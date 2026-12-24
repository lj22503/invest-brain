#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""decisions-from-journal.py — 从 Obsidian 投资周记/复盘里抽取决策，写进 InvestBrain。

为什么需要：invest-brain 的 behavior_patterns 依赖 decisions 表，
但目前 decisions 一直是 0 条，导致 invest-review-bridge.py 永远输出「暂无已记录模式」。

约定格式（写在 `07-投资\周记\*.md` 或 `07-投资\复盘\*.md` 里，一行一条）：

    - [买] 600519 贵州茅台 | 1400.5 | 按六问全过，稳账户 | 闸=PASS
    - [卖] 000858 五粮液 | 128 | 触发估值兑现
    - [不动] 601318 中国平安 | 52 | 四道线均未触发

2026-12-24 接闸：第 4 段可选 `闸=PASS / 缺件停 / 判定停 / 未记录`，
现行权威口径见 D:/claudework/investment-skills/frameworks/TIPS-RUNBOOK.md §三、§六。
买入类缺闸或闸不为 PASS，显式标注并告警；闸 PASS 只表示两片交割形式与算式一致，
不代表「能买」，也不替代立场、代价、认领。不扩 decisions 表结构，标记写入 reason。

用法：
    python decisions-from-journal.py            # 扫描并写入
    python decisions-from-journal.py --dry      # 只看会写什么（含过闸汇总）
    python decisions-from-journal.py --gate-report  # 只读输出过闸汇总
    python decisions-from-journal.py --stats    # 看当前 decisions 统计

幂等：用一个 sidecar 文件记录已导入的指纹（日期+代码+动作+价格），重复跑不会重复插入。
"""

import argparse
import hashlib
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, "..", "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

JOURNAL_DIRS = [
    r"D:\ObsidianVault\07-投资\周记",
    r"D:\ObsidianVault\07-投资\复盘",
]
# 测试用：BRAIN_JOURNAL_DIRS 用 ; 分隔可覆盖扫描目录
_env = os.environ.get("BRAIN_JOURNAL_DIRS")
if _env:
    JOURNAL_DIRS = [p for p in _env.split(";") if p]
STATE = os.environ.get("BRAIN_DECISION_STATE") or os.path.join(_HERE, ".decisions_synced.json")

ACTION_MAP = {"买": "buy", "买入": "buy", "卖": "sell", "卖出": "sell", "不动": "hold", "持有": "hold"}

# 过闸状态（口径来自 TIPS-RUNBOOK.md §三；「未记录」= 行里没写闸字段）
GATE_PASS = "PASS"
GATE_MISSING = "缺件停"
GATE_STOP = "判定停"
GATE_NONE = "未记录"
GATE_ORDER = [GATE_PASS, GATE_MISSING, GATE_STOP, GATE_NONE]
GATE_ALIAS = {
    "pass": GATE_PASS, "通过": GATE_PASS, "闸pass": GATE_PASS,
    "缺件停": GATE_MISSING, "缺件": GATE_MISSING,
    "判定停": GATE_STOP, "停": GATE_STOP,
    "未记录": GATE_NONE, "无": GATE_NONE, "空": GATE_NONE,
}
GATE_RE = re.compile(r"(?:^|[|｜])\s*闸\s*=\s*([^|｜]+)")

# 六项默认待确认（TIPS-RUNBOOK.md §六，唯一权威）；命中只提醒，不阻断写入、不代认领
PENDING_HINTS = [
    ("周期股周期位置/商品拐点", ["周期位置", "商品拐点", "拐点判定"]),
    ("成长股 C/A/L 阈值", ["C/A/L", "CAL", "20-25%", "20–25%", "RS 前"]),
    ("宽基 >80% 分派减仓批次比例", ["分派减仓", "批次比例", ">80%"]),
    ("类债固定%与下跌市分批力度", ["固定%", "15% 暂行", "分批力度", "下跌市分批"]),
    ("单方向总风险上限", ["单方向总风险", "同类 60%", "60% 口径"]),
    ("p 的已平仓台账", ["已平仓台账", "凯利", "估 p"]),
]

LINE_RE = re.compile(
    r"^\s*[-*]\s*[\[【]\s*(买|买入|卖|卖出|不动|持有)\s*[\]】]\s*"
    r"(\S+)\s+(.+?)\s*[|｜]\s*([^|｜]*?)\s*[|｜]\s*(.*)$"
)


def parse_gate(reason: str):
    """从理由段解析闸状态，返回 (gate, clean_reason, unknown_token)。"""
    m = GATE_RE.search(reason or "")
    if not m:
        return GATE_NONE, (reason or "").strip(), None
    token = m.group(1).strip()
    clean = (reason[:m.start()] + reason[m.end():]).strip(" |｜")
    gate = GATE_ALIAS.get(token.lower())
    if gate is None:
        gate = GATE_ALIAS.get(token)
    if gate is None:
        return GATE_NONE, clean, token
    return gate, clean, None


def pending_hits(text: str):
    return [name for name, keys in PENDING_HINTS if any(k in text for k in keys)]


def summarize_gates(found):
    """输出人读的过闸汇总，供 decisions-from-journal 与 weekly-loop 共用。"""
    buys = [d for d in found if d["action"] == "buy"]
    others = [d for d in found if d["action"] != "buy"]
    counts = {g: sum(1 for d in buys if d["gate"] == g) for g in GATE_ORDER}
    unpassed = [d for d in buys if d["gate"] != GATE_PASS]
    unknown = [d for d in found if d["gate_unknown"]]
    pending = [(d, h) for d in found for h in d["pending"]]
    return {
        "total": len(found),
        "buy": len(buys),
        "other": len(others),
        "counts": counts,
        "unpassed": unpassed,
        "unknown": unknown,
        "pending": pending,
    }


def parse_price(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s.replace(",", "").replace("，", ""))
    except Exception:
        return None


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(state):
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def scan():
    found = []
    for d in JOURNAL_DIRS:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith(".md"):
                continue
            path = os.path.join(d, fn)
            date = re.match(r"(\d{4}-\d{2}-\d{2})", fn)
            day = date.group(1) if date else ""
            try:
                text = open(path, encoding="utf-8-sig", errors="replace").read()
            except Exception:
                continue
            for ln in text.splitlines():
                m = LINE_RE.match(ln)
                if not m:
                    continue
                act_cn, code, name, price, reason = m.groups()
                gate, clean_reason, unknown = parse_gate(reason or "")
                found.append({
                    "date": day,
                    "file": fn,
                    "ticker": code.strip(),
                    "name": name.strip(),
                    "action": ACTION_MAP[act_cn],
                    "price": parse_price(price),
                    "reason": clean_reason[:200],
                    "gate": gate,
                    "gate_unknown": unknown,
                    "pending": pending_hits(clean_reason),
                })
    return found


def fingerprint(d):
    raw = f"{d['date']}|{d['ticker']}|{d['action']}|{d['price']}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def print_gate_report(found):
    s = summarize_gates(found)
    c = s["counts"]
    print(f"过闸：买入 {s['buy']} 条（PASS {c[GATE_PASS]} / 缺件停 {c[GATE_MISSING]} / "
          f"判定停 {c[GATE_STOP]} / 未记录 {c[GATE_NONE]}）；卖与不动 {s['other']} 条")
    for d in s["unpassed"]:
        print(f"  [!] 买入未过闸：{d['date']} {d['ticker']} {d['name']} — 闸={d['gate']}")
    for d in s["unknown"]:
        print(f"  [!] 闸状态写法不认识：{d['date']} {d['ticker']} {d['name']} — 闸={d['gate_unknown']}（按未记录处理）")
    for d, h in s["pending"]:
        print(f"  [待确认] {d['date']} {d['ticker']} — 命中「{h}」，默认待确认不是默认放行，不代认领")
    if s["buy"]:
        print("  边界：闸 PASS 只表示两片交割形式与算式一致，不代表「能买」")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只打印，不写库")
    ap.add_argument("--gate-report", action="store_true", help="只读输出过闸汇总")
    ap.add_argument("--stats", action="store_true", help="只输出当前 decisions 统计")
    args = ap.parse_args()

    from mcp_server.memory.store import MemoryStore

    store = MemoryStore()

    if args.stats:
        conn = store._get_conn()
        cur = conn.cursor()
        n = cur.execute("select count(*) from decisions").fetchone()[0]
        rows = cur.execute("select action, count(*) from decisions group by action").fetchall()
        conn.close()
        print(f"decisions 共 {n} 条")
        for a, c in rows:
            print(f"  {a}: {c}")
        return

    found = scan()
    print(f"扫描到 {len(found)} 条决策行")
    if not found:
        print("（没有匹配的行。格式：- [买/卖/不动] 代码 名称 | 价格 | 理由 [| 闸=PASS/缺件停/判定停/未记录]）")
        return

    print_gate_report(found)

    if args.gate_report:
        return

    state = load_state()
    new = [d for d in found if fingerprint(d) not in state]
    print(f"其中新增 {len(new)} 条，已导入 {len(found) - len(new)} 条")

    new_fp = {fingerprint(x) for x in new}
    for d in found[:10]:
        tag = "新增" if fingerprint(d) in new_fp else "跳过"
        print(f"  [{tag}] {d['date']} {d['action']} {d['ticker']} {d['name']} @{d['price']} "
              f"— 闸={d['gate']} | {d['reason'][:40]}")

    if args.dry or not new:
        return

    for d in new:
        reason = d["reason"]
        gate_tag = f"[闸:{d['gate']}]"
        if d["action"] == "buy" and d["gate"] != GATE_PASS:
            gate_tag += "[买入未过闸]"
        reason = f"{gate_tag} {reason}".strip()
        if d["date"]:
            reason = f"[{d['date']}] {reason}"
        store.add_decision(d["ticker"], d["action"], d["price"], reason)
        state[fingerprint(d)] = d

    save_state(state)
    print(f"写入完成，累计已导入 {len(state)} 条")


if __name__ == "__main__":
    main()
