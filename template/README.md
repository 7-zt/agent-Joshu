# 旧 bootstrap 模板说明

本目录保留旧 `memtrace bootstrap` 的模板，不参与新的 `agent-joshu init`。新项目请用仓库根 [README](../README.md) 的 init 入口；第一版没有 `upgrade`。

## 旧 bootstrap 写什么

`memtrace bootstrap` 是旧路径，按目标路径决定安装范围：

- 目标不是用户主目录且已有 `.omp/`：项目级完整安装，写入 `agent-joshu/`、`.omp/skills/`、`.omp/extensions/memtrace/`、`.agents/memtrace_config.toml`、`.memtrace/` 与规则区块。
- 目标等于用户主目录，或目标没有 `.omp/`：系统级只安装 OMP Skills 到 `~/.omp/agent/skills/`，不写 manifest、规则、扩展、`.agents/` 或 `.memtrace/`。
- Claude Code 与 Codex 只支持项目级：分别写 `.claude/skills/` 与 `CLAUDE.md`、`.codex/skills/` 与 `AGENTS.md`。

作用域用 `--scope auto|project|system` 控制；Agent 用 `--agents auto|omp,claude,codex` 或 `--all` 控制。`--skills` 选子集，`--dry-run` 预览，`--skip-init` 跳过收尾初始化。

## 运行旧 bootstrap

```bash
# 源码根执行；target 是已有项目路径
PYTHONPATH=src python -m memtrace bootstrap /path/to/project

# 显式项目级与多 Agent
PYTHONPATH=src python -m memtrace bootstrap /path/to/project --agents omp,claude,codex --scope project
```

```powershell
$env:PYTHONPATH="src"; python -m memtrace bootstrap C:\path\to\project
```

仓库根的 `install.sh` / `install.ps1` 现在调用 `memtrace scaffold`（新 init），不是旧 bootstrap 安装器。要跑旧路径，直接调用上面的 Python 命令。

## 旧更新流程

重跑同一条 bootstrap 命令即可比对更新：

- 项目级 kit 内容比对更新：Skills、`agent-joshu/memtrace/`、OMP 扩展、模板静态文件；`agent-joshu/VERSION` 与 `bootstrap-manifest.json` 同步。
- 项目自有内容（`agent-joshu/adr/` 中的提案与决定、规则文件已有标记区块、`agent-joshu/reports/`）不覆盖，只在漂移报告中列出。
- 你改过的 kit 文件不覆盖：新版写同名 `.new`，由你决定采用与否。
- 主包已删除的内容不清理：漂移报告列出残留，手动删除。
- 系统级安装没有 manifest：逐文件比对摘要，内容不同写 `.new`。

## 新入口

新项目由 `agent-joshu init` 注入，主包布局直接落根，不生成 `agent-joshu/`。安装来源是 npm 包或根目录离线脚本，不 clone 主包。完整产物与前置条件见仓库根 README。
