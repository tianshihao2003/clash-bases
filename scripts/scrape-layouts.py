#!/usr/bin/env python3
"""从 clashofclans-layouts.com 抓取阵型图片与复制链接，生成本地阵型数据。

用法: python3 scripts/scrape-layouts.py [--per-th 24] [--max-th 19] [--min-th 3]
产物:
  - public/bases/th{N}_{cat}_{id}.webp   压缩后的阵型图（本地，无需图床）
  - src/content/bases/th{N}-{cat}-{id}.md  阵型数据（含游戏内复制链接）
  - scrape-log.json                      抓取日志（成功/跳过/失败明细）
说明: 抓 war/farm/defence/troll 四类（映射 war/farm/trophy/art 艺术阵）；
      默认按网站日期排序取每本最新 24 个；旧阵型文件不会自动删除。
"""
import argparse
import gzip
import io
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image

SITE = "https://clashofclans-layouts.com"
ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "public" / "bases"
MD_DIR = ROOT / "src" / "content" / "bases"
USAGE = {"war": "war", "farm": "farm", "defence": "trophy", "troll": "art"}
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
TODAY = time.strftime("%Y-%m-%d")
MAX_W, QUALITY = 1000, 82

_lock = threading.Lock()
_local = threading.local()
REAL_DATES = {}  # 源站 sitemap 真实 lastmod: url -> YYYY-MM-DD


def load_real_dates():
    """抓取时直接写入源站真实日期（sitemap lastmod），不再自定义。"""
    try:
        r = requests.get(SITE + "/sitemaps/bases_zh.xml.gz", headers=HEADERS, timeout=90)
        xml = gzip.decompress(r.content).decode("utf-8")
        pairs = re.findall(r"<url>\s*<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
        REAL_DATES.update({u: d[:10] for u, d in pairs if "/plans/" in u and u.endswith(".html")})
    except Exception as e:
        print(f"[warn] 真实日期表加载失败({e})，新阵型暂用今日日期，fix-dates.py 会补齐", flush=True)


def sess() -> requests.Session:
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update(HEADERS)
    return _local.s


def get(url: str, binary=False, tries=3):
    for i in range(tries):
        try:
            r = sess().get(url, timeout=30)
            if r.status_code == 200:
                return r.content if binary else r.text
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def collect_entries(min_th: int, max_th: int, per_th: int):
    """按日期排序（网站默认）收集每本最新 per_th 个阵型详情页。"""
    entries, seen = [], set()
    for th in range(min_th, max_th + 1):
        got = []
        max_pages = (per_th + 11) // 12 + 2  # 每页约12个，留2页余量（跳过troll/去重会损耗）
        for page in range(1, max_pages + 1):
            url = f"{SITE}/zh/plans/th_{th}/" + (f"page_{page}/" if page > 1 else "")
            html = get(url)
            if not html:
                break
            pat = rf'href="(/zh/plans/th_{th}/(war|farm|defence|troll)_(\d+)\.html)"'
            for href, cat, num in re.findall(pat, html):
                if href in seen:
                    continue
                seen.add(href)
                got.append({"th": th, "cat": cat, "id": num, "url": SITE + href})
                if len(got) >= per_th:
                    break
            if len(got) >= per_th:
                break
            time.sleep(0.2)
        entries.extend(got)
        print(f"TH{th}: 收集 {len(got)} 个", flush=True)
    return entries


def process(entry: dict):
    th, cat, num = entry["th"], entry["cat"], entry["id"]
    key = f"th{th}_{cat}_{num}"
    md = MD_DIR / f"th{th}-{cat}-{num}.md"
    out = IMG_DIR / f"{key}.webp"
    if md.exists() and out.exists():
        return {**entry, "key": key, "status": "cached", "bytes": out.stat().st_size}
    html = get(entry["url"])
    if not html:
        return {**entry, "key": key, "status": "fail", "reason": "详情页抓取失败"}
    m_link = re.search(r'https://link\.clashofclans\.com[^"\'<>\s]+', html)
    m_img = re.search(r'href="(/pics/[^"]+/original/[^"]+\.(?:jpg|jpeg|png|webp)(?:\?[^"]*)?)"', html)
    if not m_img:
        return {**entry, "key": key, "status": "skip", "reason": "无原图"}
    raw = get(SITE + m_img.group(1), binary=True)
    if not raw:
        return {**entry, "key": key, "status": "fail", "reason": "图片下载失败"}
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width > MAX_W:
            im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=QUALITY)
    except Exception as e:
        return {**entry, "key": key, "status": "fail", "reason": f"图片处理失败: {e}"}
    copy = m_link.group(0).replace("&amp;", "&") if m_link else None
    copy_line = f"copyLink: '{copy}'\n" if copy else ""
    md.write_text(
        "---\n"
        f"thLevel: {th}\n"
        f"usage: {USAGE[cat]}\n"
        f"image: /bases/{key}.webp\n"
        "isFeatured: false\n"
        f"createdAt: '{REAL_DATES.get(entry['url'], TODAY)}'\n"
        f"{copy_line}"
        "---\n\n"
        f"来源：[clashofclans-layouts.com]({entry['url']})\n",
        encoding="utf-8",
    )
    return {**entry, "key": key, "status": "ok" if copy else "ok_nolink",
            "copyLink": copy, "image": f"/bases/{key}.webp", "bytes": out.stat().st_size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-th", type=int, default=24)
    ap.add_argument("--min-th", type=int, default=3)
    ap.add_argument("--max-th", type=int, default=19)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    IMG_DIR.mkdir(parents=True, exist_ok=True)
    MD_DIR.mkdir(parents=True, exist_ok=True)

    cache_file = ROOT / f"scripts/entries-cache-{args.min_th}-{args.max_th}-{args.per_th}.json"
    entries = None
    if cache_file.exists() and time.time() - cache_file.stat().st_mtime < 6 * 3600:
        entries = json.loads(cache_file.read_text(encoding="utf-8"))
        print(f"复用列表缓存 {len(entries)} 个（{cache_file.name}）", flush=True)
    if not entries:
        entries = collect_entries(args.min_th, args.max_th, args.per_th)
        cache_file.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    print(f"共 {len(entries)} 个阵型待处理", flush=True)
    load_real_dates()
    print(f"真实日期表 {len(REAL_DATES)} 条", flush=True)

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(process, e): e for e in entries}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            results.append(r)
            if r["status"] in ("skip", "fail"):
                print(f"[{r['status']}] {r['key']}: {r['reason']}", flush=True)
            if i % 50 == 0:
                print(f"进度 {i}/{len(entries)}", flush=True)

    ok = [r for r in results if r["status"] in ("ok", "ok_nolink", "cached")]
    total_mb = sum(r.get("bytes", 0) for r in ok) / 1048576
    nolink = sum(r["status"] == "ok_nolink" for r in results)
    cached = sum(r["status"] == "cached" for r in results)
    log = {"date": TODAY, "per_th": args.per_th, "total": len(entries),
           "ok": len(ok), "nolink": nolink, "cached": cached,
           "skip": sum(r["status"] == "skip" for r in results),
           "fail": sum(r["status"] == "fail" for r in results),
           "image_mb": round(total_mb, 1), "items": results}
    (ROOT / "scrape-log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成: 入库 {len(ok)}（其中无复制链接 {nolink}，缓存复用 {cached}）/ 跳过 {log['skip']} / 失败 {log['fail']}，图片共 {total_mb:.1f}MB", flush=True)


if __name__ == "__main__":
    main()