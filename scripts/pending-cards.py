#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""pending-cards.py — 把每篇「周认知」里的 3 条认知升级抽出来，变成一张待确认清单。

产出：D:\ObsidianVault\07-投资\_待确认.md
已落卡的（记录在 _已落卡.json）会被跳过。

用法：
    python pending-cards.py            # 重建清单
    python pending-cards.py --list     # 只看，不写文件
"""

import argparse
import json
import os
import re

SRC = r"D:\ObsidianVault\07-投资\周认知"
OUT = r"D:\ObsidianVault\07-投资\_待确认.md"
DONE = r"D:\ObsidianVault\07-投资\_已落卡.json"
DISTILLED = r"D:\ObsidianVault\07-投资\_已提炼.json"

SECTION = re.compile(r"^##\s*三[、.].*认知升级|^##\s*.*认知升级", re.M)


def load_done():
    try:
        return json.load(open(DONE, encoding="utf-8-sig"))
    except Exception:
        return {}


def load_done_file(path, field):
    """读 _已提炼.json 之类的 {'keys': [...]} 文件。"""
    try:
        d = json.load(open(path, encoding="utf-8-sig"))
        v = d.get(field) if isinstance(d, dict) else d
        return v or []
    except Exception:
        return []


def norm_week(stem):
    m = re.match(r"(\d{4})-?W?(\d{2})", stem)
    if m:
        return f"{m.group(1)}-W{int(m.group(2)):02d}"
    return stem


def clean_title(t):
    t = re.sub(r"^[\[\]\s\-*]+", "", t)
    t = re.sub(r"^\d+[.、]\s*", "", t)
    return t.strip(" 　*_`")


def parse_items(text):
    """返回 [(序号, 标题, 沉淀方向)]"""
    m = SECTION.search(text)
    if not m:
        return []
    body = text[m.end():]
    nxt = re.search(r"^##\s", body, re.M)
    if nxt:
        body = body[:nxt.start()]

    items = []
    cur = None
    for ln in body.splitlines():
        s = ln.strip()
        mm = re.match(r"^(\d+)[.、]\s*(.+)$", s)
        if mm:
            if cur:
                items.append(cur)
            title = clean_title(re.sub(r"[*_`]", "", mm.group(2)))
            cur = [int(mm.group(1)), title, ""]
            continue
        if cur is not None and ("知识卡沉淀方向" in s or "沉淀方向" in s or "知识卡方向" in s):
            path = re.findall(r"`([^`]+)`", s)
            cur[2] = path[0] if path else s[:80]
    if cur:
        items.append(cur)

    out = []
    for a, b, c in items:
        if len(b) < 6:                     # 空条目
            continue
        if "无法提炼" in b or "待用户补充" in b:
            continue
        out.append((a, b, c))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    done = load_done()
    distilled = set(load_done_file(DISTILLED, "keys"))
    rows = []
    if os.path.isdir(SRC):
        for fn in sorted(os.listdir(SRC)):
            if not fn.endswith(".md"):
                continue
            text = open(os.path.join(SRC, fn), encoding="utf-8", errors="replace").read()
            wk = norm_week(fn[:-3])
            for idx, title, path in parse_items(text):
                key = f"{wk}#{idx}"
                if key in done or key in distilled:
                    continue
                rows.append({"week": wk, "idx": idx, "title": title, "path": path, "key": key})

    print(f"待确认 {len(rows)} 条（已落卡 {len(done)} ｜ 已提炼进操作规则 {len(distilled)}）")
    for r in rows:
        print(f"  [{r['week']} #{r['idx']}] {r['title'][:50]}")

    if args.list:
        return

    L = ["---", "type: 待确认", "updated: auto", "---", "",
         "# 投资 · 待确认（落卡候选）", "",
         "> 从 `07-投资\\周认知\\` 自动抽取的认知升级。",
         "> **勾选 = 我同意把它落成永久卡**。勾完让 AI 跑一次落卡即可。", ""]

    by_week = {}
    for r in rows:
        by_week.setdefault(r["week"], []).append(r)

    if not by_week:
        L.append("（暂无待确认项）")
    for wk in sorted(by_week, reverse=True):
        L.append(f"## {wk}")
        L.append("")
        for r in by_week[wk]:
            L.append(f"- [ ] **{r['title']}**")
            L.append(f"  - 来源：[[{wk}--投资周认知]]")
            if r["path"]:
                L.append(f"  - 原定落点：`{r['path']}`")
        L.append("")

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("写入", OUT)


if __name__ == "__main__":
    main()
