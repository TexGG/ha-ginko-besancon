"""Build HA brand images from the white-on-transparent Ginko logo."""
import sys
from pathlib import Path
from PIL import Image

src, out, preview = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
im = Image.open(src).convert("RGBA")
a = im.getchannel("A"); px = a.load(); w, h = im.size

def keep_largest_component(img, threshold=128):
    """Keep only the largest opaque blob: the leaf and its stem, without the
    'o' ring, which the stem crosses with a thin transparent gap."""
    al = img.getchannel("A"); ap = al.load(); W, H = img.size
    seen = bytearray(W * H); best = []
    for sy in range(H):
        for sx in range(W):
            if seen[sy * W + sx] or ap[sx, sy] < threshold:
                continue
            comp, stack = [], [(sx, sy)]; seen[sy * W + sx] = 1
            while stack:
                x, y = stack.pop(); comp.append((x, y))
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < W and 0 <= ny < H and not seen[ny * W + nx] and ap[nx, ny] >= threshold:
                        seen[ny * W + nx] = 1; stack.append((nx, ny))
            if len(comp) > len(best):
                best = comp
    # Keep the anti-aliased edge: pixels within 2 px of the main blob.
    keep = Image.new("L", img.size, 0); kp = keep.load()
    for x, y in best:
        kp[x, y] = 255
    from PIL import ImageFilter
    keep = keep.filter(ImageFilter.MaxFilter(5))
    out = img.copy(); out.putalpha(Image.composite(al, Image.new("L", img.size, 0), keep))
    return out


# Top band (wordmark + leaf); drop the first tagline line under the wordmark.
band = im.crop((0, 0, w, 622))
bp = band.load()
tag_top = next(y for y in range(470, 622) if any(px[x, y] > 40 for x in range(0, 700)))
for y in range(tag_top, 622):
    for x in range(0, 745):
        bp[x, y] = (0, 0, 0, 0)
wordmark = band.crop(band.getbbox())
leaf = keep_largest_component(band.crop((761, 0, w, 622)))
leaf = leaf.crop(leaf.getbbox())
print("tagline starts at", tag_top, "| wordmark", wordmark.size, "| leaf", leaf.size)

TEAL = (0x00, 0xAB, 0xC4)  # Ginko colour, for both themes

def recolor(img, rgb):
    r = Image.new("RGBA", img.size, rgb + (0,)); r.putalpha(img.getchannel("A")); return r

def fit(img, box_w, box_h, square=False):
    img = img.copy(); img.thumbnail((box_w, box_h), Image.LANCZOS)
    if not square: return img
    canvas = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((box_w - img.width) // 2, (box_h - img.height) // 2)); return canvas

files = {}
# Same teal version for light and dark themes: no dark_* files, HA falls back
# to icon.png / logo.png.
for prefix, rgb in (("", TEAL),):
    base_icon = recolor(leaf, rgb)
    base_logo = recolor(wordmark, rgb)
    files[f"{prefix}icon.png"] = fit(base_icon, 256, 256, square=True)
    files[f"{prefix}icon@2x.png"] = fit(base_icon, 512, 512, square=True)
    # logo: shortest side between 128 and 256 (x2 for @2x); keep aspect ratio
    files[f"{prefix}logo.png"] = fit(base_logo, 1024, 128)
    files[f"{prefix}logo@2x.png"] = fit(base_logo, 2048, 256)
for name, img in files.items():
    img.save(out / name, optimize=True); print(name, img.size)

# Preview: light and dark backgrounds
pv = Image.new("RGBA", (1200, 640), (255, 255, 255, 255))
pv.paste((32, 32, 32, 255), (0, 320, 1200, 640))
for top in (32, 352):
    pv.alpha_composite(files["icon.png"], (20, top))
    pv.alpha_composite(files["logo.png"], (320, top + 64))
pv.convert("RGB").save(preview)
