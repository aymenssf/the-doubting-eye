import random
from pathlib import Path

import numpy as np
import onnx
import torch
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static

from app.vision.data import SEED, digest, load, rows, save
from app.vision.inference import Predictor
from app.vision.model import network, tensor


class Representative(CalibrationDataReader):
    def __init__(self):
        sample = random.Random(SEED).sample(rows("train"), 64)
        self.stream = iter({"image": tensor(load(r))[None]} for r in sample)

    def get_next(self):
        return next(self.stream, None)


def export():
    torch.set_num_threads(4)
    model = network()
    fp = "artifacts/fp32.onnx"
    quant = "artifacts/int8.onnx"
    inp = torch.from_numpy(tensor(load(rows("val")[0]))[None])
    torch.onnx.export(
        model,
        inp,
        fp,
        input_names=["image"],
        output_names=["logits"],
        opset_version=17,
        dynamo=False,
    )
    onnx.checker.check_model(fp)
    engine = Predictor("fp32")
    diffs = []
    with torch.inference_mode():
        for r in rows("val")[:10]:
            x = tensor(load(r))[None]
            a = model(torch.from_numpy(x)).numpy()
            b = engine.session.run(None, {"image": x})[0]
            diffs.append(float(abs(a - b).max()))
            np.testing.assert_allclose(a, b, atol=2e-4, rtol=1e-4)
    quantize_static(
        fp,
        quant,
        Representative(),
        quant_format=QuantFormat.QDQ,
        per_channel=True,
        activation_type=QuantType.QInt8,
        weight_type=QuantType.QInt8,
        op_types_to_quantize=["Conv"],
    )
    onnx.checker.check_model(quant)
    result = dict(
        source=digest("artifacts/best.pt"),
        max_logit_diff=max(diffs),
        sizes={p: Path(p).stat().st_size for p in (fp, quant)},
    )
    save("artifacts/export.json", result)
    print(result)


if __name__ == "__main__":
    export()
