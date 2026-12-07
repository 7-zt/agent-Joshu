#!/usr/bin/env node
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const root = process.cwd();
const pkg = JSON.parse(readFileSync(join(root, "package.json"), "utf8"));
const pythonInit = readFileSync(join(root, "src/memtrace/__init__.py"), "utf8");
const pyproject = readFileSync(join(root, "pyproject.toml"), "utf8");
const versionFile = readFileSync(join(root, "template/agent-joshu/VERSION"), "utf8").trim();
const versions = {
  "package.json": pkg.version,
  "pyproject.toml": /^version = "([^"]+)"/m.exec(pyproject)?.[1],
  "src/memtrace/__init__.py": /__version__ = "([^"]+)"/.exec(pythonInit)?.[1],
  "template/agent-joshu/VERSION": versionFile,
};

for (const [name, value] of Object.entries(versions)) {
  if (value !== pkg.version) {
    console.error(`版本不一致：${name}=${value}，package.json=${pkg.version}`);
    process.exit(1);
  }
}

const output = execSync("npm pack --dry-run --json", { cwd: root, encoding: "utf8" });
const files = new Set(JSON.parse(output)[0].files.map((file) => file.path));

const required = [
  "bin/agent-joshu.mjs",
  "src/memtrace/__init__.py",
  "src/memtrace/scaffold.py",
  "AGENTS.md",
  ".agents/rule/README.md",
  ".agents/adr/README.md",
  ".agents/adr/glossary.md",
  ".omp/skills/memtrace/SKILL.md",
  ".omp/extensions/memtrace/index.ts",
  "template/scaffold/gitignore",
  "template/scaffold/tests/test_smoke.py",
  "Makefile",
  "pyproject.toml",
  "uv.lock",
  ".pre-commit-config.yaml",
  ".gitlint",
  ".prettierrc.yaml",
  ".gitattributes",
  "install.sh",
  "install.ps1",
  "LICENSE",
  "THIRD_PARTY_NOTICES.md",
  "README.md",
];
const missing = required.filter((path) => !files.has(path));
const leaked = [...files].filter(
  (path) =>
    path === "tests" ||
    path.startsWith("tests/") ||
    path === "reports" ||
    path.startsWith("reports/") ||
    path === ".memtrace" ||
    path.startsWith(".memtrace/") ||
    path.startsWith(".agents/maintainers/") ||
    path.startsWith("docs/") ||
    path.startsWith("grill-") ||
    path.includes("__pycache__") ||
    path.endsWith(".pyc"),
);
if (missing.length > 0 || leaked.length > 0) {
  if (missing.length > 0) console.error(`缺少文件：\n${missing.join("\n")}`);
  if (leaked.length > 0) console.error(`不应打包：\n${leaked.join("\n")}`);
  process.exit(1);
}
console.log(`包检查通过：${files.size} 个文件，版本 ${pkg.version}`);
