"""The networks of LivePortrait, which studio.face uses to move a face.

LivePortrait (Guo et al., "LivePortrait: Efficient Portrait Animation with Stitching and Retargeting Control",
2024) animates a portrait from a single picture.  It is five networks:

    F  Appearance  a 256 x 256 picture of the face -> its appearance as a volume (32 channels, 16 deep, 64 x 64)
    M  Motion      the same picture -> 21 key points at rest, the head's rotation, the expression, size and place
    W  Warp        the volume, the key points as they are and as they should be -> the volume, moved
    G  Decoder     the moved volume -> a 512 x 512 picture
    S  three small networks that keep the moved face joined to the still and open or close lips and eyes

This file only defines them, with the sizes of the released model fixed, and loads the weights the authors
published (``python -m studio.fetch liveportrait``).  Those weights are read as plain tensors; no code is
downloaded or run from anywhere else.  Every parameter keeps the name it has in the released files, so each
file loads strictly: a weight without a place, or a place without a weight, is an error.

The definitions follow the authors' reference implementation (github.com/KwaiVGI/LivePortrait), which carries
this notice:

    MIT License

    Copyright (c) 2024 Kuaishou Visual Generation and Interaction Center

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

The motion network's backbone is a ConvNeXt V2 (Woo et al., "ConvNeXt V2: Co-designing and Scaling ConvNets
with Masked Autoencoders", 2023), written here from the paper.
"""
import torch
import torch.nn.functional as F
from torch import nn

KP = 21                 # implicit key points
DEPTH, CHANNELS = 16, 32   # the appearance volume


# ------------------------------------------------------------------ building blocks
class Same2d(nn.Module):
    """Convolution, batch norm, ReLU; the size stays."""

    def __init__(self, cin, cout, leaky=False):
        super().__init__()
        self.conv = nn.Conv2d(cin, cout, 3, padding=1)
        self.norm = nn.BatchNorm2d(cout)
        self.leaky = leaky

    def forward(self, x):
        x = self.norm(self.conv(x))
        return F.leaky_relu(x) if self.leaky else F.relu(x)


class Down2d(nn.Module):
    def __init__(self, cin, cout):
        super().__init__()
        self.conv = nn.Conv2d(cin, cout, 3, padding=1)
        self.norm = nn.BatchNorm2d(cout)

    def forward(self, x):
        return F.avg_pool2d(F.relu(self.norm(self.conv(x))), 2)


class Down3d(nn.Module):
    """Halves height and width of a volume; the depth stays."""

    def __init__(self, cin, cout):
        super().__init__()
        self.conv = nn.Conv3d(cin, cout, 3, padding=1)
        self.norm = nn.BatchNorm3d(cout)

    def forward(self, x):
        return F.avg_pool3d(F.relu(self.norm(self.conv(x))), (1, 2, 2))


class Up3d(nn.Module):
    def __init__(self, cin, cout):
        super().__init__()
        self.conv = nn.Conv3d(cin, cout, 3, padding=1)
        self.norm = nn.BatchNorm3d(cout)

    def forward(self, x):
        return F.relu(self.norm(self.conv(F.interpolate(x, scale_factor=(1, 2, 2)))))


class Res3d(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.conv1 = nn.Conv3d(c, c, 3, padding=1)
        self.conv2 = nn.Conv3d(c, c, 3, padding=1)
        self.norm1 = nn.BatchNorm3d(c)
        self.norm2 = nn.BatchNorm3d(c)

    def forward(self, x):
        y = self.conv1(F.relu(self.norm1(x)))
        return x + self.conv2(F.relu(self.norm2(y)))


# ------------------------------------------------------------------ F: appearance
class Appearance(nn.Module):
    def __init__(self):
        super().__init__()
        self.first = Same2d(3, 64)
        self.down_blocks = nn.ModuleList([Down2d(64, 128), Down2d(128, 256)])
        self.second = nn.Conv2d(256, CHANNELS * DEPTH, 1)
        self.resblocks_3d = nn.Sequential()
        for i in range(6):
            self.resblocks_3d.add_module(f"3dr{i}", Res3d(CHANNELS))

    def forward(self, picture):
        x = self.first(picture)
        for down in self.down_blocks:
            x = down(x)
        x = self.second(x)
        b, _, h, w = x.shape
        return self.resblocks_3d(x.view(b, CHANNELS, DEPTH, h, w))


# ------------------------------------------------------------------ M: motion
class ChannelNorm(nn.Module):
    """Layer norm over the channels of a picture (N, C, H, W)."""

    def __init__(self, c, eps=1e-6):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(c))
        self.bias = nn.Parameter(torch.zeros(c))
        self.eps = eps

    def forward(self, x):
        mean = x.mean(1, keepdim=True)
        var = (x - mean).pow(2).mean(1, keepdim=True)
        return self.weight[:, None, None] * ((x - mean) / torch.sqrt(var + self.eps)) + self.bias[:, None, None]


class ResponseNorm(nn.Module):
    """ConvNeXt V2's global response normalisation, on (N, H, W, C)."""

    def __init__(self, c):
        super().__init__()
        self.gamma = nn.Parameter(torch.zeros(1, 1, 1, c))
        self.beta = nn.Parameter(torch.zeros(1, 1, 1, c))

    def forward(self, x):
        g = torch.norm(x, p=2, dim=(1, 2), keepdim=True)
        return self.gamma * (x * (g / (g.mean(-1, keepdim=True) + 1e-6))) + self.beta + x


class NextBlock(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.dwconv = nn.Conv2d(c, c, 7, padding=3, groups=c)
        self.norm = nn.LayerNorm(c, eps=1e-6)
        self.pwconv1 = nn.Linear(c, 4 * c)
        self.grn = ResponseNorm(4 * c)
        self.pwconv2 = nn.Linear(4 * c, c)

    def forward(self, x):
        y = self.norm(self.dwconv(x).permute(0, 2, 3, 1))
        y = self.pwconv2(self.grn(F.gelu(self.pwconv1(y))))
        return x + y.permute(0, 3, 1, 2)


class ConvNeXtV2(nn.Module):
    """The "tiny" ConvNeXt V2, with one linear head for each thing the model reads in a face."""

    def __init__(self, depths=(3, 3, 9, 3), widths=(96, 192, 384, 768), bins=66):
        super().__init__()
        self.downsample_layers = nn.ModuleList([nn.Sequential(nn.Conv2d(3, widths[0], 4, stride=4), ChannelNorm(widths[0]))])
        for a, b in zip(widths, widths[1:]):
            self.downsample_layers.append(nn.Sequential(ChannelNorm(a), nn.Conv2d(a, b, 2, stride=2)))
        self.stages = nn.ModuleList([nn.Sequential(*[NextBlock(c) for _ in range(n)]) for n, c in zip(depths, widths)])
        c = widths[-1]
        self.norm = nn.LayerNorm(c, eps=1e-6)
        self.fc_kp = nn.Linear(c, 3 * KP)       # the key points of the face at rest
        self.fc_exp = nn.Linear(c, 3 * KP)      # how the expression moves each of them
        self.fc_scale = nn.Linear(c, 1)
        self.fc_t = nn.Linear(c, 3)
        self.fc_pitch = nn.Linear(c, bins)      # the rotation, each angle as a distribution over 3-degree bins
        self.fc_yaw = nn.Linear(c, bins)
        self.fc_roll = nn.Linear(c, bins)

    def forward(self, x):
        for down, stage in zip(self.downsample_layers, self.stages):
            x = stage(down(x))
        x = self.norm(x.mean([-2, -1]))
        return dict(kp=self.fc_kp(x), exp=self.fc_exp(x), scale=self.fc_scale(x), t=self.fc_t(x),
                    pitch=self.fc_pitch(x), yaw=self.fc_yaw(x), roll=self.fc_roll(x))


class Motion(nn.Module):
    def __init__(self):
        super().__init__()
        self.detector = ConvNeXtV2()

    def forward(self, picture):
        return self.detector(picture)


# ------------------------------------------------------------------ W: warp
def volume_grid(d, h, w, like):
    """Where each cell of a d x h x w volume is: (d, h, w, 3) of x (right), y (down), z (inward), each -1..1."""
    axis = lambda n: 2 * (torch.arange(n).type(like.dtype).to(like.device) / (n - 1)) - 1
    z, y, x = torch.meshgrid(axis(d), axis(h), axis(w), indexing="ij")
    return torch.stack([x, y, z], -1)


class Hourglass(nn.Module):
    def __init__(self, cin, base, blocks, widest):
        super().__init__()
        width = lambda i: min(widest, base * 2 ** i)
        self.encoder, self.decoder = nn.Module(), nn.Module()
        self.encoder.down_blocks = nn.ModuleList([Down3d(cin if i == 0 else width(i), width(i + 1)) for i in range(blocks)])
        self.decoder.up_blocks = nn.ModuleList([Up3d((1 if i == blocks - 1 else 2) * width(i + 1), width(i))
                                                for i in reversed(range(blocks))])
        self.out_filters = base + cin
        self.decoder.conv = nn.Conv3d(self.out_filters, self.out_filters, 3, padding=1)
        self.decoder.norm = nn.BatchNorm3d(self.out_filters)

    def forward(self, x):
        kept = [x]
        for down in self.encoder.down_blocks:
            kept.append(down(kept[-1]))
        out = kept.pop()
        for up in self.decoder.up_blocks:
            out = torch.cat([up(out), kept.pop()], 1)
        return F.relu(self.decoder.norm(self.decoder.conv(out)))


class DenseMotion(nn.Module):
    """From the key points as they are and as they should be: where each cell of the moved volume comes from."""

    def __init__(self, compress=4):
        super().__init__()
        self.hourglass = Hourglass((KP + 1) * (compress + 1), 32, 5, 1024)
        self.mask = nn.Conv3d(self.hourglass.out_filters, KP + 1, 7, padding=3)
        self.compress = nn.Conv3d(CHANNELS, compress, 1)
        self.norm = nn.BatchNorm3d(compress)
        self.occlusion = nn.Conv2d(self.hourglass.out_filters * DEPTH, 1, 7, padding=3)

    def forward(self, feature, kp_driving, kp_source):
        b, _, d, h, w = feature.shape
        small = F.relu(self.norm(self.compress(feature)))
        grid = volume_grid(d, h, w, kp_source).view(1, 1, d, h, w, 3)
        new, old = kp_driving.view(b, KP, 1, 1, 1, 3), kp_source.view(b, KP, 1, 1, 1, 3)
        # one candidate for every key point (the whole volume moved as that point moved) and one for what stays
        moves = torch.cat([grid.repeat(b, 1, 1, 1, 1, 1), grid - new + old], 1)
        moved = F.grid_sample(small.unsqueeze(1).repeat(1, KP + 1, 1, 1, 1, 1).view(b * (KP + 1), -1, d, h, w),
                              moves.view(b * (KP + 1), d, h, w, 3), align_corners=False).view(b, KP + 1, -1, d, h, w)
        bump = lambda kp: torch.exp(-0.5 * ((grid - kp) ** 2).sum(-1) / 0.01)
        heat = bump(new) - bump(old)
        heat = torch.cat([torch.zeros(b, 1, d, h, w).type(heat.type()).to(heat.device), heat], 1).unsqueeze(2)
        x = self.hourglass(torch.cat([heat, moved], 2).view(b, -1, d, h, w))
        # each cell takes a mixture of the candidates.  The mixing is done in full precision whatever precision the
        # convolutions run in: weights that do not add up to exactly one would shift the whole picture a little
        weight = F.softmax(self.mask(x).float(), 1).unsqueeze(2)
        flow = (moves.permute(0, 1, 5, 2, 3, 4) * weight).sum(1).permute(0, 2, 3, 4, 1)
        return flow, torch.sigmoid(self.occlusion(x.view(b, -1, h, w)))


class Warp(nn.Module):
    def __init__(self):
        super().__init__()
        self.dense_motion_network = DenseMotion()
        self.third = Same2d(CHANNELS * DEPTH, 256, leaky=True)
        self.fourth = nn.Conv2d(256, 256, 1)

    def forward(self, feature, kp_driving, kp_source):
        """The moved appearance as a 256-channel picture for the decoder, and the flow that moved it."""
        flow, seen = self.dense_motion_network(feature, kp_driving, kp_source)
        out = F.grid_sample(feature, flow, align_corners=False)
        b, c, d, h, w = out.shape
        return self.fourth(self.third(out.view(b, c * d, h, w))) * seen, flow


# ------------------------------------------------------------------ G: decoder
class Spade(nn.Module):
    """Normalise, then scale and shift every place by what the moved appearance says about it."""

    def __init__(self, c, guide):
        super().__init__()
        self.mlp_shared = nn.Sequential(nn.Conv2d(guide, 128, 3, padding=1), nn.ReLU())
        self.mlp_gamma = nn.Conv2d(128, c, 3, padding=1)
        self.mlp_beta = nn.Conv2d(128, c, 3, padding=1)

    def forward(self, x, guide):
        a = self.mlp_shared(F.interpolate(guide, size=x.shape[2:], mode="nearest"))
        return F.instance_norm(x) * (1 + self.mlp_gamma(a)) + self.mlp_beta(a)


class SpadeRes(nn.Module):
    def __init__(self, cin, cout, guide):
        super().__init__()
        mid = min(cin, cout)
        self.conv_0 = nn.Conv2d(cin, mid, 3, padding=1)
        self.conv_1 = nn.Conv2d(mid, cout, 3, padding=1)
        self.norm_0 = Spade(cin, guide)
        self.norm_1 = Spade(mid, guide)
        self.narrows = cin != cout
        if self.narrows:
            self.conv_s = nn.Conv2d(cin, cout, 1, bias=False)
            self.norm_s = Spade(cin, guide)

    def forward(self, x, guide):
        skip = self.conv_s(self.norm_s(x, guide)) if self.narrows else x
        y = self.conv_0(F.leaky_relu(self.norm_0(x, guide), 0.2))
        return skip + self.conv_1(F.leaky_relu(self.norm_1(y, guide), 0.2))


class Decoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = nn.Conv2d(256, 512, 3, padding=1)
        for i in range(6):
            setattr(self, f"G_middle_{i}", SpadeRes(512, 512, 256))
        self.up_0 = SpadeRes(512, 256, 256)
        self.up_1 = SpadeRes(256, 64, 256)
        self.conv_img = nn.Sequential(nn.Conv2d(64, 3 * 4, 3, padding=1), nn.PixelShuffle(2))

    def forward(self, feature):
        x = self.fc(feature)
        for i in range(6):
            x = getattr(self, f"G_middle_{i}")(x, feature)
        x = self.up_0(F.interpolate(x, scale_factor=2), feature)
        x = self.up_1(F.interpolate(x, scale_factor=2), feature)
        return torch.sigmoid(self.conv_img(F.leaky_relu(x, 0.2)))


def plain_convolutions(weights):
    """The decoder was trained with spectral normalisation, which stores each convolution as a raw weight and
    two vectors u, v; at inference the weight used is raw / (u . raw v).  Do that division once, here."""
    out = {}
    for key, value in weights.items():
        if key.endswith(".weight_orig"):
            name = key[:-len("_orig")]
            out[name] = value / torch.dot(weights[name + "_u"], torch.mv(value.flatten(1), weights[name + "_v"]))
        elif not key.endswith((".weight_u", ".weight_v")):
            out[key] = value
    return out


# ------------------------------------------------------------------ S: stitching, lips, eyes
def small_network(cin, hidden, cout):
    layers = []
    for h in hidden:
        layers += [nn.Linear(cin, h), nn.ReLU()]
        cin = h
    return nn.Sequential(*layers, nn.Linear(cin, cout))


SMALL = {
    # name: (part of the released file, inputs, hidden layers, outputs)
    "stitch": ("retarget_shoulder", 2 * 3 * KP, (128, 128, 64), 3 * KP + 2),     # both sets of key points -> a correction and a shift
    "lip": ("retarget_mouth", 3 * KP + 2, (128, 128, 64), 3 * KP),              # key points, lips now, lips wanted -> a correction
    "eye": ("retarget_eye", 3 * KP + 3, (256, 256, 128, 128, 64), 3 * KP),      # key points, each eye now, eyes wanted -> a correction
}


def load(root):
    """All the networks, ready for inference.  `root` holds base_models/ and retargeting_models/ as published."""
    read = lambda path: torch.load(path, map_location="cpu", weights_only=True)
    nets = {}
    for key, kind, name in (("F", Appearance, "appearance_feature_extractor"), ("M", Motion, "motion_extractor"),
                            ("W", Warp, "warping_module"), ("G", Decoder, "spade_generator")):
        weights = read(root / "base_models" / f"{name}.pth")
        nets[key] = kind()
        nets[key].load_state_dict(plain_convolutions(weights) if key == "G" else weights)
    parts = read(root / "retargeting_models" / "stitching_retargeting_module.pth")
    for key, (part, cin, hidden, cout) in SMALL.items():
        nets[key] = small_network(cin, hidden, cout)
        nets[key].load_state_dict({k.split("mlp.", 1)[1]: v for k, v in parts[part].items()})
    return {k: v.eval() for k, v in nets.items()}
