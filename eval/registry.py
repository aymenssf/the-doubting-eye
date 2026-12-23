"""Local MLflow model versions pair immutable ONNX weights with a matching policy."""

import argparse
import json
import os
from pathlib import Path

from app.vision.data import digest, save

NAME = "surface-inspection"


def client():
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    from mlflow import MlflowClient

    return MlflowClient(tracking_uri=Path("artifacts/registry").resolve().as_uri())


def register(engine):
    model = Path("artifacts") / f"{engine}.onnx"
    policy = Path("artifacts") / f"{engine}-fixed.json"
    if json.loads(policy.read_text())["identity"]["model"] != digest(model):
        raise ValueError("Recalibrate before registration")
    c = client()
    if not c.search_registered_models(f"name = '{NAME}'"):
        c.create_registered_model(NAME)
    import shutil
    import uuid

    root = Path("artifacts/registry/bundles") / uuid.uuid4().hex
    root.mkdir(parents=True)
    for p in (model, policy):
        shutil.copyfile(p, root / p.name)
    version = c.create_model_version(
        NAME,
        root.resolve().as_uri(),
        tags={"engine": engine, "model": digest(model), "policy": digest(policy)},
    )
    print(version.version)


def activate(version):
    from urllib.parse import unquote, urlparse

    c = client()
    v = c.get_model_version(NAME, version)
    root = Path(unquote(urlparse(v.source).path)).resolve()
    engine = v.tags["engine"]
    if not root.is_relative_to(Path("artifacts/registry").resolve()) or engine not in (
        "int8",
        "fp32",
    ):
        raise ValueError("Expected local registered model")
    if (
        digest(root / f"{engine}.onnx") != v.tags["model"]
        or digest(root / f"{engine}-fixed.json") != v.tags["policy"]
    ):
        raise ValueError("Bundle changed")
    c.set_registered_model_alias(NAME, "champion", version)
    save(
        "artifacts/active.json",
        dict(
            version=version,
            engine=engine,
            root=str(root.relative_to(Path.cwd())),
            model=v.tags["model"],
            policy=v.tags["policy"],
        ),
    )
    print("Selected", version, engine)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--register", choices=["fp32", "int8"])
    mode.add_argument("--activate", type=int)
    args = p.parse_args()
    if args.register:
        register(args.register)
    else:
        activate(args.activate)
