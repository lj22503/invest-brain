# -*- coding: utf-8 -*-
"""把 26 只持仓 / 60 只自选，对照飞书镜像里的行业与个股文档，算覆盖率。"""
import json
import os
import re

WIKI = r"D:\ObsidianVault\03-Resources\Feishu\投资框架知识库\行业类目的投资逻辑"
BACKUP = r"D:\ObsidianVault\06-Attachments\workbench\MangoForge-工作台备份-2026-11-29.json"
OUT = r"D:\ObsidianVault\07-投资\_行业覆盖.md"

# 收文档名 → 相对路径
docs = []
for root, _, fs in os.walk(WIKI):
    for f in fs:
        if f.endswith(".md"):
            stem = re.sub(r"^\d{8,14}--", "", f[:-3])
            docs.append((stem, os.path.join(root, f).replace(WIKI + "\\", "")))

data = json.load(open(BACKUP, encoding="utf-8"))
db = data.get("db") or data
hs = db.get("holdings") or []
ws = db.get("watch") or []


def match(name):
    name = re.sub(r"[（(].*?[)）]", "", name or "").strip()
    hits = [p for stem, p in docs if stem == name]
    if not hits:
        hits = [p for stem, p in docs if name and name in stem]
    return hits


rows = []
for h in hs:
    hits = match(h.get("name"))
    rows.append(("持仓", h.get("name"), h.get("value") or 0, hits))
for w in ws:
    hits = match(w.get("name"))
    rows.append(("自选", w.get("name"), 0, hits))

cov = sum(1 for r in rows if r[3])
L = ["---", "type: 行业覆盖", "generated: true", "---", "",
     "# 持仓 / 自选 ↔ 行业文档 覆盖", "",
     f"> 飞书「行业类目的投资逻辑」共 {len(docs)} 篇文档；你的 26 只持仓 + 60 只自选里，**{cov} 个能对上**。",
     "> 对不上 = 这个标的还没有行业/个股分析。", ""]

for kind in ("持仓", "自选"):
    sub = [r for r in rows if r[0] == kind]
    hit = [r for r in sub if r[3]]
    L.append(f"## {kind}（{len(hit)}/{len(sub)} 有文档）")
    L.append("")
    L.append("| 名称 | 市值 | 对应文档 |")
    L.append("|---|---:|---|")
    for k, name, val, hits in sorted(sub, key=lambda r: -r[2]):
        p = "；".join(f"`{x}`" for x in hits[:2]) if hits else "**无**"
        L.append(f"| {name} | {val:,.0f} | {p} |" if val else f"| {name} | — | {p} |")
    L.append("")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("写入", OUT)
print(f"文档 {len(docs)} 篇；覆盖 {cov}/{len(rows)}")
for kind in ("持仓", "自选"):
    sub = [r for r in rows if r[0] == kind]
    print(f"  {kind}: {sum(1 for r in sub if r[3])}/{len(sub)}")
