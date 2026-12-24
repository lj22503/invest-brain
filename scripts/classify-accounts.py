#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""classify-accounts.py — 按特征把持仓归到 稳 / 增 / 弹 三个账户。

规则（写在代码里，改规则就改这里）：
    稳：防守与流动性 —— 债券类
    增：现金流与红利 —— 红利/股息/价值类，公用事业、通信、交运、石油石化、银行
    弹：进攻与周期 —— 有色/商品、军工、农业、医药、汽车、白酒、主题指数
    其余 → 待定（人工判断）

输出：D:\ObsidianVault\07-投资\账户归属.md（每次覆盖）

用法：
    python classify-accounts.py --backup <工作台导出.json>
"""

import argparse
import json
import os

OUT = r"D:\ObsidianVault\07-投资\账户归属.md"
CODE_MAP = os.path.join(r"D:\ObsidianVault\07-投资", "_代码补全.json")

# ---- 规则表（先匹配先得，顺序有意义）----
RULES = [
    # (账户, 判定函数, 依据文案)
    ("稳", lambda n, s: "债" in s or "债" in n or "货币" in n, "债券/货币类"),
    ("稳", lambda n, s: "国债" in n, "国债"),
    ("增", lambda n, s: any(k in n for k in ("红利", "股息", "价值")), "红利/股息/价值类"),
    ("增", lambda n, s: "现金流" in n, "自由现金流指数"),
    ("增", lambda n, s: any(k in n for k in ("恒生", "纳指", "标普", "QDII")), "海外宽基"),
    ("增", lambda n, s: s in ("公用事业", "通信", "交通运输", "银行", "石油石化", "煤炭"),
     "现金流型行业（公用/通信/交运/银行/石化/煤炭）"),
    ("弹", lambda n, s: any(k in n for k in ("医疗", "医药", "汽车", "白酒", "酒", "农业", "军工", "证券", "芯片", "新能源")),
     "进攻型主题（医疗/汽车/白酒/农业/军工/证券等）"),
    ("弹", lambda n, s: s in ("有色金属", "商品ETF", "国防军工", "农林牧渔"), "资源/周期/军工/农业"),
    ("弹", lambda n, s: "黄金" in n, "黄金/贵金属"),
    ("增", lambda n, s: s == "行业ETF" and any(k in n for k in ("石油", "煤炭", "银行", "红利")), "行业ETF·现金流型"),
    ("弹", lambda n, s: s == "行业ETF", "其余行业ETF·主题"),
    ("增", lambda n, s: s in ("宽基ETF",), "宽基指数"),
]


def load(p):
    raw = open(p, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return json.loads(raw.decode("utf-8"))


def code_map():
    try:
        d = load(CODE_MAP)
        return {k: v for k, v in d.items() if not k.startswith("_") and isinstance(v, str)}
    except Exception:
        return {}


def override_map():
    """_归属覆盖.json：形如 {"齐翔腾达": "弹"}，人工钉死，优先于规则。"""
    p = os.path.join(r"D:\ObsidianVault\07-投资", "_归属覆盖.json")
    try:
        d = load(p)
        return {k: v for k, v in d.items() if not k.startswith("_") and v in ("稳", "增", "弹", "待定")}
    except Exception:
        return {}


def classify(name, sector, ov=None):
    if ov and name in ov:
        return ov[name], "人工指定"
    for acct, fn, why in RULES:
        try:
            if fn(name or "", sector or ""):
                return acct, why
        except Exception:
            continue
    return "待定", "没有命中规则"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", required=True)
    args = ap.parse_args()

    data = load(args.backup)
    db = data.get("db") if isinstance(data, dict) and data.get("db") else data
    hs = db.get("holdings") or []
    cmap = code_map()
    for h in hs:
        if not str(h.get("code") or "").strip():
            h["code"] = cmap.get(h.get("name") or "", "")

    total = sum(float(h.get("value") or 0) for h in hs)
    ov = override_map()
    rows = []
    for h in hs:
        v = float(h.get("value") or 0)
        acct, why = classify(h.get("name"), h.get("sector"), ov)
        rows.append({
            "name": h.get("name") or "", "code": h.get("code") or "",
            "sector": h.get("sector") or "", "value": v,
            "pct": (v / total * 100) if total else 0,
            "acct": acct, "why": why,
        })
    rows.sort(key=lambda r: (r["acct"], -r["value"]))

    agg = {}
    for r in rows:
        agg.setdefault(r["acct"], [0.0, 0])
        agg[r["acct"]][0] += r["value"]
        agg[r["acct"]][1] += 1

    L = []
    L.append("---")
    L.append("type: 账户归属")
    L.append("generated: true")
    L.append("---")
    L.append("")
    L.append("# 账户归属（草案）")
    L.append("")
    L.append("> 由 `classify-accounts.py` 按规则自动归类，**改规则比改结果好**。")
    L.append("> 规则：稳=债券/货币；增=红利股息、公用/通信/交运/银行/石化/煤炭、宽基；弹=医疗汽车白酒农业军工证券、有色商品、黄金。")
    L.append(f"> 合计 {total:,.0f} 元 / {len(rows)} 只")
    L.append("")
    L.append("| 账户 | 市值 | 占比 | 只数 |")
    L.append("|---|---:|---:|---:|")
    for k in ("稳", "增", "弹", "待定"):
        if k in agg:
            v, c = agg[k]
            L.append(f"| **{k}** | {v:,.0f} | {v/total*100:.1f}% | {c} |")
    L.append("")
    L.append("| 名称 | 代码 | 行业 | 市值 | 占比 | 归属 | 依据 |")
    L.append("|---|---|---|---:|---:|---|---|")
    for r in rows:
        acct = f"**{r['acct']}**" if r["acct"] == "待定" else r["acct"]
        L.append(f"| {r['name']} | {r['code']} | {r['sector']} | {r['value']:,.0f} | {r['pct']:.1f}% | {acct} | {r['why']} |")
    L.append("")
    L.append("## 怎么用")
    L.append("")
    L.append("- 看「待定」那几行：要么改规则，要么标明它到底归哪个账户")
    L.append("- 判断标准（你 2026-W47 写的）：稳=会不会爆雷；增=胜率与股息可持续；弹=盈亏比")
    L.append("- 定稿后，这条归属会成为以后每条 decision 的必填项")

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"写入 {OUT}")
    for k in ("稳", "增", "弹", "待定"):
        if k in agg:
            v, c = agg[k]
            print(f"  {k}: {v:,.0f} ({v/total*100:.1f}%) {c} 只")


if __name__ == "__main__":
    main()
