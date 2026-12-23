"""Independent, frozen ImageNet features. The segmentation model is never queried here."""

import os
from functools import lru_cache

import numpy as np
import torch
from torch.nn import functional as F
from torchvision.models import ResNet18_Weights, resnet18


@lru_cache
def encoder():
    os.environ.setdefault("TORCH_HOME", "artifacts/torch")
    return resnet18(weights=ResNet18_Weights.DEFAULT).eval()


@torch.inference_mode()
def patches(images):
    net = encoder()
    x = (
        torch.tensor(np.stack([np.asarray(i.resize((96, 256))) for i in images])).permute(
            0, 3, 1, 2
        )
        / 255.0
    )
    x = (x - torch.tensor([0.485, 0.456, 0.406])[None, :, None, None]) / torch.tensor(
        [0.229, 0.224, 0.225]
    )[None, :, None, None]
    a = net.layer2(net.layer1(net.maxpool(net.relu(net.bn1(net.conv1(x))))))
    b = net.layer3(a)
    out = torch.cat([F.avg_pool2d(a, 2), b], 1)
    return F.normalize(F.avg_pool2d(out, 3, 1, 1), dim=1).flatten(2).transpose(1, 2).contiguous()


def distance(x, bank):
    # Maximum nearest-neighbour cosine distance across the patch grid.
    return 1 - (x @ bank.T).amax(2).amin(1)


def quality(im):
    x = np.asarray(im.convert("L").resize((96, 256)), dtype=float)
    return [float(x.mean()), float(x.std()), float(np.abs(np.diff(x)).mean())]


def limits(q):
    center = np.median(q, 0)
    scale = np.maximum(np.median(np.abs(q - center), 0) * 1.4826, 1e-6)
    return dict(
        center=center.tolist(),
        scale=scale.tolist(),
        limit=float(np.quantile(np.max(abs(q - center) / scale, axis=1), 0.99, method="higher")),
    )


def shift(im, config):
    return float(np.max(np.abs(np.array(quality(im)) - config["center"]) / config["scale"]))
