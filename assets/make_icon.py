"""Erzeugt assets/icon.ico + icon.png (Funke ueber Profil-Balken). Aufruf: python assets/make_icon.py"""
import math, os
from PIL import Image, ImageDraw, ImageFilter

N, SS = 256, 4
W = N * SS
img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, W - 1, W - 1], radius=W // 5, fill=(24, 30, 48, 255))
# Balken (Flamegraph-Andeutung)
bars = [(0.18, 0.62), (0.34, 0.78), (0.50, 0.70), (0.66, 0.84), (0.82, 0.74)]
for i, (cx, top) in enumerate(bars):
    col = (255, 170 - i * 18, 40 + i * 10, 255)
    d.rounded_rectangle([(cx - 0.055) * W, 0.92 * W - (0.92 - top) * W * 0.0 - (1 - top) * W * 0.55,
                         (cx + 0.055) * W, 0.92 * W], radius=int(0.02 * W), fill=col)
# Funke: vierzackiger Stern mit Glow
def star(cx, cy, R, r):
    pts = []
    for k in range(8):
        a = math.pi / 4 * k - math.pi / 2
        rad = R if k % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts
glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
ImageDraw.Draw(glow).polygon(star(W * .5, W * .33, W * .30, W * .09), fill=(255, 200, 60, 200))
glow = glow.filter(ImageFilter.GaussianBlur(W * 0.025))
img = Image.alpha_composite(img, glow)
d = ImageDraw.Draw(img)
d.polygon(star(W * .5, W * .33, W * .27, W * .075), fill=(255, 226, 90, 255))
d.polygon(star(W * .5, W * .33, W * .13, W * .04), fill=(255, 250, 220, 255))
out = img.resize((N, N), Image.LANCZOS)
here = os.path.dirname(os.path.abspath(__file__))
out.save(os.path.join(here, "icon.png"))
out.save(os.path.join(here, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
