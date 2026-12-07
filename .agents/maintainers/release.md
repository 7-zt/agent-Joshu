# 发布与版本

第一版版本号 `0.1.0`，npm 包 `@7zt/agent-joshu`，MIT。

## 版本来源

四处必须一致：

- `template/agent-joshu/VERSION`
- `package.json`
- `pyproject.toml`
- `src/memtrace/__init__.py`

`uv.lock` 的根包版本由 `uv lock` 生成；`tests/test_scaffold.py` 与 `tests/omp-loading.md` 的版本断言同步更新。`bin/agent-joshu.mjs` 从 `package.json` 读版本。

## 发布前检查

```bash
uv run --no-sync pytest
uv run --no-sync ruff check src tests
uv run --no-sync ty check src
node --check bin/agent-joshu.mjs
node --check scripts/check-pack.mjs
node scripts/check-pack.mjs
```

- `make check` 覆盖格式、文档与提交检查；提交前先跑。
- `node scripts/check-pack.mjs` 校验版本一致、npm 包包含必需文件、不包含测试与本地产物。
- 在临时空目录创建 `.omp/`，执行 `npx @7zt/agent-joshu init --dry-run` 与真实 init，检查目标树与 `PYTHONPATH=src python -m memtrace --version`。
- 不创建 CI 工作流；上述命令手动执行。

## 发布步骤

1. 确认工作区干净，版本四处一致，`uv.lock` 已更新。
2. 在 `main` 上创建 tag：`git tag -a v0.1.0 -m "agent-Joshu 0.1.0"`。
3. 推送分支与 tag。
4. 确认 npm 登录与 scope 权限后执行 `npm publish --access public`；本仓库不保存 token。
5. 发布后从 npm 包在临时目录跑 init，确认包内容与本地一致。

## 延后项

- `upgrade` 未实现；不要在旧项目上重跑 init 或手工合并。
- Rust 版 memtrace 延后；第一版保留 Python 包。
- 不添加 CI、`docs/`、项目自有 Python 包目录或目标内安装脚本。
