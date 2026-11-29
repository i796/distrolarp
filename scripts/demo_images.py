"""Draw the original demo pictures used in the README screenshots (no third-party art)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def penguin(size=512):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = size / 512
    def e(box, fill):
        d.ellipse([v * s for v in box], fill=fill)
    e((150, 380, 250, 440), (245, 166, 35, 255))   # feet
    e((262, 380, 362, 440), (245, 166, 35, 255))
    e((130, 120, 382, 420), (28, 30, 38, 255))      # body
    e((175, 190, 337, 410), (240, 240, 235, 255))   # belly
    e((170, 40, 342, 210), (28, 30, 38, 255))       # head
    e((205, 95, 245, 140), (255, 255, 255, 255))    # eyes
    e((267, 95, 307, 140), (255, 255, 255, 255))
    e((220, 110, 238, 132), (20, 20, 20, 255))
    e((274, 110, 292, 132), (20, 20, 20, 255))
    d.polygon([(226 * s, 150 * s), (286 * s, 150 * s), (256 * s, 185 * s)], fill=(245, 166, 35, 255))  # beak
    e((105, 200, 165, 340), (28, 30, 38, 255))      # wings
    e((347, 200, 407, 340), (28, 30, 38, 255))
    return im


def planet(size=512):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((96, 96, 416, 416), fill=(120, 80, 255, 140))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(28)))
    body = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    for i in range(160, 0, -1):  # radial gradient, light from the top left
        t = i / 160
        col = (int(40 + 180 * (1 - t)), int(60 + 90 * (1 - t)), int(200 + 40 * (1 - t)), 255)
        cx, cy = 256 - (160 - i) * 0.25, 256 - (160 - i) * 0.25
        bd.ellipse((cx - i, cy - i, cx + i, cy + i), fill=col)
    im = Image.alpha_composite(im, body)
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((40, 215, 472, 300), outline=(255, 200, 120, 255), width=14)
    ring = ring.rotate(-18, resample=Image.BICUBIC)
    return Image.alpha_composite(im, ring)


def sunset(w=640, h=400):
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(255 - 120 * t), int(120 - 80 * t), int(80 + 90 * t), 255))
    d.ellipse((w / 2 - 80, h * 0.45 - 80, w / 2 + 80, h * 0.45 + 80), fill=(255, 220, 120, 255))
    d.polygon([(0, h), (0, h * 0.62), (140, h * 0.42), (260, h * 0.6), (390, h * 0.38), (520, h * 0.58),
               (w, h * 0.45), (w, h)], fill=(45, 30, 70, 255))
    d.polygon([(0, h), (0, h * 0.8), (180, h * 0.66), (330, h * 0.8), (470, h * 0.7), (w, h * 0.82),
               (w, h)], fill=(25, 18, 45, 255))
    return im


def heart(size=24, scale=20):
    rows = ["..XX...XX..", ".XXXX.XXXX.", "XXXXXXXXXXX", "XXXXXXXXXXX", ".XXXXXXXXX.",
            "..XXXXXXX..", "...XXXXX...", "....XXX....", ".....X....."]
    im = Image.new("RGBA", (len(rows[0]) * scale, len(rows) * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == "X":
                shade = 255 - y * 12
                d.rectangle((x * scale, y * scale, x * scale + scale - 2, y * scale + scale - 2),
                            fill=(shade, 50, 90, 255))
    return im


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-images")
    out.mkdir(parents=True, exist_ok=True)
    penguin().save(out / "penguin.png")
    planet().save(out / "planet.png")
    sunset().save(out / "sunset.png")
    heart().save(out / "pixel-heart.png")
    print("wrote", out)
