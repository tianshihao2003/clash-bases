#!/usr/bin/env python3
"""把主源阵型的 createdAt 同步为源站真实日期（sitemap 中每个阵型 URL 的 lastmod）。

不再自定义/生成日期。Base Drop（-bd-）阵型保留其详情页真实 dateCreated，本脚本不改动。
源 URL 取自 md 正文的「来源：」链接；sitemap 中查不到的阵型保持原日期并记入 missing。
用法: python3 scripts/fix-dates.py
日志: date-fix-log.json (每个文件的旧/新日期 + missing 清单)
"""
import gzip
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "src" / "content" / "bases"
SITEMAP = "https://clashofclans-layouts.com/sitemaps/bases_zh.xml.gz"
TODAY = date.today()


def fetch_real_dates():
    req = urllib.request.Request(SITEMAP, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=90).read()
    xml = gzip.decompress(raw).decode("utf-8")
    pairs = re.findall(r"<url>\s*<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
    return {u: d[:10] for u, d in pairs if "/plans/" in u and u.endswith(".html")}


def main():
    real = fetch_real_dates()
    log, missing, total = [], [], 0
    for md in sorted(MD_DIR.glob("th*-*.md")):
        if not re.match(r"th\d+-(war|farm|defence|troll)-\d+\.md", md.name):
            continue  # 跳过 -bd- 等其它来源
        text = md.read_text(encoding="utf-8")
        src = re.search(r"来源：\[[^\]]*\]\((https://clashofclans-layouts\.com/[^)]+)\)", text)
        url = src.group(1) if src else None
        d = real.get(url) if url else None
        if not d:
            missing.append(md.name)
            continue
        old = re.search(r"createdAt: '([^']+)'", text)
        old_val = old.group(1) if old else ""
        if old_val == d:
            continue
        text = re.sub(r"createdAt: '[^']+'", f"createdAt: '{d}'", text, count=1)
        md.write_text(text, encoding="utf-8")
        log.append({"file": md.name, "old": old_val, "new": d})
        total += 1
    (ROOT / "date-fix-log.json").write_text(
        json.dumps({"date": TODAY.isoformat(), "changed": total,
                    "missing": missing, "items": log},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已同步真实日期 {total} 个, sitemap 查不到 {len(missing)} 个, 日志: date-fix-log.json")


if __name__ == "__main__":
    main()