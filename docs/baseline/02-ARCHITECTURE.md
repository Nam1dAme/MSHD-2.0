# 02 总体架构与公共契约（增量重构）

> **目录变更说明（v2.0 重构）**　本仓库已按根目录 `architecture_design.md` 重组为 `services/`（六大限界上下文服务包）、`gateways/`（内部/开放双网关）、`web/`（原 `static/`）、`libs/mshd_shared/` 与 `contracts/`，`mshd/` 仅保留兼容启动入口。下表“现有位置”中的旧路径与当前目录的逐项对应关系见 [`docs/architecture/README.md`](../architecture/README.md)；本文其余内容保留为 v1.2 团队基准记录。

## 现有基础及目标
实际上传快照包含 `mshd/`、`static/`、`scripts/`、`tests/`、`docs/`、`evidence/`，不新建前后端工程。Flask同源提供静态页面和REST API，保持表现层、接口层、业务层及持久化层逻辑分离，不要求物理拆分服务。
```mermaid
flowchart TD
 D[官方原始数据] --> T[B:离线转换脚本]
 T --> U[标准化Excel及媒体/来源清单]
 U --> API[Flask Blueprint API]
 W[浏览器 static HTML JS CSS] --> API
 E[外部请求方] --> API
 API --> A[A:编码与接入服务]
 API --> B[B:查询/生命周期/权限/日志]
 A --> R[B:持久化接口]
 B --> R
 R --> DB[(SQLite 持久化目录)]
 R --> V[独立媒体卷]
```
单应用容器运行Waitress，一个应用进程管理定时任务，多个线程访问SQLite；每请求独立连接，启用外键、合理WAL/busy_timeout与短事务，验证并发行为；不把数据库放到网络共享目录。不以课程规模推断性能达标。

## 文件责任与演进
| 现有位置 | 处理/主责 |
|---|---|
| mshd/codec.py、ingest.py、routes/codec_api.py | A保留并完善编码/文件解析及异常；核查实际规则 |
| mshd/routes/reports.py | A负责接入路由，B负责查询/更新/导出等；M0按接口拆分，明确共同文件编辑窗口，避免同时整文件重写 |
| mshd/store.py、schema.sql | B重构数据身份、来源、版本及存储接口；旧数据库先备份，迁移或明确重建测试库 |
| mshd/routes/admin.py | B负责认证、生命周期、日志等业务 |
| mshd/app.py、config.py | A维护应用组装与公共API配置，B接入认证和任务，C协调容器环境；公共变更评审 |
| static/index.html、style.css、js/*、atlas.json、leaflet/ | C保留UI及地图交互，完善真实数据、权限、版本、归档、来源和大屏 |
| scripts/regions.py、map_data.py、samples.py、backup.py | B负责字典/数据/备份；C协助地图；模拟素材脚本仅限夹具 |
| tests/ | A/B各自后端测试，C端到端；共同更新冲突断言 |
| docs/、evidence/ | 保留原型材料，增加正式设计及版本证据，避免覆盖历史 |
| .github/workflows/ci.yml、Dockerfile、compose.yaml | C负责CI、镜像及部署；A/B提供启动、迁移及测试要求 |

新增 `contracts/`（openapi.yaml、data-contract.md、error-contract.md）、`mshd/migrations/`（版本化SQL）、`datasets/`（清单、允许的小样例、独立夹具）、`docs/baseline/`、`docs/adr/`。新增目录以实际必要性为准，保留原仓库布局；不另建frontend/backend空项目。旧文档、README、CONTRIBUTING按真实架构更新，原版本由Git留存。大文件使用合法共享存储或既有LFS；不能把LFS指针当成数据库。

## 概念数据模型（非最终DDL）
- earthquake_event：独立事件ID及跨来源原始事件映射。
- disaster_record：独立主键、36位文本编码、业务身份、事件及来源关联。
- record_version：原始值、单位、时间、版本、状态；同业务更新追加版本而非覆盖。
- source_provenance：机构、URL、原始ID、许可及转换版本；与粗粒度编码分离。
- media_asset：文件存储键、SHA256、MIME、大小、版本关联；实际内容在媒体卷。
- region_dict（可保留现有独立只读区划库）、其他编码字典、import_batch/import_error、retention_policy/lifecycle_log、user/session/operation_log。

SQLite使用TEXT存储36位编码，配合长度和ASCII数字验证；索引按查询场景；独立主键不能只用编码。迁移脚本有版本号、备份/回滚说明及旧库测试；媒体暂存、事务提交与失败补偿防孤立资源。使用参数绑定、外键、稳定分页、唯一约束及原子状态变更；具体Q04身份键与版本顺序评审后实现。

## API契约
先清点现有 `/api/*` 路径、前端调用与测试，尽量兼容；破坏性变更同步前端、文档及回归，不强制改成 `/api/v1`。OpenAPI描述真实路径、方法、Schema、分页、错误码、权限、文件限制、时间与来源字段，健康检查保留 `/api/health`。A负责导入/解码，B负责存储、查询、统计、媒体授权、认证、日志、归档、导出；C维护 `static/js/api.js` 与交互。公共接口先评审后修改，禁止前端直接操作数据库或自行创建第二套业务规则。旧Token需明确迁移为角色认证；若保留外部API Token，必须绑定主体与权限，不允许全局万能Token作为正式登录。

## UI与设计产物
保留原型管理界面并优化，新增或完善登录、两事件切换、综合态势大屏、数据导入/查询、来源追溯、多媒体、历史/归档、字典、日志和Excel导出。原型图、ER及架构SVG可复用，但修改为真实最终设计；优先以导入/解码时序或版本生命周期作为详细设计例子。
