#!/usr/bin/env python3
"""Lets the green beams of Marathon 2's wall 17:23 stand in front of the rock between them.

The renderer works a wall's heights out from its normal map, in which beams and rock look about
as high. This writes the edges of the beams into that map and calms the rock.
beams.py <bump.jpg as it was> <out.jpg> [mask.png]
"""
import sys
import numpy as np
from PIL import Image, ImageDraw

bump, out = sys.argv[1:3]
m = np.asarray(Image.open(bump).convert('RGB')).astype(float)


def blur(a, r):  # the picture repeats
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.fftfreq(a.shape[1])[None]
    return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * r) ** 2 * (fx * fx + fy * fy))).real


# The corners of the beams in the albedo, in its 512 pixels. Grooves between them lie halfway down.
BEAMS = [
    [(10, 0), (127, 0), (247, 137), (247, 161), (161, 161)],
    [(257, 134), (392, 0), (512, 0), (352, 161), (257, 161)],
    [(0, 168), (512, 168), (512, 215), (0, 215)],
    [(0, 232), (512, 232), (512, 287), (0, 287)],
    [(208, 303), (228, 300), (248, 300), (248, 427), (108, 512), (0, 512)],
    [(257, 300), (295, 300), (310, 311), (512, 506), (512, 512), (395, 512), (257, 428)],
]
GROOVES = [(0, 161, 512, 291), (248, 138, 257, 426)]
plan = Image.new('L', (2048, 2048))
draw = ImageDraw.Draw(plan)
for box in GROOVES:
    draw.rectangle([4 * n for n in box], fill=128)
for beam in BEAMS:
    draw.polygon([(4 * x, 4 * y) for x, y in beam], fill=255)
draw.rectangle([4 * n for n in GROOVES[1]], fill=128)
high = blur(np.asarray(plan.resize((m.shape[1], m.shape[0]), Image.BOX)).astype(float), 1.6) / 255
slope = 22.0  # how high a beam is, in pixels
gx = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) / 2 * slope
gy = (np.roll(high, -1, 0) - np.roll(high, 1, 0)) / 2 * slope
nx, ny = m[..., 0] / 127.5 - 1, m[..., 1] / 127.5 - 1
nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.05, 1))
calm = 0.35 + 0.65 * high
x, y = nx / nz * calm - gx, ny / nz * calm + gy
length = np.sqrt(x * x + y * y + 1)
m[..., 0], m[..., 1] = (x / length + 1) * 127.5, (y / length + 1) * 127.5
Image.fromarray(np.clip(m + 0.5, 0, 255).astype(np.uint8)).save(out, quality=92)
if len(sys.argv) > 3:  # to look at what it took for beams
    Image.fromarray((high * 255).astype(np.uint8)).save(sys.argv[3])
