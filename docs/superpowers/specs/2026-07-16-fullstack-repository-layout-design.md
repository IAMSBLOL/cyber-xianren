# 全栈仓库目录设计

## 目标

将当前位于仓库根目录的 Python/uv 应用迁移到 `backend/`，同时创建仅含 `.gitkeep` 的 `frontend/` 占位目录。仓库根目录只保留跨项目文件，包括项目说明、统一忽略规则、设计文档和本地 CodeGraph 索引。

## 目标结构

```text
cyber-xianren/
├── backend/
│   ├── .python-version
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── src/
│   └── tests/
├── frontend/
│   └── .gitkeep
├── docs/
├── .codegraph/
├── .gitignore
└── README.MD
```

## 后端迁移

`.python-version`、`pyproject.toml`、`uv.lock`、`src/` 和 `tests/` 整体迁入 `backend/`。根目录现有 `.venv` 不直接搬迁，因为 Python 虚拟环境不应视为可移植目录；迁移后由 `uv --project backend sync` 在 `backend/.venv` 重建，再移除根目录旧环境。

后端运行和检查统一从仓库根目录执行：

```powershell
uv --directory backend sync
uv --directory backend run python -m cyber_xianren
uv --directory backend run pytest
uv --directory backend run ruff check .
uv --directory backend run basedpyright
```

## 前端占位

本次不创建前端框架、依赖或构建配置，仅创建 `frontend/.gitkeep`，确保空目录能够进入版本控制。后续可在该目录单独初始化前端项目。

## CodeGraph

保留仓库根目录唯一的 `.codegraph/`。CodeGraph 继续以整个仓库为索引根：Python 文件移动后会以 `backend/...` 新路径重新索引，未来的 TypeScript/JavaScript 文件会从 `frontend/...` 加入同一图谱。不会在子目录创建额外 CodeGraph 数据库。

## 验证标准

- 根目录不再存在 Python 项目清单、源码目录、测试目录或旧 `.venv`。
- `backend/` 中的 uv 锁文件和环境保持一致。
- Ruff、basedpyright 和 pytest 全部通过。
- `uv --directory backend run python -m cyber_xianren` 输出 `Cyber Xianren is ready.`。
- `frontend/.gitkeep` 存在，且没有创建前端依赖文件。
- `.codegraph/codegraph.db` 保留在仓库根目录。
