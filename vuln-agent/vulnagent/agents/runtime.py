from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from vulnagent.config import get_settings

ROLE_TOOL_MAP = {
    "orchestrator": (),
    "environment_inspector": ("list_directory", "read_file"),
    "static_code_analyzer": ("list_directory", "read_file", "search_files", "run_scanner"),
    "supply_chain_analyzer": ("read_file", "run_scanner"),
    "vulnerability_verifier": ("read_file", "execute_verify"),
    "attack_path_analyst": ("read_findings", "save_attack_path"),
    "report_writer": ("read_findings", "render_report"),
    "operations_assistant": ("container_status", "resource_usage"),
}

AI_REVIEW_ROLES = {
    "static_code_analyzer",
    "supply_chain_analyzer",
    "vulnerability_verifier",
    "attack_path_analyst",
    "report_writer",
}


@dataclass(frozen=True)
class AgentContext:
    project_id: int
    run_id: str
    stage_id: int
    environment_id: str | None


class AgentFactory:
    """Builds role definitions without granting direct DB/Docker access."""

    def build(self, role: str, context: AgentContext) -> dict:
        if role not in ROLE_TOOL_MAP:
            raise ValueError(f"未知角色：{role}")
        definition = {"role": role, "context": context, "tools": ROLE_TOOL_MAP[role],
                      "framework_agent": None, "review_model": None}
        settings = get_settings()
        if settings.agent_enabled and role in AI_REVIEW_ROLES:
            if not settings.model_name or not settings.model_api_key:
                raise ValueError("启用 Agent 后必须配置 MODEL_NAME 和 MODEL_API_KEY")
            try:
                from deepagents import create_deep_agent
                from langchain_openai import ChatOpenAI
            except ImportError as exc:
                raise RuntimeError("请使用 uv sync --extra agent 安装 Agent 依赖") from exc
            model = ChatOpenAI(model=settings.model_name, api_key=settings.model_api_key,
                               base_url=settings.model_base_url or None, temperature=0)
            definition["review_model"] = model
            definition["framework_agent"] = create_deep_agent(
                model=model,
                tools=[],
                system_prompt=(
                    f"你是 VulnAgent 的 {role}。只能在项目 {context.project_id} 的隔离上下文中工作；"
                    f"允许的工具标识为 {', '.join(ROLE_TOOL_MAP[role]) or '无'}。"
                    "不得虚构扫描结果，最终结论必须引用已持久化的确定性证据。"
                ),
            )
        return definition


class AgentWrapper:
    def __init__(self, role: str, context: AgentContext) -> None:
        self.definition = AgentFactory().build(role, context)
        self.token_count = 0

    async def run(self, operation: Callable[[], Awaitable[str]]) -> str:
        deterministic_result = await operation()
        model = self.definition["review_model"]
        if model is None:
            return deterministic_result
        prompt = (
            "请复核并专业化下面这段确定性工具结果。保持简洁，只能解释已有内容，不得新增漏洞、"
            "数字、文件位置或验证结论。直接输出中文复核摘要。\n\n"
            f"{deterministic_result}"
        )
        try:
            async with asyncio.timeout(45):
                message = await model.ainvoke([
                    {"role": "system", "content": (
                        f"你是 VulnAgent 的 {self.definition['role']}，只复核已有确定性证据。"
                    )},
                    {"role": "user", "content": prompt},
                ])
            usage = getattr(message, "usage_metadata", None) or {}
            self.token_count = int(usage.get("total_tokens", 0))
            content = getattr(message, "content", "")
            if isinstance(content, list):
                content = "".join(str(block.get("text", "")) if isinstance(block, dict)
                                  else str(block) for block in content)
            summary = str(content).strip()
            return (f"{deterministic_result}\n\nDeepSeek 复核：{summary}"
                    if summary else deterministic_result)
        except Exception as exc:
            return f"{deterministic_result}\n\nDeepSeek 复核暂不可用：{type(exc).__name__}"


class AgentRegistry:
    """Process-local cache only; worker_tasks remains the source of truth."""

    def __init__(self) -> None:
        self._items: dict[str, AgentWrapper] = {}

    def register(self, worker_task_id: str, wrapper: AgentWrapper) -> None:
        self._items[worker_task_id] = wrapper

    def remove(self, worker_task_id: str) -> None:
        self._items.pop(worker_task_id, None)


registry = AgentRegistry()
