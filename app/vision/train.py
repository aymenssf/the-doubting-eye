import argparse
import os
import random
from pathlib import Path

import numpy as np
import torch
import yaml
from PIL import Image, ImageEnhance, ImageOps
from sklearn.metrics import average_precision_score
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

from app.vision.data import SEED, SIZE, digest, load, mask, rows, save
from app.vision.model import UNet, tensor


class Images(Dataset):
    def __init__(self, split):
        self.items = rows(split)
        self.augment = split == "train"

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        r = self.items[i]
        im, gt = load(r), mask(r)
        if self.augment:
            if random.random() < 0.5:
                im, gt = ImageOps.mirror(im), ImageOps.mirror(gt)
            if random.random() < 0.5:
                im, gt = ImageOps.flip(im), ImageOps.flip(gt)
            im = ImageEnhance.Brightness(im).enhance(random.uniform(0.85, 1.15))
        y = np.asarray(ImageOps.pad(gt, SIZE, method=Image.Resampling.NEAREST)) > 0
        return tensor(im), y[None].astype("float32")


def train(cfg, limit=0):
    random.seed(SEED)
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print("Device", device, flush=True)
    ds = Images("train")
    y = np.array([r["label"] for r in ds.items])
    sampler = WeightedRandomSampler(1 / np.bincount(y)[y], limit or len(y))
    train_loader = DataLoader(ds, batch_size=cfg["batch"], sampler=sampler)
    val = DataLoader(Images("val"), batch_size=cfg["batch"])
    model = UNet(True).to(device)
    opt = torch.optim.AdamW(
        [
            {"params": model.encoder.parameters(), "lr": cfg["encoder_rate"]},
            {"params": model.decoder.parameters()},
            {"params": model.head.parameters()},
        ],
        lr=cfg["learning_rate"],
    )
    criterion = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor([10.0], device=device))
    best = -1
    history = []
    dest = Path("artifacts/smoke" if limit else "artifacts")
    dest.mkdir(exist_ok=True, parents=True)
    for epoch in range(cfg["epochs"]):
        model.train()
        losses = []
        for x, t in train_loader:
            t = t.to(device)
            opt.zero_grad()
            logits = model(x.to(device))
            p = logits.sigmoid()
            loss = criterion(logits, t) + 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
            loss.backward()
            opt.step()
            losses.append(loss.item())
        model.eval()
        scores = []
        labels = []
        with torch.no_grad():
            for x, t in val:
                p = model(x.to(device)).sigmoid().cpu().flatten(1)
                scores.extend(p.topk(16).values.mean(1).tolist())
                labels.extend(t.flatten(1).amax(1).tolist())
                if limit and len(labels) >= 64:
                    break
        ap = float(average_precision_score(labels, scores))
        log = {"epoch": epoch + 1, "loss": float(np.mean(losses)), "val_ap": ap}
        print(log, flush=True)
        history.append(log)
        if ap > best:
            best = ap
            peak = epoch
            torch.save(model.state_dict(), dest / "best.tmp")
            os.replace(dest / "best.tmp", dest / "best.pt")
        save(
            dest / "training.json",
            {
                "config": cfg,
                "device": device,
                "seed": SEED,
                "train": digest("data/train.json"),
                "best_epoch": peak + 1,
                "history": history,
            },
        )
        if epoch - peak >= cfg["patience"]:
            break
    if not limit:
        os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
        import mlflow

        mlflow.set_tracking_uri(Path("mlruns").resolve().as_uri())
        with mlflow.start_run():
            mlflow.log_params(cfg)
            for log in history:
                mlflow.log_metrics(log, step=log["epoch"])
            mlflow.log_artifact(str(dest / "training.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path("configs/training.yaml").read_text())
    if args.smoke:
        cfg["epochs"] = 1
    train(cfg, 32 if args.smoke else 0)
