# MSHD2.0 多源异构灾情数据一体化编码管理系统 — 纯业务驱动软件架构设计（v2.0）

> **设计原则**：本版架构**完全剥离团队人数与人员分工约束**，纯粹从《多源异构灾情数据的一体化编码管理 - MSHD2.0》的业务本质出发，遵循 **领域驱动设计（DDD 限界上下文）**、**读写职责分离（CQRS）** 与 **事件驱动架构（EDA）**，让每一个服务的边界、每一个模块的拆分、每一种代码组织模式都严格服务于真实地震应急业务需求。

---

MSHD-2.0/
├── contracts/        # 事件 Schema / OpenAPI / 编码规则契约（唯一事实源）
├── services/         # 6 大 DDD 限界上下文，与架构文档一一对应
│   ├── ingestion-service/            # 1 接入与解码
│   ├── standard-geo-service/         # 2 编码标准与空间基准
│   ├── disaster-lifecycle-service/   # 3 灾情全周期治理
│   ├── situation-analytics-service/  # 4 态势感知与空间可视化
│   ├── open-distribution-service/    # 5 开放共享与分发
│   └── iam-audit-service/            # 6 身份权限与全局审计
├── gateways/         # internal-gateway（内部） + open-gateway（外部）
├── web/              # 应急指挥可视化门户（专题/大屏/GIS）
├── libs/             # contracts 生成物、可观测性、鉴权客户端、testkit
├── data/             # 只读权威基准：standards / divisions / geo / samples
├── infra/            # compose、kafka、postgres、对象存储桶、监控
├── scripts/          # 初始化、契约代码生成、读模型重建、死信重放
├── tests/            # contract / e2e / performance / resilience
└── docs/             # architecture、adr、runbooks、onboarding

---

## 一、从需求文档提炼出的 6 大核心业务驱动力（Architectural Drivers）

重读项目需求文档，MSHD2.0 绝不是一个简单的“文件上传增删改查后台”，其真实的业务驱动力如下：

1. **多源异构与持续扩展的接入压力**
   - 数据源涵盖：业务报送、泛在感知（互联网/通信/电力/交通）、舆情感知、承载体基础数据，且**未来持续扩展新数据源**；
   - 输入通道多元：既有**接口实时输入**，也有 **Excel 表格、外部数据库读取、图片/音频/视频批量接入**。
2. **极端潮汐流量与实时动态性**
   - 平时低频静默，强震发生后黄金 72 小时出现**百倍级多模态并发写入洪峰**，且需求明确要求利用**“实时动态管理技术”**及时反映灾情演进。
3. **36 位编码到空间语义的鸿沟**
   - 原始编码前 12 位只是省-市-县-乡-村行政区划数字代码（且跨年代地震如 2008 汶川与 2021 玛多存在历史区划变迁），但可视化末端却需要**五级行政归属 + GIS 地图空间经纬度落点与区域边界叠加**。
4. **时效性驱动的全生命周期分级治理**
   - 需求明确规定：**“依据数据的时效性进行数据存储，随着时间的延续，实现新数据存储、旧数据淘汰”**——不同灾种（如初期伤亡快报 vs 房屋损毁评估）时效窗口不同，要求系统具备热、温、冷分级存储与动态淘汰机制。
5. **高并发多维态势可视化与故障强隔离**
   - 指挥端需按五大灾种（震情、伤亡、房屋、生命线、次生灾害）实时检索、统计图表展示与 GIS 空间态势渲染；任何接入端的大文件解析异常或外部系统刷接口，**绝不能影响核心灾情库与应急指挥大屏**。
6. **标准化对外数据开放与输出**
   - 当外界发出数据请求时，系统需安全、受控、稳定地将目标灾情数据（结构化语义数据、标准编码数据或离线导出包）输出给请求方。

---

## 二、宏观架构优化：6 大业务域微服务 + 事件驱动 + CQRS

摆脱人员分工束缚后，我们将上一版存在耦合的地方彻底理顺：
- **拆分“字典空间基准”与“身份安全”**：编码规范与 12 位空间地理基准是核心业务支撑域，不应与用户登录权限混为一谈；
- **引入事件总线（Event Bus）解耦“接入”与“入库”**：用异步事件削峰填谷替代同步阻塞直推，扛住震后突发洪峰；
- **引入 CQRS 拆分“灾情生命周期写治理”与“态势/GIS 高并发读”**：让严谨的事务状态机与高频的地图空间聚合互不干扰；
- **独立多模态对象存储与冷热分层体系**：匹配“按时效存储与淘汰”与音视频流式访问需求。

### 宏观架构全景图

```mermaid
flowchart TD
    subgraph Sources["多源数据输入侧 & 展现消费侧"]
        PushSrc["实时报送/泛在感知系统 (API/Webhook推送)"]
        FileSrc["批量文件/外部库数据源 (Excel/图音视频/DB)"]
        PortalUI["应急指挥可视化门户 (五类专题列表 / 统计大屏 / GIS态势图)"]
        ThirdParty["外部数据请求方 (兄弟应急系统 / 科研平台)"]
    end

    subgraph Gateways["南北向双网关层 (流量与安全边界隔离)"]
        InternalGW["内部应用网关 (认证路由 / WebSocket长连接 / 流式上传)"]
        OpenGW["外部开放网关 (API Key验签 / 租户配额限流 / 防护)"]
    end

    subgraph CoreServices["核心业务微服务集群 (6大DDD限界上下文)"]
        S1["1. 多源数据接入与解码服务 (ingestion-service)"]
        S2["2. 编码标准与空间基准服务 (standard-geo-service)"]
        S3["3. 灾情全周期核心治理服务 (disaster-lifecycle-service)"]
        S4["4. 态势感知与空间可视化服务 (situation-analytics-service)"]
        S5["5. 开放数据共享与分发服务 (open-distribution-service)"]
        S6["6. 身份权限与全局审计服务 (iam-audit-service)"]
    end

    subgraph Backbone["异步事件中枢 & 多模态分层存储"]
        MQ["领域事件总线 Event Bus (Kafka / RabbitMQ)"]
        ObjStore["多模态对象存储 (热存储媒资 + 冷归档媒资)"]
        WriteDB["核心灾情事务库 + 历史版本库 + 冷归档库"]
        ReadDB["GIS空间索引与多维统计读库 + 内存高速缓存"]
        MetaDB["编码标准与五级空间地理库 / 安全审计库"]
    end

    PushSrc --> InternalGW
    FileSrc --> InternalGW
    PortalUI <-->|"REST + WebSocket/SSE实时推送"| InternalGW
    ThirdParty --> OpenGW

    InternalGW --> S1
    InternalGW --> S3
    InternalGW --> S4
    InternalGW --> S6
    OpenGW --> S5

    S1 -->|"同步/本地缓存查码表与空间编码"| S2
    S1 -->|"流式写入/暂存转正"| ObjStore
    S1 -->|"发布: 标准化灾情已解码事件"| MQ

    MQ -->|"消费: 幂等去重与事务入库"| S3
    S3 -->|"读写核心状态与冷热分层"| WriteDB
    S3 -->|"冷归档联动生命周期"| ObjStore
    S3 -->|"发布: 灾情新增/版本演进/失效/淘汰事件"| MQ

    MQ -->|"消费: 实时构建空间与统计读模型"| S4
    S4 -->|"空间聚合与亚秒级检索"| ReadDB
    S4 -->|"查询区划边界GeoJSON"| S2
    S4 -->|"重特大灾情毫秒级推送"| InternalGW

    S5 -->|"防腐层只读查询"| S4
    S5 -->|"精确单据/历史溯源查询"| S3
    S5 -->|"生成媒资临时签名URL"| ObjStore

    S2 --> MetaDB
    S6 --> MetaDB
    MQ -->|"消费: 全链路业务审计事件"| S6
```

---

## 三、六大微服务深度设计（职责、Motivation、内部模块与实现模式）

---

### 微服务 1：多源数据接入与解码服务（`ingestion-service`）

#### 1. 核心业务职责
- 统一承接三大类输入通道：**批量文件导入**（Excel、图像、音频、视频、ZIP 归档）、**外部数据源拉取**（如需求第 6 页提到的直连外部数据库表读取）、**开放上报接口实时推送**（泛在感知/舆情 JSON 流）；
- 执行 **36 位一体化编码** 的多级语法、语义、跨字段联动与载体文件真实性校验，完成语义解码；
- 协调多媒体大文件的流式暂存、内容哈希（SHA-256）去重与对象存储转正；
- 管理接入批次状态，隔离异常脏数据并输出**结构化导入错误报告**；将合法解码记录投递至领域事件总线（支持小批量同步回执与大批量异步削峰）。

#### 2. 划分动机（Business Motivation）
- **异构解析的故障隔离**：解压大型音视频包、解析非标 Excel、拉取外部异构库最容易引发内存暴涨或解析器异常，独立成无状态计算服务，挂掉可秒级重启，绝不波及核心灾情库与指挥大屏。
- **震后写入洪峰弹性扩缩容**：强震后多源上报骤增时，可单独横向扩容接入节点并依托事件总线削峰填谷。
- **隔离最频繁的业务变化点**：未来新增“无人机回传”、“微博舆情流”、“通信基站退服感知接口”，只需在本服务挂载新连接器插件，下游核心服务零感知。

#### 3. 内部模块化划分与微观实现模式

```mermaid
flowchart LR
    subgraph Connectors["connectors 接入通道模块 (微内核层1)"]
        C1["FileUploadConnector (Multipart/ZIP)"]
        C2["ExternalDbPullConnector (JDBC/DB抽取)"]
        C3["RealtimePushConnector (Webhook/流接口)"]
    end

    subgraph Parsers["parsers 载体解析模块 (微内核层2)"]
        P1["ExcelTextParser"]
        P2["ImageMediaParser"]
        P3["AudioMediaParser"]
        P4["VideoMediaParser"]
    end

    ORCH["orchestrator 批次编排与错误报告内核"]

    subgraph CodecCore["codec 36位校验解码引擎 (整洁核心: 管道-过滤器)"]
        F1["1. 文本清洗与防科学计数法 Filter"] --> F2["2. 36位结构与时间戳合法性 Filter"]
        F2 --> F3["3. 编码标准与区划快照校验 Filter"]
        F3 --> F4["4. 灾种-指标联动与载体MIME一致性 Filter"]
        F4 --> F5["5. 标准领域事件解码组装器 Decoder"]
    end

    subgraph OutboundPorts["ports 外部基础设施端口 (六边形适配器)"]
        PortStd["StandardSnapshotPort (本地内存同步标准与区划树)"]
        PortObj["MediaObjectPort (流式写入对象存储暂存桶)"]
        PortBus["EventPublishPort (投递标准化灾情事件至MQ)"]
    end

    Connectors --> ORCH
    ORCH <--> Parsers
    ORCH --> F1
    F5 --> ORCH
    F3 -.-> PortStd
    ORCH -.-> PortObj
    ORCH -.-> PortBus
```

| 内部模块 | 职责 | 代码组织 / 实现模式 | 选型理由 |
| :--- | :--- | :--- | :--- |
| **`connectors` + `parsers`** | 多渠道接入 + 多载体格式拆解 | **双层微内核插件架构（Microkernel）** | 把“数据从哪来（文件/外部DB/实时流）”与“数据是什么载体（Excel/图/音/视频）”正交拆成两类插件接口，组合复用度极高，扩展新源零侵入。 |
| **`codec`** | 36 位码多级校验与解码 | **管道-过滤器（Pipe & Filter）+ 整洁核心** | 零外部 IO 框架污染的纯内存流水线；通过订阅服务 2 的字典版本快照在本地内存查表，消除逐行跨服务 RPC 的 N+1 性能瓶颈，单机可达十万条/秒解码吞吐。 |
| **`media_staging`** | 媒资流式上传、Magic Bytes 校验、哈希去重与清理 | **流式处理 + 暂存补偿模式（Staging & Saga）** | 大视频不进内存直接流式写对象存储 `staging` 前缀；若校验不通过或事件投递失败，自动触发补偿清理，杜绝孤儿文件。 |
| **`batch_report`** | 批次进度追踪、行级异常隔离、错误报告导出 | **聚合组装器 + 状态追踪模式** | 确保“部分成功（Partial Success）”：1000 条中错 5 条不阻断其余 995 条流转，同时精确记录错误码、定位（行号/文件名）与修复建议。 |
| **`ports & adapters`** | 对接字典快照、对象存储、事件总线 | **六边形架构（Ports & Adapters）** | 将外部中间件全部隔离在适配器外，核心解码与编排逻辑可 100% 脱离网络和中间件独立测试。 |

---

### 微服务 2：编码标准与空间基准服务（`standard-geo-service`）

#### 1. 核心业务职责
- 权威管理 MSHD2.0 **一体化编码标准元数据**：来源码（大类/子类）、载体码、灾情码（五大类-子类-灾情指标的**合法联动规则矩阵**）及编码规范版本演进；
- 权威管理 **12 位国家五级行政区划代码树**（省-市-县-乡镇-行政村），并兼容历史区划代码映射（例如兼容 2008 年与 2021 年间的撤县设区代码变更）；
- 提供 **空间地理基准映射（Geo-Coding）**：将 12 位行政区划码解析为标准中心点经纬度（`lng, lat`）、行政区划层级路径及多边形空间边界（GeoJSON），弥补 36 位编码不含经纬度、无法直接在 GIS 上画点的业务断层。

#### 2. 划分动机（Business Motivation）
- **消除领域污染**：编码规范与空间地理基准是防灾减灾的核心领域知识库，与“用户登录鉴权”风马牛不相及，必须独立建域。
- **跨年代与多服务共享基准**：接入解码需要它校验 12 位地理码与灾种联动规则；GIS 态势服务需要它的行政边界 GeoJSON 做空间渲染与下钻；独立维护并支持规则版本快照广播，可保证全系统口径绝对一致。

#### 3. 内部模块化划分与微观实现模式
- **`coding_spec`（编码规范与联动规则模块）**：采用 **元数据驱动 / 规则表模式（Metadata-Driven）**，将“灾情大类 → 允许的子类 → 允许的指标代码及量纲单位”建模为可配置规则树，新增灾种指标无需改代码，发布新版本快照即自动同步至 `ingestion-service`。
- **`admin_division`（五级行政区划与历史映射模块）**：采用 **前缀树（Trie / 层级树）+ 多级缓存模式**，支持按 2/4/6/9/12 位前缀极速匹配（当部分泛在感知数据村级码缺失补 `000` 时，能智能降级定位到乡镇/县区级而不丢失数据——直接呼应需求第 1 页“部分数据维度缺失导致无法综合利用”的痛点！）。
- **`spatial_geocoder`（空间坐标与边界模块）**：采用 **经典分层 + 空间缓存查询模式**，提供区划码到经纬度及 GeoJSON 边界的高速映射。

---

### 微服务 3：灾情全周期核心治理服务（`disaster-lifecycle-service`）

#### 1. 核心业务职责
- 消费标准化灾情事件，作为全系统灾情数据的 **唯一事实来源（Command 侧核心写库）**；
- 执行 **幂等去重、多源冲突合并与历史版本演进**（同一 36 位 ID 重复投递自动幂等吸收；同一地点同一灾情指标数值随救援深入发生更新时，生成不可篡改的历史版本链）；
- 执行 **基于时效性的全生命周期动态管理与分级存储**（需求核心要求：新数据热存储 → 超时效转失效温存储 → 应急期结束或淘汰阈值触发冷归档存储与主库瘦身）；
- 维护 **全链路数据血缘追溯（Data Lineage）**：从当前灾情记录一键回溯至原始上报来源、接入批次、原始载体文件与历次修订记录。

#### 2. 划分动机（Business Motivation）
- **强事务聚合边界（DDD 核心域）**：灾情主实体、去重锁、版本快照链、生命周期状态、数据血缘必须在**同一个本地强事务**中推进，放在同一限界上下文内才能保证绝对的数据一致性。
- **写治理与高并发读隔离**：剥离大屏高频查询压力，让核心服务专注于数据准确性、时效淘汰调度与冷热分层迁移。

#### 3. 内部模块化划分与微观实现模式

```mermaid
stateDiagram-v2
    [*] --> HOT_ACTIVE: 解码事件消费入库 (热存储层)
    HOT_ACTIVE --> HOT_ACTIVE: 最新进展更新 (生成 v2..vN 历史版本快照)
    HOT_ACTIVE --> WARM_EXPIRED: 触发灾种时效策略阈值 / 人工核实失效 (温存储层)
    WARM_EXPIRED --> HOT_ACTIVE: 权威复核重新激活
    WARM_EXPIRED --> COLD_ARCHIVED: 淘汰周期到达自动迁移冷库并清理热索引 (冷归档层)
    HOT_ACTIVE --> COLD_ARCHIVED: 地震应急响应终止整体归档
```

| 内部模块 | 职责 | 代码组织 / 实现模式 | 选型理由 |
| :--- | :--- | :--- | :--- |
| **`domain_aggregate`** | 灾情核心实体、幂等合并、历史版本链维护 | **DDD 充血领域模型（Aggregate Root）** | 业务规则（何为重复、何时产生新版本、版本差异计算）内聚在 `DisasterRecord` 聚合根内部，避免贫血模型导致逻辑散落。 |
| **`lifecycle_engine`** | 有效/失效/归档流转与定时淘汰迁移 | **有限状态机（State Machine）+ 策略模式（`TimelinessPolicy`）** | 不同灾种时效不同（如余震/通信中断快报时效为小时级，房屋结构破坏评估时效为周/月级），用策略模式配置各灾种时效规则，由状态机统一驱动状态迁跃与冷热库迁移。 |
| **`lineage_tracker`** | 数据来源、导入批次、变更链路追溯 | **事件溯源轻量变体（Audit Trail / Lineage Graph）** | 以追加写（Append-only）方式记录每条数据的来源凭证与演化轨迹，天然防篡改。 |
| **`outbox_publisher`** | 数据库状态变更与领域事件可靠同步 | **事务发件箱模式（Transactional Outbox）** | 将“业务表更新”与“待发领域事件”写进同一数据库事务，再异步投递至事件总线，100% 解决“写库成功但发消息失败”的双写不一致顽疾。 |

---

### 微服务 4：态势感知与空间可视化服务（`situation-analytics-service`）

#### 1. 核心业务职责
- 作为 **CQRS 的查询与分析侧（Query 侧）**，订阅 `disaster-lifecycle-service` 发布的灾情新增、更新、失效、淘汰事件，实时维护面向展示优化的多维读模型与空间索引；
- 支撑需求第 7 页的 **五大灾情专题分类检索**（震情、人员伤亡及失踪、房屋破坏、生命线工程、次生灾害）及全文/多条件组合筛选；
- 支撑 **GIS 空间态势地图**（震中烈度影响圈计算、省/市/县/乡/村五级空间聚合下钻、空间框选统计、点击点位调阅现场图片/音频/视频）；
- 提供 **实时动态态势推送**（通过 WebSocket / SSE 将新接入的高等级伤亡或次生灾害毫秒级推送到大屏动态刷新）。

#### 2. 划分动机（Business Motivation）
- **读写彻底解耦**：大屏统计与 GIS 空间框选需要空间索引（如 PostGIS / R-Tree）和预聚合宽表，与核心写库的三范式事务模型完全不同；拆出独立读服务后，哪怕上千个终端同时刷新地图，核心入库链路也稳如泰山。
- **贴合“实时动态管理”**：事件驱动投影 + 主动推送通道，让系统从“死板的静态报表库”真正变成“实时动态应急态势平台”。

#### 3. 内部模块化划分与微观实现模式
- **`event_projector`（读模型事件投影器）**：采用 **CQRS 事件投影模式（Projector）**，收到新增/更新事件即增量刷新大屏统计缓存与空间宽表；收到“旧数据失效/淘汰事件”即自动从实时态势视图中摘除，保证大屏只展示当前时效内的有效灾情。
- **`spatial_query`（GIS 空间检索与聚合模块）**：采用 **空间索引仓储分层模式**，专门处理按行政区划层级聚合、震中半径缓冲圈查询、图层叠加查询。
- **`topic_search`（五类专题检索与多维统计模块）**：采用 **查询对象模式（Specification / Query Builder）**，灵活组装多条件分页检索与图表交叉聚合。
- **`realtime_push`（实时态势推送模块）**：采用 **发布-订阅 / Hub 模式（WebSocket / SSE）**，按客户端当前关注的震区推送增量灾情卡片。

---

### 微服务 5：开放数据共享与分发服务（`open-distribution-service`）

#### 1. 核心业务职责
- 落实需求核心闭环：**“当外界发出数据请求时，从管理系统中获取目标数据，并通过接口发送给请求方”** 以及 **“必要的输出”**；
- 提供面向外部系统的标准化 **OpenAPI 查询服务**（支持输出“解码后的标准语义 JSON”或“原始 36 位一体化编码标准格式”）；
- 提供 **多格式大数据量离线导出能力**（Excel 报表、CSV、供第三方 GIS 使用的 GeoJSON，以及关联音视频媒资的临时签名下载链接）；
- 支持 **事件订阅分发（Webhook）**：允许下游救援调度系统订阅特定区域或特定灾种（如“生命线-交通中断”），有新灾情自动外呼推送。

#### 2. 划分动机（Business Motivation）
- **外部爆炸半径隔离（Blast Radius Isolation）**：外部系统请求频率不可控，独立部署并配专属开放网关限流，即使外部请求打满也不会影响内部指挥人员使用大屏。
- **契约防腐与数据脱敏**：内部模型随业务迭代升级时，通过本服务保持对外接口协议长期稳定，并按外部调用方授权级别执行字段脱敏（如村级精确坐标模糊化或敏感来源隐匿）。

#### 3. 内部模块化划分与微观实现模式
- **`acl_translator`（外部协议防腐层）**：采用 **防腐层模式（Anti-Corruption Layer, ACL）**，隔离内部模型与外部公开契约。
- **`guard_chain`（外部接入治理链）**：采用 **责任链模式（Chain of Responsibility）**，依次执行：`租户验签` ➔ `授权范围过滤` ➔ `令牌桶限流` ➔ `敏感字段脱敏` ➔ `调用计量日志`。
- **`export_worker`（异步流式导出引擎）**：采用 **策略模式（`ExcelExporter` / `CsvExporter` / `GeoJsonExporter`）+ 异步任务流式生成**，防止导出十万条灾情时阻塞接口或撑爆内存。

---

### 微服务 6：身份权限与全局审计服务（`iam-audit-service`）

#### 1. 核心业务职责
- 管理内部用户、外部接入应用凭证（AppKey/Secret）、统一身份认证（JWT / OAuth2）；
- 提供 **RBAC（角色权限）+ 数据域权限（按行政区划管辖范围授权）** 校验模型；
- 异步收集并不可篡改地归档全系统关键行为审计日志（谁接入了数据、谁人工干预了时效状态、哪个外部机构拉取了哪些灾情）。

#### 2. 划分动机（Business Motivation）
- 典型的 **安全通用支撑域（Generic Subdomain）**，独立收敛后为南北向双网关和所有业务微服务提供统一安全底座，满足国家应急管理系统的合规可审计要求。

#### 3. 内部模块化划分与微观实现模式
- **`auth_token` & `policy_rbac`**：采用 **经典三层架构**（规则极其稳定明确，直截了当最安全）。
- **`audit_collector`**：采用 **事件消费者 + 只追加存储模式（Append-Only Log）**，消费事件总线上的审计事件批量落库，对主业务链路零性能损耗。

---

## 四、核心业务闭环全景流转时序（端到端异步高可靠链路）

```mermaid
sequenceDiagram
    participant Src as 多源上报方 (文件/DB/感知API)
    participant Ing as 1. ingestion-service
    participant Std as 2. standard-geo-service
    participant Obj as 多模态对象存储
    participant MQ as 领域事件总线 (Event Bus)
    participant Life as 3. disaster-lifecycle-service
    participant Sit as 4. situation-analytics-service
    participant UI as 应急指挥大屏 / GIS
    participant Open as 5. open-distribution-service

    Note over Ing,Std: 启动及规则变更时，同步36位编码规则树与12位空间区划快照至本地内存
    Src->>Ing: 输入编码灾情 (Excel / 图音视频 / 实时上报流)
    Ing->>Ing: 微内核插件提取 + codec管道校验解码 (纳秒/微秒级内存查表)
    opt 载体为图片/音频/视频
        Ing->>Obj: 流式写入媒资对象并校验文件头与SHA-256
    end
    alt 存在格式或语义错误
        Ing-->>Src: 隔离异常条目，即时生成/更新批次结构化错误报告
    end
    Ing->>MQ: 投递标准化事件 DisasterDecodedEvent (含空间坐标与媒资URI)

    MQ->>Life: 异步消费入库 (削峰填谷)
    Life->>Life: 聚合根幂等查重 + 生成历史版本链 + 绑定灾种时效策略 + 记录血缘
    Life->>MQ: 事务发件箱可靠发布 DisasterActiveEvent

    par 实时态势更新与外部订阅分发
        MQ->>Sit: 投影更新GIS空间索引与五类专题聚合读模型
        Sit-->>UI: WebSocket/SSE 毫秒级推送增量灾情至GIS大屏闪烁展示
    and 外部共享输出
        Open->>Sit: 外部系统请求数据时，经防腐层与限流脱敏后高速查询输出
    end

    Note over Life,Obj: 时效巡检引擎持续运行：超期数据转 WARM_EXPIRED -> 淘汰归档至 COLD_ARCHIVED，并通知 Sit 从实时态势图摘除
```

---

## 五、全系统“微服务 → 模块 → 代码实现模式”总表（架构设计速查）

| 微服务（限界上下文） | 核心业务定位 | 内部模块划分 | 选用的代码组织 / 设计模式 | 为什么不选其他模式？ |
| :--- | :--- | :--- | :--- | :--- |
| **1. `ingestion-service`** | 多源接入、36位校验解码、媒资暂存、错误报告 | `connectors`, `parsers`, `codec`, `media_staging`, `batch_report`, `ports` | **双层微内核插件 + 管道-过滤器 + 六边形整洁内核 + 暂存补偿** | 输入源和载体格式变化最剧烈，微内核+管道能做到极致热插拔与高吞吐单测 |
| **2. `standard-geo-service`** | 36位规范码表、12位五级区划树、历史兼容、GIS空间地理编码 | `coding_spec`, `admin_division`, `spatial_geocoder` | **元数据规则表驱动 + 前缀树（Trie）多级缓存 + 经典分层** | 读多写极少且具层级树特征，前缀树能优雅解决“村级码缺失智能降级定位”痛点 |
| **3. `disaster-lifecycle-service`** | 灾情唯一事实库、去重与版本链、时效性分级存储与淘汰、数据血缘 | `domain_aggregate`, `lifecycle_engine`, `lineage_tracker`, `outbox_publisher` | **DDD 充血聚合根 + 有限状态机 + 时效策略模式 + 事务发件箱** | 状态流转与一致性要求极严，充血模型+状态机+发件箱可杜绝脏状态与双写丢失 |
| **4. `situation-analytics-service`** | 五类专题检索、大屏多维统计、GIS空间聚合、实时态势推送 | `event_projector`, `spatial_query`, `topic_search`, `realtime_push` | **CQRS 事件投影器 + 空间索引仓储 + WebSocket/SSE 发布订阅** | 纯高并发读与实时推送场景，读写分离投影比在事务库上硬跑 `JOIN` 快一个数量级 |
| **5. `open-distribution-service`** | 外部系统数据请求接口、多格式流式导出、Webhook订阅推送 | `acl_translator`, `guard_chain`, `export_worker`, `webhook_dispatcher` | **防腐层（ACL）+ 责任链拦截 + 导出策略模式** | 对外契约需长期稳定且防外部流量冲击，防腐层+责任链是边界治理最优解 |
| **6. `iam-audit-service`** | 认证授权、行政区划数据权限、全链路不可篡改审计 | `auth_token`, `policy_rbac`, `audit_collector` | **经典三层架构 + 异步事件追加写（Append-Only）** | 安全基础域逻辑固定，拒绝花哨微内核，越简单直接越不容易出安全漏洞 |




