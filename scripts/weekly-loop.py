#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""weekly-loop.py — 一键跑通"我的投资"整条链路。

链路：周记里的决定（买入须过两片交割闸）→ invest-brain → 行为模式 → 盲区文本 → 回填周记
      外加：工作台备份 JSON → 07-投资\持仓.md

2026-12-24 接闸：买入决定行第 4 段写 `闸=PASS/缺件停/判定停/未记录`，
闸判据与六项默认待确认见 D:/claudework/investment-skills/frameworks/TIPS-RUNBOOK.md §三、§六。
闸 PASS 只代表两片交割形式与算式一致，不代表「能买」。

用法：
    python weekly-loop.py                # 跑全链
    python weekly-loop.py --no-bridge    # 只同步 decisions + 跑检测
    python weekly-loop.py --report       # 只输出当前状态，不做任何写操作
    python weekly-loop.py --gate-report  # 只读输出过闸汇总，不做任何写操作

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


def load_decisions_module():
    """文件名带连字符，用 importlib 按路径加载，不用 import。"""
    import importlib.util
    path = os.path.join(HERE, "decisions-from-journal.py")
    spec = importlib.util.spec_from_file_location("decisions_from_journal", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
    ap.add_argument("--gate-report", action="store_true")
    ap.add_argument("--no-bridge", action="store_true")
    args = ap.parse_args()

    if args.gate_report:
        dfj = load_decisions_module()
        dfj.print_gate_report(dfj.scan())
        return

    d0, t0, p0, by0 = stats()
    print(f"[起点] decisions={d0} thoughts={t0} patterns={p0}" + (f" {dict(by0)}" if by0 else ""))
    if args.report:
        return

    print("\n[1/4] 从周记/复盘同步决定（含过闸检查）-> invest-brain")
    run("decisions-from-journal.py")
    dfj = load_decisions_module()
    gate_summary = dfj.summarize_gates(dfj.scan())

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
    unpassed = gate_summary["unpassed"]
    print("\n" + "=" * 46)
    if d1 == 0:
        print("结论：链路空转（一条决定都没有）")
    elif unpassed:
        print(f"结论：链路已通，但有 {len(unpassed)} 条买入决定未过闸")
        print("      （买入须两片交割齐且 validate_tips.py 判 PASS；闸 PASS 也不等于能买）")
    elif p1 == 0:
        print("结论：决定已在库里，但还没跑出行为模式")
        print("      （只有 hold 不足以触发检测；至少要有 buy/sell 才会出模式）")
    else:
        print("结论：链路已通，行为模式已产出" + ("；买入决定已过闸（PASS 不等于能买）" if gate_summary["buy"] else ""))
    print(f"  · decisions {d0} -> {d1}")
    print(f"  · patterns  {p0} -> {p1}")
    print(f"  · 买入过闸  PASS {gate_summary['counts']['PASS']} / 未过闸 {len(unpassed)}")
    if d1 == 0:
        print("建议：在 07-投资\\周记\\ 里写一行 `- [买/卖/不动] 代码 名称 | 价格 | 理由 [| 闸=PASS]`，再跑一次。")
    elif unpassed:
        print("建议：给未过闸的买补全两片交割并重跑 validate_tips.py；补不齐就把该行改成「停 / 未执行」，不把未过闸当已买。")
    elif gate_summary["pending"]:
        print("建议：核对上方「待确认」命中项，默认待确认不是默认放行，不代认领。")
    else:
        print("建议：把盲区扫描填回本周周记，完成 07-投资\\_入口.md 的闭环。")


if __name__ == "__main__":
    main()
