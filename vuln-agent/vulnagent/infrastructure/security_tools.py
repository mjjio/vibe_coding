from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from vulnagent.config import get_settings
from vulnagent.infrastructure.scanner import FindingCandidate, scan_source


def tool_status() -> dict[str, dict[str, str | bool]]:
    return {
        "builtin": {"available": True, "path": "internal"},
        "semgrep": {"available": shutil.which("semgrep") is not None,
                    "path": shutil.which("semgrep") or ""},
        "trivy": {"available": shutil.which("trivy") is not None,
                  "path": shutil.which("trivy") or ""},
    }


def _execute(argv: list[str], source: Path, timeout: int = 180) -> dict:
    result = subprocess.run(argv, cwd=source, capture_output=True, text=True, timeout=timeout,
                            shell=False, encoding="utf-8", errors="replace")
    if result.returncode not in {0, 1}:
        raise RuntimeError(f"安全工具执行失败：{argv[0]}: {result.stderr[-500:]}")
    return json.loads(result.stdout or "{}")


def _semgrep(source: Path) -> list[FindingCandidate]:
    payload = _execute(["semgrep", "scan", "--config", "auto", "--json", "--metrics", "off",
                        "--no-git-ignore", str(source)], source)
    findings = []
    for item in payload.get("results", []):
        extra = item.get("extra", {})
        metadata = extra.get("metadata", {})
        severity = str(extra.get("severity", "WARNING")).lower()
        risk = {"error": "high", "warning": "medium", "info": "low"}.get(severity, "medium")
        findings.append(FindingCandidate(
            title=extra.get("message") or item.get("check_id", "Semgrep finding"), risk=risk,
            relative_path=Path(item.get("path", "unknown")).as_posix(),
            line_number=int(item.get("start", {}).get("line", 1)),
            condition=str(metadata.get("impact") or metadata.get("confidence") or "规则匹配"),
            evidence=str(extra.get("lines", ""))[:500], rule_id=item.get("check_id", "semgrep"),
            tool_name="semgrep",
        ))
    return findings


def _trivy(source: Path) -> list[FindingCandidate]:
    payload = _execute(["trivy", "fs", "--format", "json", "--scanners", "vuln,secret",
                        "--quiet", str(source)], source, timeout=300)
    findings = []
    for result in payload.get("Results", []):
        target = result.get("Target", "dependency manifest")
        for item in result.get("Vulnerabilities") or []:
            severity = str(item.get("Severity", "MEDIUM")).lower()
            findings.append(FindingCandidate(
                title=item.get("Title") or item.get("VulnerabilityID", "Dependency vulnerability"),
                risk=severity if severity in {"critical", "high", "medium", "low"} else "medium",
                relative_path=target, line_number=1,
                condition=f"{item.get('PkgName', '')} {item.get('InstalledVersion', '')}",
                evidence=f"fixed version: {item.get('FixedVersion') or 'not published'}",
                rule_id=item.get("VulnerabilityID", "trivy-vulnerability"), tool_name="trivy",
            ))
    return findings


def scan_with_configured_tools(source: Path) -> list[FindingCandidate]:
    findings = scan_source(source)
    settings = get_settings()
    available = tool_status()
    if settings.semgrep_enabled and available["semgrep"]["available"]:
        findings.extend(_semgrep(source))
    if settings.trivy_enabled and available["trivy"]["available"]:
        findings.extend(_trivy(source))
    unique = {finding.fingerprint: finding for finding in findings}
    return list(unique.values())
