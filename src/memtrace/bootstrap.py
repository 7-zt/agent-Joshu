"""把 agent-Joshu 主包复制为项目自含工具包或系统 Skills。"""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from memtrace import bootstrap_files as files
from memtrace import config as config_mod
from memtrace import store
from memtrace import targets as targets_mod
from memtrace.timeutil import rfc3339_now


@dataclass
class ComponentStats:
    """单个组件在本次 bootstrap 中的同步统计。"""

    directories: int
    files: int = 0
    added: int = 0
    updated: int = 0
    conflicts: int = 0
    unchanged: int = 0


@dataclass
class BootstrapReport:
    """bootstrap 运行报告：范围、目标、各组件统计与按动作分组的路径列表。"""

    stats: dict[str, ComponentStats]
    scope: str
    target_labels: list[str]
    component_order: list[str]
    installed: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    residual: list[str] = field(default_factory=list)
    untouched: list[str] = field(default_factory=list)
    written: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    manifest_changed: bool = False


def kit_root() -> Path:
    """按包自身位置定位主包根（src/memtrace/ → 仓库根），不依赖 cwd。"""
    return Path(__file__).resolve().parents[2]


def available_skills(root: Path) -> list[str]:
    """列出主包 .omp/skills/ 下可安装的 Skill 名。"""
    skills_root = root / ".omp" / "skills"
    try:
        return sorted(path.name for path in skills_root.iterdir() if path.is_dir() and (path / "SKILL.md").is_file())
    except OSError as exc:
        raise store.MemtraceError("主包 .omp/skills/ 目录不可读") from exc


def parse_skills(raw: str | None, valid: list[str]) -> list[str]:
    """解析 --skills 参数：逗号分隔的有效名子集，缺省全部。"""
    if raw is None:
        return list(valid)
    requested = sorted({name.strip() for name in raw.split(",") if name.strip()})
    if not requested:
        raise ValueError("--skills 至少要包含一个 Skill 名")
    unknown = sorted(set(requested) - set(valid))
    if unknown:
        raise ValueError("--skills 含未知名字：" + ", ".join(unknown) + "；有效名字：" + ", ".join(valid))
    return requested


def bootstrap_project(
    target_arg: str | Path | None,
    *,
    skills_arg: str | None,
    dry_run: bool,
    skip_init: bool,
    init_project: Callable[[Path], int],
    print_line: Callable[[str], None],
    agents_arg: str | None = None,
    all_agents: bool = False,
    scope_arg: str = "auto",
    home: Path | None = None,
) -> int:
    """校验目标并执行项目级完整安装或系统级 Skills 安装。"""
    root = kit_root()
    target_input = Path(target_arg).expanduser() if target_arg is not None else Path.cwd()
    target = target_input.resolve()
    home_path = (home or Path.home()).expanduser().resolve()
    _validate_target(root, target, target_input)

    detected = targets_mod.detect_agents(target, home=home_path)
    selected_agents = targets_mod.parse_agents(agents_arg, all_agents=all_agents, detected=detected)
    scope = targets_mod.resolve_scope(target, scope_arg, home=home_path)
    target_specs, notices = targets_mod.build_targets(
        target,
        scope=scope,
        agents=selected_agents,
        home=home_path,
    )
    if scope == "project":
        _validate_project_target(target)

    valid_skills = available_skills(root)
    selected_skills = parse_skills(skills_arg, valid_skills)
    version = files.read_version(root)
    manifest_path = target / "agent-joshu" / files.MANIFEST_NAME if scope == "project" else None
    previous_manifest = files.load_manifest(manifest_path) if manifest_path else {}
    previous_files = files.manifest_files(previous_manifest)
    try:
        sources = files.collect_sources(root, selected_skills, target_specs)
    except (OSError, UnicodeError) as exc:
        raise store.MemtraceError("读取主包 kit 内容失败，请检查源目录权限与编码") from exc

    component_order = _component_order(sources)
    report = BootstrapReport(
        stats={
            component: ComponentStats(directories=_component_directories(component, selected_skills))
            for component in component_order
        },
        scope=scope,
        target_labels=[_target_label(spec) for spec in target_specs],
        component_order=component_order,
        notices=list(notices),
    )
    for source in sources:
        report.stats[source.component].files += 1

    desired_files: dict[str, str] = {}
    active_path = "."
    try:
        for source in sources:
            active_path = source.relative
            old_digest = previous_files.get(source.relative) if manifest_path else None
            action, wrote = files.sync_file(source.base, source, old_digest, dry_run=dry_run)
            stats = report.stats[source.component]
            if action == "added":
                stats.added += 1
                report.installed.append(source.relative)
                if manifest_path:
                    desired_files[source.relative] = source.digest
                if wrote:
                    report.written.append(source.relative)
            elif action == "updated":
                stats.updated += 1
                report.updated.append(source.relative)
                if manifest_path:
                    desired_files[source.relative] = source.digest
                if wrote:
                    report.written.append(source.relative)
            elif action == "conflict":
                stats.conflicts += 1
                conflict_path = source.relative + ".new"
                report.conflicts.append(conflict_path)
                if manifest_path and old_digest is not None:
                    desired_files[source.relative] = old_digest
                if wrote:
                    report.written.append(conflict_path)
            else:
                stats.unchanged += 1
                if manifest_path:
                    desired_files[source.relative] = source.digest

        if manifest_path:
            current_paths = {source.relative for source in sources}
            report.residual = sorted(
                relative
                for relative in previous_files
                if relative not in current_paths and (target / relative).exists()
            )
            report.untouched.extend(files.collect_project_owned(target))

        if scope == "project":
            _merge_project_content(
                root,
                target,
                version,
                target_specs,
                report,
                dry_run=dry_run,
                skip_init=skip_init,
                init_project=init_project,
                print_line=print_line,
            )
            manifest_state = {
                "schema_version": files.MANIFEST_SCHEMA_VERSION,
                "version": version,
                "targets": sorted(spec.key for spec in target_specs),
                "skills": selected_skills,
                "files": dict(sorted(desired_files.items())),
            }
            previous_state = files.manifest_state(previous_manifest)
            kit_writes = bool(report.installed or report.updated)
            conflict_writes = (
                bool(report.conflicts) if dry_run else any(path.endswith(".new") for path in report.written)
            )
            report.manifest_changed = previous_state != manifest_state or kit_writes or conflict_writes

            if report.manifest_changed and not dry_run:
                active_path = f"agent-joshu/{files.MANIFEST_NAME}"
                manifest: dict[str, object] = dict(manifest_state)
                manifest["generated_at"] = rfc3339_now()
                files.write_manifest(target / "agent-joshu" / files.MANIFEST_NAME, manifest)
                report.written.append(active_path)
        else:
            report.notices.append("系统级安装只写 Skills，不创建 .memtrace/、规则或扩展。")
    except store.MemtraceError:
        raise
    except (OSError, UnicodeError) as exc:
        written = "、".join(report.written) if report.written else "无"
        raise store.MemtraceError(f"写入失败：{active_path}（{type(exc).__name__}）；本次已写入：{written}") from exc

    _print_report(
        report,
        selected_skills=selected_skills,
        dry_run=dry_run,
        skip_init=skip_init,
        print_line=print_line,
    )
    return 0


def _component_order(sources: list[files.SourceFile]) -> list[str]:
    order: list[str] = []
    for source in sources:
        if source.component not in order:
            order.append(source.component)
    return order or ["系统 Skills"]


def _component_directories(component: str, selected_skills: list[str]) -> int:
    if component in {"模板", "memtrace", "OMP 扩展"}:
        return 1
    return len(selected_skills)


def _target_label(spec: targets_mod.TargetSpec) -> str:
    scope = "项目级" if spec.scope == "project" else "系统级"
    return f"{spec.agent} {scope}"


def _merge_project_content(
    root: Path,
    target: Path,
    version: str,
    target_specs: list[targets_mod.TargetSpec],
    report: BootstrapReport,
    *,
    dry_run: bool,
    skip_init: bool,
    init_project: Callable[[Path], int],
    print_line: Callable[[str], None],
) -> None:
    config = config_mod.load_config(target)
    raw_git_policy = str(config.get("git_policy", config_mod.DEFAULT_GIT_POLICY))
    if raw_git_policy in {"ignore", "track", "none"}:
        git_policy = raw_git_policy
    else:
        git_policy = config_mod.DEFAULT_GIT_POLICY
        report.notices.append(f"警告：git_policy={raw_git_policy} 无效，按默认 ignore 处理")

    gitignore_action = files.merge_gitignore(
        root,
        target,
        git_policy=git_policy,
        dry_run=dry_run,
    )
    if gitignore_action == "changed" and not dry_run:
        report.written.append(".gitignore")
    elif gitignore_action == "changed":
        report.notices.append("git_policy=ignore：将追加 .gitignore")
    elif gitignore_action == "unchanged":
        report.untouched.append(".gitignore")
    elif gitignore_action == "conflict-track":
        report.untouched.append(
            ".gitignore（git_policy=track 与现有 .memtrace/ 忽略规则冲突，请手动移除该追加块；未自动修改）"
        )
    elif gitignore_action == "skipped-track":
        verb = "将跳过" if dry_run else "已跳过"
        report.notices.append(f"git_policy=track：{verb}追加 .gitignore")
    elif gitignore_action == "skipped-none":
        verb = "将跳过" if dry_run else "已跳过"
        report.notices.append(f"git_policy=none：{verb}追加 .gitignore")

    for spec in target_specs:
        if not spec.rules_file or not spec.rules_template or not spec.rules_marker or not spec.rules_marker_end:
            continue
        rules_action = files.merge_rules(
            root,
            spec.base,
            version,
            template_name=spec.rules_template,
            destination_name=spec.rules_file.as_posix(),
            marker_prefix=spec.rules_marker,
            marker_end=spec.rules_marker_end,
            dry_run=dry_run,
        )
        rules_display = spec.rules_file.as_posix()
        if rules_action == "changed" and not dry_run:
            report.written.append(rules_display)
        elif rules_action == "unchanged":
            report.untouched.append(f"{rules_display}（已有 {spec.agent} 标记区块）")

    if skip_init:
        return
    if dry_run:
        print_line("预览：将执行 memtrace init。")
        return
    try:
        init_result = init_project(target)
    except Exception as exc:
        raise store.MemtraceError("memtrace init 失败；kit 内容已就位，可修复后重跑 bootstrap。") from exc
    if init_result != 0:
        raise store.MemtraceError(
            f"memtrace init 失败（退出码 {init_result}）；kit 内容已就位，可修复后重跑 bootstrap。"
        )


def _validate_target(root: Path, target: Path, target_input: Path) -> None:
    if target == root or root in target.parents:
        raise store.MemtraceError("目标项目不能是主包自身或其子目录")
    if not target.exists() or not target.is_dir():
        raise store.MemtraceError(f"目标路径不存在或不是目录：{_display_input_path(target_input)}")


def _validate_project_target(target: Path) -> None:
    agent_dir = target / "agent-joshu"
    if agent_dir.exists() and not (agent_dir / "VERSION").is_file():
        raise store.MemtraceError("目标已有 agent-joshu/ 但缺少 VERSION，疑似项目自建目录；请先确认并删除或移走该目录")


def _display_input_path(path: Path) -> str:
    try:
        relative = os.path.relpath(path.resolve(), Path.cwd().resolve())
    except (OSError, ValueError):
        return path.name or "."
    return Path(relative).as_posix()


def _print_report(
    report: BootstrapReport,
    *,
    selected_skills: list[str],
    dry_run: bool,
    skip_init: bool,
    print_line: Callable[[str], None],
) -> None:
    mode = "预览完成" if dry_run else "完成"
    scope_label = "项目级" if report.scope == "project" else "系统级（仅 Skills）"
    print_line(f"bootstrap {mode}：{scope_label}")
    print_line("目标：" + "、".join(report.target_labels))
    for component in report.component_order:
        stats = report.stats[component]
        print_line(
            f"{component}：{stats.directories} 个目录，{stats.files} 个文件"
            f"（新增 {stats.added}，更新 {stats.updated}，冲突 {stats.conflicts}，无变化 {stats.unchanged}）"
        )
    print_line("Skills：" + ", ".join(selected_skills))
    for notice in report.notices:
        print_line(notice)
    _print_section("已更新（kit 覆盖）", report.updated, print_line)
    conflict_title = "冲突预览（将写 .new）" if dry_run else "冲突保留项目版（.new 已写）"
    _print_section(conflict_title, report.conflicts, print_line)
    _print_section("主包已删除（项目残留）", report.residual, print_line)
    _print_section("项目自有内容（未触碰）", sorted(set(report.untouched)), print_line)
    if report.scope == "project":
        if report.manifest_changed:
            verb = "将更新" if dry_run else "已更新"
            print_line(f"{verb} agent-joshu/{files.MANIFEST_NAME}")
        else:
            print_line(f"agent-joshu/{files.MANIFEST_NAME} 无变化")
        if skip_init:
            print_line("已跳过 memtrace init（--skip-init）。")
    else:
        print_line("系统级安装不写 manifest、不写规则、不创建 .memtrace/。")
    print_line("后续：重启 OMP，检查目标 Skill 目录是否被发现。")


def _print_section(
    title: str,
    paths: list[str],
    print_line: Callable[[str], None],
) -> None:
    print_line(f"{title}：")
    if not paths:
        print_line("  （无）")
        return
    for path in sorted(set(paths)):
        print_line(f"  {path}")
