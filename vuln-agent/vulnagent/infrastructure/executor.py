from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path
from urllib.parse import urlparse

from vulnagent.config import get_settings
from vulnagent.infrastructure.storage import storage

MAX_FILES = 10000
MAX_BYTES = 200 * 1024 * 1024


class SourcePreparationError(ValueError):
    pass


def _validate_tree(source: Path) -> None:
    files = 0
    total = 0
    for item in source.rglob("*"):
        if item.is_symlink():
            raise SourcePreparationError(f"源码包含符号链接：{item}")
        if item.is_file():
            files += 1
            total += item.stat().st_size
            if files > MAX_FILES or total > MAX_BYTES:
                raise SourcePreparationError("源码超过文件数量或总体积限制")


def prepare_source(project_id: int, source_type: str, source_path: str) -> tuple[str, Path]:
    environment_id = f"env-{uuid.uuid4().hex[:16]}"
    target = storage.project_dir("sources", project_id) / "snapshot"
    if target.exists():
        shutil.rmtree(target)

    if source_type == "local":
        source = Path(source_path).expanduser().resolve()
        if not source.exists():
            raise SourcePreparationError("本地源码路径不存在")
        roots = get_settings().allowed_source_roots
        if not any(source == root or root in source.parents for root in roots):
            raise SourcePreparationError("源码目录不在管理员配置的 SOURCE_ROOTS 白名单内")
        if source.is_file():
            if source.is_symlink():
                raise SourcePreparationError("源码文件不能是符号链接")
            if source.stat().st_size > MAX_BYTES:
                raise SourcePreparationError("源码文件超过体积限制")
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target / source.name)
        elif source.is_dir():
            _validate_tree(source)
            shutil.copytree(source, target)
        else:
            raise SourcePreparationError("本地源码路径不是普通文件或目录")
    elif source_type == "git":
        parsed = urlparse(source_path)
        if parsed.scheme not in {"https", "ssh"} and not source_path.startswith("git@"):
            raise SourcePreparationError("Git 地址只允许 https、ssh 或 git@ 格式")
        host = parsed.hostname or (source_path.split("@", 1)[1].split(":", 1)[0]
                                   if source_path.startswith("git@") else "")
        if host.lower() not in get_settings().allowed_git_hosts:
            raise SourcePreparationError("Git 主机不在管理员配置的 GIT_ALLOWED_HOSTS 白名单内")
        target.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["git", "clone", "--depth", "1", "--", source_path, str(target)],
            capture_output=True, text=True, timeout=120, shell=False,
        )
        if result.returncode != 0:
            raise SourcePreparationError(f"Git 克隆失败：{result.stderr[-500:]}")
        _validate_tree(target)
        shutil.rmtree(target / ".git", ignore_errors=True)
    else:
        raise SourcePreparationError("不支持的源码来源")
    return environment_id, target


def detect_environment(source: Path) -> dict:
    files = [p for p in source.rglob("*") if p.is_file()]
    suffixes = {p.suffix.lower() for p in files}
    languages = []
    for suffix, language in ((".py", "Python"), (".java", "Java"), (".js", "JavaScript"),
                             (".ts", "TypeScript"), (".go", "Go")):
        if suffix in suffixes:
            languages.append(language)
    manifests = [p.name for p in files if p.name in {
        "pyproject.toml", "requirements.txt", "package.json", "pom.xml", "go.mod"
    }]
    return {"languages": languages or ["Unknown"], "file_count": len(files),
            "manifests": sorted(set(manifests))}
