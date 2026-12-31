"""The two frozen backbones and the image preparation, shared by the extractor and infer.py.

  dino  DINOv2 ViT-S/14 (facebook/dinov2-small from the Hugging Face hub, Apache-2.0, 88 MB), input 280 x 224
  res   ResNet18 ImageNet (torchvision IMAGENET1K_V1, BSD-3-Clause code, 45 MB), input 320 x 256
"""
import os
import numpy as np, torch

MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
SIZE = {"dino": (280, 224), "res": (320, 256)}      # width, height
STAT_NAMES = ["grey_mean", "grey_std", "white_share", "dark_share", "saturation", "laplace", "top_mean", "bottom_mean",
              "edge_share", "flat_share"]


class Dino(torch.nn.Module):
    def __init__(self):
        super().__init__()
        from transformers import AutoModel
        self.m = AutoModel.from_pretrained("facebook/dinov2-small").eval()

    def forward(self, x):
        h = self.m(pixel_values=x).last_hidden_state                 # [B, 1 + 16 * 20, 384]
        cls, pt = h[:, 0], h[:, 1:]
        grid = torch.nn.functional.adaptive_avg_pool2d(pt.transpose(1, 2).reshape(len(x), 384, 16, 20), (4, 5))
        return torch.cat([cls, pt.mean(1)], 1), grid.flatten(2).transpose(1, 2)


class Res(torch.nn.Module):
    def __init__(self):
        super().__init__()
        import torchvision
        m = torchvision.models.resnet18(weights="IMAGENET1K_V1")
        self.body = torch.nn.Sequential(m.conv1, m.bn1, m.relu, m.maxpool, m.layer1, m.layer2, m.layer3, m.layer4).eval()

    def forward(self, x):
        f = self.body(x)                                             # [B, 512, 8, 10]
        return f.mean((2, 3)), torch.nn.functional.adaptive_avg_pool2d(f, (3, 4)).flatten(2).transpose(1, 2)


def load_backbone(tag):
    net = Dino() if tag == "dino" else Res()
    for p in net.parameters(): p.requires_grad_(False)
    return net.eval()


def prep(im, tag):
    """PIL RGB image -> normalised tensor [3, H, W] at the backbone's size."""
    from PIL import Image
    a = np.asarray(im.resize(SIZE[tag], Image.BICUBIC if tag == "dino" else Image.BILINEAR), np.float32) / 255.0
    return torch.from_numpy(((a - MEAN) / STD).transpose(2, 0, 1).copy())


def image_stats(im):
    """Ten plain statistics of a still (no learning) and a 32 x 26 grey thumbnail."""
    from PIL import Image
    a = np.asarray(im, np.float32); g = a.mean(2); h = g.shape[0]
    lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    s = np.array([g.mean(), g.std(), (g > 240).mean(), (g < 20).mean(), (a.max(2) - a.min(2)).mean() / 255.0, lap.mean(),
                  g[: h // 3].mean(), g[-(h // 3):].mean(), (lap > 40).mean(), (lap < 2).mean()], np.float32)
    return s, np.asarray(im.convert("L").resize((32, 26), Image.BOX), np.uint8)
