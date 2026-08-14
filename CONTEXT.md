# Cyber Xianren 知识库上下文

本上下文定义知识库后端的领域词汇，避免 API、数据库和 LlamaIndex 实现使用不同名称描述同一概念。

## 知识来源与版本

**Source（来源）**：本地文件系统中的一个可识别文件，是知识库追踪的长期对象。
_Avoid_：文档、文件记录、输入文件（这些词只在非领域语境使用）。

**Revision（修订）**：某个 Source 在特定内容和处理配置下形成的一次可索引版本。
_Avoid_：快照、备份、版本号（它们不能表达处理配置也参与版本身份）。

**Canonical Document（规范文档）**：Reader 将一种文件格式转换后的统一正文、定位信息和原始元数据表示。
_Avoid_：原文件、Document（后者仅在明确指 LlamaIndex 类型时使用）。

**Node（节点）**：从一个 Revision 切分出来、可以被向量检索和引用的最小文本单元。
_Avoid_：Chunk（实现讨论可以使用，但领域记录统一称 Node）。

## 图谱与检索

**Entity（实体）**：图谱中代表人物、组织、地点、概念或其他领域对象的规范化节点。
_Avoid_：关键词、对象、节点（Node 是文本检索单元，两者不同）。

**Relation（关系）**：两个 Entity 之间带有谓词、置信度和来源 Node 的有向事实。
_Avoid_：边（图数据库实现语境可以使用，但领域接口统一称 Relation）。

**Index Generation（索引代次）**：一组可以整体加载的向量、docstore、index store 和图谱持久化文件。
_Avoid_：索引版本、缓存（Generation 是可切换的完整检索状态，不是临时缓存）。

**Joint Query（联合查询）**：同时使用结构化元数据过滤、向量/关键词候选和图谱扩展，并统一排序的查询。
_Avoid_：混合搜索（该词只描述某一种检索实现，不能覆盖 SQL 与图谱）。

**Citation（引用）**：回答或检索结果指向 Source、Revision、Node 及其页码/段落/JSON path 的可验证定位。
_Avoid_：来源链接（本地文件不一定有 URL，引用必须包含内部 lineage）。

