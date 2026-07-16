# 赛博仙人

前后端分离的全栈仓库。当前后端是基于 Python 3.11 和 `uv` 管理的可运行应用，前端目录暂时仅作占位。

## 项目结构

```text
cyber-xianren/
├── backend/    # Python/uv 应用
├── frontend/   # 前端项目占位
└── docs/       # 设计与实施文档
```

## 环境要求

- Python 3.11
- uv 0.9 或更高版本

## 初始化后端环境

```powershell
uv --directory backend sync
```

`uv` 会根据 `backend/.python-version` 创建 `backend/.venv`，并按照 `backend/uv.lock` 安装依赖。

## 运行后端应用

```powershell
uv --directory backend run python -m cyber_xianren
```

## 后端开发检查

```powershell
uv --directory backend run pytest
uv --directory backend run ruff format .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
```

## 前端

`frontend/` 当前仅包含 `.gitkeep`。后续可直接在该目录初始化独立的前端项目。

## CodeGraph

CodeGraph 保持仓库级索引，根目录的 `.codegraph/` 同时覆盖 `backend/` 和未来的 `frontend/` 代码。
