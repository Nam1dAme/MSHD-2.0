# 代码架构与目录说明（对齐 architecture_design.md v2.0）

## 1. 重构目标与落地形态

以 [`architecture_design.md`](../../architecture_design.md) 的 6 个 DDD 限界上下文、CQRS 读写分离、事件驱动与南北向双网关为基准，把原型单包 `mshd/` 拆分为**按限界上下文组织的服务包**，并保留原有全部功能、HTTP 路径、静态资源 URL 与 `python -m mshd [--demo]` 启动方式：

- **服务包**：`services/<service-name>/src/<package>/`，服务目录名与架构文档一致；内部模块目录、文件名与架构文档中的模块名一致（如 `connectors`、`parsers`、`codec`、`coding_spec`、`admin_division`、`domain_aggregate`、`lifecycle_engine`、`topic_search`、`spatial_query`、`export_worker`、`audit_collector`、`auth_token`）。
- **网关层**：`gateways/internal-gateway/` 承担应用装配、CSRF/Origin 防护、Bearer 令牌校验、请求级数据库连接、安全响应头、统一异常与路由注册；`gateways/open-gateway/` 是对外数据输出（`/api/export`）的统一边界。
- **契约先行**：`contracts/openapi.yaml` 描述现有全部 `/api/*` 接口的真实入参、出参与错误结构；路径与原型保持兼容。
- **共享基础设施**：`libs/mshd_shared/` 只放配置、SQLite 连接/写事务/建表、统一时钟、查询列清单与请求解析等与业务无关的代码。
- **前端独立门户**：原 `static/` 迁入 `web/`，Flask 通过 `static_url_path="/static"` 保持浏览器访问路径 `/static/...` 不变；`index.html` 与 ES Modules 无需改动业务逻辑。
- **兼容入口**：`mshd/` 仅保留工作区路径引导、`python -m mshd` 启动兼容层与 `--demo` 演示数据装载。

> 原型阶段采用**模块化单体**部署：一个 Flask/Waitress 进程内装配六个服务包与双网关，共用同一 SQLite 文件与只读区划库 `data/regions.db`。服务包之间只通过对方的接口模块或共享基础设施交互，为后续按架构文档拆分为独立进程、引入事件总线/对象存储保留清晰边界。

## 2. 目录总览

```text
MSHD-2.0/
├── architecture_design.md              # 业务驱动架构设计 v2.0
├── contracts/
│   └── openapi.yaml                    # 现有 HTTP 接口契约
├── services/
│   ├── ingestion-service/
│   │   └── src/ingestion_service/
│   │       ├── api.py                  # POST /api/codec、/api/import、/api/reports
│   │       ├── connectors/file_upload.py
│   │       ├── parsers/{excel_text.py, media.py}
│   │       ├── codec/{__init__.py, engine.py}
│   │       └── orchestrator/batch_orchestrator.py
│   ├── standard-geo-service/
│   │   └── src/standard_geo_service/
│   │       ├── api.py                  # GET /api/config、/api/regions
│   │       ├── coding_spec/rule_book.py
│   │       └── admin_division/region_directory.py
│   ├── disaster-lifecycle-service/
│   │   ├── migrations/001_lifecycle.sql
│   │   └── src/disaster_lifecycle_service/
│   │       ├── api.py                  # /api/reports/<code>、/api/files/<code>、/api/expire
│   │       ├── domain_aggregate/{disaster_record.py, value_objects.py}
│   │       └── lifecycle_engine/retention.py
│   ├── situation-analytics-service/
│   │   └── src/situation_analytics_service/
│   │       ├── api.py                  # GET /api/reports
│   │       ├── topic_search/query.py
│   │       └── spatial_query/map.py
│   ├── open-distribution-service/
│   │   └── src/open_distribution_service/
│   │       ├── api.py                  # GET /api/export
│   │       └── export_worker/exporters/csv_exporter.py
│   └── iam-audit-service/
│       ├── migrations/001_audit.sql
│       └── src/iam_audit_service/
│           ├── api.py                  # GET /api/audit
│           ├── auth_token/bearer.py
│           └── audit_collector/append_only.py
├── gateways/
│   ├── internal-gateway/src/internal_gateway/
│   │   ├── app.py                      # create_app、Waitress main、过期巡检线程
│   │   ├── middleware.py               # 防跨站、令牌校验、g.db、安全头、异常映射
│   │   └── routing.py                  # 蓝图注册、首页、/api/health
│   └── open-gateway/src/open_gateway/
│       └── gateway.py                  # 挂载 open-distribution-service 输出接口
├── web/                                # 前端门户（index.html、js/、leaflet/、atlas.json）
├── libs/mshd_shared/src/mshd_shared/   # config、clock、database、schema、web
├── mshd/                               # 兼容启动包（__init__、__main__、app、seed）
├── data/                               # regions.db（Git LFS）与运行期数据库
├── samples/                            # 官方/演示样例
├── scripts/                            # 启动、备份、建库、打包、文档工具
├── tests/                              # 隔离验收、性能、界面、发布测试
├── docs/                               # baseline/、architecture/ 与历史材料
└── evidence/                           # 原型实测证据
```

## 3. 架构模块 → 代码落点

| 限界上下文 | 架构模块 | 代码落点 |
| :--- | :--- | :--- |
| **ingestion-service** 接入与解码 | `connectors` | `connectors/file_upload.py`（Multipart/ZIP 上传通道） |
| | `parsers` | `parsers/excel_text.py`（CSV/XLS/XLSX）、`parsers/media.py`（图片/音频/视频/其他魔数校验） |
| | `codec` | `codec/engine.py`（结构/时间戳、来源载体、灾种-指标联动、区划快照四级校验 + encode）、`codec/__init__.py`（导出字典快照） |
| | `orchestrator` | `orchestrator/batch_orchestrator.py`（接入 → 校验解码 → 生命周期入库） |
| | `api` | `api.py`（`/api/codec`、`/api/import`、POST `/api/reports`） |
| **standard-geo-service** 编码标准与空间基准 | `coding_spec` | `coding_spec/rule_book.py`（来源码/载体码/五大类-子类-指标字典、`MSHD_EXTRA_SOURCES` 扩展来源） |
| | `admin_division` | `admin_division/region_directory.py`（数字前缀/中文地名检索 LRU 缓存、12 位地理码定位） |
| | `api` | `api.py`（`/api/config`、`/api/regions`） |
| **disaster-lifecycle-service** 全周期治理 | `domain_aggregate` | `domain_aggregate/disaster_record.py`（整批原子写入、幂等主键冲突、修订/删除、空间范围）、`value_objects.py`（描述与坐标半径校验） |
| | `lifecycle_engine` | `lifecycle_engine/retention.py`（按保留天数淘汰 + 过期审计裁剪） |
| | `api` + `migrations` | `api.py`（`/api/reports/<code>`、`/api/files/<code>`、`/api/expire`）、`migrations/001_lifecycle.sql` |
| **situation-analytics-service** 态势与空间可视化 | `topic_search` | `topic_search/query.py`（统一筛选 `predicate`、统计分组、分页明细） |
| | `spatial_query` | `spatial_query/map.py`（按位置聚合地图点位，翻页稳定） |
| | `api` | `api.py`（GET `/api/reports`） |
| **open-distribution-service** 开放分发 | `export_worker` | `export_worker/exporters/csv_exporter.py`（UTF-8 BOM、防公式注入） |
| | `api` | `api.py`（GET `/api/export`，经开放网关挂载） |
| **iam-audit-service** 身份与审计 | `auth_token` | `auth_token/bearer.py`（常量时间 Bearer 校验） |
| | `audit_collector` | `audit_collector/append_only.py`（审计追加写与最近 100 条检索） |
| | `api` + `migrations` | `api.py`（GET `/api/audit`）、`migrations/001_audit.sql` |
| **内部应用网关** | 认证路由 / 安全边界 | `gateways/internal-gateway/`（`app.py`、`middleware.py`、`routing.py`） |
| **外部开放网关** | 外部请求边界 | `gateways/open-gateway/gateway.py` |
| **PortalUI** | 可视化门户 | `web/`（`index.html`、`js/main.js` 等 ES Modules、`leaflet/`、`atlas.json`） |
| **契约** | API 契约 | `contracts/openapi.yaml` |

## 4. 依赖规则

1. `codec/`、`domain_aggregate/`、`value_objects.py` 等核心模块不导入 Flask/Werkzeug；解码核心只依赖 `standard_geo_service` 的字典与区划目录快照，便于纯内存单测。
2. 服务之间不直接相互导入内部实现细节：
   - `ingestion-service` 通过 `orchestrator` 调用 `disaster-lifecycle-service` 的聚合根入库（拆分为独立进程后替换为发布 `DisasterDecodedEvent`）；
   - `open-distribution-service` 调用 `situation-analytics-service` 的只读查询（拆分为独立进程后改为防腐层客户端）。
3. `gateways/` 是唯一挂载 Flask 蓝图与统一请求治理的层；`mshd/` 不包含业务代码，只做兼容与装配引导。
4. `libs/mshd_shared/` 不得包含任何业务规则（如编码字典、灾情字段校验）。
5. 每个服务的 DDL 在各自 `migrations/` 目录，启动时由 `internal-gateway/app.py` 统一执行；拆分为独立库后只需替换连接配置。

## 5. 架构设计中尚未在原型落地的模块

下列模块属于架构设计的后续演进方向，当前原型没有对应业务逻辑，因此**不建空目录/空壳文件**，在后续迭代中按目录规划补齐：

| 服务 | 规划模块 | 演进内容 |
| :--- | :--- | :--- |
| ingestion-service | `ports/`、`adapters/`、`media_staging/`、`batch_report/` | 远程标准快照同步、对象存储暂存与补偿、批次错误报告、事件总线投递 |
| standard-geo-service | `spatial_geocoder/` | 12 位区划码 → 中心点经纬度 / GeoJSON 边界服务 |
| disaster-lifecycle-service | `lineage_tracker/`、`outbox_publisher/`、状态机策略 | 历史版本链、数据血缘图、事务发件箱、热/温/冷分级迁移 |
| situation-analytics-service | `event_projector/`、`realtime_push/` | CQRS 事件投影、WebSocket/SSE 实时推送 |
| open-distribution-service | `acl_translator/`、`guard_chain/`、`webhook_dispatcher/` | 防腐层、租户验签/限流/脱敏责任链、Webhook 订阅分发、Excel/GeoJSON 导出 |
| iam-audit-service | `policy_rbac/` | RBAC 角色权限与行政区划数据域授权 |
| 基础设施 | `contracts/events/`、`infra/` | 事件 Schema、Kafka/PostGIS/对象存储编排、Docker Compose |

## 6. 扩展新能力时放哪里

- 新数据源/上传方式 → `services/ingestion-service/.../connectors/` 新增通道并在 `orchestrator` 调用；
- 新载体格式 → `services/ingestion-service/.../parsers/` 新增解析器并登记到 `connectors/file_upload.py`；
- 新灾种指标/来源码 → 只改 `services/standard-geo-service/.../coding_spec/rule_book.py` 或通过 `MSHD_EXTRA_SOURCES` 扩展，编解码核心无需改动；
- 新的查询筛选/统计 → `services/situation-analytics-service/.../topic_search/query.py` 与 `spatial_query/map.py`；
- 新导出格式 → `services/open-distribution-service/.../export_worker/exporters/` 新增导出器（如 Excel/GeoJSON）；
- 新接口路径 → 对应服务的 `api.py` 蓝图，并在 `gateways/internal-gateway/routing.py`（或开放网关 `gateway.py`）注册；
- 接口变更 → 先更新 `contracts/openapi.yaml`，再同步路由、前端与 `tests/test_system.py`。

## 7. 验证方式

```bash
python -B tests/test_system.py   # 19 组隔离后端验收（导入/导出/事务/权限/地图/回归）
python -B tests/perf.py          # 性能基准（输出 tmp/perf.json）
node --check web/js/main.js      # 前端入口语法检查
python -B -m mshd --demo         # 演示模式启动，浏览器访问 http://127.0.0.1:8066/
```
