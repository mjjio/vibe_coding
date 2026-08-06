import asyncio
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.infrastructure.database import engine

app = FastAPI(title="Insight Demo Data Agent")


class QueryRequest(BaseModel):
    query: str


@app.post("/api/query")
async def query(body: QueryRequest):
    async def events():
        yield "event: progress\ndata: " + json.dumps({"type": "progress", "message": "正在查询"}, ensure_ascii=False) + "\n\n"
        await asyncio.sleep(0.02)
        customer_terms = ("客户", "用户", "访问", "加购", "下单", "渠道")
        if any(term in body.query for term in customer_terms):
            sql = "SELECT * FROM v_customer_funnel ORDER BY orders DESC, cart_events DESC, visits DESC"
            source_name = "v_customer_funnel"
        else:
            sql = "SELECT * FROM v_catalog_funnel ORDER BY event_date, impressions DESC"
            source_name = "v_catalog_funnel"
        async with engine.connect() as connection:
            result = await connection.execute(text(sql))
            rows = [dict(row) for row in result.mappings().all()]
        payload = {"type": "result", "data": rows, "source_name": source_name}
        yield "event: result\ndata: " + json.dumps(payload, ensure_ascii=False, default=str) + "\n\n"
    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/health")
async def health():
    return {"status": "healthy"}
