"""Makes the bot's Telegram stickers from Vita's pictures.

docs/vita/stickers/<name>.png (square) -> secondwind/assets/stickers/<name>.webp: 512 x 512, the
picture cut round with transparent corners, as Telegram wants a static sticker (WebP, one side
512 px, under 512 KB). Run after changing a picture:

    .venv/bin/python scripts/make_stickers.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "vita" / "stickers"
OUT = ROOT / "secondwind" / "assets" / "stickers"
SIZE = 512


def make(src: Path, out: Path) -> None:
    img = Image.open(src).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
    scale = 4                                   # draw the mask larger, then shrink it: smooth edge
    mask = Image.new("L", (SIZE * scale, SIZE * scale), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, SIZE * scale - 1, SIZE * scale - 1), fill=255)
    img.putalpha(mask.resize((SIZE, SIZE), Image.LANCZOS))
    img.save(out, "WEBP", quality=88, method=6)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for src in sorted(SRC.glob("*.png")):
        make(src, OUT / f"{src.stem}.webp")
        print(src.stem, (OUT / f"{src.stem}.webp").stat().st_size // 1024, "KB")
