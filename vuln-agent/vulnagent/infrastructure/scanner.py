from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FindingCandidate:
    title: str
    risk: str
    relative_path: str
    line_number: int
    condition: str
    evidence: str
    rule_id: str
    tool_name: str = "builtin-static-scanner"

    @property
    def fingerprint(self) -> str:
        raw = f"{self.rule_id}:{self.relative_path}:{self.line_number}:{self.evidence}"
        return hashlib.sha256(raw.encode()).hexdigest()


RULES = (
    ("PY-EVAL-001", re.compile(r"\beval\s*\("), "危险动态代码执行", "high",
     "攻击者可控字符串进入 eval()"),
    ("PY-SHELL-001", re.compile(r"shell\s*=\s*True"), "Shell 命令注入风险", "critical",
     "外部输入参与 Shell 命令构造"),
    ("PY-SQL-001", re.compile(r"execute\s*\(\s*f?[\"'].*(?:SELECT|INSERT|UPDATE|DELETE)", re.I),
     "SQL 字符串拼接风险", "high", "用户输入未经参数化进入 SQL"),
    ("SECRET-001", re.compile(r"(?i)(api[_-]?key|password|secret)\s*=\s*[\"'][^\"']{8,}"),
     "疑似硬编码凭证", "medium", "源码中存在可用的固定凭证"),
)


def scan_source(source: Path) -> list[FindingCandidate]:
    findings: list[FindingCandidate] = []
    for path in source.rglob("*"):
        if not path.is_file() or path.stat().st_size > 512 * 1024:
            continue
        if path.suffix.lower() not in {".py", ".js", ".ts", ".java", ".go", ".env", ".txt"}:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, 1):
            for rule_id, pattern, title, risk, condition in RULES:
                if pattern.search(line):
                    findings.append(FindingCandidate(
                        title=title, risk=risk, relative_path=path.relative_to(source).as_posix(),
                        line_number=number, condition=condition, evidence=line.strip()[:500],
                        rule_id=rule_id,
                    ))
    return findings
