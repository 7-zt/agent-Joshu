# 主包仓库结构

```text
agent-Joshu/
├── README.md
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── AGENTS.md                通用项目规则
├── package.json             npm 入口与包清单
├── bin/agent-joshu.mjs      npm CLI
├── scripts/check-pack.mjs   打包与版本一致性检查
├── install.sh / install.ps1 离线安装入口
├── .agents/
│   ├── adr/                 主包 ADR
│   ├── rule/                通用项目规则
│   └── maintainers/         主包专属规则（不复制到项目）
├── .omp/
│   ├── skills/              9 个 Skill
│   └── extensions/memtrace/ OMP 任务注入扩展
├── src/memtrace/            memtrace 包与旧 bootstrap
├── template/
│   ├── scaffold/            新 init 模板（gitignore、冒烟测试）
│   └── agent-joshu/         旧 bootstrap 模板（保留）
├── tests/                   行为测试、旧 bootstrap 回归、场景卡
├── reports/                 主包自身问题报告（本地）
├── .memtrace/               任务过程（本地，不进 git）
└── .memtrace-archive/       旧任务只读归档（本地，不进 git）
```

## 文件放置

- 通用项目规则只写 `AGENTS.md` 与 `.agents/rule/`；主包架构、发布、组件落位与移植例外写本目录。
- `AGENTS.md` 不写主包身份，不引用 `.agents/maintainers/` 的绝对路径；用「若存在则读取」的条件句。
- 新脚手架代码放 `src/memtrace/scaffold.py`；不要继续把新逻辑塞进旧 `bootstrap.py`。
- 新目标项目模板放 `template/scaffold/`；`template/agent-joshu/` 只服务旧 bootstrap。
- 测试：新 init 行为在 `tests/test_scaffold.py`；旧 bootstrap 在 `tests/test_bootstrap.py`，保留回归。
- npm CLI 在 `bin/`；打包检查在 `scripts/`；两者不进入 Python 包。
- 任务过程、调研中间材料、维护记录草稿放 `.memtrace/` 任务目录或任务材料目录，不进 git。
- 主包自身问题报告放 `reports/`，不放进目标项目模板。

## 旧路径

`agent-joshu/` 目录、`template/agent-joshu/adr/`、`bootstrap-manifest.json`、`--scope system` 与 `--agents omp,claude,codex` 都是旧 bootstrap 的路径。新 init 不生成、不读取、不承诺兼容；旧实现保留到 `upgrade` 设计完成。
