# -*- coding: utf-8 -*-
"""GetNotes -> Obsidian 投资复盘渲染器

把 invest-brain thoughts 表中 indicator='getnotes' 的条目，按笔记日期渲染成
D:\ObsidianVault\07-投资\复盘\YYYY-MM-DD--投资复盘.md。

设计口径：
- 只做原文摘录，不改写、不归纳、不生成判断，避免污染用户自己的复盘内容。
- 第二节（决策复盘）、第三节（认知盲区）、第四节（可复用原则）、第五节（明日1件事）
  保留模板空位，由用户自己填写。
- 目标文件已存在时默认跳过，绝不覆盖。

用法：
  python getnotes_review_render.py --from 2026-11-30 --to 2026-12-06 --dry-run
  python getnotes_review_render.py --from 2026-11-30 --to 2026-12-06
"""
import argparse, datetime as dt, os, re, sqlite3, sys

DB = r"D:\claudework\invest-brain\data\memory\memory.db"
TEMPLATE = r"D:\ObsidianVault\05-Templates\投资日复盘模板.md"
OUT_DIR = r"D:\ObsidianVault\07-投资\复盘"
LOG = r"D:\content_out_logs\getnotes_review_render.log"

HEAD_RE = re.compile(r"^\[GetNotes (\d{4}-\d{2}-\d{2})\]\s*(.*)$")

ESC_RE = re.compile(r"\\([#*_`\-\[\]()>~|])")


def unescape(s):
    """GetNotes 同步过来的正文带 markdown 转义反斜杠，引用前还原。"""
    return ESC_RE.sub(r"\1", s)

INVEST_KW = ["投资","股票","基金","仓位","买入","卖出","加仓","减仓","持仓","估值","回撤",
             "收益","风险","宏观","行业","标的","ETF","指数","债券","黄金","组合","决策"]
WEAK_KW = ["app","网站","小程序","产品体验"]


def log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    line = "[%s] %s" % (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)


def fetch(start, end):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT id, text, created_at FROM thoughts WHERE indicator='getnotes'").fetchall()
    con.close()
    out = {}
    for r in rows:
        text = (r["text"] or "").strip()
        m = HEAD_RE.match(text.split("\n", 1)[0].strip())
        if not m:
            continue
        d, title = m.group(1), m.group(2).strip() or "（无标题）"
        if not (start <= d <= end):
            continue
        body = text.split("\n", 1)[1].strip() if "\n" in text else ""
        body = unescape(body)
        title = unescape(title)
        out.setdefault(d, []).append({"id": r["id"], "title": title, "body": body})
    return out


def relevance(text):
    hit = sum(1 for k in INVEST_KW if k.lower() in text.lower())
    weak = sum(1 for k in WEAK_KW if k.lower() in text.lower())
    if hit >= 3:
        return "强"
    if hit >= 1 and weak == 0:
        return "中"
    return "弱"


def make_block(items):
    lines = []
    for it in items:
        rel = relevance(it["title"] + "\n" + it["body"])
        lines.append("- **《%s》**（GetNotes 原文，投资相关性：%s）" % (it["title"], rel))
        if rel == "弱":
            lines.append("  - 注：该条主题偏产品/网站，投资属性不足，是否作为复盘依据请自行判断。")
        body = it["body"].strip()
        if len(body) > 900:
            body = body[:900].rstrip() + "……（原文已截断，完整内容见 GetNotes）"
        for para in body.split("\n"):
            para = para.strip()
            if not para:
                continue
            lines.append("  > " + para)
        lines.append("")
    return "\n".join(lines).rstrip()


def render(date, items, dry=False, include_weak=False):
    if not include_weak:
        kept = [it for it in items if relevance(it["title"] + "\n" + it["body"]) != "弱"]
        dropped = [it for it in items if it not in kept]
        for d in dropped:
            log("跳过弱相关条目（非投资主题）: %s %s" % (date, d["title"]))
        items = kept
        if not items:
            log("日期 %s 全部为弱相关条目，未生成文件" % date)
            return None, False
    with open(TEMPLATE, encoding="utf-8") as f:
        tmpl = f.read()
    content = tmpl.replace("{{date}}", date)
    block = make_block(items)
    content = content.replace("- [ ]", block, 1)
    path = os.path.join(OUT_DIR, "%s--投资复盘.md" % date)
    if os.path.exists(path) and not dry:
        log("跳过（已存在，不覆盖）: %s" % path)
        return path, False
    if dry:
        print("\n" + "=" * 70)
        print("[DRY-RUN] 目标: %s" % path)
        print("=" * 70)
        print(content[:1500])
        return path, True
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    log("已生成: %s（%d 条原文）" % (path, len(items)))
    return path, True


def main():
    ap = argparse.ArgumentParser()
    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    ap.add_argument("--from", dest="start", default=yesterday)
    ap.add_argument("--to", dest="end", default=yesterday)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--include-weak", action="store_true", help="连弱相关条目一起渲染")
    a = ap.parse_args()
    data = fetch(a.start, a.end)
    if not data:
        log("区间 %s~%s 无 getnotes 条目，未生成任何文件" % (a.start, a.end))
        print("命中 0 条，未生成文件")
        return
    total = sum(len(v) for v in data.values())
    print("区间 %s~%s 命中 %d 条，覆盖 %d 个日期: %s" % (a.start, a.end, total, len(data), sorted(data)))
    for d in sorted(data):
        render(d, data[d], dry=a.dry_run, include_weak=a.include_weak)


if __name__ == "__main__":
    main()
