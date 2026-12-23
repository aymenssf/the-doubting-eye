from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.special import expit

from app.vision.data import digest
from app.vision.model import network, restore, tensor


def components(prob):
    labels, _n = ndimage.label(prob >= 0.5, np.ones((3, 3)))
    regions = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        values = prob[ys, xs][labels[ys, xs] == i]
        regions.append(
            dict(
                box=[xs.start, ys.start, xs.stop, ys.stop],
                area=int(len(values)),
                confidence=float(values.mean()),
            )
        )
    return sorted(regions, key=lambda r: -r["confidence"])


def observe(prob):
    score = float(np.partition(prob.ravel(), -16)[-16:].mean())
    regions = components(prob)
    y, x = map(int, np.unravel_index(prob.argmax(), prob.shape))
    box = regions[0]["box"] if regions else [x, y, x + 1, y + 1]
    return dict(score=score, box=box, area=sum(r["area"] for r in regions), count=len(regions))


def overlay(im, p):
    return Image.composite(
        Image.new("RGB", im.size, "#ff572b"),
        im,
        Image.fromarray(((p >= 0.5) * 118).astype("uint8")),
    )


def annotated(im, p):
    out = overlay(im, p)
    draw = ImageDraw.Draw(out)
    for r in components(p):
        draw.rectangle(r["box"], outline="#ffbe47", width=2)
    return out


class Predictor:
    def __init__(self, mode="torch", device="cpu", root="artifacts"):
        self.root = Path(root)
        self.mode = mode
        self.device = device
        if mode == "torch":
            self.model = network(device)
            self.fingerprint = digest("artifacts/best.pt")
        else:
            import onnxruntime as ort

            path = self.root / f"{mode}.onnx"
            self.fingerprint = digest(path)
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 4
            self.session = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])

    def __call__(self, im):
        x = tensor(im)[None]
        if self.mode == "torch":
            import torch

            with torch.no_grad():
                logits = self.model(torch.from_numpy(x).to(self.device)).cpu().numpy()
        else:
            logits = self.session.run(None, {"image": x})[0]
        if not np.isfinite(logits).all():
            raise ValueError("invalid inference")
        return restore(expit(logits[0, 0]), im)


def recheck(predict, im, prob, action):
    if action == "flip":
        return np.fliplr(predict(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))), [0, 0, *im.size]
    if action != "zoom":
        raise ValueError("unsupported action")
    x, y, u, v = observe(prob)["box"]
    w, h = im.size
    cw, ch = min(w, max(w // 2, u - x + 32)), min(h, max(h // 2, v - y + 32))
    left = max(0, min((x + u - cw) // 2, w - cw))
    top = max(0, min((y + v - ch) // 2, h - ch))
    box = [left, top, left + cw, top + ch]
    out = prob.copy()
    out[top : top + ch, left : left + cw] = predict(im.crop(box))
    return out, box
