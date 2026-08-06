from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class TextPart(BaseModel):
    type: Literal["text"] = "text"
    text: str


class ImagePart(BaseModel):
    type: Literal["image"] = "image"
    url: str
    alt: str = ""


class ToolCallPart(BaseModel):
    type: Literal["tool_call"] = "tool_call"
    tool_call_id: str
    name: str
    args: dict = {}


class ToolResultPart(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_call_id: str
    name: str
    content: str
    status: Literal["success", "error"] = "success"


MessagePart = Annotated[TextPart | ImagePart | ToolCallPart | ToolResultPart, Field(discriminator="type")]


class AttachmentOut(BaseModel):
    attachment_id: str | None = None
    raw_name: str
    path: str
    mime_type: str
    size: int = 0
    parse_status: str = "pending"
    created_at: datetime | None = None


class MessageSchema(BaseModel):
    message_id: int | None = None
    context_seq: int | None = None
    role: Literal["user", "assistant", "tool", "system"]
    parts: list[MessagePart]
    attachments: list[AttachmentOut] = []
    finish_reason: Literal["stop", "tool_calls"] | None = None
    timestamp: datetime | None = None

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.parts if isinstance(p, TextPart))


class ConversationCreate(BaseModel):
    title: str = Field(default="新对话", min_length=1, max_length=100)
    is_draft: bool = True


class ConversationUpdate(BaseModel):
    conversation_id: int
    title: str | None = Field(default=None, min_length=1, max_length=100)
    status: Literal["active", "archived"] | None = None


class ConversationDelete(BaseModel):
    conversation_ids: list[int] = Field(min_length=1, max_length=50)


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    conversation_id: int = Field(validation_alias="id")
    title: str
    status: str
    is_draft: bool
    last_message_at: datetime | None
    created_at: datetime


class WebSocketTokenOut(BaseModel):
    websocket_token: str
    expires_in: int


class WebSocketChatRequest(BaseModel):
    type: Literal["analyze", "cancel", "ping"] = "analyze"
    request_id: str = Field(min_length=1, max_length=64)
    message: MessageSchema | None = None
    task_id: str | None = None


class Metric(BaseModel):
    metric_name: str
    metric_value: int | float | str
    metric_unit: str
    metric_period: str


class Evidence(BaseModel):
    source_type: str
    source_name: str
    evidence_text: str
    related_metric: str
    confidence: float = Field(ge=0, le=1)


class AnalysisResultSchema(BaseModel):
    problem_definition: str
    key_metrics: list[Metric]
    evidence_list: list[Evidence]
    conclusion_text: str
    missing_data_text: str
    next_action_text: list[str] = Field(min_length=2)


class EventEnvelope(BaseModel):
    protocol_version: str = "1.0"
    event_id: str
    event_seq: int
    type: Literal[
        "ack", "pong", "message_start", "message_delta", "message", "tool_start",
        "tool_finish", "task_status", "result_ready", "error", "done"
    ]
    task_id: str | None = None
    conversation_id: int
    timestamp: datetime
    payload: dict


class CurrentUser(BaseModel):
    id: int
    external_user_id: str
    username: str
    display_name: str
    role: str


class ErrorResponse(BaseModel):
    code: str
    exc_type: str
    message: str
    detail: dict | str | None = None
    trace_id: str = ""
