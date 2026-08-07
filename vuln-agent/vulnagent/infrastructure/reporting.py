from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, select_autoescape

from vulnagent.infrastructure.storage import storage

REPORT_TEMPLATE = """
<article class="security-report">
  <header>
    <p class="report-kicker">VULNAGENT / SECURITY ASSESSMENT</p>
    <h1>{{ project_name }} 安全评估报告</h1>
    <p>运行编号：<code>{{ run_id }}</code></p>
  </header>
  <section>
    <h2>执行摘要</h2>
    <div class="report-summary">
      <strong>{{ vulnerabilities|length }}</strong><span>项已确认漏洞</span>
      <strong>{{ paths|length }}</strong><span>条攻击路径</span>
    </div>
    <p>本报告仅使用扫描器证据和确定性验证结果，不将模型推测作为漏洞结论。</p>
  </section>
  <section>
    <h2>漏洞明细</h2>
    {% if not vulnerabilities %}<p>本轮确定性扫描未发现匹配漏洞。</p>{% endif %}
    {% for vuln in vulnerabilities %}
    <div class="report-finding">
      <div><span class="report-risk {{ vuln.risk_level }}">{{ vuln.risk_level|upper }}</span>
      <h3>{{ vuln.vuln_code }} · {{ vuln.vuln_title }}</h3></div>
      <dl><dt>代码位置</dt><dd><code>{{ vuln.file_path }}:{{ vuln.line_number or 0 }}</code></dd>
      <dt>验证状态</dt><dd>{{ vuln.verify_status }}</dd>
      <dt>触发条件</dt><dd>{{ vuln.condition_text }}</dd></dl>
      <pre>{{ vuln.evidence_text }}</pre>
    </div>
    {% endfor %}
  </section>
  <section>
    <h2>攻击路径</h2>
    {% if not paths %}<p>本轮未形成高风险攻击路径。</p>{% endif %}
    {% for path in paths %}<div class="report-path"><h3>{{ path.path_code }} · {{ path.path_title }}</h3>
    <p>{{ path.path_summary }}</p><p><strong>最终影响：</strong>{{ path.final_impact_text }}</p></div>{% endfor %}
  </section>
  <section><h2>修复优先级</h2><ol><li>先修复 critical/high 且位于攻击路径中的漏洞。</li>
  <li>使用参数化查询、安全进程 API 和集中密钥管理替换危险实现。</li>
  <li>修复后重新运行同一规则与确定性断言，保留回归证据。</li></ol></section>
</article>
"""


def render_report(project_id: int, project_name: str, run_id: str, vulnerabilities,
                  paths) -> tuple[str, str, Path]:
    lines = [f"# {project_name} 安全评估报告", "", f"运行编号：`{run_id}`", "", "## 执行摘要", "",
             f"发现 {len(vulnerabilities)} 项已确认漏洞，形成 {len(paths)} 条攻击路径。", "",
             "## 漏洞明细", ""]
    if not vulnerabilities:
        lines.append("本轮确定性扫描未发现匹配漏洞。")
    for vuln in vulnerabilities:
        lines.extend([f"### {vuln.vuln_code} {vuln.vuln_title}", "",
                      f"- 风险等级：{vuln.risk_level}",
                      f"- 文件位置：`{vuln.file_path}:{vuln.line_number or 0}`",
                      f"- 验证状态：{vuln.verify_status}", f"- 触发条件：{vuln.condition_text}", "",
                      "```text", vuln.evidence_text, "```", ""])
    lines.extend(["## 攻击路径", ""])
    for path in paths:
        lines.extend([f"### {path.path_code} {path.path_title}", "", path.path_summary, "",
                      f"最终影响：{path.final_impact_text}", ""])
    lines.extend(["## 修复建议", "", "1. 优先修复攻击路径中的 critical/high 漏洞。",
                  "2. 使用参数化查询、安全进程 API 和集中密钥管理。",
                  "3. 在 CI 中持续执行静态规则、依赖扫描与回归验证。"])
    markdown = "\n".join(lines)
    environment = Environment(autoescape=select_autoescape(default=True))
    report_html = environment.from_string(REPORT_TEMPLATE).render(
        project_name=project_name, run_id=run_id, vulnerabilities=vulnerabilities, paths=paths)
    report_dir = storage.project_dir("reports", project_id)
    path = report_dir / f"report-{run_id}.md"
    path.write_text(markdown, encoding="utf-8")
    (report_dir / f"report-{run_id}.html").write_text(
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><title>安全评估报告"
        f"</title></head><body>{report_html}</body></html>", encoding="utf-8")
    return markdown, report_html, path
