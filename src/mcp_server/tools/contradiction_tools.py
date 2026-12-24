"""矛盾检测 MCP 工具 — 基于 LLM 的语义级矛盾判定。

背景：原 detect_contradiction / check_contradiction 为硬编码假实现
（恒返回 has_contradiction=False 或仅按简单规则），从未真实判定。
本模块提供真实判定：

- check_contradiction: 判定两段表述是否语义矛盾（LLM 判定）
- detect_contradiction: 将新表述与用户历史活跃记录逐条对比，检测矛盾

接线：
- server.py 以 ("contradiction", contradiction_tools) 注册为 contradiction_* 工具
- user_tools.record_activity 写入活跃记录时自动检测（见 user_tools.py）
"""

import json
import re
from typing import Any, Dict, Optional

from mcp.server.fastmcp import FastMCP

from ..llm import llm_chat, is_llm_available
from ..user.store import get_user_store

contradiction_tools = FastMCP("contradiction-tools")

_CONTRADICTION_SYSTEM = (
    "你是一名严谨的投资观点一致性分析师。你的任务是比较两句关于投资的陈述，"
    "判断它们在语义上是否相互矛盾（对立、冲突、明显不一致）。"
    "只输出 JSON，格式：{\"has_contradiction\": true 或 false, \"reason\": \"简要理由（中文，不超过50字）\"}"
)


def _parse_llm_json(text: str) -> Dict[str, Any]:
    """从 LLM 输出中稳健提取 JSON 对象。"""
    text = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}


def _llm_judge(statement_a: str, statement_b: str) -> Dict[str, Any]:
    """调用 LLM 判定两段表述是否语义矛盾。

    Returns:
        {has_contradiction: bool, reason: str}；
        LLM 未配置或调用失败时返回 {has_contradiction: False, reason: "", error: 描述}
    """
    if not is_llm_available():
        return {"has_contradiction": False, "reason": "", "error": "LLM 未配置（缺少 API Key）"}
    prompt = (
        f"请判断以下两句投资表述是否语义矛盾：\n"
        f"表述A：{statement_a}\n"
        f"表述B：{statement_b}\n"
        f"只输出 JSON：{{\"has_contradiction\": true 或 false, \"reason\": \"简要理由\"}}"
    )
    try:
        raw = llm_chat(prompt, scene="rag_synthesis", system=_CONTRADICTION_SYSTEM)
    except Exception as e:
        return {"has_contradiction": False, "reason": "", "error": f"LLM 调用失败: {e}"}
    parsed = _parse_llm_json(raw)
    has = parsed.get("has_contradiction")
    if not isinstance(has, bool):
        return {"has_contradiction": False, "reason": "", "error": f"LLM 输出无法解析: {str(raw)[:200]}"}
    return {"has_contradiction": has, "reason": parsed.get("reason", "") or ""}


@contradiction_tools.tool()
def check_contradiction(statement_a: str, statement_b: str) -> dict:
    """判定两段投资表述是否语义矛盾（LLM 语义级判定）。

    Args:
        statement_a: 表述 A（如历史记录内容）
        statement_b: 表述 B（如用户新增输入）

    Returns:
        {has_contradiction: true/false, reason: 简要理由}
        判定失败时 reason 为空并附 error 字段
    """
    result = _llm_judge(statement_a, statement_b)
    result["statement_a"] = statement_a
    result["statement_b"] = statement_b
    return result


def detect_with_history(
    user_id: str,
    new_statement: str,
    activity_type: Optional[str] = None,
    limit: int = 20,
    exclude_id: Optional[int] = None,
) -> Dict[str, Any]:
    """将新表述与用户最近活跃记录逐条对比，返回是否存在矛盾。

    供 user_tools.record_activity 接线调用。无历史或未发现矛盾时
    has_contradiction=False。

    Returns:
        {has_contradiction, reason, conflicts: [{record_id, activity_type,
         record_detail, created_at, reason}]}
    """
    store = get_user_store()
    rows = store.get_recent_activity(
        user_id=user_id,
        activity_type=activity_type,
        limit=limit,
        exclude_id=exclude_id,
    )
    if not rows:
        return {"has_contradiction": False, "reason": "无历史记录可对比", "conflicts": []}

    conflicts = []
    for record_id, rtype, detail, created_at in rows:
        if not detail or not detail.strip():
            continue
        verdict = _llm_judge(detail, new_statement)
        if verdict.get("has_contradiction"):
            conflicts.append(
                {
                    "record_id": record_id,
                    "activity_type": rtype,
                    "record_detail": detail,
                    "created_at": created_at,
                    "reason": verdict.get("reason", ""),
                }
            )

    if conflicts:
        first = conflicts[0]
        return {
            "has_contradiction": True,
            "reason": f"与 {len(conflicts)} 条历史记录矛盾，最近一条：{first['reason']}",
            "conflicts": conflicts,
        }
    return {"has_contradiction": False, "reason": "未发现与历史记录矛盾", "conflicts": []}


@contradiction_tools.tool()
def detect_contradiction(
    new_statement: str,
    user_id: str = "local",
    activity_type: Optional[str] = None,
) -> dict:
    """检测新表述与用户历史活跃记录是否矛盾（语义级，LLM 判定）。

    逐条对比用户最近的活跃记录（默认 20 条），返回是否矛盾、理由及冲突记录明细。

    Args:
        new_statement: 用户新增的表述/想法
        user_id: 用户 ID（默认 local）
        activity_type: 可选，限定对比的活跃类型（如 thought / decision）

    Returns:
        {has_contradiction, reason, conflicts: [{record_id, activity_type,
         record_detail, created_at, reason}]}
    """
    return detect_with_history(
        user_id=user_id,
        new_statement=new_statement,
        activity_type=activity_type,
    )
