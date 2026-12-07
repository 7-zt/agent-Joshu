import tempfile
import unittest
from pathlib import Path

from memtrace import store, targets


class DetectAgentsTests(unittest.TestCase):
    def test_detects_target_omp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "project"
            target.mkdir()
            (target / ".omp").mkdir()
            home = base / "home"
            home.mkdir()

            self.assertEqual(
                targets.detect_agents(target, home=home, which=lambda _name: None),
                ["omp"],
            )

    def test_detects_home_dirs_and_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "project"
            target.mkdir()
            home = base / "home"
            home.mkdir()
            (home / ".claude").mkdir()

            self.assertEqual(
                targets.detect_agents(target, home=home, which=lambda _name: None),
                ["claude"],
            )
            self.assertEqual(
                targets.detect_agents(
                    target,
                    home=home,
                    which=lambda name: "/bin/omp" if name == "omp" else None,
                ),
                ["omp", "claude"],
            )


class ParseAgentsTests(unittest.TestCase):
    def test_default_is_omp(self) -> None:
        self.assertEqual(targets.parse_agents(None), ["omp"])

    def test_all_and_auto(self) -> None:
        self.assertEqual(targets.parse_agents(None, all_agents=True), list(targets.AGENTS))
        self.assertEqual(
            targets.parse_agents("auto", detected=["codex", "omp"]),
            ["omp", "codex"],
        )

    def test_zero_detection_and_invalid_names(self) -> None:
        with self.assertRaises(store.MemtraceError):
            targets.parse_agents("auto", detected=[])
        with self.assertRaises(ValueError):
            targets.parse_agents("unknown")
        with self.assertRaises(ValueError):
            targets.parse_agents("omp", all_agents=True)


class ResolveScopeTests(unittest.TestCase):
    def test_auto_uses_omp_presence_except_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            project = base / "project"
            project.mkdir()
            (project / ".omp").mkdir()
            home = base / "home"
            home.mkdir()

            self.assertEqual(targets.resolve_scope(project, "auto", home=home), "project")
            self.assertEqual(targets.resolve_scope(home, "auto", home=home), "system")

            other = base / "other"
            other.mkdir()
            self.assertEqual(targets.resolve_scope(other, "auto", home=home), "system")

    def test_explicit_project_requires_dot_omp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "project"
            target.mkdir()
            home = base / "home"
            home.mkdir()

            with self.assertRaises(store.MemtraceError):
                targets.resolve_scope(target, "project", home=home)
            with self.assertRaises(store.MemtraceError):
                targets.resolve_scope(home, "project", home=home)

    def test_explicit_system(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.assertEqual(targets.resolve_scope(target, "system", home=target), "system")


class BuildTargetsTests(unittest.TestCase):
    def test_project_targets_are_agent_specific(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            target.mkdir()
            (target / ".omp").mkdir()
            specs, notices = targets.build_targets(
                target,
                scope="project",
                agents=["omp", "claude", "codex"],
                home=Path(tmp),
            )

            self.assertEqual(notices, [])
            by_agent = {spec.agent: spec for spec in specs}
            self.assertEqual(by_agent["omp"].skills_root, Path(".omp") / "skills")
            self.assertEqual(by_agent["omp"].rules_file, Path("AGENTS.md"))
            self.assertTrue(by_agent["omp"].install_extension)
            self.assertEqual(by_agent["claude"].skills_root, Path(".claude") / "skills")
            self.assertEqual(by_agent["claude"].rules_file, Path("CLAUDE.md"))
            self.assertFalse(by_agent["claude"].install_extension)
            self.assertEqual(by_agent["codex"].skills_root, Path(".codex") / "skills")
            self.assertFalse(by_agent["codex"].install_extension)

    def test_system_target_skips_other_agents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "project"
            target.mkdir()
            home = base / "home"
            home.mkdir()
            specs, notices = targets.build_targets(
                target,
                scope="system",
                agents=["omp", "claude", "codex"],
                home=home,
            )

            self.assertEqual(len(specs), 1)
            self.assertEqual(specs[0].agent, "omp")
            self.assertEqual(specs[0].base, home.resolve())
            self.assertEqual(specs[0].skills_root, Path(".omp") / "agent" / "skills")
            self.assertTrue(any("已跳过" in notice for notice in notices))

    def test_system_requires_omp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "project"
            target.mkdir()
            home = base / "home"
            home.mkdir()
            with self.assertRaises(store.MemtraceError):
                targets.build_targets(target, scope="system", agents=["claude"], home=home)


if __name__ == "__main__":
    unittest.main()
