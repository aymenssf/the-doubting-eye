import os

import numpy as np
import torch
from PIL import Image, ImageOps
from torch import nn
from torchvision.models import ResNet18_Weights, resnet18

from app.vision.data import SIZE


def tensor(im):
    x = (
        np.asarray(
            ImageOps.pad(im.convert("RGB"), SIZE, method=Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        / 255
    )
    return (
        ((x - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225]))
        .transpose(2, 0, 1)
        .copy()
    )


def restore(prob, im):
    w, h = im.size
    scale = min(SIZE[0] / w, SIZE[1] / h)
    rw, rh = round(w * scale), round(h * scale)
    a, b = round((SIZE[0] - rw) / 2), round((SIZE[1] - rh) / 2)
    return np.asarray(
        Image.fromarray(prob.astype("float32"))
        .crop((a, b, a + rw, b + rh))
        .resize(im.size, Image.Resampling.BILINEAR)
    )


def block(cin, cout):
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1, bias=False),
        nn.BatchNorm2d(cout),
        nn.ReLU(),
        nn.Conv2d(cout, cout, 3, padding=1, bias=False),
        nn.BatchNorm2d(cout),
        nn.ReLU(),
    )


class UNet(nn.Module):
    def __init__(self, pretrained=False):
        super().__init__()
        os.environ.setdefault("TORCH_HOME", "artifacts/torch")
        net = resnet18(weights=ResNet18_Weights.DEFAULT if pretrained else None)
        self.encoder = nn.ModuleList(
            [
                nn.Sequential(net.conv1, net.bn1, net.relu),
                nn.Sequential(net.maxpool, net.layer1),
                net.layer2,
                net.layer3,
                net.layer4,
            ]
        )
        self.decoder = nn.ModuleList(
            [block(768, 128), block(256, 64), block(128, 32), block(96, 16)]
        )
        self.head = nn.Conv2d(16, 1, 1)

    def forward(self, x):
        skips = []
        for layer in self.encoder:
            x = layer(x)
            skips.append(x)
        for layer, skip in zip(self.decoder, reversed(skips[:-1]), strict=False):
            x = layer(torch.cat([nn.functional.interpolate(x, scale_factor=2), skip], 1))
        return nn.functional.interpolate(
            self.head(x), scale_factor=2, mode="bilinear", align_corners=False
        )


def network(device="cpu"):
    model = UNet()
    model.load_state_dict(torch.load("artifacts/best.pt", map_location="cpu", weights_only=True))
    return model.eval().to(device)
