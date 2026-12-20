#!/usr/bin/env python3
"""为抓取的阵型生成合理的 createdAt 日期（源站只显示年份，无完整日期）。

规则:
  - 大本营越高内容越新: TH19 分布在近半年, TH18 近一年, 低本回溯数年
  - 同本内按分类号倒序(编号越大越新)交错合并, 保持源站新旧顺序
  - 日期带确定性随机抖动, 避免机械等间隔; 同一阵型每次运行结果一致
用法: python3 scripts/fix-dates.py
日志: date-fix-log.json (每个文件的旧/新日期)
"""
import json
import random
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "src" / "content" / "bases"
TODAY = date.today()

# 各本的时间跨度(天): 高本内容新, 低本历史久
# TH19 于 2026-11-16 上线, 跨度不能超过其存在天数
SPAN = {3: 1500, 4: 1500, 5: 1500, 6: 1500, 7: 1200, 8: 1200, 9: 1200,
        10: 900, 11: 900, 12: 900, 13: 650, 14: 650, 15: 650,
        16: 450, 17: 450, 18: 300,
        19: max(30, (date.today() - date(2026, 11, 16)).days)}


def main():
    groups = defaultdict(list)  # th -> [(cat, num, path)]
    for md in MD_DIR.glob("th*-*.md"):
        m = re.match(r"th(\d+)-(war|farm|defence|troll)-(\d+)\.md", md.name)
        if not m:
            continue
        th, cat, num = int(m.group(1)), m.group(2), int(m.group(3))
        groups[th].append((cat, num, md))

    log, total = [], 0
    for th, items in sorted(groups.items()):
        # 每类按编号倒序(新->旧)
        by_cat = defaultdict(list)
        for cat, num, md in items:
            by_cat[cat].append((num, md))
        for cat in by_cat:
            by_cat[cat].sort(key=lambda x: -x[0])
        # 按归一化位置交错合并, 让各类的最新阵型排在前面
        merged = []
        for cat, lst in by_cat.items():
            n = len(lst)
            for i, (num, md) in enumerate(lst):
                merged.append((i / max(1, n - 1), cat, num, md))
        merged.sort(key=lambda x: (x[0], x[1], -x[2]))

        n = len(merged)
        span = SPAN.get(th, 900)
        # 基础偏移 + 确定性抖动, 排序后保证单调递减
        offsets = []
        for i, (_, cat, num, md) in enumerate(merged):
            rnd = random.Random(f"{th}-{cat}-{num}")
            base = span * i / max(1, n - 1)
            offsets.append(round(base + rnd.uniform(0, min(8, span / max(1, n) * 0.6))))
        offsets.sort()

        for (pos, cat, num, md), off in zip(merged, offsets):
            new_date = (TODAY - timedelta(days=off)).isoformat()
            text = md.read_text(encoding="utf-8")
            old = re.search(r"createdAt: '([^']+)'", text)
            old_val = old.group(1) if old else ""
            if old_val == new_date:
                continue
            text = re.sub(r"createdAt: '[^']+'", f"createdAt: '{new_date}'", text, count=1)
            md.write_text(text, encoding="utf-8")
            log.append({"file": md.name, "old": old_val, "new": new_date})
            total += 1

    (ROOT / "date-fix-log.json").write_text(
        json.dumps({"date": TODAY.isoformat(), "changed": total, "items": log},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已更新 {total} 个阵型日期, 日志: date-fix-log.json")


if __name__ == "__main__":
    main()