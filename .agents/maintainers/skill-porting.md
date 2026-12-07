# Skill 移植例外

## 英文正文

以下 Skill 自上游移植，保留英文正文，便于与上游同步；frontmatter 标识与文件名仍用英文：

- `grill-me`
- `python-engineering`
- `architect`
- `code-quality`
- `deep-research`
- `unslop`

其余 Skill 正文用中文，首次出现的领域术语给中英对照。

## 同步规则

- 上游更新时整体替换对应 Skill，不把中文规则混进英文正文。
- 必要的本地补充写在该 Skill 目录内的 `references/` 或 `workflow/`，并在 `SKILL.md` 内引用；不跨 Skill 引用。
- 组件必须可单独复制使用；不依赖 `.agents/maintainers/`、其他 Skill 或主包模板。
- 组合用法只在主包 README 或工作区说明中写，不写入 Skill 正文。

## 路由

Skill 路由表在通用 `AGENTS.md`；新增或删除 Skill 时同步更新路由表与 README 的 Skill 库列表。显式触发型 Skill 必须提供 `agents/openai.yaml`。
