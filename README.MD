# 赛博仙人

前后端分离的全栈仓库。当前后端是基于 Python 3.11、FastAPI 和 `uv` 管理的 API 应用，前端目录暂时仅作占位。

```
uv run uvicorn cyber_xianren.main:app --reload
```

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

## 运行后端 API

```powershell
uv --directory backend run python -m cyber_xianren
```

服务默认监听 `http://127.0.0.1:8000`，基础接口如下：

- 健康检查：`GET /api/v1/health`
- OpenAPI：`GET /openapi.json`
- Swagger UI：`GET /docs`

可复制 `backend/.env.example` 为 `backend/.env`，通过 `CYBER_XIANREN_` 前缀的环境变量调整应用名称、版本、调试模式、监听地址和端口。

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
