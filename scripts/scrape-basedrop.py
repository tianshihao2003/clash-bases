#!/usr/bin/env python3
"""从 cocbasedrop.com（Base Drop）抓取阵型图片与复制链接，生成本地阵型数据。

用法: python3 scripts/scrape-basedrop.py [--entries scripts/bd-entries.json] [--workers 6]
说明:
  - 清单由浏览器按「每本最新 20 个」提取（TH9-19），见 bd-entries.json
  - 详情页公开可抓（robots 允许），解析 JSON-LD 取名称/图片/真实上传日期
  - 用途映射: war/cwl→war, farm/progress→farm, trophy→trophy, fun→art
  - 增量: 已有 md+图片自动跳过；日志 basedrop-log.json
产物:
  - public/bases/th{N}_bd_{id}.webp
  - src/content/bases/th{N}-bd-{id}.md
"""
import argparse
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image

SITE = "https://cocbasedrop.com"
ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "public" / "bases"
MD_DIR = ROOT / "src" / "content" / "bases"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
MAX_W, QUALITY = 1000, 82
USAGE = {"war": "war", "cwl": "war", "farm": "farm", "progress": "farm",
         "trophy": "trophy", "fun": "art"}


def get(url, binary=False, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                return r.content if binary else r.text
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def parse_detail(html):
    """从详情页提取 (name, image, date, copyLink, usage)。"""
    name = image = date = copy = usage = None
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            d = json.loads(block)
        except Exception:
            continue
        items = d if isinstance(d, list) else [d]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "CreativeWork":
                name = it.get("name") or name
                image = it.get("image") or image
                dc = it.get("dateCreated") or ""
                if dc:
                    date = dc[:10]
    m = re.search(r'link\.clashofclans\.com(?:[^"\'<>\s]|\\u0026)*', html)
    if m:
        copy = "https://" + m.group(0).replace("\\u0026", "&").replace("&amp;", "&")
    # 用途: 优先 JSON-LD 名称中的关键词, 其次 <title>
    src = (name or "") + " " + (re.search(r"<title>([^<]+)</title>", html).group(1) if re.search(r"<title>([^<]+)</title>", html) else "")
    low = src.lower()
    for key in ("cwl", "war", "trophy", "farm", "progress", "fun"):
        if key in low:
            usage = USAGE[key]
            break
    return name, image, date, copy, usage


def process(th, bid):
    key = f"th{th}_bd_{bid}"
    md = MD_DIR / f"th{th}-bd-{bid}.md"
    out = IMG_DIR / f"{key}.webp"
    if md.exists() and out.exists():
        return {"th": th, "id": bid, "key": key, "status": "cached", "bytes": out.stat().st_size}
    html = get(f"{SITE}/base/{bid}")
    if not html:
        return {"th": th, "id": bid, "key": key, "status": "fail", "reason": "详情页抓取失败"}
    name, image, date, copy, usage = parse_detail(html)
    if not image:
        return {"th": th, "id": bid, "key": key, "status": "skip", "reason": "无图片"}
    raw = get(image, binary=True)
    if not raw:
        return {"th": th, "id": bid, "key": key, "status": "fail", "reason": "图片下载失败"}
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width > MAX_W:
            im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=QUALITY)
    except Exception as e:
        return {"th": th, "id": bid, "key": key, "status": "fail", "reason": f"图片处理失败: {e}"}
    usage = usage or "war"
    date = date or time.strftime("%Y-%m-%d")
    # 名称取 JSON-LD 后半段(更口语化), 去掉重复前缀
    clean = (name or "").split(" - ")[-1].strip()
    lines = ["---", f"thLevel: {th}", f"usage: {usage}", f"image: /bases/{key}.webp",
             f"createdAt: '{date}'"]
    if clean:
        lines.append(f"name: '{clean.replace(chr(39), '')}'")
    if copy:
        lines.append(f"copyLink: '{copy}'")
    lines += ["---", "", f"来源：[Base Drop]({SITE}/base/{bid})", ""]
    md.write_text("\n".join(lines), encoding="utf-8")
    return {"th": th, "id": bid, "key": key, "status": "ok" if copy else "ok_nolink",
            "copyLink": copy, "date": date, "usage": usage, "bytes": out.stat().st_size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", default=str(ROOT / "scripts" / "bd-entries.json"))
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    data = json.loads(Path(args.entries).read_text(encoding="utf-8"))
    tasks = [(int(th), bid) for th, ids in data.items() for bid in ids]
    print(f"共 {len(tasks)} 个阵型待处理", flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(process, th, bid): (th, bid) for th, bid in tasks}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            results.append(r)
            if r["status"] in ("skip", "fail"):
                print(f"[{r['status']}] {r['key']}: {r['reason']}", flush=True)
            if i % 40 == 0:
                print(f"进度 {i}/{len(tasks)}", flush=True)
    ok = [r for r in results if r["status"] in ("ok", "ok_nolink", "cached")]
    log = {"date": time.strftime("%Y-%m-%d"), "source": "cocbasedrop.com",
           "total": len(tasks), "ok": len(ok),
           "nolink": sum(r["status"] == "ok_nolink" for r in results),
           "cached": sum(r["status"] == "cached" for r in results),
           "skip": sum(r["status"] == "skip" for r in results),
           "fail": sum(r["status"] == "fail" for r in results),
           "image_mb": round(sum(r.get("bytes", 0) for r in ok) / 1048576, 1),
           "items": results}
    (ROOT / "basedrop-log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成: 入库 {len(ok)}（无复制链接 {log['nolink']}，缓存 {log['cached']}）/ 跳过 {log['skip']} / 失败 {log['fail']}，图片 {log['image_mb']}MB", flush=True)


if __name__ == "__main__":
    main()