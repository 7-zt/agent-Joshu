"""安装目标、Agent 检测与 scope 解析。

安装规则：
- 目标目录不是用户主目录且存在 `.omp/`：项目级完整安装。
- 目标目录等于用户主目录，或目标不存在 `.omp/`：系统级只安装 OMP Skills。
- Claude/Codex 只支持项目级；系统级安装时跳过。
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from memtrace import store

AGENTS = ("omp", "claude", "codex")
SCOPES = ("auto", "project", "system")
SYSTEM_SKILLS_ROOT = Path(".omp") / "agent" / "skills"

RULES_MARKERS: dict[str, tuple[str, str]] = {
    "omp": (
        "<!-- agent-joshu:agents-rules v",
        "<!-- /agent-joshu:agents-rules -->",
    ),
    "claude": (
        "<!-- agent-joshu:claude-rules v",
        "<!-- /agent-joshu:claude-rules -->",
    ),
    "codex": (
        "<!-- agent-joshu:codex-rules v",
        "<!-- /agent-joshu:codex-rules -->",
    ),
}


@dataclass(frozen=True)
class TargetSpec:
    """单个 Agent 的安装目标；路径相对 base（项目根或用户主目录）。"""

    agent: str
    scope: str
    base: Path
    skills_root: Path
    rules_file: Path | None = None
    rules_template: str | None = None
    rules_marker: str | None = None
    rules_marker_end: str | None = None

    @property
    def key(self) -> str:
        return f"{self.agent}:{self.scope}"

    @property
    def install_extension(self) -> bool:
        return self.agent == "omp" and self.scope == "project"

    @property
    def install_shared(self) -> bool:
        return self.scope == "project"


def detect_agents(
    target: Path,
    *,
    home: Path | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> list[str]:
    """检测 PATH、主目录与目标项目中的 Agent 痕迹。"""
    target = target.resolve()
    home = (home or Path.home()).resolve()
    detected: list[str] = []
    if (target / ".omp").is_dir() or (home / ".omp").is_dir() or which("omp"):
        detected.append("omp")
    if (target / ".claude").is_dir() or (home / ".claude").is_dir() or which("claude"):
        detected.append("claude")
    if (target / ".codex").is_dir() or (home / ".codex").is_dir() or which("codex"):
        detected.append("codex")
    return detected


def parse_agents(
    raw: str | None,
    *,
    all_agents: bool = False,
    detected: list[str] | None = None,
) -> list[str]:
    """解析 --agents/--all；缺省保持 OMP，auto 使用检测结果。"""
    if all_agents and raw is not None:
        raise ValueError("--all 与 --agents 不能同时使用")
    if all_agents:
        return list(AGENTS)
    if raw is None:
        return ["omp"]

    text = raw.strip().lower()
    if not text:
        raise ValueError("--agents 不能为空；可传 auto 或逗号分隔的 Agent 名")
    if text == "auto":
        selected = detected or []
        if not selected:
            raise store.MemtraceError("未检测到 OMP、Claude Code 或 Codex；请安装 Agent，或显式传 --agents")
        return [agent for agent in AGENTS if agent in set(selected)]

    requested = {name.strip().lower() for name in text.split(",") if name.strip()}
    if not requested:
        raise ValueError("--agents 至少要包含一个 Agent 名")
    if "auto" in requested:
        raise ValueError("auto 不能与具体 Agent 名同时使用")
    unknown = sorted(requested - set(AGENTS))
    if unknown:
        raise ValueError("--agents 含未知名字：" + ", ".join(unknown) + "；有效名字：" + ", ".join(AGENTS))
    return [agent for agent in AGENTS if agent in requested]


def resolve_scope(
    target: Path,
    requested: str,
    *,
    home: Path | None = None,
) -> str:
    """解析 auto/project/system；auto 按目标 `.omp/` 是否存在。"""
    target = target.resolve()
    home = (home or Path.home()).resolve()
    if requested not in SCOPES:
        raise ValueError(f"不支持的 scope：{requested}")

    omp_dir = target / ".omp"
    if omp_dir.exists() and not omp_dir.is_dir():
        raise store.MemtraceError(f"目标 .omp 不是目录：{omp_dir}")

    if requested == "system":
        return "system"
    if requested == "project":
        if target == home:
            raise store.MemtraceError("用户主目录不能做项目级安装；请指定项目目录，或使用 --scope system")
        if not omp_dir.is_dir():
            raise store.MemtraceError("项目级安装要求目标已有 .omp/ 目录")
        return "project"

    if target != home and omp_dir.is_dir():
        return "project"
    return "system"


def build_targets(
    target: Path,
    *,
    scope: str,
    agents: list[str],
    home: Path | None = None,
) -> tuple[list[TargetSpec], list[str]]:
    """按 scope 与 Agent 生成安装目标；返回目标与跳过提示。"""
    target = target.resolve()
    home = (home or Path.home()).resolve()
    notices: list[str] = []

    if scope == "system":
        skipped = [agent for agent in agents if agent != "omp"]
        if skipped:
            notices.append("系统级安装只支持 OMP，已跳过：" + ", ".join(skipped))
        if "omp" not in agents:
            raise store.MemtraceError("系统级安装只支持 OMP；Claude/Codex 需要项目级 .omp/")
        return [
            TargetSpec(
                agent="omp",
                scope="system",
                base=home,
                skills_root=SYSTEM_SKILLS_ROOT,
            )
        ], notices

    if scope != "project":
        raise ValueError(f"不支持的 scope：{scope}")
    if target == home or not (target / ".omp").is_dir():
        raise store.MemtraceError("项目级安装要求目标不是用户主目录且已有 .omp/ 目录")

    specs: list[TargetSpec] = []
    for agent in agents:
        if agent == "omp":
            marker, marker_end = RULES_MARKERS["omp"]
            specs.append(
                TargetSpec(
                    agent="omp",
                    scope="project",
                    base=target,
                    skills_root=Path(".omp") / "skills",
                    rules_file=Path("AGENTS.md"),
                    rules_template="agents-rules.md",
                    rules_marker=marker,
                    rules_marker_end=marker_end,
                )
            )
        elif agent == "claude":
            marker, marker_end = RULES_MARKERS["claude"]
            specs.append(
                TargetSpec(
                    agent="claude",
                    scope="project",
                    base=target,
                    skills_root=Path(".claude") / "skills",
                    rules_file=Path("CLAUDE.md"),
                    rules_template="claude-rules.md",
                    rules_marker=marker,
                    rules_marker_end=marker_end,
                )
            )
        elif agent == "codex":
            marker, marker_end = RULES_MARKERS["codex"]
            specs.append(
                TargetSpec(
                    agent="codex",
                    scope="project",
                    base=target,
                    skills_root=Path(".codex") / "skills",
                    rules_file=Path("AGENTS.md"),
                    rules_template="codex-rules.md",
                    rules_marker=marker,
                    rules_marker_end=marker_end,
                )
            )
        else:
            raise ValueError(f"未知 Agent：{agent}")

    if not specs:
        raise store.MemtraceError("没有可安装的 Agent 目标")
    return specs, notices
