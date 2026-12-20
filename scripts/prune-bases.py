#!/usr/bin/env python3
"""滚动窗口淘汰：每个大本营等级只保留最新 --keep 个阵型，删除其余最旧的。

用法: python3 scripts/prune-bases.py [--keep 72] [--dry-run]
规则:
  - 按 thLevel 分组，组内按 createdAt 降序（同日期按文件名稳定排序）保留前 keep 个
  - 删除淘汰阵型的 md、原图 public/bases/<key>.webp、缩略图 public/bases/thumbs/<key>.webp
  - 日志 prune-log.json（每次覆盖：保留数/删除明细），git 历史可追溯恢复
"""
import argparse
import json
import re
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "src" / "content" / "bases"
IMG_DIR = ROOT / "public" / "bases"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=72)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    groups = defaultdict(list)
    for md in MD_DIR.glob("*.md"):
        text = md.read_text(encoding="utf-8")
        th = int(re.search(r"thLevel: (\d+)", text).group(1))
        date = re.search(r"createdAt: '([^']+)'", text).group(1)
        img = re.search(r"image: (\S+)", text).group(1)
        groups[th].append((date, md.name, md, img))

    removed, summary = [], {}
    for th in sorted(groups):
        items = sorted(groups[th], key=lambda x: (x[0], x[1]), reverse=True)
        keep, drop = items[:args.keep], items[args.keep:]
        summary[th] = {"before": len(items), "kept": len(keep), "removed": len(drop)}
        for date, name, md, img in drop:
            key = Path(img).stem
            targets = [md, IMG_DIR / f"{key}.webp", IMG_DIR / "thumbs" / f"{key}.webp"]
            if not args.dry_run:
                for p in targets:
                    if p.exists():
                        p.unlink()
            removed.append({"th": th, "file": name, "date": date,
                            "deleted": [str(p.relative_to(ROOT)) for p in targets if p.exists()] if not args.dry_run else []})
    log = {"date": time.strftime("%Y-%m-%d"), "keep_per_th": args.keep,
           "dry_run": args.dry_run, "total_removed": len(removed),
           "summary": summary, "items": removed}
    if not args.dry_run:
        (ROOT / "prune-log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'[dry-run] ' if args.dry_run else ''}每本保留 {args.keep}，共淘汰 {len(removed)} 个")
    for th, s in summary.items():
        print(f"TH{th}: {s['before']} -> {s['kept']} (删 {s['removed']})")


if __name__ == "__main__":
    main()