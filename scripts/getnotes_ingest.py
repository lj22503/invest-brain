"""GetNotes → InvestBrain 纪律层同步。

背景
----
投资相关的口述笔记现在主要沉淀在 Obsidian 的 GetNotes 目录（GetNotes 自动同步）。
但 InvestBrain 的纪律层（想法卡 / 行为模式 / 矛盾检测）只读 data/memory/memory.db 里的
thoughts 表，看不到这些笔记 —— 分析来源窄了一半。

这个脚本把 GetNotes 里**投资相关**的笔记增量写进 thoughts 表：
- 只挑投资相关（关键词打分，标题加权），跳过「无内容/未命名」和过短笔记；
- 新增「行为/判断 vs 知识/规划」判别层：只写用户本人的投资行为/判断/反思
  （决策、操作、持仓、复盘、认知反思），排除三类——研报转述/第三方深度复盘、
  产品/站点/运营规划、知识方法分享/他人内容转述；
- 文本前缀 `[GetNotes YYYY-MM-DD] 标题`，便于回溯，也便于幂等去重；
- indicator 统一写 `getnotes`，可整批 purge；
- 索引落在 data/memory/getnotes_index.json，重复运行只补新增。

用法
----
    python scripts/getnotes_ingest.py                    # 预演，只统计不写库
    python scripts/getnotes_ingest.py --apply            # 真写
    python scripts/getnotes_ingest.py --apply --since 2026-09-01 --limit 200
    python scripts/getnotes_ingest.py --purge --apply    # 清掉所有 getnotes 来源的想法
    python scripts/getnotes_ingest.py --show-excluded    # 预演时打印被排除篇目清单

不调用任何 LLM，不联网，只读笔记 + 写本地 SQLite。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from mcp_server.memory.store import MemoryStore  # noqa: E402

GETNOTES_DIR = Path(r"D:\ObsidianVault\03-Resources\GetNotes")
DAILY_DIR = Path(r"D:\ObsidianVault\04-Daily")
INDEX_PATH = REPO / "data" / "memory" / "getnotes_index.json"
SOURCE_TAG = "getnotes"
MAX_BODY_CHARS = 2000

# 投资相关关键词：命中越多越像投资内容；标题命中权重 ×2
KEYWORDS = [
    "投资", "股票", "基金", "估值", "仓位", "买入", "卖出", "持仓", "止损", "加仓", "减仓",
    "黄金", "债券", "利率", "美元", "汇率", "周期", "资产", "组合", "风险", "回撤", "复利",
    "财报", "指数", "A股", "美股", "港股", "红利", "分红", "定投", "安全边际", "护城河",
    "PE", "PB", "ROE", "市值", "牛市", "熊市", "板块", "行业", "券商", "银行", "保险",
    "半导体", "能源", "消费", "白酒", "医药", "地产", "宏观", "通胀", "流动性", "配置",
    "交割单", "复盘", "交易", "套利", "期权", "期货", "美股", "标普", "纳指", "沪深300",
]

# 标题里出现这些词的，多半是「别人的产品/工具/求职」，不是自己的判断，排除
EXCLUDE_TITLE_WORDS = [
    "工具", "看板", "指南", "全解析", "拆解", "介绍", "教程", "开源", "App", "APP",
    "产品", "面试", "求职", "岗位", "招聘", "评测", "实测", "盘点", "推荐", "教程",
]
FILENAME_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<title>.*?)(?:_(?P<fid>\d+))?$")
SKIP_TITLES = {"无内容", "未命名", "无内容输入", "未命名笔记"}

# 强投资词：至少要命中一个，否则不算纪律层素材（挡住 AI 创业/生活类笔记）
STRONG_KEYWORDS = [
    "投资", "股票", "基金", "估值", "仓位", "持仓", "买入", "卖出", "止损", "加仓", "减仓",
    "黄金", "债券", "利率", "美元", "汇率", "通胀", "流动性", "红利", "分红", "定投",
    "财报", "A股", "美股", "港股", "沪深300", "标普", "纳指", "交割单", "安全边际", "护城河",
    "市场", "行情", "周期", "宏观", "资产配置", "回撤",
]
MIN_SCORE = 4
# 高分兜底：被判 other/planning 但投资密度很高 → 仍收（研报不受影响）
HIGH_SCORE_OVERRIDE = 10

# ── 「行为/判断 vs 知识/规划」判别层 ──────────────────────────────────
# 目标：只把「用户本人的投资行为/判断/反思」写进 thoughts 表。
# 排除三类：研报转述/第三方深度复盘、产品/站点/运营规划、知识方法分享/他人转述。
# 判别顺序：research → planning → knowledge → behavior → other（全部排除）。

# 研报转述 / 第三方深度复盘：出现即排除（正文级）
RESEARCH_MARKERS = [
    "报告发布方", "分析师", "原文链接", "深度复盘", "百年复盘",
    "定价框架", "历史周期", "天风证券", "固收",
    "本轮牛市", "还有多少空间", "史诗级", "非货登顶", "财富管理转型",
]
# 研报转述（标题级）：标题带这些词的整篇转述概率极高
RESEARCH_TITLE_MARKERS = ["研报", "专题", "分析框架"]

# 产品 / 站点 / 应用 / 公众号 功能与运营规划：出现即排除
PLANNING_MARKERS = [
    "产品定位", "产品功能", "功能设计", "功能清单", "用户流程", "用户旅程",
    "用户痛点", "公众号", "专栏", "运营", "宣发", "品牌定位", "个人主页",
    "站点定位", "愿景", "子产品", "To C", "用户增长", "获客", "留存",
    "创业复盘", "产品设计", "产品体系", "主理人", "生态布局", "痛点",
]
PLANNING_TITLE_MARKERS = ["解决用户", "站点定位", "功能设计", "用户流程", "规划", "计划", "愿景", "公众号", "专栏"]

# 知识方法分享 / 风险提示 / 他人内容转述（标题级强信号）：出现即排除
KNOWLEDGE_TITLE_MARKERS = ["方法分享", "思路分享", "风险提示", "警惕", "知乎", "内容梳理", "科普"]

# AI 陪伴式转述/复述他人观点（正文级）：出现即排除
KNOWLEDGE_MARKERS = ["这篇文章讲了", "顺着文章", "要不要我帮你", "你这个问题抓得很准"]

# 第一人称行为 / 判断 / 反思（标题级）：命中即保留
BEHAVIOR_TITLE_MARKERS = [
    "个人", "我的", "反思", "复盘", "现状", "仍需", "两分法",
    "学习现状", "投资思考", "投资决策", "市场反思",
]

# 第一人称行为 / 判断 / 反思（正文级）：第一人称足够 + 命中行为词 才算保留
BEHAVIOR_BODY_MARKERS = [
    "决策", "操作", "持仓", "仓位", "止损", "赎回", "判断", "认知", "反思",
    "得失", "亏损", "盈利", "琢磨", "买入", "卖出", "加仓", "减仓",
    "经验", "教训", "我买", "我卖", "我持有", "我发现", "我意识到",
    "我觉得", "我认为", "我的",
]
MIN_PERSONAL_COUNT = 4



def own_note_override(note: dict) -> bool:
    """本人的笔记优先：只认强信号，命中即保留（不走关键词排除）。"""
    title = note["title"]
    head = note["title"] + "\n" + (note["body"] or "")[:400]
    # 1) 第一人称 + 决策/复盘动作（标题级）
    if re.search(r"(持仓|我的账户|我的判断|我的组合|要不要卖|该不该|减仓|加仓|清仓)", title):
        return True
    # 2) 正文前 400 字里出现第一人称的决策表述
    if re.search(r"(我决定|我不买|我没有卖|我当时|我自己的|我今年|我本月|我这次|我的钱|我亏|我赚)", head):
        return True
    return False


def classify_kind(note: dict) -> str:
    """返回 'behavior'（保留）或排除原因：'research' / 'planning' / 'knowledge' / 'other'。"""
    title = note["title"]
    text = title + "\n" + note["body"]
    if any(m in text for m in RESEARCH_MARKERS):
        return "research"
    if any(m in title for m in RESEARCH_TITLE_MARKERS):
        return "research"
    if any(m in text for m in PLANNING_MARKERS):
        return "planning"
    if any(m in title for m in PLANNING_TITLE_MARKERS):
        return "planning"
    if any(m in text for m in KNOWLEDGE_MARKERS):
        return "knowledge"
    if any(m in title for m in KNOWLEDGE_TITLE_MARKERS):
        return "knowledge"
    if any(m in title for m in BEHAVIOR_TITLE_MARKERS):
        return "behavior"
    if note["body"].count("我") >= MIN_PERSONAL_COUNT and any(
        m in note["body"] for m in BEHAVIOR_BODY_MARKERS
    ):
        return "behavior"
    return "other"


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4 :].lstrip()
    return text


def parse_note(path: Path) -> dict | None:
    match = FILENAME_RE.match(path.stem)
    if not match:
        return None
    raw = path.read_text(encoding="utf-8", errors="ignore")
    body = strip_frontmatter(raw).strip()
    title = match.group("title").strip() or path.stem
    return {
        "key": path.stem,
        "date": match.group("date"),
        "title": title,
        "body": body,
    }


def relevance(note: dict) -> int:
    text = note["title"] + "\n" + note["body"]
    strong_hits = sum(1 for kw in STRONG_KEYWORDS if kw in text)
    strong_hits += sum(2 for kw in STRONG_KEYWORDS if kw in note["title"])
    if strong_hits < 2:
        return 0
    hits = sum(1 for kw in KEYWORDS if kw in text)
    hits += sum(2 for kw in KEYWORDS if kw in note["title"])
    # 精确优先：标题带强投资词，或正文投资密度足够高，才收进纪律层
    if not any(kw in note["title"] for kw in STRONG_KEYWORDS) and hits < 12:
        return 0
    return hits


def collect(since: str, include_daily: bool, include_research: bool = False) -> tuple[list[dict], dict, dict]:
    stats = {"scanned": 0, "short": 0, "irrelevant": 0, "picked": 0}
    excluded: dict[str, list[dict]] = {"research": [], "planning": [], "knowledge": [], "other": []}
    picked: list[dict] = []

    paths = sorted(GETNOTES_DIR.glob("*.md"))
    if include_daily:
        paths += sorted(DAILY_DIR.glob("*投资周记*.md"))

    for path in paths:
        stats["scanned"] += 1
        note = parse_note(path)
        if note is None:
            continue
        if note["date"] < since:
            continue
        if note["title"] in SKIP_TITLES or len(note["body"]) < 80:
            stats["short"] += 1
            continue
        if any(word in note["title"] for word in EXCLUDE_TITLE_WORDS):
            stats["irrelevant"] += 1
            excluded["other"].append(note)
            continue
        score = relevance(note)
        if score < MIN_SCORE:
            stats["irrelevant"] += 1
            excluded["other"].append(note)
            continue
        kind = classify_kind(note)
        # 高分兜底（2026-12-04）：被判 other/planning 但投资密度很高 → 仍当行为收
        # 理由：本人的口语投资记录常无"我决定/我的持仓"强信号，会被归到 other
        if kind in ("other", "planning") and score >= 10:
            kind = "behavior"
        if kind == "behavior":
            note["score"] = score
            note["kind"] = kind
            picked.append(note)
        elif include_research:
            note["score"] = score
            note["kind"] = kind
            picked.append(note)
        else:
            stats["irrelevant"] += 1
            excluded[kind].append(note)

    picked.sort(key=lambda n: (n["date"], n["key"]))
    stats["picked"] = len(picked)
    return picked, stats, excluded


def load_index() -> dict:
    if INDEX_PATH.exists():
        try:
            return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_index(index: dict) -> None:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(
        json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def purge(store: MemoryStore, apply: bool) -> int:
    import sqlite3

    conn = sqlite3.connect(store.db_path)
    rows = conn.execute(
        "SELECT COUNT(*) FROM thoughts WHERE indicator = ?", (SOURCE_TAG,)
    ).fetchone()[0]
    if apply:
        if rows:
            conn.execute("DELETE FROM thoughts WHERE indicator = ?", (SOURCE_TAG,))
        # 索引与 thoughts 表保持一致：清掉 getnotes 登记，避免重写时被旧索引跳过
        if INDEX_PATH.exists():
            INDEX_PATH.write_text("{}", encoding="utf-8")
        conn.commit()
    conn.close()
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="GetNotes → InvestBrain thoughts 同步")
    parser.add_argument("--apply", action="store_true", help="真正写库（默认只预演）")
    parser.add_argument("--since", default="2026-07-01", help="起始日期 YYYY-MM-DD")
    parser.add_argument("--limit", type=int, default=0, help="最多写入条数，0 = 不限")
    parser.add_argument("--include-daily", action="store_true", help="同时扫 04-Daily 投资周记")
    parser.add_argument(
        "--include-research",
        action="store_true",
        help="连研报转述/知识/规划类一起收（默认只收个人投资行为/判断/反思）",
    )
    parser.add_argument("--show-excluded", action="store_true", help="打印被排除篇目清单")
    parser.add_argument("--purge", action="store_true", help="删除所有 getnotes 来源的想法")
    args = parser.parse_args()

    store = MemoryStore()

    if args.purge:
        count = purge(store, args.apply)
        mode = "已删除" if args.apply else "将删除（预演）"
        print(f"{mode} {count} 条 getnotes 想法")
        return 0

    notes, stats, excluded = collect(args.since, args.include_daily, args.include_research)
    index = load_index()
    pending = [n for n in notes if n["key"] not in index]
    if args.limit:
        pending = pending[: args.limit]

    synced = len(notes) - len(pending)
    print(f"扫描 {stats['scanned']} 篇，入选 {stats['picked']} 篇，已同步 {synced} 篇")
    print(
        "排除分类：研报/深度复盘 "
        f"{len(excluded['research'])}，产品/运营规划 {len(excluded['planning'])}，"
        f"知识/方法/转述 {len(excluded['knowledge'])}，其他非个人 {len(excluded['other'])}"
    )
    if args.show_excluded:
        for kind in ("research", "planning", "knowledge", "other"):
            for n in excluded[kind]:
                print(f"  [排除-{kind}] {n['date']} {n['title'][:60]}")
    print(f"本次待写入 {len(pending)} 篇（since={args.since}）")
    for note in pending[:5]:
        print(f"  · {note['date']} {note['title'][:40]} (score={note['score']})")
    if len(pending) > 5:
        print(f"  … 其余 {len(pending) - 5} 篇")

    if not args.apply:
        print("\n预演结束。加 --apply 才会写库。")
        return 0

    today = date.today().isoformat()
    for note in pending:
        text = f"[GetNotes {note['date']}] {note['title']}\n{note['body'][:MAX_BODY_CHARS]}"
        thought_id = store.add_thought(text=text, indicator=SOURCE_TAG)
        index[note["key"]] = {
            "thought_id": thought_id,
            "date": note["date"],
            "title": note["title"],
            "synced_at": today,
        }
    save_index(index)
    print(f"\n已写入 {len(pending)} 条，索引：{INDEX_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
