# 项目结构

## 顶层

```text
<项目>/
├── README.md
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── AGENTS.md 或 CLAUDE.md
├── .gitignore
├── .agents/
│   ├── adr/                  # 长期决定（proposal/decision/rejected/archived）
│   ├── rule/                 # 工作规则
│   └── memtrace_config.toml  # memtrace 项目配置
├── src/memtrace/             # memtrace 包：任务过程记录 CLI
├── Makefile
├── pyproject.toml
├── uv.lock
├── tests/                    # 行为测试与冒烟测试
├── .memtrace/                # 任务过程（本地，不进 git）
├── .omp/ 或 .claude/ 或 .codex/  # 当前 Agent 的工作目录
└── reports/                  # 事实-only 问题报告，按需创建
```

`.memtrace-archive/` 是旧任务只读归档，同样留在本地。

## 代码与测试

- 运行时 Python 代码放 `src/`；memtrace 固定在 `src/memtrace/`，不要移动到其他位置。
- 项目自有代码按包放 `src/<package>/`，与 memtrace 平级；新增包时同步更新 `pyproject.toml`。
- 测试放 `tests/`，按领域分组；`tests/test_smoke.py` 验证 memtrace CLI 可运行。
- 临时脚本与任务材料不放在仓库根；放任务目录或 `tmp/`，`tmp/` 不作为正式提交内容。
- 不在根目录直接堆 Python 模块；根目录只放项目元数据、构建入口与顶层文档。

## Agent 组件

- Skill 放当前 Agent 的 skills 目录：`.omp/skills/`、`.claude/skills/` 或 `.codex/skills/`。
- OMP 扩展只放 `.omp/extensions/memtrace/`；Claude 与 Codex 目标不写扩展。
- `AGENTS.md` 是 OMP 与 Codex 的规则入口，`CLAUDE.md` 是 Claude 的规则入口；两者内容同源，不维护第二套规则。
- 工作规则改 `.agents/rule/`；长期决定走 `.agents/adr/`；问题报告写 `reports/`。
- `.agents/maintainers/` 只存在于主包仓库，目标项目没有，不复制。

## 依赖边界

- `src/memtrace/` 只用标准库，兼容 Python 3.10+；不得为它引入第三方运行时依赖。
- 工具链（ruff、ty、pytest、pre-commit、gitlint）只进 `pyproject.toml` 的 dev 依赖组，不作为运行时依赖。
- OMP 扩展以子进程调用 CLI，不 import Python 代码；CLI 不感知扩展存在。
- `.agents/`、`.omp/`、`.claude/`、`.codex/` 的 Markdown 是手写规则或上游同步文档，prettier 不重排；`make check-docs` 排除这些目录。

## 初始化与更新

- 新项目由 `agent-joshu init` 在当前空仓库注入；目标必须已有 `.omp/`、`.claude/` 或 `.codex/`，且除可选 `.git/` 外没有其他内容。
- 第一版只有 `init`；`upgrade` 尚未实现。不要在已有项目上手工合并，也不要重跑旧 bootstrap。
- `.memtrace/` 与 `.memtrace-archive/` 是本地任务过程，不进 git；ADR 正文是否进 git 由项目策略决定。
