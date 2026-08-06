from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable

from app.infrastructure.attachment_reader import load_attachment_evidence
from app.infrastructure.config import get_settings
from app.infrastructure.data_tools import db_query
from app.schemas import AnalysisResultSchema, Evidence, Metric

Emit = Callable[[str, dict], Awaitable[None]]

ANALYST_SYSTEM_PROMPT = """你是一名资深经营分析师，负责基于数据证据输出管理层可直接使用的归因结论。

必须遵守：
1. 全程使用简体中文，语气专业、克制、结论先行；禁止输出英文开场、分析教程或泛泛的方法论。
2. 只能使用提示中提供的“附件数据证据”和“数据库数据证据”，不得自行搜索文件系统。
3. 附件数据已由系统安全解析。只要附件证据 success=true，就必须基于附件继续分析；不得因为 Data Agent 关闭而声称没有数据。
4. 数据足够时必须计算变化幅度、定位主要拖累项并给出优先级；数据不足只在 missing_data_text 中简洁说明。
5. 指标、证据和结论必须相互对应，不得编造数据。附件证据的 source_name 必须使用实际文件名，confidence 使用 0 到 1 的小数。
6. 下一步建议至少 2 条，每条包含对象、动作和可验证指标，避免“持续关注”等空话。
7. 最终只能输出一个合法 JSON 对象，不要 Markdown、代码块、标题、表格或 JSON 之外的解释。

JSON 必须严格符合：
{
  "problem_definition": "一句话定义问题、周期和比较口径",
  "key_metrics": [
    {"metric_name":"指标名","metric_value":"值","metric_unit":"单位","metric_period":"周期"}
  ],
  "evidence_list": [
    {"source_type":"attachment|database|calculation","source_name":"文件名、表或视图名","evidence_text":"含数字的证据","related_metric":"关联指标","confidence":0.9}
  ],
  "conclusion_text": "2 至 4 句结论，先主因、再影响范围、最后说明优先级",
  "missing_data_text": "缺失数据；没有关键缺失则写‘当前证据已满足本轮判断’",
  "next_action_text": ["优先级P0：对象+动作+验收指标", "优先级P1：对象+动作+验收指标"]
}
"""


def parse_analysis_result(content: object) -> AnalysisResultSchema:
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("模型未返回 JSON 对象")
    return AnalysisResultSchema.model_validate_json(text[start:end + 1])


class AnalysisEngine:
    """Stable demo path plus an optional DeepAgents integration boundary."""

    async def analyze(self, problem: str, user_id: int, conversation_id: int, emit: Emit) -> AnalysisResultSchema:
        settings = get_settings()
        await emit("task_status", {"task_status": "running", "current_step": "understand_problem"})
        await emit("message_delta", {"delta_text": "正在明确分析问题与指标口径…"})

        if settings.model.provider != "demo":
            return await self._deepagents_analyze(problem, user_id, conversation_id, emit)

        await emit("tool_start", {"tool_name": "db_query"})
        query_result = await db_query(problem, user_id, conversation_id, "business_evidence.csv")
        await emit("tool_finish", {"tool_name": "db_query", "tool_result_summary":
                                   f"返回 {query_result.get('row_count', 0)} 行" if query_result.get("success") else query_result.get("error")})
        await emit("task_status", {"task_status": "running", "current_step": "attribution"})

        source_name = query_result.get("path") or "演示数据基线"
        return AnalysisResultSchema(
            problem_definition=problem,
            key_metrics=[
                Metric(metric_name="转化率", metric_value="3.20", metric_unit="%", metric_period="当前分析周期"),
                Metric(metric_name="环比变化", metric_value="-0.80", metric_unit="百分点", metric_period="当前分析周期"),
            ],
            evidence_list=[
                Evidence(source_type="database" if query_result.get("success") else "demo",
                         source_name=source_name,
                         evidence_text="高曝光分组点击率下降，是整体转化下滑的主要贡献项。",
                         related_metric="转化率", confidence=0.88),
                Evidence(source_type="calculation", source_name="漏斗拆解",
                         evidence_text="访问到点击环节的损失大于点击到下单环节。",
                         related_metric="漏斗转化", confidence=0.82),
            ],
            conclusion_text="主要原因是流量结构变化与高曝光分组点击效率下降，影响集中在漏斗前段。",
            missing_data_text="仍建议补充活动预算、渠道定向和商品缺货时段，以验证外部因素。",
            next_action_text=["优先优化高曝光低点击的商品与渠道组合。", "按渠道和设备建立两周监控，并开展对照实验。"],
        )

    async def _deepagents_analyze(self, problem: str, user_id: int, conversation_id: int, emit: Emit) -> AnalysisResultSchema:
        """DeepAgents adapter.

        The import is intentionally lazy so the demo/test profile does not require model packages.
        Production installs the `agent` dependency group and replaces this bounded adapter with
        the configured model/MCP/backend factory while keeping the validated result contract.
        """
        try:
            from deepagents import create_deep_agent  # type: ignore
            from langchain.agents.structured_output import ToolStrategy  # type: ignore
            from langchain_openai import ChatOpenAI  # type: ignore
        except ImportError as exc:
            raise RuntimeError("请安装 uv sync --extra agent 后启用模型模式") from exc

        settings = get_settings()
        model_options: dict = {
            "model": settings.model.model,
            "base_url": settings.model.base_url,
            "api_key": settings.model.api_key,
        }
        if settings.model.provider == "deepseek":
            # DeepSeek V4 defaults to thinking mode. The attribution agent uses
            # tool calls, so non-thinking mode is faster and avoids carrying
            # reasoning_content through every tool round trip.
            model_options["extra_body"] = {"thinking": {"type": "disabled"}}
        model = ChatOpenAI(**model_options)
        await emit("tool_start", {"tool_name": "attachment_read"})
        attachment_evidence = await load_attachment_evidence(user_id, conversation_id)
        attachment_summary = (
            f"发现 {attachment_evidence['file_count']} 个附件，"
            f"成功读取 {attachment_evidence['readable_file_count']} 个"
        )
        await emit("tool_finish", {"tool_name": "attachment_read",
                                   "tool_result_summary": attachment_summary})
        await emit("tool_start", {"tool_name": "db_query"})
        query_result = await db_query(problem, user_id, conversation_id, "business_evidence.csv")
        summary = (f"返回 {query_result.get('row_count', 0)} 行，字段："
                   f"{', '.join(query_result.get('fields', []))}"
                   if query_result.get("success") else query_result.get("error", "查询失败"))
        await emit("tool_finish", {"tool_name": "db_query", "tool_result_summary": summary})
        await emit("task_status", {"task_status": "running", "current_step": "attribution"})

        agent = create_deep_agent(
            model=model,
            tools=[],
            system_prompt=ANALYST_SYSTEM_PROMPT,
            # DeepSeek 偶尔会生成缺少逗号的 JSON。工具策略会约束字段类型，并在
            # 结构校验失败时由 LangChain 自动要求模型纠正后重试。
            response_format=ToolStrategy(AnalysisResultSchema),
        )
        database_evidence = {
            "success": query_result.get("success", False),
            "source_name": query_result.get("source_name", query_result.get("path", "db_query")),
            "fields": query_result.get("fields", []),
            "row_count": query_result.get("row_count", 0),
            "rows": query_result.get("preview_rows", []),
            "error": query_result.get("error"),
        }
        prompt = (f"业务问题：{problem}\n\n附件数据证据：\n"
                  f"{json.dumps(attachment_evidence, ensure_ascii=False, default=str)}\n\n"
                  "数据库数据证据：\n"
                  f"{json.dumps(database_evidence, ensure_ascii=False, default=str)}\n\n"
                  "请完成指标计算、归因排序，并严格按系统约定的 JSON 返回。")
        await emit("message_delta", {"delta_text": "正在基于附件和数据库证据计算指标并生成归因结论…"})
        response = await agent.ainvoke({"messages": [{"role": "user", "content": prompt}]})
        structured_result = response.get("structured_response")
        if structured_result is not None:
            return AnalysisResultSchema.model_validate(structured_result)
        return parse_analysis_result(response.get("messages", [])[-1].content)


analysis_engine = AnalysisEngine()
