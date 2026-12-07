# 架构与分发

## 主包与项目侧

主包是复杂源仓，维护成本留在本仓库。项目侧是自含轻量包，由 `agent-joshu init` 在当前空仓库注入，之后随项目 git 独立演进。

- 主包负责：Skill 能力层、通用规则、模板、memtrace 源码、npm 与离线分发、ADR 与发布流程。
- 项目侧负责：项目自己的代码、ADR、报告、任务过程与 Agent 会话。
- 项目不 clone 主包；安装来源是 npm 包或离线脚本复制的文件，目标项目不出现嵌套 `.git`。

## 新项目路径（第一版）

`agent-joshu init` 只做 `init`，不做 `upgrade`。

- 目标必须是当前目录，不创建父目录或新项目目录。
- 当前目录必须已有 `.omp/`、`.claude/` 或 `.codex/`；多个目录按 OMP > Claude > Codex 选一套，其余目录不删除、不修改。
- 当前目录除 Agent 目录与可选 `.git/` 外不能有其他内容；否则报错且不写文件。
- 主包布局直接落到目标根，不再生成 `agent-joshu/` 隔离目录。
- 目标 `README.md` 初始为空；`LICENSE` 为 MIT；规则与 `AGENTS.md` 使用主包通用版本原文。
- 目标包含 `.agents/adr/`、`.agents/rule/`、`.agents/memtrace_config.toml`、`src/memtrace/`、`Makefile`、`pyproject.toml`、`uv.lock`、`tests/test_smoke.py`、`.memtrace/` 与对应 Agent 的 skills。OMP 目标额外带 `.omp/extensions/memtrace/`。
- 不生成 `docs/`、CI、项目自有 Python 包目录，也不在目标内写 `install.sh` / `install.ps1`。

## 旧 bootstrap

`memtrace bootstrap` 保留给已有项目与旧路径，不在新文档中推广；相关测试保留为回归。新代码不要继续扩展 bootstrap 的 scope/system 分支，`upgrade` 统一设计时再处理旧路径。

## 组件落位

- 通用规则：`AGENTS.md` 与 `.agents/rule/`；主包专属规则：`.agents/maintainers/`。
- Skill：`.omp/skills/`；OMP 扩展：`.omp/extensions/memtrace/`。
- memtrace：`src/memtrace/`；旧 bootstrap 仍在 `src/memtrace/bootstrap.py` 与 `bootstrap_files.py`。
- 新脚手架：`src/memtrace/scaffold.py`；模板：`template/scaffold/`。
- 旧模板：`template/agent-joshu/`，仅供旧 bootstrap 与回归。
- npm 入口：`package.json`、`bin/agent-joshu.mjs`、`scripts/check-pack.mjs`。
- 离线入口：仓库根 `install.sh`、`install.ps1`。

## 分发与版本

- npm 包名：`@7zt/agent-joshu`；公开版本从 `0.1.0` 开始。
- 版本来源统一为四个位置：`template/agent-joshu/VERSION`、`package.json`、`pyproject.toml`、`src/memtrace/__init__.py`。测试与发布前检查必须一致。
- npm 包只带运行所需文件；`tests/`、`.memtrace/`、`reports/`、维护记录与主包专属规则不进入包。
- 目标项目的 `pyproject.toml` 与 `uv.lock` 在复制时渲染项目名与版本，不直接使用主包文件。
- 目标项目的 `.memtrace/` 由 `.gitignore` 忽略；规则、Skills、ADR 与 memtrace 源码随项目 git 提交。

## 记录策略

- 决策进 ADR：主包 `.agents/adr/`，项目侧 `.agents/adr/`。
- 任务过程只留本地 `.memtrace/`，不进 git。
- 项目经验可泛化到多个项目时，回流主包 ADR 或对应文档，不在单个项目私藏。
