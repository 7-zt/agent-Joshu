import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from memtrace import cli as cli_mod
from memtrace import scaffold, store


class ScaffoldTests(unittest.TestCase):
    def make_target(self, tmp: str, *, name: str = "project", dirs: tuple[str, ...] = (".omp",)) -> Path:
        target = Path(tmp) / name
        target.mkdir()
        for dirname in dirs:
            (target / dirname).mkdir()
        return target

    def run_scaffold(self, target: Path, **kwargs: object) -> tuple[int, str]:
        lines: list[str] = []
        code = scaffold.scaffold_project(target, print_line=lines.append, **kwargs)
        return code, "\n".join(lines)

    def test_rejects_missing_agent_directory(self) -> None:
        """没有 Agent 工作目录时拒绝，且不写文件。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, dirs=())
            with self.assertRaises(store.MemtraceError) as raised:
                self.run_scaffold(target)
            self.assertIn("没有目标目录", str(raised.exception))
            self.assertEqual(list(target.iterdir()), [])

    def test_rejects_other_top_level_content(self) -> None:
        """除 Agent 目录与 .git 外存在其他内容时拒绝。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp)
            (target / "README.md").write_text("已有内容", encoding="utf-8")
            with self.assertRaises(store.MemtraceError) as raised:
                self.run_scaffold(target)
            message = str(raised.exception)
            self.assertIn("不是空仓库", message)
            self.assertIn("README.md", message)
            self.assertFalse((target / "AGENTS.md").exists())

    def test_allows_git_directory_and_file(self) -> None:
        """允许可选 .git 目录或文件，且不修改它。"""
        for kind in ("dir", "file"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                target = self.make_target(tmp)
                git_path = target / ".git"
                if kind == "dir":
                    git_path.mkdir()
                    (git_path / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
                    before = (git_path / "HEAD").read_bytes()
                else:
                    git_path.write_text("gitdir: ../.git/worktrees/demo\n", encoding="utf-8")
                    before = git_path.read_bytes()

                code, _ = self.run_scaffold(target)

                self.assertEqual(code, 0)
                self.assertTrue((target / "AGENTS.md").is_file())
                self.assertEqual(git_path.read_bytes() if kind == "file" else (git_path / "HEAD").read_bytes(), before)

    def test_priority_prefers_omp_and_keeps_other_agent_dir(self) -> None:
        """多个 Agent 目录时选择 OMP，其他目录保持不改。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, dirs=(".claude", ".omp"))
            code, output = self.run_scaffold(target)

            self.assertEqual(code, 0)
            self.assertIn("Agent：omp", output)
            self.assertIn(".claude/", output)
            self.assertTrue((target / ".omp" / "skills" / "memtrace" / "SKILL.md").is_file())
            self.assertFalse((target / ".claude" / "skills").exists())
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertFalse((target / "CLAUDE.md").exists())

    def test_claude_target(self) -> None:
        """Claude 目标写 CLAUDE.md 与 .claude/skills，不写 OMP 扩展。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, dirs=(".claude",))
            code, _ = self.run_scaffold(target)

            self.assertEqual(code, 0)
            self.assertTrue((target / "CLAUDE.md").is_file())
            self.assertFalse((target / "AGENTS.md").exists())
            self.assertTrue((target / ".claude" / "skills" / "memtrace" / "SKILL.md").is_file())
            self.assertFalse((target / ".omp").exists())

    def test_explicit_agent_override(self) -> None:
        """多个 Agent 目录并存时，显式 --agent 可以覆盖默认优先级。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, dirs=(".omp", ".claude"))
            code, output = self.run_scaffold(target, agent="claude")

            self.assertEqual(code, 0)
            self.assertIn("Agent：claude", output)
            self.assertTrue((target / "CLAUDE.md").is_file())
            self.assertFalse((target / "AGENTS.md").exists())
            self.assertFalse((target / ".omp" / "skills").exists())
            self.assertFalse((target / ".omp" / "extensions").exists())
            self.assertTrue((target / ".claude" / "skills" / "memtrace" / "SKILL.md").is_file())

    def test_codex_target(self) -> None:
        """Codex 目标写 AGENTS.md 与 .codex/skills，不写 OMP 扩展。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, dirs=(".codex",))
            code, _ = self.run_scaffold(target)

            self.assertEqual(code, 0)
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertFalse((target / "CLAUDE.md").exists())
            self.assertTrue((target / ".codex" / "skills" / "memtrace" / "SKILL.md").is_file())
            self.assertFalse((target / ".omp").exists())

    def test_writes_expected_layout(self) -> None:
        """OMP 目标写入完整框架，不写安装脚本、docs、CI 或 agent-joshu 隔离目录。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp)
            code, _ = self.run_scaffold(target)

            self.assertEqual(code, 0)
            self.assertEqual((target / "README.md").read_bytes(), b"")
            self.assertTrue((target / "LICENSE").is_file())
            self.assertTrue((target / "THIRD_PARTY_NOTICES.md").is_file())
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / ".agents" / "adr" / "README.md").is_file())
            self.assertTrue((target / ".agents" / "adr" / "glossary.md").is_file())
            for lifecycle in ("proposal", "decision", "rejected", "archived"):
                self.assertTrue((target / ".agents" / "adr" / lifecycle / ".gitkeep").is_file())
            self.assertTrue((target / ".agents" / "rule" / "project-structure.md").is_file())
            self.assertFalse((target / ".agents" / "maintainers").exists())
            self.assertTrue((target / "src" / "memtrace" / "cli.py").is_file())
            self.assertTrue((target / "Makefile").is_file())
            self.assertTrue((target / "pyproject.toml").is_file())
            self.assertTrue((target / "uv.lock").is_file())
            self.assertTrue((target / "tests" / "test_smoke.py").is_file())
            self.assertTrue((target / ".pre-commit-config.yaml").is_file())
            self.assertTrue((target / ".gitlint").is_file())
            self.assertTrue((target / ".prettierrc.yaml").is_file())
            self.assertTrue((target / ".gitattributes").is_file())
            self.assertTrue((target / ".memtrace").is_dir())
            self.assertTrue((target / ".agents" / "memtrace_config.toml").is_file())
            self.assertTrue((target / ".omp" / "extensions" / "memtrace" / "index.ts").is_file())
            self.assertFalse((target / "install.sh").exists())
            self.assertFalse((target / "install.ps1").exists())
            self.assertFalse((target / "docs").exists())
            self.assertFalse((target / ".github").exists())
            self.assertFalse((target / "agent-joshu").exists())
            self.assertFalse((target / ".git").exists())
            self.assertIn(".memtrace/", (target / ".gitignore").read_text(encoding="utf-8"))

            agents_md = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertNotIn("本仓库是个人 AI 工作流主包", agents_md)
            self.assertIn(".agents/maintainers/", agents_md)
            self.assertIn(".agents/rule/", agents_md)
            structure = (target / ".agents" / "rule" / "project-structure.md").read_text(encoding="utf-8")
            self.assertIn("src/memtrace/", structure)
            self.assertNotIn("bootstrap-manifest", structure)

    def test_renders_project_name_into_metadata(self) -> None:
        """pyproject 与 uv.lock 使用目录名，不残留主包名。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp, name="demo-app")
            code, _ = self.run_scaffold(target)
            self.assertEqual(code, 0)

            pyproject = (target / "pyproject.toml").read_text(encoding="utf-8")
            lock = (target / "uv.lock").read_text(encoding="utf-8")
            self.assertIn('name = "demo-app"', pyproject)
            self.assertIn('version = "0.1.0"', pyproject)
            self.assertIn('name = "demo-app"', lock)
            self.assertIn('version = "0.1.0"', lock)
            self.assertNotIn('name = "agent-joshu"', pyproject)
            self.assertNotIn('name = "agent-joshu"', lock)

    def test_dry_run_writes_nothing(self) -> None:
        """预览模式只输出计划，不写任何文件。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp)
            before = sorted(path.relative_to(target).as_posix() for path in target.rglob("*"))

            code, output = self.run_scaffold(target, dry_run=True)

            self.assertEqual(code, 0)
            self.assertIn("将写入 AGENTS.md", output)
            self.assertEqual(sorted(path.relative_to(target).as_posix() for path in target.rglob("*")), before)
            self.assertFalse((target / "AGENTS.md").exists())
            self.assertFalse((target / ".memtrace").exists())

    def test_cli_scaffold_dry_run(self) -> None:
        """CLI scaffold 子命令可用，且预览不写文件。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp)
            with patch.object(cli_mod.Path, "cwd", return_value=target):
                code = cli_mod.main(["scaffold", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertFalse((target / "AGENTS.md").exists())

    def test_target_cli_smoke(self) -> None:
        """目标项目的 memtrace CLI 能读版本与空任务列表。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = self.make_target(tmp)
            self.run_scaffold(target)
            env = os.environ.copy()
            env["PYTHONPATH"] = str(target / "src")
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            version = subprocess.run(
                [sys.executable, "-m", "memtrace", "--version"],
                cwd=target,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(version.returncode, 0, version.stderr)
            self.assertEqual(version.stdout.strip(), "memtrace 0.1.0")

            listing = subprocess.run(
                [sys.executable, "-m", "memtrace", "read", "--list"],
                cwd=target,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(listing.returncode, 0, listing.stderr)
            self.assertIn("（无任务）", listing.stdout)


if __name__ == "__main__":
    unittest.main()
