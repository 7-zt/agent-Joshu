"""bootstrap 的文件同步、manifest 与项目内容合并。"""

import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from memtrace import store
from memtrace import targets as targets_mod

MANIFEST_NAME = "bootstrap-manifest.json"
MANIFEST_SCHEMA_VERSION = 1
HASH_LENGTH = 16
GITIGNORE_MARKER = "# 追加到项目 .gitignore 的内容"
ADR_LIFECYCLES = {"proposal", "decision", "rejected", "archived"}


@dataclass(frozen=True)
class SourceFile:
    """bootstrap 待同步的单个源文件：组件、来源、base、相对路径与摘要。"""

    component: str
    source: Path
    base: Path
    relative: str
    digest: str


def read_version(root: Path) -> str:
    """读主包版本号（template/agent-joshu/VERSION）。"""
    path = root / "template" / "agent-joshu" / "VERSION"
    try:
        version = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise store.MemtraceError("主包模板缺少可读的 template/agent-joshu/VERSION") from exc
    if not version:
        raise store.MemtraceError("主包 template/agent-joshu/VERSION 为空")
    return version


def collect_sources(
    root: Path,
    selected_skills: list[str],
    target_specs: list[targets_mod.TargetSpec],
) -> list[SourceFile]:
    """按目标收集待同步文件。

    项目级共享模板、memtrace 与术语表只收一次；OMP 扩展只给 OMP 项目级。
    系统级只收 Skills，不写模板、CLI、扩展、规则或术语表。
    """
    files: list[SourceFile] = []
    shared = [spec for spec in target_specs if spec.install_shared]
    if shared:
        base = shared[0].base
        _append_tree(
            files,
            "模板",
            root / "template" / "agent-joshu",
            base,
            Path("agent-joshu"),
            skip_project_owned=True,
        )
        _append_tree(
            files,
            "memtrace",
            root / "src" / "memtrace",
            base,
            Path("agent-joshu") / "memtrace",
        )
        if any(spec.install_extension for spec in shared):
            _append_tree(
                files,
                "OMP 扩展",
                root / ".omp" / "extensions" / "memtrace",
                base,
                Path(".omp") / "extensions" / "memtrace",
            )
        glossary = root / ".agents" / "adr" / "glossary.md"
        glossary_digest = file_digest(glossary)
        if glossary_digest is None:
            raise store.MemtraceError("主包 .agents/adr/glossary.md 缺失或不可读（术语表分发源）")
        files.append(
            SourceFile(
                component="模板",
                source=glossary,
                base=base,
                relative="agent-joshu/adr/glossary.md",
                digest=glossary_digest,
            )
        )

    for spec in target_specs:
        component = _skills_component(spec)
        for name in selected_skills:
            _append_tree(
                files,
                component,
                root / ".omp" / "skills" / name,
                spec.base,
                spec.skills_root / name,
            )

    return sorted(files, key=lambda item: (item.base.as_posix(), item.relative))


def _skills_component(spec: targets_mod.TargetSpec) -> str:
    if spec.scope == "system":
        return "系统 Skills"
    return {"omp": "OMP Skills", "claude": "Claude Skills", "codex": "Codex Skills"}[spec.agent]


def _append_tree(
    files: list[SourceFile],
    component: str,
    source_root: Path,
    base: Path,
    destination_root: Path,
    *,
    skip_project_owned: bool = False,
) -> None:
    if not source_root.is_dir():
        raise store.MemtraceError(f"主包源目录缺失：{destination_root.as_posix()}")
    for source in sorted(source_root.rglob("*")):
        relative_source = source.relative_to(source_root)
        if not source.is_file() or _ignored_source(relative_source):
            continue
        destination = destination_root / relative_source
        if skip_project_owned and _project_owned_template_path(destination):
            continue
        digest = file_digest(source)
        if digest is None:
            continue
        files.append(
            SourceFile(
                component=component,
                source=source,
                base=base,
                relative=destination.as_posix(),
                digest=digest,
            )
        )


def sync_file(
    target: Path,
    source: SourceFile,
    old_digest: str | None,
    *,
    dry_run: bool,
) -> tuple[str, bool]:
    """同步单个文件；返回（动作，是否写入），动作 ∈ added/updated/unchanged/conflict。"""
    destination = target / source.relative
    if not destination.exists():
        if not dry_run:
            _atomic_copy(source.source, destination)
        return "added", not dry_run
    if destination.is_file():
        current_digest = file_digest(destination)
        if current_digest == source.digest:
            return "unchanged", False
        if (old_digest is not None and current_digest == old_digest) or (
            old_digest is None and source.relative == "agent-joshu/VERSION"
        ):
            if not dry_run:
                _atomic_copy(source.source, destination)
            return "updated", not dry_run

    candidate = destination.with_name(destination.name + ".new")
    candidate_changed = not candidate.is_file() or file_digest(candidate) != source.digest
    if not dry_run and candidate_changed:
        _atomic_copy(source.source, candidate)
    return "conflict", candidate_changed and not dry_run


def merge_gitignore(
    root: Path,
    target: Path,
    *,
    git_policy: str,
    dry_run: bool,
) -> str:
    """按 git_policy 合并 .memtrace/ 忽略规则到目标 .gitignore。"""
    destination = target / ".gitignore"
    current = destination.read_text(encoding="utf-8") if destination.is_file() else ""
    if git_policy == "track":
        active_lines = {
            line.strip() for line in current.splitlines() if line.strip() and not line.lstrip().startswith("#")
        }
        if GITIGNORE_MARKER in current or ".memtrace/" in active_lines:
            return "conflict-track"
        return "skipped-track"
    if git_policy == "none":
        return "skipped-none"
    if git_policy != "ignore":
        raise ValueError(f"不支持的 git_policy：{git_policy}")

    source = (root / "template" / "gitignore.additions").read_text(encoding="utf-8")
    if destination.is_file():
        current_lines = set(current.splitlines())
        wanted_lines = {line for line in source.splitlines() if line}
        if GITIGNORE_MARKER in current or wanted_lines.issubset(current_lines):
            return "unchanged"
    if not dry_run:
        _append_text_block(destination, source)
    return "changed"


def merge_rules(
    root: Path,
    target: Path,
    version: str,
    *,
    template_name: str,
    destination_name: str,
    marker_prefix: str,
    marker_end: str,
    dry_run: bool,
) -> str:
    """把目标 Agent 的规则块幂等追加到目标规则文件。"""
    rules = (root / "template" / template_name).read_text(encoding="utf-8")
    destination = target / destination_name
    if destination.is_file():
        current = destination.read_text(encoding="utf-8")
        if marker_prefix in current:
            return "unchanged"
    start = f"{marker_prefix}{version} -->"
    block = f"{start}\n{rules.rstrip()}\n{marker_end}\n"
    if not dry_run:
        _append_text_block(destination, block)
    return "changed"


def load_manifest(path: Path) -> dict[str, object]:
    """读目标项目 manifest；不存在返回空表，损坏则报错。"""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise store.MemtraceError(f"无法读取 agent-joshu/{MANIFEST_NAME}，请先修复该文件") from exc
    if not isinstance(data, dict):
        raise store.MemtraceError(f"agent-joshu/{MANIFEST_NAME} 顶层必须是 JSON 对象")
    return data


def manifest_files(manifest: dict[str, object]) -> dict[str, str]:
    """从 manifest 提取相对路径 → 摘要映射。"""
    raw = manifest.get("files", {})
    if not isinstance(raw, dict):
        return {}
    return {str(path): str(digest) for path, digest in raw.items() if isinstance(path, str) and isinstance(digest, str)}


def manifest_state(manifest: dict[str, object]) -> dict[str, object]:
    """manifest 的可比较状态快照（版本、目标、Skill、文件摘要）。"""
    if not manifest:
        return {}
    skills = manifest.get("skills", [])
    targets = manifest.get("targets", [])
    return {
        "schema_version": manifest.get("schema_version"),
        "version": manifest.get("version"),
        "targets": sorted(str(name) for name in targets) if isinstance(targets, list) else [],
        "skills": sorted(str(name) for name in skills) if isinstance(skills, list) else [],
        "files": dict(sorted(manifest_files(manifest).items())),
    }


def dump_manifest(manifest: dict[str, object]) -> str:
    """序列化 manifest 为稳定 JSON 文本（键排序、UTF-8、带尾换行）。"""
    return (
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


def write_manifest(path: Path, manifest: dict[str, object]) -> None:
    """原子写入 manifest 文件。"""
    _atomic_write_bytes(path, dump_manifest(manifest).encode("utf-8"))


def collect_project_owned(target: Path) -> list[str]:
    """列出 bootstrap 不触碰的项目自有内容（ADR、reports、配置、任务过程）。"""
    paths: set[str] = set()
    agent_root = target / "agent-joshu"
    for lifecycle in sorted(ADR_LIFECYCLES):
        root = agent_root / "adr" / lifecycle
        if root.is_dir():
            for path in root.rglob("*"):
                if path.is_file() and path.name != ".gitkeep":
                    paths.add(path.relative_to(target).as_posix())
    reports = agent_root / "reports"
    if reports.is_dir():
        paths.add("agent-joshu/reports/")
    config = target / ".agents" / "memtrace_config.toml"
    if config.is_file():
        paths.add(".agents/memtrace_config.toml")
    task_root = target / ".memtrace"
    if task_root.is_dir():
        paths.add(".memtrace/")
    return sorted(paths)


def file_digest(path: Path) -> str | None:
    """文件内容 SHA-256 前 16 位；非普通文件返回 None。"""
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:HASH_LENGTH]


def _ignored_source(relative: Path) -> bool:
    return "__pycache__" in relative.parts or relative.suffix == ".pyc" or relative.name.endswith(".tmp")


def _project_owned_template_path(relative: Path) -> bool:
    parts = relative.parts
    if len(parts) >= 3 and parts[:2] == ("agent-joshu", "reports"):
        return True
    if len(parts) >= 4 and parts[1] == "adr" and parts[2] in ADR_LIFECYCLES:
        return parts[-1] != ".gitkeep"
    return False


def _append_text_block(path: Path, block: str) -> None:
    existing = path.read_bytes() if path.is_file() else b""
    separator = b""
    if existing:
        separator = b"\n" if existing.endswith(b"\n") else b"\n\n"
    content = existing + separator + block.rstrip().encode("utf-8") + b"\n"
    _atomic_write_bytes(path, content)


def _atomic_copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".tmp",
        dir=destination.parent,
    )
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        shutil.copyfile(source, tmp)
        os.replace(tmp, destination)
    finally:
        if tmp.exists():
            tmp.unlink()


def _atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        tmp = Path(tmp_name)
        if tmp.exists():
            tmp.unlink()
