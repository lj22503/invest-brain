#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""weekly-loop.py — 一键跑通"我的投资"整条链路。

链路：周记里的决定 → invest-brain → 行为模式 → 盲区文本 → 回填周记
      外加：工作台备份 JSON → 07-投资\持仓.md

用法：
    python weekly-loop.py                # 跑全链
    python weekly-loop.py --no-bridge    # 只同步 decisions + 跑检测
    python weekly-loop.py --report       # 只输出当前状态，不做任何写操作

输出控制在 1-2-1：1 个结论 + 2-3 条要点 + 1 条建议。
"""

import argparse
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

WB_BACKUP_DIR = r"D:\ObsidianVault\06-Attachments\workbench"


def run(script, *args, quiet=False):
    p = subprocess.run([sys.executable, os.path.join(HERE, script), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not quiet:
        out = (p.stdout or "").strip()
        if out:
            print(out)
    if p.returncode != 0:
        print(f"[!] {script} 退出码 {p.returncode}: {(p.stderr or '')[:300]}")
    return p


def stats():
    from mcp_server.memory.store import MemoryStore
    s = MemoryStore()
    conn = s._get_conn()
    cur = conn.cursor()
    d = cur.execute("select count(*) from decisions").fetchone()[0]
    t = cur.execute("select count(*) from thoughts").fetchone()[0]
    p = cur.execute("select count(*) from behavior_patterns").fetchone()[0]
    by = cur.execute("select action, count(*) from decisions group by action").fetchall()
    conn.close()
    return d, t, p, by


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--no-bridge", action="store_true")
    args = ap.parse_args()

    d0, t0, p0, by0 = stats()
    print(f"[起点] decisions={d0} thoughts={t0} patterns={p0}" + (f" {dict(by0)}" if by0 else ""))
    if args.report:
        return

    print("\n[1/4] 从周记/复盘同步决定 -> invest-brain")
    run("decisions-from-journal.py")

    print("\n[2/4] 跑行为模式检测")
    try:
        from mcp_server.tools.pattern_tools import run_pattern_detection
        res = run_pattern_detection()
        n = res.get("count") if isinstance(res, dict) else None
        print(f"      检测结果：{n if n is not None else res}")
    except Exception as e:
        print(f"      [!] 检测失败：{e}")

    if not args.no_bridge:
        print("\n[3/4] 生成盲区文本（invest-review-bridge）")
        run("invest-review-bridge.py")

    print("\n[4/4] 工作台备份 -> 07-投资\\持仓.md")
    files = sorted(glob.glob(os.path.join(WB_BACKUP_DIR, "*.json")), key=os.path.getmtime, reverse=True)
    if not files:
        print(f"      没找到备份。把工作台「导出备份」的 json 放到 {WB_BACKUP_DIR}\\ 再跑。")
    else:
        newest = files[0]
        print(f"      用最新备份：{os.path.basename(newest)}")
        run("workbench-to-obsidian.py", "--backup", newest)

    d1, t1, p1, by1 = stats()
    print("\n" + "=" * 46)
    if d1 == 0:
        print("结论：链路空转（一条决定都没有）")
    elif p1 == 0:
        print("结论：决定已在库里，但还没跑出行为模式")
        print("      （只有 hold 不足以触发检测；至少要有 buy/sell 才会出模式）")
    else:
        print("结论：链路已通，行为模式已产出")
    print(f"  · decisions {d0} -> {d1}")
    print(f"  · patterns  {p0} -> {p1}")
    if d1 == 0:
        print("建议：在 07-投资\\周记\\ 里写一行 `- [不动] 代码 名称 | 价格 | 理由`，再跑一次。")


if __name__ == "__main__":
    main()
