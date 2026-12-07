# agent-joshu 项目上下文：安装与更新

把 agent-Joshu 工作流装进项目或设备。`memtrace bootstrap` 是唯一安装入口；运行时只需要 Python 3.10+，零第三方依赖，不联网。

## 安装规则

bootstrap 按目标路径决定安装范围，不按 Agent 是否在 PATH 中安装：

- 目标不是用户主目录且已有 `.omp/`：项目级完整安装。写入 `agent-joshu/`、`.omp/skills/`、`.omp/extensions/memtrace/`、`.agents/memtrace_config.toml`、`.memtrace/` 和规则文件。
- 目标等于用户主目录，或目标没有 `.omp/`：系统级只安装 OMP Skills 到 `~/.omp/agent/skills/`。不创建 manifest、规则、扩展、`.agents/` 或 `.memtrace/`。
- 项目没有 `.omp/` 时，bootstrap 不会替你创建 `.omp/`，也不会在该项目创建 `.memtrace/`。需要项目级安装时，先让项目成为 OMP 项目（已有 `.omp/`），再重跑。
- Claude Code 与 Codex 只支持项目级：分别写 `.claude/skills/` 与 `CLAUDE.md`、`.codex/skills/` 与 `AGENTS.md`。系统级安装跳过两者，只装 OMP Skills。
- 用户主目录即使存在 `.omp/`，也按系统级处理，避免把完整工具包铺进主目录。

作用域可用 `--scope auto|project|system` 显式控制，默认 `auto`。`--scope project` 要求目标已有 `.omp/`；`--scope system` 强制系统级 Skills。

Agent 选择用 `--agents auto|omp,claude,codex` 或 `--all`，默认 `omp`。`auto` 检测目标目录、主目录与 PATH 中的 OMP、Claude Code、Codex 痕迹；零检测直接报错，不做猜测安装。

## 离线安装

源码目录或解压后的 ZIP 根目录带有 `install.sh` 与 `install.ps1`，只做两件事：定位 Python 3.10+，设置 `PYTHONPATH=src`，然后调用 `memtrace bootstrap --agents auto --scope auto`。没有 git、npm 或网络依赖。

```bash
# macOS / Linux / Git Bash，目标缺省当前目录
./install.sh /path/to/project

# 显式操作，参数会覆盖脚本默认值
./install.sh /path/to/project --agents omp,claude,codex --scope project
```

```powershell
# Windows PowerShell
.\install.ps1 C:\path\to\project
.\install.ps1 C:\path\to\project --agents omp,claude,codex --scope project
```

没有 `install` 脚本时，在源码根直接调用：

```bash
PYTHONPATH=src python -m memtrace bootstrap /path/to/project
```

```powershell
$env:PYTHONPATH="src"; python -m memtrace bootstrap C:\path\to\project
```

`--dry-run` 只预览动作与漂移，不写文件；`--skip-init` 跳过收尾的 `memtrace init`；`--skills` 传逗号分隔的 Skill 子集。

### ZIP 用法

1. 把 ZIP 解压到目标项目之外的目录。不要把 ZIP 解压进目标项目，否则 ZIP 内容会混进项目树。
2. 在解压目录运行 `install.sh` / `install.ps1`，目标指向项目。
3. 也可以直接把解压目录当 OMP 项目使用：`.omp/skills/` 与 `.omp/extensions/memtrace/` 已就位，memtrace CLI 用 `PYTHONPATH=src python -m memtrace`。
4. 更新时用新 ZIP 重复第 2 步；项目自有内容不覆盖，kit 冲突写 `.new`。

npm 入口由独立 PR 接入；当前源码包和离线 ZIP 不依赖 npm。

## 项目级安装写什么

1. 复制 `template/agent-joshu/` 到目标 `agent-joshu/`（adr 骨架、VERSION、README）。
2. 复制 9 个 Skill 到目标 OMP Skills 目录（不要某技能时用 `--skills`）。
3. 复制 `memtrace/` 包到 `agent-joshu/memtrace/`（项目内 CLI：`PYTHONPATH=<项目>/agent-joshu python -m memtrace`）。
4. 复制 `.omp/extensions/memtrace/` 到目标（OMP 自动加载，优先调用项目内 CLI）。
5. 按 `--agents` 写入 Claude/Codex Skills 与规则文件；OMP 规则并入根 `AGENTS.md`，Claude 并入 `CLAUDE.md`，Codex 并入 `AGENTS.md` 的独立标记区块。
6. 执行 `memtrace init`（`.agents/memtrace_config.toml` + `.memtrace/`），并幂等追加 `.gitignore`。

规则文件用带版本标记的区块追加，项目原有内容不动。重复安装同一 Agent 不重复追加。

## 验证

项目级安装后，在新 OMP 会话运行主包 `tests/omp-loading.md` 触发矩阵。有 git 仓库时 `git status` 应只见 `agent-joshu/`、`.omp/`（以及选装的 `.claude/`、`.codex/`）、`.agents/`、规则文件与 `.gitignore`；`.memtrace/` 按 `git_policy` 留在本地。无 git 项目完全支持。

系统级安装后，确认 `~/.omp/agent/skills/` 下有 9 个 Skill；项目目录不应出现 `agent-joshu/`、`.agents/` 或 `.memtrace/`。

## 更新（重跑 bootstrap）

- 项目级 kit 内容比对更新：Skills、`agent-joshu/memtrace/`、OMP 扩展、模板静态文件；`agent-joshu/VERSION` 与 `bootstrap-manifest.json` 同步，并记录安装目标。
- 项目自有内容（`agent-joshu/adr/` 中的提案与决定、规则文件已有标记区块、`agent-joshu/reports/`）永不覆盖，只在漂移报告中列出。
- 你改过的 kit 文件不覆盖：主包新版写同名 `.new`，由你决定采用与否。
- 主包已删除的内容不清理：漂移报告列出残留，手动删除。
- 系统级安装没有 manifest：更新时逐文件比对摘要，内容不同写 `.new`，不自动覆盖；也不写入版本清单。
