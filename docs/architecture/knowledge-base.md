# 知识库后端基础架构

> 状态：Approved v1
>
> 更新时间：2026-08-17
>
> 适用范围：本地单用户、单机运行的知识库后端。本文只定义基础架构和可替换的实现接缝，不实现具体功能。

## 1. 目标与边界

### 1.1 目标

知识库需要同时支持四类能力：

1. **多格式摄取**：JSON、PDF、DOCX、TXT/Markdown，并允许以后增加新的 reader。
2. **语义检索**：对文档节点生成 embedding，支持向量检索和可选的关键词检索。
3. **知识图谱**：从文档节点抽取实体、关系和属性，支持实体邻居、关系路径和图谱约束检索。
4. **元数据检索**：保存文件元数据、解析元数据和语义元数据，支持结构化过滤。
5. **联合查询**：将 SQL 元数据过滤、向量候选、关键词候选和图谱候选统一为可排序的结果，并返回来源引用。
6. **增量更新**：文件未变化时不重复解析、切分、抽取和 embedding；文件变化、删除或处理配置变化时只更新受影响的内容。

### 1.2 非目标

第一阶段不考虑：

- 多用户、权限、租户或项目隔离。
- 分布式任务队列、远程对象存储和高可用部署。
- 在线协同编辑和实时同步云盘。
- 以 SQLite 直接承载高并发向量搜索或图数据库能力。

本地 SQLite 是**知识库目录与处理状态的事实来源**，不是最终的向量数据库或通用图数据库。向量和图谱使用 LlamaIndex 的独立存储接缝，以便未来替换实现。

## 2. 技术基线与关键决策

本文按 Context7 查询到的 LlamaIndex Python 当前文档设计。2026-08-12 从官方 PyPI 元数据核验到 `llama-index` 最新稳定版本为 `0.14.23`；真正实施时使用 `uv` 解析并锁定该稳定版本及其拆分集成包，不能只依赖本文中的版本号。

### 2.1 推荐技术栈

| 领域 | 第一阶段选择 | 责任 |
| --- | --- | --- |
| Web | FastAPI | 暴露健康检查、摄取任务和联合查询接口 |
| ORM | SQLAlchemy 2.x typed ORM | SQLite 元数据、状态和事务 |
| Schema migration | Alembic | 数据库表结构演进 |
| 文档读取 | `llama-index-readers-file` + `SimpleDirectoryReader` | 按扩展名选择 PDF、DOCX、JSON、TXT/Markdown reader |
| 节点处理 | `IngestionPipeline` | 切分、规范化、元数据抽取和 embedding |
| 向量索引 | `VectorStoreIndex` + `SimpleVectorStore` | 本地向量索引及持久化，保持可替换 |
| 图谱索引 | `PropertyGraphIndex` + `SimplePropertyGraphStore` | 实体、关系、属性和图检索，保持可替换 |
| 图谱抽取 | `ImplicitPathExtractor` + `SimpleLLMPathExtractor` | 先抽取显式来源关系，再抽取 LLM 关系 |
| 元数据抽取 | 内置 extractor + 自定义 `BaseExtractor` | 标题、摘要、关键词、问句、实体和领域字段 |
| 模型 provider | OpenAI-compatible relay | LLM 与 embedding 分别配置中转地址、密钥和模型名 |
| 本地事实库 | SQLite | source、revision、node lineage、任务和索引 manifest |

### 2.2 ORM 为什么选 SQLAlchemy 2.x

推荐使用 SQLAlchemy 2.x 的 `DeclarativeBase`、`Mapped`、`mapped_column` 和 `Session`，而不是把 SQLModel 作为核心 ORM。

- 知识库元数据是内部领域模型，不应与 FastAPI 请求模型或 LlamaIndex `Document`/`Node` 绑定。
- SQLAlchemy 的类型映射、事务边界、关系查询和 Alembic 迁移更适合 revision、lineage、任务状态等内部模型。
- SQLite 仍可以保持简单：当前使用同步 `Session`、文件数据库、WAL、外键约束和短事务。
- 将来迁移到 PostgreSQL 时，Repository 接口不需要暴露 SQLite 细节。

SQLModel 适合简单 CRUD，但会把 Pydantic 模型和表模型绑定得更紧。除非未来明确要快速生成大量简单 HTTP CRUD，否则不作为知识库核心依赖。

### 2.3 存储分工

```text
SQLite catalog.sqlite
  ├─ 文件来源、内容指纹、状态
  ├─ revision 和 pipeline 配置指纹
  ├─ source/revision/node/graph 的 lineage
  ├─ 任务、错误和重试信息
  └─ 当前 index generation manifest

LlamaIndex generation directory
  ├─ SimpleVectorStore 持久化数据
  ├─ docstore / index store
  ├─ SimplePropertyGraphStore 持久化数据
  └─ generation manifest 与统计信息
```

SQLite 不保存 embedding 二进制和全部图谱 payload；它只保存可查询的目录字段以及指向 LlamaIndex 对象的稳定 ID。

## 3. 总体架构

```mermaid
flowchart TD
    A[Source Directory] --> B[Source Scanner]
    B --> C[SQLite Catalog]
    B --> D[Ingestion Orchestrator]
    D --> E[Reader Adapters]
    E --> F[Canonical Document]
    F --> G[IngestionPipeline]
    G --> G1[Chunk / Node Parser]
    G --> G2[Metadata Extractors]
    G --> G3[Embedding]
    G --> H[Revision Nodes]
    H --> I[Vector Index Adapter]
    H --> J[Property Graph Adapter]
    I --> K[LlamaIndex Generation]
    J --> K
    H --> C

    Q[QuerySpec] --> R[Query Planner]
    R --> C
    R --> I
    R --> J
    R --> S[Keyword / BM25 Adapter]
    C --> T[Candidate Filter]
    I --> T
    J --> T
    S --> T
    T --> U[Rank Fusion / Rerank]
    U --> V[Context Builder]
    V --> W[Answer + Citations]
```

架构中的核心原则是：**摄取链路和查询链路共享稳定 lineage，但不共享具体存储实现**。SQLite、向量索引、图谱索引和 LLM/embedding provider 都通过 adapter 接缝隔离。

## 4. 模块与接口

这里的“模块”指拥有小接口、隐藏较多实现的深模块；调用方不应直接操作 `SimpleVectorStore`、`SimplePropertyGraphStore` 或 SQLAlchemy session。

### 4.1 Source Catalog Module

职责：维护本地文件的可观察事实和增量状态。

外部接口建议保持为：

- `scan(source_root) -> ScanResult`
- `classify(scan_result, pipeline_fingerprint) -> ChangeSet`
- `begin_ingestion(change_set) -> IngestionRun`
- `commit_revision(...)`
- `mark_failed(source_id, error)`

该模块负责事务、唯一约束和恢复，不负责读取文件或调用 LlamaIndex。

### 4.2 Reader Module

职责：把不同格式转换为统一的 `CanonicalDocument`。

reader 通过扩展名和 MIME 类型注册：

- `.json`：保留原始 JSON 路径、对象 key 和数组位置。
- `.pdf`：使用 PDF reader，保留页码。
- `.docx`：使用 DOCX reader，保留段落/表格可定位信息。
- `.txt`、`.md`：使用纯文本/Markdown reader。

`CanonicalDocument` 至少包含：`source_id`、`revision_id`、正文、标题、原始路径、格式、页/段落定位、解析器版本和原始元数据。Reader 失败只影响当前 source，不得覆盖上一次成功 revision。

### 4.3 Metadata Module

元数据分为三层：

1. **文件元数据**：路径、扩展名、大小、mtime、SHA-256、编码、页数等，由 scanner/reader 提供。
2. **文档元数据**：标题、语言、摘要、章节、发布时间等，由 reader 和 extractor 提供。
3. **语义元数据**：关键词、问句、实体、标签、领域属性等，由 `IngestionPipeline` 产生。

内置 extractor（如 `TitleExtractor`、`SummaryExtractor`、`QuestionsAnsweredExtractor`、`KeywordExtractor`、`EntityExtractor`）和自定义 `BaseExtractor` 都必须输出可序列化字段，并记录 `extractor_version`。

元数据落点：

- 需要 SQL 过滤、排序或统计的字段使用 SQLite 列。
- 变化频繁或领域不稳定的字段保存在 `metadata_json`。
- 同一份元数据同时写入 LlamaIndex node metadata，但 SQLite 只保存查询需要的投影，避免两边成为两个事实来源。

### 4.4 Node / Lineage Module

职责：生成可重复、可追踪的文档节点 ID。

推荐 ID 规则：

- `source_id`：首次发现文件时生成并持久化的 UUID；文件移动时可通过路径扫描和人工映射保留它。
- `ref_doc_id`：使用 `source_id`，同一来源的 revision 更新保持不变。
- `revision_id`：`source_id + content_hash + pipeline_fingerprint` 的稳定哈希或 UUID。
- `node_id`：`revision_id + chunk_ordinal + chunker_fingerprint` 的稳定哈希。
- 图谱实体 ID：规范化后的 `entity_type + canonical_name`，必要时加 namespace，避免同名实体冲突。

所有 vector node 和 graph triplet 都必须携带 `source_id`、`revision_id`、`node_id` 和 locator，查询结果才能返回可解释引用。

`pipeline_fingerprint` 必须包含 embedding/LLM 的 API base、模型名、embedding dimensions 和抽取器/提示词版本；API key 不得进入 fingerprint、SQLite、manifest 或日志。

### 4.5 Vector Index Adapter

职责：隐藏 LlamaIndex `VectorStoreIndex` 和具体 vector store。

接口建议：

- `upsert_revision(nodes, revision_id)`
- `delete_revision(ref_doc_id)`
- `retrieve(query, filters, top_k)`
- `persist(generation_dir)` / `load(generation_dir)`

第一阶段默认使用 `SimpleVectorStore` 和 `StorageContext.persist()`。查询层不得依赖其 JSON 文件格式；后续可以替换为 Qdrant、Chroma、LanceDB 或其他 LlamaIndex integration。

### 4.6 Property Graph Adapter

职责：隐藏 `PropertyGraphIndex`、graph store 和关系抽取器。

第一阶段使用：

- `ImplicitPathExtractor`：读取节点已有结构和元数据，形成低成本关系。
- `SimpleLLMPathExtractor`：从文本抽取开放式实体关系。
- 当领域 schema 稳定后再引入 `SchemaLLMPathExtractor`，限制实体类型、关系类型和属性。

接口建议：

- `upsert_revision(nodes, revision_id)`
- `delete_revision(ref_doc_id)`
- `lookup_entities(names, filters)`
- `expand(entity_ids, hops, relation_types)`
- `retrieve(query, seed_nodes, filters, top_k)`
- `persist(generation_dir)` / `load(generation_dir)`

图谱边和实体必须保留来源 node 的 lineage。若当前 graph store 对文档级删除支持不足，adapter 采用 generation 重建受影响子集，不能在上层泄漏存储限制。

### 4.7 Query Planner Module

查询入口只接受一个 `QuerySpec`，不让 API 层分别拼装四种检索：

```text
QuerySpec
  ├─ text
  ├─ metadata_filters
  ├─ entity_hints
  ├─ relation_constraints
  ├─ retrieval_modes: vector | keyword | graph | metadata
  ├─ top_k
  └─ explain
```

Planner 流程：

1. 用 SQLite 执行硬过滤，先排除 disabled/deleted source 和不符合格式、标签、时间的 revision。
2. 并行执行 vector、keyword/BM25、graph 和 metadata candidate retrieval。
3. 将候选统一到 `node_id`/`source_id`，去重并保留各路得分与命中原因。
4. 使用加权分数或 Reciprocal Rank Fusion 合并结果；需要时再调用 reranker。
5. 对高分节点做图谱邻居扩展，补足实体关系上下文，但限制 hop 数和 token 预算。
6. 由 Context Builder 组装上下文，按 source/revision/node locator 生成 citations。

联合查询不是“把所有文本拼在一起”：结构化过滤是硬约束，向量/关键词/图谱是候选来源，融合器负责可解释排序。

## 5. SQLite 领域模型

表名为建议名，实际编码时可按 SQLAlchemy 命名规范调整。

### `knowledge_source`

表示一个本地文件来源。

- `source_id`（PK）
- `canonical_path`（UNIQUE）
- `display_name`
- `media_type`、`extension`
- `status`：active、disabled、deleted、error
- `size_bytes`、`mtime_ns`、`content_hash`
- `current_revision_id`
- `created_at`、`updated_at`

### `knowledge_revision`

表示一次可索引的内容版本。

- `revision_id`（PK）
- `source_id`（FK）
- `content_hash`
- `parser_fingerprint`
- `pipeline_fingerprint`
- `embedding_fingerprint`
- `extractor_fingerprint`
- `status`：staging、active、superseded、failed
- `node_count`、`triplet_count`
- `error_json`
- `created_at`、`activated_at`

### `knowledge_node`

表示一个可检索 chunk 的 lineage 和结构化投影。

- `node_id`（PK）
- `revision_id`（FK）
- `ordinal`
- `locator_json`
- `text_hash`
- `metadata_json`
- `active`

### `knowledge_entity` / `knowledge_relation`

保存图谱的可诊断投影，真正的图查询仍由 PropertyGraph adapter 执行。

- entity：`entity_id`、`canonical_name`、`entity_type`、`properties_json`
- relation：`relation_id`、`subject_entity_id`、`predicate`、`object_entity_id`、`confidence`、`source_node_id`、`revision_id`

### `ingestion_run` / `index_generation`

`ingestion_run` 记录批次、变更数量、失败数量和耗时；`index_generation` 记录可加载的 LlamaIndex 存储目录、内容 manifest、创建 run 和 active 指针。

## 6. 增量摄取与一致性

### 6.1 变更分类

scanner 为每个 source 计算 SHA-256。比较内容指纹和处理配置指纹后得到：

- `unchanged`：内容和所有 pipeline fingerprints 都相同，跳过。
- `added`：首次发现，创建 revision。
- `changed`：内容变化，创建新 revision 并替换旧 revision。
- `reprocess`：内容不变但 parser/chunker/extractor、embedding/LLM 模型、API base 或 embedding dimensions 变化，创建新 revision。仅轮换 API key 不触发重建。
- `deleted`：磁盘已不存在，停用 source 并删除其索引数据。
- `failed`：本轮失败，保留上一次 active revision。

### 6.2 更新顺序

1. scanner 写入待处理 ChangeSet，不立即改变 active revision。
2. orchestrator 为每个 added/changed/reprocess source 读取并规范化 Document。
3. pipeline 生成 nodes、metadata、embeddings 和 graph paths。
4. 在 staging generation 中应用向量、docstore、index store 和 graph store 变更。
5. 对 changed/deleted source 删除旧 `ref_doc_id`；对新 revision upsert。
6. 持久化 staging generation 并校验 manifest、node 数量和 graph triplet 数量。
7. SQLite 在一个短事务中写入 revision、node、entity/relation 投影和新的 generation 指针。
8. 原子切换 `active` generation；清理旧 generation 延后执行。

如果任一步失败，active generation 和 active revision 不变，错误只写入 `ingestion_run`/revision，下一次任务可以重试。

### 6.3 崩溃恢复

启动时检查：

- SQLite active generation 是否存在且 manifest 校验通过。
- 是否存在未完成的 staging generation。
- catalog 中的 active revision 是否能在 generation 中找到对应 `ref_doc_id`。

发现不一致时，优先回滚到最近一个完整 generation；无法恢复时报告需要重建的 source 集合，而不是静默返回不完整结果。

## 7. 查询与结果契约

联合检索结果至少包含：

- `node_id`、`source_id`、`revision_id`
- 文本片段和 locator（页码、段落、JSON path 等）
- 各路分数：vector、keyword、graph、metadata
- `matched_entities`、`matched_relations`
- 最终融合分数和命中原因
- citation 信息：文件名、路径、定位和 revision

建议保留 `explain=true` 调试模式，返回候选来源、过滤条件、融合权重和图谱扩展路径；生产默认只返回精简结果。

## 8. 推荐目录布局

```text
backend/
├── src/cyber_xianren/
│   ├── api/
│   ├── core/
│   └── knowledge/
│       ├── domain/          # Source、Revision、Node、QuerySpec 等领域类型
│       ├── catalog/         # SQLAlchemy models、repositories、Alembic glue
│       ├── ingestion/       # scanner、reader registry、orchestrator
│       ├── metadata/        # file/semantic metadata extractors
│       ├── indexes/          # vector/property-graph adapters
│       ├── query/            # planner、retrievers、fusion、context builder
│       └── storage/          # generation、manifest、recovery
└── data/knowledge/           # 默认本地数据根目录，不提交 Git
    ├── catalog.sqlite
    ├── indexes/generation-*/
    ├── staging/
    └── backups/
```

`knowledge/` 对 API 层暴露少量深接口；API 路由不能直接导入 SQLAlchemy model 或 LlamaIndex index 类。

## 9. 配置与依赖建议

第一阶段建议把以下配置纳入 `Settings`，但不把 provider 绑定到业务代码：

- `knowledge_data_dir`
- `knowledge_source_dirs`
- `llamaindex_pipeline_version`
- `embedding_api_base`、`embedding_api_key`、`embedding_model`
- `llm_api_base`、`llm_api_key`、`llm_model`
- `openai_timeout_seconds`、`openai_max_retries`
- `chunk_size`、`chunk_overlap`
- `graph_max_paths_per_chunk`
- `retrieval_top_k`、`graph_hops`

依赖分层建议：

- 核心：`llama-index-core`、`sqlalchemy`、`alembic`
- 文件读取：`llama-index-readers-file` 及 PDF/DOCX 所需的具体解析依赖
- provider：使用 `llama-index-embeddings-openai` 和 `llama-index-llms-openai`；通过构造参数传入中转站地址、密钥和模型名，不修改 LlamaIndex 全局 `Settings`
- 可选检索：BM25、reranker 和其他 vector/graph store integration 作为独立 extras

## 10. 错误处理与可观测性

- 单个文件解析失败不阻塞其他文件；记录失败阶段、异常类型、parser fingerprint 和可重试性。
- 元数据或图谱抽取失败时，保留文本节点和向量结果，并将图谱状态标记为 partial；不能让一个 extractor 失败导致整个 source 丢失。
- 所有 ingestion 和 query 记录结构化日志：run_id、source_id、revision_id、generation_id、耗时、候选数量和错误。
- 不在日志中写入完整文档正文、API key 或敏感元数据。

## 11. 测试与验收

基础架构落地后至少需要这些测试：

1. reader contract：JSON/PDF/DOCX/TXT 都能生成同一 `CanonicalDocument` 契约，并保留 locator。
2. deterministic identity：同一 source、revision 和 pipeline 配置生成相同 ID。
3. incremental classification：unchanged/added/changed/reprocess/deleted 分类正确。
4. partial failure：单文件失败不影响上一 active revision。
5. graph lineage：实体和关系能追溯到 source/revision/node。
6. joint retrieval：SQL 硬过滤、向量候选、关键词候选和图谱候选能融合，并返回 citations。
7. recovery：模拟 staging 失败或进程中断后，active generation 仍可加载。

验收不能只跑单元测试：需要用临时 SQLite 和临时 generation 目录，导入至少一份 JSON、一份 PDF、一份 DOCX 和一份 TXT，然后执行一次联合查询并检查来源定位。

## 12. 当前需要在实现阶段确认的事项

以下事项不阻塞本文架构，但会影响依赖和质量：

- 中转站是否同时兼容 OpenAI chat/completions 与 embeddings 接口；若两类接口由不同站点提供，分别配置 API base 和 key。
- 中转站支持的模型名、embedding dimensions、自定义 header、超时和限流策略；默认只假设标准 OpenAI-compatible 请求格式。
- PDF/DOCX 的复杂版面是否需要 LlamaParse；如果不需要，第一阶段优先使用本地 reader。
- 图谱实体 schema：先开放式抽取，还是第一版就限定领域实体类型和关系类型。
- 联合查询的默认权重和是否启用 reranker；这些应通过配置和评估集迭代，不写死在 API 路由中。

## 13. 参考资料

- [LlamaIndex file readers and SimpleDirectoryReader](https://github.com/run-llama/llama_index/blob/main/llama-index-integrations/readers/llama-index-readers-file/README.md)
- [LlamaIndex document management and refresh](https://github.com/run-llama/llama_index/blob/main/docs/src/content/docs/framework/module_guides/indexing/document_management.md)
- [LlamaIndex property graph guide](https://github.com/run-llama/llama_index/blob/main/docs/src/content/docs/framework/module_guides/indexing/lpg_index_guide.md)
- [LlamaIndex metadata extractors](https://github.com/run-llama/llama_index/blob/main/docs/src/content/docs/framework/module_guides/loading/documents_and_nodes/usage_metadata_extractor.md)
- [LlamaIndex hybrid retrieval examples](https://github.com/run-llama/llama_index/blob/main/docs/examples/vector_stores/OpensearchDemo.ipynb)
- [SQLAlchemy 2.x ORM mapping](https://docs.sqlalchemy.org/en/20/orm/declarative_tables.html)
- [SQLAlchemy SQLite dialect](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html)
