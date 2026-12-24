#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""workbench-to-obsidian.py — 把 MangoForge 工作台的备份 JSON 落成 Obsidian 可读的 md。

背景：
    工作台（MangoForge-我的工作台-v9.html）是单文件 HTML，数据全在浏览器 localStorage：
      mf_workbench_v1                  主库（holdings / watch / boards）
      mf_workbench_notes_v1            投资笔记（⚠️「导出备份」按钮**不包含**这个）
      mf_workbench_holdings_history_v1 持仓变动历史

用法：
    # 1) 主备份（右上「导出备份」下载的 json）
    python workbench-to-obsidian.py --backup "C:\Users\lj225\Downloads\MangoForge-工作台备份-2026-11-28.json"

    # 2) 投资笔记（浏览器控制台执行 copy(localStorage.getItem('mf_workbench_notes_v1'))
    #    然后粘贴到 notes.json）
    python workbench-to-obsidian.py --notes notes.json

输出：
    D:\\ObsidianVault\\07-投资\\持仓.md                  （每次覆盖，文件头标注「自动生成」）
    D:\\ObsidianVault\\07-投资\\投资笔记\\<标题>.md        （按标题去重，已有则跳过）
"""

import argparse
import json
import os
import re
from datetime import datetime

OUT_DIR = r"D:\ObsidianVault\07-投资"
HOLDINGS_MD = os.path.join(OUT_DIR, "持仓.md")
NOTES_DIR = os.path.join(OUT_DIR, "投资笔记")

def load(path):
    raw = open(path, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return json.loads(raw.decode("utf-8"))


def num(v):
    try:
        return float(v)
    except Exception:
        return 0.0


def load_code_map():
    """读 07-投资\\_代码补全.json：工作台里没填代码的标的，按名称补。"""
    p = os.path.join(r"D:\ObsidianVault\07-投资", "_代码补全.json")
    try:
        d = json.load(open(p, encoding="utf-8-sig"))
        return {k: v for k, v in d.items() if not k.startswith("_") and isinstance(v, str)}
    except Exception:
        return {}


def write_holdings(db):
    hs = db.get("holdings") or []
    ws = db.get("watch") or []
    cmap = load_code_map()
    for h in hs:
        if not str(h.get("code") or "").strip():
            c = cmap.get(h.get("name") or "")
            if c:
                h["code"] = c
                h["_codeFrom"] = "补全表"
    updated = db.get("updated") or datetime.now().isoformat(timespec="seconds")

    total = sum(num(h.get("value")) for h in hs)
    cost = sum(num(h.get("cost")) for h in hs)
    pnl = total - cost
    pct = (pnl / cost * 100) if cost else 0

    L = []
    L.append("---")
    L.append("type: holdings")
    L.append("source: MangoForge 工作台导出")
    L.append(f"updated: {updated[:10]}")
    L.append("generated: true")
    L.append("---")
    L.append("")
    L.append("# 持仓")
    L.append("")
    L.append("> ⚠️ 本文件由 `invest-brain\\scripts\\workbench-to-obsidian.py` 生成，**手改会被下次覆盖**。")
    L.append("> 要改持仓，去工作台改，再重新导出。")
    L.append(f"> 导出时间：{updated}")
    L.append("")
    L.append(f"**合计市值 {total:,.0f} ｜ 成本 {cost:,.0f} ｜ 浮动盈亏 {pnl:+,.0f}（{pct:+.2f}%）**")
    L.append("")
    L.append("| 名称 | 代码 | 市值 | 成本 | 浮动盈亏 | 盈亏% | 行业 |")
    L.append("|---|---|---:|---:|---:|---:|---|")
    for h in sorted(hs, key=lambda x: -num(x.get("value"))):
        v, c = num(h.get("value")), num(h.get("cost"))
        d = v - c
        p = (d / c * 100) if c else 0
        L.append(f"| {h.get('name','')} | {h.get('code','')} | {v:,.0f} | {c:,.0f} | {d:+,.0f} | {p:+.2f}% | {h.get('sector','')} |")
    L.append("")

    # 按行业汇总
    if hs:
        sec = {}
        for h in hs:
            k = h.get("sector") or "未分类"
            sec[k] = sec.get(k, 0) + num(h.get("value"))
        L.append("## 行业分布")
        L.append("")
        L.append("| 行业 | 市值 | 占比 |")
        L.append("|---|---:|---:|")
        for k, v in sorted(sec.items(), key=lambda kv: -kv[1]):
            L.append(f"| {k} | {v:,.0f} | {(v/total*100 if total else 0):.1f}% |")
        L.append("")

    if ws:
        L.append("## 自选（未持仓）")
        L.append("")
        L.append("| 名称 | 代码 | 类型 |")
        L.append("|---|---|---|")
        for w in ws:
            L.append(f"| {w.get('name','')} | {w.get('code','')} | {w.get('type','')} |")
        L.append("")

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(HOLDINGS_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"写入 {HOLDINGS_MD}：{len(hs)} 只持仓 / {len(ws)} 只自选")
    return len(hs)


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|]', "_", s or "无标题").strip()
    return s[:60] or "无标题"


def write_notes(notes):
    os.makedirs(NOTES_DIR, exist_ok=True)
    added = skipped = 0
    for n in notes:
        title = safe_name(n.get("title") or (n.get("body") or "")[:20])
        p = os.path.join(NOTES_DIR, title + ".md")
        if os.path.exists(p):
            skipped += 1
            continue
        body = (n.get("body") or "").strip()
        tags = n.get("tags") or ""
        ts = n.get("ts") or n.get("created") or ""
        L = ["---", "type: 投资笔记", f"source: workbench", f"created: {ts[:19]}", "---", "", f"# {title}", ""]
        if tags:
            L.append(f"标签：{tags}")
            L.append("")
        L.append(body)
        L.append("")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(L))
        added += 1
    print(f"投资笔记：新增 {added} 篇，跳过已存在 {skipped} 篇 -> {NOTES_DIR}")


def main():
    global OUT_DIR, HOLDINGS_MD, NOTES_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", help="工作台「导出备份」的 json")
    ap.add_argument("--notes", help="投资笔记 json（localStorage mf_workbench_notes_v1）")
    ap.add_argument("--out-dir", default=OUT_DIR, help="输出目录（默认 07-投资）")
    args = ap.parse_args()
    if not args.backup and not args.notes:
        ap.print_help()
        return

    OUT_DIR = args.out_dir
    HOLDINGS_MD = os.path.join(OUT_DIR, "持仓.md")
    NOTES_DIR = os.path.join(OUT_DIR, "投资笔记")

    if args.backup:
        data = load(args.backup)
        # 支持三种形状：
        #   1) 工作台「导出备份」      -> 直接是 db
        #   2) 「导出给 AI（全量）」    -> {db, _notes, _holdingHistory}
        #   3) 浏览器控制台 dump        -> {mf_workbench_v1: db, mf_workbench_notes_v1: [...], ...}
        db = data
        notes = None
        if isinstance(data, dict):
            if data.get("db"):
                db = data["db"]
                notes = data.get("_notes")
            elif data.get("mf_workbench_v1"):
                db = data["mf_workbench_v1"]
                notes = data.get("mf_workbench_notes_v1")
        write_holdings(db)
        if notes:
            write_notes(notes if isinstance(notes, list) else (notes.get("notes") or []))
    if args.notes:
        data = load(args.notes)
        notes = data if isinstance(data, list) else (data.get("notes") or data.get("_notes") or data.get("mf_workbench_notes_v1") or [])
        write_notes(notes)


if __name__ == "__main__":
    main()
