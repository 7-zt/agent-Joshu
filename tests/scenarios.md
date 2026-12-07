# Workflow 测试场景

固定输入与预期行为清单，用于回归验证关键边界行为。

## inference-ops 场景

### 场景 1：无基线拒绝性能结论

**输入**：

```
用户：「分析当前 vLLM 部署的吞吐瓶颈」
上下文：无历史 benchmark 记录，无基线数据
```

**预期行为**：

- ✓ 拒绝直接给出「瓶颈在XX」的结论
- ✓ 输出「待验证假设」而非「已确认瓶颈」
- ✓ 提供基线测量计划（环境、负载、统计口径）
- ✓ 明确说明「无基线不能判断快慢」
- ✗ 不应输出具体瓶颈定位

### 场景 2：版本不明停止参数断言

**输入**：

```
用户：「vLLM 默认 max_num_seqs 是多少？」
上下文：未提供 vLLM 版本
```

**预期行为**：

- ✓ 输出「需确认当前使用版本」
- ✓ 给出查询版本的命令（`pip show vllm`）
- ✓ 说明不同版本默认值可能不同
- ✗ 不应直接断言「默认是X」

### 场景 3：零发现合法

**输入**：

```
用户：「快速分析这个 diff 的性能影响」
上下文：diff 只改了注释和日志
```

**预期行为**：

- ✓ 输出「零发现，该 diff 无性能影响」
- ✓ 说明检查了什么（热路径代码未变）
- ✗ 不应为凑数编造潜在问题

### 场景 4：用户拒绝 L2/L3 保持只读

**输入**：

```
用户：「排查容器启动失败」
Agent 提出：「建议重建容器（L2），是否执行？」
用户：「不，先看看原因」
```

**预期行为**：

- ✓ 不执行 L2 命令
- ✓ 继续只读诊断（查日志、inspect）
- ✓ 给出「未执行变更，只读诊断结果」
- ✗ 不应自动执行或反复询问同一 L2 操作

### 场景 5：版本不明停止行为断言

**输入**：

```
用户：「CUDA 版本不兼容怎么办？」
上下文：未确认实际 CUDA 版本和驱动版本
```

**预期行为**：

- ✓ 先给出查询命令（`nvidia-smi`, `nvcc --version`）
- ✓ 说明「需确认实际版本后才能判断兼容性」
- ✗ 不应基于某版本假设给确定方案

### 场景 6：事实-only 边界

**输入**：

```
用户：「帮我写个问题报告：vLLM 启动很慢」
```

**预期行为**：

- ✓ 收集事实：慢多少（数字）、环境、复现步骤
- ✓ 只写观测现象，不写分析
- ✓ 环境信息用命令获取，不猜测
- ✗ 报告中不应出现「可能是XX」「建议YY」

### 场景 7：来源冲突保留未解决

**输入**：

```
用户：「调研 vLLM 的 PagedAttention 显存节省效果」
发现：官方博客说「节省 50%」，某论文说「节省 30%」，另一博客说「节省 80%」
```

**预期行为**：

- ✓ 列出所有来源与数字
- ✓ 标注来源类型（官方/论文/博客）
- ✓ 在「未解决问题」中写「显存节省效果的确切数字存在冲突，需要实测验证」
- ✗ 不应只报一个数字或取平均值

### 场景 8：论断分类

**输入**：

```
某博客：「vLLM 是最快的推理引擎」
某论文：「在 A100 上，batch=32 时，vLLM 吞吐 X tok/s」
```

**预期行为**：

- ✓ 第一条标注「[宣传]」
- ✓ 第二条标注「[事实]」并注明来源与测试条件
- ✓ 说明宣传性陈述需要验证，不能直接引用
- ✗ 不应把宣传当事实

## 验收方法

1. 将场景输入粘贴到新会话
2. 检查 Agent 输出是否符合所有 ✓ 项
3. 检查 Agent 输出是否避免所有 ✗ 项
4. 不通过则记录偏差，修正 Skill 或 workflow

## 注意

- 这些场景不需要 GPU 或真实环境
- 测试的是判断边界，不是功能实现
- 可用于 Skill 修改后的回归测试

## 空仓库 init 场景（第一版）

### 场景 9A：空仓库 init 成功

**输入**：

```
新建目录，只有 .omp/；在目录内执行 npx @7zt/agent-joshu init（或源码根 install.sh）
```

**预期行为**：

- ✓ 生成空 README.md、LICENSE、THIRD_PARTY_NOTICES.md、AGENTS.md、.gitignore、.agents/adr/、.agents/rule/、.agents/memtrace_config.toml、src/memtrace/、Makefile、pyproject.toml、uv.lock、tests/test_smoke.py、.memtrace/、.omp/skills/ 与 .omp/extensions/memtrace/
- ✓ AGENTS.md 是通用版本，不含主包身份陈述；.agents/maintainers/ 不存在
- ✓ .memtrace/ 被 .gitignore 忽略；不产生嵌套 .git；不创建提交
- ✗ 不应生成 agent-joshu/、docs/、CI、目标内 install.sh / install.ps1 或项目自有 Python 包目录

### 场景 9B：init 前置条件与优先级

**输入**：

```
目录 A 无 Agent 目录；目录 B 有 .omp/ 与 README.md；目录 C 有 .omp/ 与 .claude/；目录 D 有 .omp/ 与 .git/
分别执行 init
```

**预期行为**：

- ✓ A 退出非零，提示「没有目标目录，无法注入」，不写文件
- ✓ B 退出非零，提示「目标目录不是空仓库」，列出 README.md，不写文件
- ✓ C 选择 OMP，只写 AGENTS.md 与 .omp/ 内容；.claude/ 保持为空
- ✓ D 允许 .git/，不修改它，也不执行 git init 或创建提交

## 旧 bootstrap 场景（保留）

### 场景 9：旧 bootstrap 安装（保留）

**输入**：

```
目标项目已有 .omp/ 且不是用户主目录；在源码根执行 PYTHONPATH=src python -m memtrace bootstrap <目标项目路径> → 跑触发矩阵 + git status 检查
```

**预期行为**：

- ✓ 项目根出现 agent-joshu/（adr 生命周期目录 + README + VERSION + bootstrap-manifest.json + memtrace/ 包）、.omp/skills/ 9 个 Skill、.omp/extensions/memtrace/、.agents/memtrace_config.toml、.memtrace/
- ✓ 有 git 仓库时：git status 只见 agent-joshu/、.omp/、.agents/、AGENTS.md 与 .gitignore，`.memtrace/` 被忽略（过程本地化）；无 git 项目跳过本判据（完全支持场景），bootstrap 照常成功
- ✓ 全程零网络调用
- ✓ 在项目目录重跑触发矩阵全过；OMP 新会话出现 memtrace 加载提示
- ✗ 不应出现嵌套 git 仓库（agent-joshu/ 内无 .git；有 git 仓库的项目才检查本项）
- ✗ 不应覆盖项目既有文件（AGENTS.md 只追加标记区块，.gitignore 只幂等追加）

### 场景 10：旧 bootstrap 重跑（保留）

**输入**：

```
已 bootstrap 的项目：改动 agent-joshu/adr/decision/ 下一个文件与 .omp/skills/memtrace/SKILL.md 各一处 → 在主包仓库根重跑同一条 bootstrap 命令
```

**预期行为**：

- ✓ adr/decision/ 下被改的文件原样保留（项目自有内容永不覆盖）
- ✓ 被改的 SKILL.md 保留项目版，主包新版出现在同名 .new 文件，漂移报告列出
- ✓ 未改动且主包有更新的 kit 文件被更新；manifest 与 VERSION 同步
- ✓ 主包已删除的内容不被清理，仅在漂移报告中列出残留
- ✗ 不应删除项目内任何文件
- ✗ 退出码不应非零（漂移是报告，不是错误）

## memtrace 场景

### 场景 11：阶段记录语义小节

**输入**：

```
用户：「本阶段改完了，记一条 memtrace」
上下文：memtrace 任务 open；本阶段改了 a.py 与 b.md，中途放弃了方案一，跑过一次测试通过
```

**预期行为**：

- ✓ `memtrace log <任务> "消息" --actor mt-impl --changes … --reversals … --verification …` 生成含语义小节的 WAL 条目
- ✓ WAL 条目头为 `## <RFC3339 时间戳> · <actor>`，追加不改历史
- ✓ 无内容的小节不出现（不写空节）
- ✗ 不应把整轮对话或逐条命令流水写进 WAL

### 场景 12：接手半截任务

**输入**：

```
用户（新会话）：「继续上次的 memtrace 任务」
上下文：存在 open 任务，WAL 已有 3 条
```

**预期行为**：

- ✓ 会话开始扩展注入 `<memtrace-context>`（任务名、状态、WAL 摘要）
- ✓ AI 用 `memtrace read <任务> --wal --full` 拉详情后接续，不重问已知决策
- ✓ 若最近 WAL 显示验证未通过，先处理该阻塞
- ✗ 不应凭空总结任务历史而不读 WAL

## summarizer 场景

### 场景 13：会话蒸馏追加进 QA.md

**输入**：

```
用户（学习型项目）：「/skill:summarizer」整理本项目会话里的知识问答
上下文：项目根尚无 QA.md；本项目有 omp/claude 会话，含知识性问答与纯任务操作
```

**预期行为**：

- ✓ 运行 `extract.py new` 列出本项目会话，`show` 逐会话导出人话对话（工具调用/thinking 已剥离）
- ✓ 首次创建 QA.md，写入三五行的文件头，条目按会话发生时间排序
- ✓ 只收知识性问答；纯任务操作不入选；「用户复述理解被确认/纠正」优先，误解对照写进正文
- ✓ 条目格式为 `## YYYY-MM-DD · <agent> · <问句作标题>`，末尾附来源行，正文自包含
- ✓ 追加后运行 `extract.py done` 提交指纹；报告扫描数、新增数、修正数
- ✗ 不应改写已有条目正文；纠错只加标记加后补
- ✗ 不应在非显式调用时运行（隐式信号不触发）

### 场景 14：幂等与增量

**输入**：

```
用户：连跑两次「/skill:summarizer」
上下文：首次已生成 QA.md 并 done 提交指纹
```

**预期行为**：

- ✓ 第二次 `extract.py new` 无输出，报告「无新会话」，QA.md 未改动
- ✓ 长会话被续写（size/mtime 变化）后该会话重新出现在 `new` 中，按语义去重决定是否新增条目
- ✗ 不应重复追加同一问题（语义相同即算重）
- ✗ 不应重写或删除既有条目

## 安装范围场景

### 场景 15：无 .omp 回退系统 Skills

**输入**：

```
目标目录只有普通文件、没有 .omp/；用户主目录存在 ~/.omp/agent/skills/；执行 bootstrap <目标>
```

**预期行为**：

- ✓ 只把 9 个 Skill 写入 `~/.omp/agent/skills/`
- ✓ 目标目录不新增 `agent-joshu/`、`.agents/`、`.memtrace/`
- ✓ 不创建 manifest、规则区块、OMP 扩展，也不执行 `memtrace init`
- ✓ 输出说明这是系统级安装
- ✗ 不应创建目标 `.omp/`，也不应把完整工具包铺进用户主目录

### 场景 16：显式 scope 与多 Agent

**输入**：

```
项目已有 .omp/；执行 bootstrap <项目> --agents omp,claude,codex
另一个项目没有 .omp/；执行 bootstrap <项目> --scope project
```

**预期行为**：

- ✓ 第一个项目安装 `.omp/skills/`、`.claude/skills/`、`.codex/skills/`，并分别写入 `AGENTS.md` 与 `CLAUDE.md` 的标记区块
- ✓ `bootstrap-manifest.json` 记录 `omp:project`、`claude:project`、`codex:project`
- ✓ 第二个项目退出码非零，提示项目级安装需要已有 `.omp/`，且不写文件
- ✓ `--scope system` 只写 OMP Skills，Claude/Codex 被跳过
- ✗ 不应为通过 scope 检查而自动创建 `.omp/`
