"""Image → terminal art (ANSI-coloured text) for fastfetch's "file-raw" logo type.

Styles:
  ascii    classic character ramp           1 char = 1×2 px
  detailed long 70-char ramp                1 char = 1×2 px
  blocks   ▀ half blocks (fg top, bg bottom) 1 char = 1×2 px, needs colour
  braille  ⣿ braille dots                    1 char = 2×4 px
"""
import re

from PIL import Image, ImageOps, ImageEnhance

STYLES = ("ascii", "detailed", "blocks", "braille")
COLORS = ("truecolor", "256", "none")

RAMP = " .:-=+*#%@"
RAMP_DETAILED = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
ALPHA_CUT = 100  # below this alpha a pixel counts as transparent


def _xterm256(r, g, b):
    def cube(v):
        return 0 if v < 48 else 1 if v < 115 else (v - 35) // 40
    ci = 16 + 36 * cube(r) + 6 * cube(g) + cube(b)
    grey = round((r + g + b) / 3)
    gi = 232 + min(23, max(0, (grey - 8) // 10))
    lv = [0, 95, 135, 175, 215, 255]
    cr, cg, cb = lv[cube(r)], lv[cube(g)], lv[cube(b)]
    gv = 8 + (gi - 232) * 10
    d_cube = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
    d_grey = (r - gv) ** 2 + (g - gv) ** 2 + (b - gv) ** 2
    return gi if d_grey < d_cube else ci


def _fg(rgb, mode):
    if mode == "truecolor":
        return "\x1b[38;2;%d;%d;%dm" % rgb
    if mode == "256":
        return "\x1b[38;5;%dm" % _xterm256(*rgb)
    return ""


def _bg(rgb, mode):
    if mode == "truecolor":
        return "\x1b[48;2;%d;%d;%dm" % rgb
    if mode == "256":
        return "\x1b[48;5;%dm" % _xterm256(*rgb)
    return ""


def load(path, brightness=1.0, contrast=1.0):
    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("RGBA")
    bbox = img.getchannel("A").point(lambda a: 255 if a >= ALPHA_CUT else 0).getbbox()
    if bbox:  # trim transparent margins so the art isn't mostly empty space
        img = img.crop(bbox)
    if brightness != 1.0 or contrast != 1.0:
        rgb, a = img.convert("RGB"), img.getchannel("A")
        rgb = ImageEnhance.Brightness(rgb).enhance(brightness)
        rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
        img = rgb.convert("RGBA")
        img.putalpha(a)
    return img


def _lum(r, g, b):
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def convert(path, width=40, style="ascii", color="truecolor", invert=False, brightness=1.0, contrast=1.0):
    """Return the art as a string (lines joined by \\n, each line reset at the end)."""
    img = load(path, brightness, contrast)
    w0, h0 = img.size
    width = max(4, min(200, int(width)))
    if style == "braille":
        pw = width * 2
        ph = max(4, round(pw * h0 / w0 / 4) * 4)    # braille dots are square: 2×4 dots per 1×2 cell
    else:
        pw = width
        ph = max(2, round(pw * h0 / w0 / 2) * 2)    # a cell is ~2× taller than wide
    img = img.resize((pw, ph), Image.LANCZOS)
    px = img.load()
    if style == "blocks" and color == "none":
        color = "256"
    lines = []
    if style == "braille":
        lums = [_lum(*px[x, y][:3]) for y in range(ph) for x in range(pw) if px[x, y][3] >= ALPHA_CUT]
        thr = sum(lums) / len(lums) if lums else 128
        bits = [(0, 0, 0x01), (0, 1, 0x02), (0, 2, 0x04), (1, 0, 0x08), (1, 1, 0x10), (1, 2, 0x20),
                (0, 3, 0x40), (1, 3, 0x80)]
        for cy in range(0, ph, 4):
            out, last = [], None
            for cx in range(0, pw, 2):
                code, acc = 0, []
                for dx, dy, bit in bits:
                    r, g, b, a = px[cx + dx, cy + dy]
                    if a < ALPHA_CUT:
                        continue
                    on = _lum(r, g, b) >= thr
                    if on != invert:
                        code |= bit
                        acc.append((r, g, b))
                if not code:
                    out.append(" ")
                    continue
                rgb = tuple(sum(c[i] for c in acc) // len(acc) for i in range(3))
                esc = _fg(rgb, color)
                if esc != last:
                    out.append(esc)
                    last = esc
                out.append(chr(0x2800 + code))
            lines.append("".join(out))
    elif style == "blocks":
        for y in range(0, ph, 2):
            out, last = [], None
            for x in range(pw):
                top, bot = px[x, y], px[x, y + 1]
                t_on, b_on = top[3] >= ALPHA_CUT, bot[3] >= ALPHA_CUT
                if not t_on and not b_on:
                    esc, ch = "\x1b[0m", " "
                elif t_on and b_on:
                    esc, ch = _fg(top[:3], color) + _bg(bot[:3], color), "▀"
                elif t_on:
                    esc, ch = "\x1b[0m" + _fg(top[:3], color), "▀"
                else:
                    esc, ch = "\x1b[0m" + _fg(bot[:3], color), "▄"
                if esc != last:
                    out.append(esc)
                    last = esc
                out.append(ch)
            lines.append("".join(out))
    else:
        ramp = RAMP_DETAILED if style == "detailed" else RAMP
        n = len(ramp) - 1
        # auto-contrast: stretch the luminance of visible pixels over the whole ramp
        lums = [_lum(*px[x, y][:3]) for y in range(ph) for x in range(pw) if px[x, y][3] >= ALPHA_CUT]
        lo, hi = (min(lums), max(lums)) if lums else (0, 255)
        span = max(1.0, hi - lo)
        for y in range(0, ph, 2):
            out, last = [], None
            for x in range(pw):
                r, g, b, a = (sum(c) // 2 for c in zip(px[x, y], px[x, y + 1]))
                if a < ALPHA_CUT:
                    out.append(" ")
                    continue
                v = (_lum(r, g, b) - lo) / span
                if invert:
                    v = 1 - v
                ch = ramp[max(1, round(v * n))]   # never a space for a visible pixel
                esc = _fg((r, g, b), color)
                if esc != last:
                    out.append(esc)
                    last = esc
                out.append(ch)
            lines.append("".join(out))
    # trim trailing blank lines, reset colours at the end of every line
    while lines and not re.sub(r"\x1b\[[0-9;]*m", "", lines[-1]).strip():
        lines.pop()
    reset = "\x1b[0m" if color != "none" or style == "blocks" else ""
    return "\n".join(line.rstrip(" ") + reset for line in lines) + "\n"
