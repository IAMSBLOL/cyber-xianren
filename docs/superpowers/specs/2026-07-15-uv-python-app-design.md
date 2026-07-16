# uv Python 应用初始化设计

## 目标

将当前仓库初始化为一个可直接运行的 Python 应用，使用 `uv` 管理 Python、依赖、虚拟环境和锁文件，并兼容现有 Python 3.11 环境。

## 项目结构

```text
cyber-xianren/
├── .python-version
├── .gitignore
├── pyproject.toml
├── uv.lock
├── README.MD
├── src/
│   └── cyber_xianren/
│       ├── __init__.py
│       └── __main__.py
└── tests/
    └── test_app.py
```

应用采用 `src` 布局，包名使用合法的 Python 标识符 `cyber_xianren`，项目分发名称保留为 `cyber-xianren`。

## 工具与配置

- Python 版本约束为 `>=3.11`，`.python-version` 固定为 `3.11`。
- 使用 `uv` 创建和同步 `.venv`，生成并维护 `uv.lock`。
- 开发依赖包括 `pytest`、`ruff`、`basedpyright` 和 `pytest-cov`。
- `ruff` 负责格式化和静态检查，目标版本为 Python 3.11。
- `basedpyright` 使用 `typeCheckingMode = "all"`。
- `pytest` 使用严格配置并从 `tests/` 收集测试。

## 应用行为

初始应用提供模块入口，可通过以下命令运行：

```bash
uv run python -m cyber_xianren
```

入口输出一条简短的启动消息，用于确认包安装、模块入口和 uv 环境均工作正常。

## 验证标准

初始化完成后必须满足：

```bash
uv sync
uv run python -m cyber_xianren
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run basedpyright
```

以上命令全部成功，且应用入口的输出可观察，即视为初始化完成。
