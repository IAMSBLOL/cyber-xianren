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

## 知识库运行

知识库使用 SQLite catalog 记录 Source、Revision、Node lineage 和当前 Index Generation；索引文件位于 `CYBER_XIANREN_KNOWLEDGE_DATA_DIR` 下。默认测试 provider 使用 `MockEmbedding` 和 `MockLLM`，不会访问网络。

生产 relay 必须分别配置 embedding 与 LLM：

```powershell
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_MODEL = "text-embedding-model"
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_BASE = "https://embedding-relay.example/v1"
$env:CYBER_XIANREN_KNOWLEDGE_EMBEDDING_API_KEY = "<redacted>"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_MODEL = "chat-model"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_API_BASE = "https://llm-relay.example/v1"
$env:CYBER_XIANREN_KNOWLEDGE_LLM_API_KEY = "<redacted>"
```

HTTP contract：`GET /api/v1/knowledge/status`、`POST /api/v1/knowledge/ingest` 和 `POST /api/v1/knowledge/query`。缺少 provider 配置时返回 `503 knowledge_provider_not_configured`；API 不返回 relay key。

迁移与恢复：先运行 `uv --directory backend run alembic upgrade head`，再启动服务。`CURRENT` 指向最近一次完整 Index Generation；发现指针或 manifest 损坏时不要删除 `staging/`，先保留其内容用于诊断，再执行离线重建。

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
