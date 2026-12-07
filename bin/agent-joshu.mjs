#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const packageRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const source = join(packageRoot, "src");
const pkg = JSON.parse(readFileSync(join(packageRoot, "package.json"), "utf8"));
const versionCheck = "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)";

function usage() {
  console.log(`agent-joshu ${pkg.version}

用法：
  agent-joshu init [--agent omp|claude|codex] [--dry-run]

init 只在当前目录执行。当前目录必须已有 .omp/、.claude/ 或 .codex/，
且除可选 .git/ 外没有其他内容。多个 Agent 目录按 OMP > Claude > Codex 选一套。`);
}

function findPython() {
  const configured = process.env.AGENT_JOSHU_PYTHON;
  const candidates = configured
    ? [{ command: configured, prefix: [] }]
    : [
        { command: "python3", prefix: [] },
        { command: "python", prefix: [] },
        { command: "py", prefix: ["-3"] },
      ];
  for (const candidate of candidates) {
    const result = spawnSync(candidate.command, [...candidate.prefix, "-c", versionCheck], {
      stdio: "ignore",
      windowsHide: true,
    });
    if (result.status === 0) return candidate;
  }
  return null;
}

function run(args) {
  const python = findPython();
  if (!python) {
    console.error("错误：需要 Python 3.10+；可设置 AGENT_JOSHU_PYTHON 指向解释器");
    process.exit(1);
  }
  const env = {
    ...process.env,
    PYTHONPATH: [source, process.env.PYTHONPATH].filter(Boolean).join(delimiter),
    PYTHONUTF8: "1",
    PYTHONIOENCODING: "utf-8",
  };
  const result = spawnSync(python.command, [...python.prefix, "-m", "memtrace", "scaffold", ...args], {
    stdio: "inherit",
    cwd: process.cwd(),
    env,
    windowsHide: false,
  });
  if (result.error) {
    console.error(`错误：无法启动 Python：${result.error.message}`);
    process.exit(1);
  }
  process.exit(result.status ?? 1);
}

const args = process.argv.slice(2);
if (args.length === 0 || args[0] === "--help" || args[0] === "-h") {
  usage();
  process.exit(0);
}
if (args[0] === "--version" || args[0] === "-V") {
  console.log(`agent-joshu ${pkg.version}`);
  process.exit(0);
}
if (args[0] !== "init") {
  console.error(`错误：未知命令 ${args[0]}；当前只支持 init`);
  usage();
  process.exit(1);
}
run(args.slice(1));
