from __future__ import annotations

from jinja2 import BaseLoader, Environment, select_autoescape

from app.infrastructure.storage import storage_service
from app.schemas import AnalysisResultSchema

HTML_TEMPLATE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>经营归因分析报告</title>
<style>body{font-family:system-ui,sans-serif;max-width:980px;margin:40px auto;padding:0 24px;color:#172033}
h1,h2{color:#146b5c}.card{background:#f3f8f7;border-left:4px solid #168b73;padding:16px;margin:12px 0}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #d5dfdc;padding:8px;text-align:left}</style></head><body>
<h1>经营归因分析报告</h1><h2>问题定义</h2><p>{{ r.problem_definition }}</p>
<h2>关键指标</h2><table><tr><th>指标</th><th>值</th><th>单位</th><th>周期</th></tr>
{% for m in r.key_metrics %}<tr><td>{{m.metric_name}}</td><td>{{m.metric_value}}</td><td>{{m.metric_unit}}</td><td>{{m.metric_period}}</td></tr>{% endfor %}</table>
<h2>证据</h2>{% for e in r.evidence_list %}<div class="card"><b>{{e.source_name}}</b>：{{e.evidence_text}}（置信度 {{e.confidence}}）</div>{% endfor %}
<h2>归因结论</h2><p>{{r.conclusion_text}}</p><h2>待补充数据</h2><p>{{r.missing_data_text}}</p>
<h2>下一步建议</h2><ol>{% for a in r.next_action_text %}<li>{{a}}</li>{% endfor %}</ol></body></html>"""


def to_markdown(result: AnalysisResultSchema) -> str:
    metrics = "\n".join(f"- {m.metric_name}: {m.metric_value} {m.metric_unit}（{m.metric_period}）" for m in result.key_metrics)
    evidence = "\n".join(f"- [{e.source_name}] {e.evidence_text}（置信度 {e.confidence:.0%}）" for e in result.evidence_list)
    actions = "\n".join(f"{i}. {a}" for i, a in enumerate(result.next_action_text, 1))
    return f"""# 经营归因分析报告

## 问题定义

{result.problem_definition}

## 关键指标

{metrics}

## 证据列表

{evidence}

## 归因结论

{result.conclusion_text}

## 待补充数据

{result.missing_data_text}

## 下一步建议

{actions}
"""


def render_reports(result: AnalysisResultSchema, user_id: int, conversation_id: int, task_id: str) -> tuple[str, str, str]:
    export_dir = storage_service.conversation_dir("exports", user_id, conversation_id)
    md_name, html_name = f"analysis-{task_id}.md", f"analysis-{task_id}.html"
    markdown = to_markdown(result)
    (export_dir / md_name).write_text(markdown, encoding="utf-8")
    env = Environment(loader=BaseLoader(), autoescape=select_autoescape(["html"]))
    document = env.from_string(HTML_TEMPLATE).render(r=result.model_dump())
    (export_dir / html_name).write_text(document, encoding="utf-8")
    return markdown, md_name, html_name
