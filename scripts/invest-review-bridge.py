#!/usr/bin/env python3
"""invest-review-bridge.py — InvestBrain 复盘桥接脚本

绕过 MCP 通道直接调用 invest-brain 的分析能力，为每日投资复盘生成盲区提示。

用法：
    python invest-review-bridge.py                          # 仅输出行为模式摘要
    python invest-review-bridge.py --input "今日想法..."     # 带当日想法做矛盾检测
    python invest-review-bridge.py --date 2026-08-27        # 指定日期
    python invest-review-bridge.py --output <文件路径>      # 写入文件而非 stdout
"""

import argparse
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, "..", "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="", help="今日投资想法/判断文本")
    ap.add_argument("--date", default="", help="日期 YYYY-MM-DD")
    ap.add_argument("--output", default="", help="输出文件路径（默认 stdout）")
    args = ap.parse_args()

    today = args.date or time.strftime("%Y-%m-%d")
    sections = [f"# InvestBrain 盲区扫描（{today}）\n"]

    # 1) 行为模式摘要
    try:
        from mcp_server.tools.pattern_tools import get_pattern_summary, get_pattern_report

        summary = get_pattern_summary()
        patterns = summary.get("patterns") or {}
        hint = summary.get("prompt_hint") or ""
        if patterns:
            lines = ["## 累计行为模式", "", "| 模式 | 次数 | 最近出现 |", "|---|---|---|"]
            for ptype, d in patterns.items():
                lines.append(f"| {ptype} | {d.get('count', '-')} | {d.get('last_seen', '-')} |")
            lines.append("")
            if hint:
                lines.append(f"> 提示：{hint}")
                lines.append("")
            sections.append("\n".join(lines))
        else:
            sections.append("## 累计行为模式\n\n（暂无已记录模式，先积累想法/决策数据）\n")

        # 周报告（字段做兼容）
        try:
            report = get_pattern_report(period="weekly")
            if report:
                content = report.get("content") or report.get("report") or report.get("markdown") or ""
                if content:
                    sections.append("## 本周行为模式报告\n\n" + content + "\n")
        except Exception as e:
            sections.append(f"## 本周行为模式报告\n\n（生成失败：{e}）\n")
    except Exception as e:
        sections.append(f"## 累计行为模式\n\n（加载失败：{e}）\n")

    # 2) 矛盾检测（需要当日想法文本）
    if args.input.strip():
        try:
            from mcp_server.tools.contradiction_tools import detect_contradiction

            result = detect_contradiction(new_statement=args.input.strip(), user_id="local")
            if result.get("has_contradiction"):
                lines = ["## 矛盾检测", "", f"- **发现矛盾**：{result.get('reason', '')}", ""]
                for c in (result.get("conflicts") or [])[:3]:
                    lines.append(f"  - 历史记录({c.get('created_at', '-')})：{str(c.get('record_detail', ''))[:80]}")
                    lines.append(f"    - 矛盾点：{c.get('reason', '')}")
                lines.append("")
                sections.append("\n".join(lines))
            else:
                sections.append(f"## 矛盾检测\n\n- 未发现与历史记录矛盾（{result.get('reason', '')}）\n")
        except Exception as e:
            sections.append(f"## 矛盾检测\n\n（执行失败：{e}）\n")
    else:
        sections.append("## 矛盾检测\n\n（未提供 --input 当日想法，跳过）\n")

    # 3) 盲区提示位
    sections.append("## 今日盲区提示\n\n- [ ] （对照上方模式与矛盾，写下今日最值得注意的思维盲区）\n")

    text = "\n".join(sections)
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        print("written:", args.output)
    else:
        print(text)


if __name__ == "__main__":
    run()
