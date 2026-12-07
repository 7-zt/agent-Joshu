"""在当前空仓库注入 agent-Joshu 项目框架。"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from memtrace import __version__, store
from memtrace import config as config_mod
from memtrace.bootstrap_files import (
    ADR_LIFECYCLES,
    atomic_copy,
    atomic_write_bytes,
)

AGENT_PRIORITY = ("omp", "claude", "codex")
AGENT_DIRS = {"omp": ".omp", "claude": ".claude", "codex": ".codex"}
AGENT_RULES = {"omp": "AGENTS.md", "claude": "CLAUDE.md", "codex": "AGENTS.md"}
ROOT_FILES = (
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "Makefile",
    ".pre-commit-config.yaml",
    ".gitlint",
    ".prettierrc.yaml",
    ".gitattributes",
)


@dataclass(frozen=True)
class PlannedFile:
    """脚手架待写入的单个文件；source 与 content 二选一。"""

    relative: str
    source: Path | None = None
    content: bytes | None = None


def kit_root() -> Path:
    """按包自身位置定位主包根（src/memtrace/ → 仓库根）。"""
    return Path(__file__).resolve().parents[2]


def project_name(root: Path) -> str:
    """从目标目录名取项目名；目录名不能为空。"""
    name = root.name.strip()
    if not name:
        raise store.MemtraceError("无法从当前目录推导项目名")
    return name


def project_slug(name: str) -> str:
    """把目录名转成 pyproject 可用的项目名。"""
    slug = re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("-._")
    return slug or "project"


def detect_agent(root: Path, requested: str | None = None) -> tuple[str, list[str]]:
    """校验当前目录并选择 Agent；返回目标与未选中的目录。"""
    if requested is not None and requested not in AGENT_PRIORITY:
        raise ValueError("--agent 只能是 omp、claude 或 codex")

    present: set[str] = set()
    invalid: list[str] = []
    for entry in sorted(root.iterdir(), key=lambda path: path.name):
        name = entry.name
        if name == ".git":
            continue
        if name in AGENT_DIRS.values():
            if not entry.is_dir():
                raise store.MemtraceError(f"Agent 工作目录必须是目录：{name}")
            present.add(name)
            continue
        invalid.append(name)

    if not present:
        raise store.MemtraceError("没有目标目录，无法注入。当前目录需存在 .omp/、.claude/ 或 .codex/。")
    if invalid:
        raise store.MemtraceError(
            "目标目录不是空仓库，无法注入。仅允许 .omp/、.claude/、.codex/ 与可选 .git/；发现：" + "、".join(invalid)
        )

    available = [agent for agent in AGENT_PRIORITY if AGENT_DIRS[agent] in present]
    if requested is not None:
        if AGENT_DIRS[requested] not in present:
            raise store.MemtraceError(f"未找到 {AGENT_DIRS[requested]}/，无法选择 {requested}")
        selected = requested
    else:
        selected = available[0]
    ignored = [AGENT_DIRS[agent] for agent in available if agent != selected]
    return selected, ignored


def scaffold_project(
    root: Path,
    *,
    agent: str | None = None,
    dry_run: bool = False,
    print_line: Callable[[str], None] = print,
) -> int:
    """在当前目录注入项目框架；前置条件不满足时不写文件。"""
    root = root.resolve()
    _validate_root(root)
    selected, ignored = detect_agent(root, agent)
    name = project_name(root)
    slug = project_slug(name)
    try:
        plan = _plan(selected, name, slug)
    except OSError as exc:
        raise store.MemtraceError(f"读取主包源文件失败：{exc}") from exc

    print_line(f"目标：{root}")
    print_line(f"项目名：{name}（{slug}）")
    print_line(f"Agent：{selected}（{AGENT_DIRS[selected]}/）")
    for dirname in ignored:
        print_line(f"检测到 {dirname}/，按优先级未修改。")
    print_line(f"版本：{__version__}")

    if dry_run:
        for item in plan:
            print_line(f"将写入 {item.relative}")
        print_line("将初始化 .agents/memtrace_config.toml 与 .memtrace/。")
        print_line("预览完成，未写入文件。")
        return 0

    try:
        for item in plan:
            _write_planned(root, item)
        _init_memtrace(root)
    except OSError as exc:
        raise store.MemtraceError(f"写入失败：{exc}") from exc

    print_line(f"完成：写入 {len(plan)} 个文件。")
    print_line("memtrace 已初始化：.agents/memtrace_config.toml、.memtrace/。")
    print_line("下一步：编辑 README.md，开始实现项目。")
    return 0


def _validate_root(root: Path) -> None:
    if not root.is_dir():
        raise store.MemtraceError(f"当前目录不存在或不是目录：{root}")
    kit = kit_root()
    if root == kit or kit in root.parents:
        raise store.MemtraceError("不能在 agent-Joshu 主包内部初始化")
    if root == Path.home().resolve():
        raise store.MemtraceError("不能在用户主目录初始化；请进入项目目录")


def _plan(agent: str, name: str, slug: str) -> list[PlannedFile]:
    kit = kit_root()
    plan: list[PlannedFile] = [PlannedFile("README.md", content=b"")]

    for relative in ROOT_FILES:
        _add_file(plan, kit / relative, relative)
    _add_file(plan, kit / "AGENTS.md", AGENT_RULES[agent])
    _add_tree(plan, kit / ".agents" / "rule", ".agents/rule")
    _add_file(plan, kit / ".agents" / "adr" / "README.md", ".agents/adr/README.md")
    _add_file(plan, kit / ".agents" / "adr" / "glossary.md", ".agents/adr/glossary.md")
    for lifecycle in sorted(ADR_LIFECYCLES):
        plan.append(PlannedFile(f".agents/adr/{lifecycle}/.gitkeep", content=b""))
    _add_tree(plan, kit / "src" / "memtrace", "src/memtrace")
    _add_tree(plan, kit / ".omp" / "skills", f"{AGENT_DIRS[agent]}/skills")
    if agent == "omp":
        _add_tree(plan, kit / ".omp" / "extensions" / "memtrace", ".omp/extensions/memtrace")
    _add_file(plan, kit / "template" / "scaffold" / "gitignore", ".gitignore")
    _add_file(plan, kit / "template" / "scaffold" / "tests" / "test_smoke.py", "tests/test_smoke.py")
    plan.append(PlannedFile("pyproject.toml", content=_render_pyproject(kit, name, slug)))
    plan.append(PlannedFile("uv.lock", content=_render_uv_lock(kit, slug)))
    return plan


def _add_file(plan: list[PlannedFile], source: Path, relative: str) -> None:
    if not source.is_file():
        raise store.MemtraceError(f"主包缺少文件：{_display(source)}")
    plan.append(PlannedFile(relative, source=source))


def _add_tree(plan: list[PlannedFile], source_root: Path, relative_root: str) -> None:
    if not source_root.is_dir():
        raise store.MemtraceError(f"主包缺少目录：{_display(source_root)}")
    for source in sorted(source_root.rglob("*")):
        relative = source.relative_to(source_root)
        if not source.is_file() or _ignored(relative):
            continue
        plan.append(PlannedFile((Path(relative_root) / relative).as_posix(), source=source))


def _display(path: Path) -> str:
    try:
        return path.relative_to(kit_root()).as_posix()
    except ValueError:
        return str(path)


def _ignored(relative: Path) -> bool:
    return "__pycache__" in relative.parts or relative.suffix == ".pyc" or relative.name.endswith(".tmp")


def _write_planned(root: Path, item: PlannedFile) -> None:
    destination = root / item.relative
    if destination.exists() and destination.is_dir():
        raise store.MemtraceError(f"目标路径是目录，无法写入：{item.relative}")
    if item.source is not None:
        atomic_copy(item.source, destination)
    else:
        atomic_write_bytes(destination, item.content or b"")


def _init_memtrace(root: Path) -> None:
    path = config_mod.config_path(root)
    if not path.is_file():
        config_mod.write_config(root)
    config_mod.task_root_dir(root).mkdir(parents=True, exist_ok=True)


def _render_pyproject(kit: Path, name: str, slug: str) -> bytes:
    text = (kit / "pyproject.toml").read_text(encoding="utf-8")
    text = _replace_once(r'^name = "agent-joshu"$', f'name = "{slug}"', text, "pyproject.toml 的 name")
    text = _replace_once(r'^version = "[^"]+"$', f'version = "{__version__}"', text, "pyproject.toml 的 version")
    description = json.dumps(f"{name} 项目", ensure_ascii=False)
    text = _replace_once(r'^description = ".*"$', f"description = {description}", text, "pyproject.toml 的 description")
    return text.encode("utf-8")


def _render_uv_lock(kit: Path, slug: str) -> bytes:
    text = (kit / "uv.lock").read_text(encoding="utf-8")
    pattern = re.compile(r'(\[\[package\]\]\nname = ")[^"]+("\nversion = ")[^"]+("\nsource = \{ virtual = "\." \})')
    new, count = pattern.subn(
        lambda match: f"{match.group(1)}{slug}{match.group(2)}{__version__}{match.group(3)}",
        text,
        count=1,
    )
    if count != 1:
        raise store.MemtraceError("无法渲染 uv.lock：未找到主项目包块")
    return new.encode("utf-8")


def _replace_once(pattern: str, replacement: str, text: str, label: str) -> str:
    new, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise store.MemtraceError(f"无法渲染 {label}：模式未命中")
    return new
