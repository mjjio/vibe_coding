from datetime import timezone

from app.infrastructure.models import Message
from app.schemas import AttachmentOut, MessageSchema, TextPart


def schema_to_entity(schema: MessageSchema, conversation_id: int, task_id: str | None = None) -> Message:
    if schema.context_seq is None:
        raise ValueError("context_seq is required")
    return Message(
        conversation_id=conversation_id,
        task_id=task_id,
        role=schema.role,
        content=schema.text,
        parts_json=[part.model_dump(mode="json") for part in schema.parts],
        attachments_json=[a.model_dump(mode="json") for a in schema.attachments] or None,
        context_seq=schema.context_seq,
        finish_reason=schema.finish_reason,
        created_at=schema.timestamp,
    )


def entity_to_schema(entity: Message) -> MessageSchema:
    data = {
        "message_id": entity.id,
        "context_seq": entity.context_seq,
        "role": entity.role,
        "parts": entity.parts_json or [{"type": "text", "text": entity.content}],
        "attachments": entity.attachments_json or [],
        "finish_reason": entity.finish_reason,
        "timestamp": entity.created_at.replace(tzinfo=entity.created_at.tzinfo or timezone.utc),
    }
    return MessageSchema.model_validate(data)


def text_message(role: str, text: str, context_seq: int, attachments: list[AttachmentOut] | None = None) -> MessageSchema:
    return MessageSchema(role=role, parts=[TextPart(text=text)], context_seq=context_seq,
                         attachments=attachments or [], finish_reason="stop")
