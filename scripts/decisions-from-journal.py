#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""decisions-from-journal.py — 从 Obsidian 投资周记/复盘里抽取决策，写进 InvestBrain。

为什么需要：invest-brain 的 behavior_patterns 依赖 decisions 表，
但目前 decisions 一直是 0 条，导致 invest-review-bridge.py 永远输出「暂无已记录模式」。

约定格式（写在 `07-投资\周记\*.md` 或 `07-投资\复盘\*.md` 里，一行一条）：

    - [买] 600519 贵州茅台 | 1400.5 | 按六问全过，稳账户
    - [卖] 000858 五粮液 | 128 | 触发估值兑现
    - [不动] 601318 中国平安 | 52 | 四道线均未触发

用法：
    python decisions-from-journal.py            # 扫描并写入
    python decisions-from-journal.py --dry      # 只看会写什么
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

LINE_RE = re.compile(
    r"^\s*[-*]\s*[\[【]\s*(买|买入|卖|卖出|不动|持有)\s*[\]】]\s*"
    r"(\S+)\s+(.+?)\s*[|｜]\s*([^|｜]*?)\s*[|｜]\s*(.*)$"
)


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
                found.append({
                    "date": day,
                    "file": fn,
                    "ticker": code.strip(),
                    "name": name.strip(),
                    "action": ACTION_MAP[act_cn],
                    "price": parse_price(price),
                    "reason": (reason or "").strip()[:200],
                })
    return found


def fingerprint(d):
    raw = f"{d['date']}|{d['ticker']}|{d['action']}|{d['price']}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只打印，不写库")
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
        print("（没有匹配的行。格式：- [买/卖/不动] 代码 名称 | 价格 | 理由）")
        return

    state = load_state()
    new = [d for d in found if fingerprint(d) not in state]
    print(f"其中新增 {len(new)} 条，已导入 {len(found) - len(new)} 条")

    for d in found[:10]:
        tag = "新增" if fingerprint(d) in {fingerprint(x) for x in new} else "跳过"
        print(f"  [{tag}] {d['date']} {d['action']} {d['ticker']} {d['name']} @{d['price']} — {d['reason'][:40]}")

    if args.dry or not new:
        return

    for d in new:
        reason = d["reason"]
        if d["date"]:
            reason = f"[{d['date']}] {reason}"
        store.add_decision(d["ticker"], d["action"], d["price"], reason)
        state[fingerprint(d)] = d

    save_state(state)
    print(f"写入完成，累计已导入 {len(state)} 条")


if __name__ == "__main__":
    main()
