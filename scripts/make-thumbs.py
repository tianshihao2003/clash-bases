#!/usr/bin/env python3
"""为阵型图生成列表页缩略图（600px 宽 webp），详情页仍用原图。

用法: python3 scripts/make-thumbs.py
产物: public/bases/thumbs/<同名>.webp（已存在的跳过，可增量运行）
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "public" / "bases"
DST = SRC / "thumbs"
WIDTH, QUALITY = 600, 80


def main():
    DST.mkdir(exist_ok=True)
    made = skipped = 0
    for f in sorted(SRC.glob("*.webp")):
        out = DST / f.name
        if out.exists():
            skipped += 1
            continue
        im = Image.open(f).convert("RGB")
        if im.width > WIDTH:
            im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=QUALITY)
        made += 1
    total_mb = sum(p.stat().st_size for p in DST.glob("*.webp")) / 1048576
    print(f"新生成 {made}，跳过 {skipped}，缩略图共 {total_mb:.1f}MB")


if __name__ == "__main__":
    main()