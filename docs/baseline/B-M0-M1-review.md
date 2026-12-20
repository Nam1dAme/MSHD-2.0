# 成员 B 的 M0 评审表与 M1 验收记录

状态为待团队评审。涉及老师区划字典、灾情文字映射、存储读写和接口兼容。关联任务为 B-01 至 B-06、F01/F02/F04/F06/F07/F08、Issue #3/#5/#6/#9。参看区划核查、数据来源清单和 M0 存储设计草稿。保留原型 Flask、SQLite、现有路由与区划数据库。

## 与 A 的架构设计对齐

按本地可读的 `origin/refactor/architecture-alignment` 快照（`b3f03fe`）中的 `architecture_design.md` v2.0、`docs/architecture/README.md` 和实际目录确定代码落点。SQLite 审核工具仍属于离线数据准备，面向应用的实现遵循六个业务域的职责。

| 成员 B 工作 | 约定位置 |
|---|---|
| 行政区划校验、历史映射 | `standard-geo-service/admin_division`，码表放在 `coding_spec` |
| 正式入库、业务身份、历史版本、归档 | `disaster-lifecycle-service/domain_aggregate`、`lifecycle_engine` 及该域迁移。来源追溯和发件箱按评审后的契约落在同一写侧 |
| 事件、专题和统计查询 | `situation-analytics-service/topic_search`，空间查询放在 `spatial_query`。CQRS 读侧通过受评审的事件契约刷新投影 |
| 对外发布及 Excel 导出 | `open-distribution-service/export_worker`，经开放网关暴露 |
| 权限和审计 | `iam-audit-service` 的权限及审计模块 |

设计的目标形态包括分进程微服务、消息队列和冷热存储。A 分支的当前 README 将落地形态定义为单个 Flask/Waitress 进程装配六个服务包与双网关，SQLite 共库，事件总线和独立对象存储列为后续边界。M0/M1 的代码组织按该快照对齐。架构提交 `0caa9d7` 尚未纳入 `B-cyc`。按仓库 AGENTS.md，合入公共架构、修改 DDL/API 或引入独立基础设施须走团队评审。架构文档提到缺失村级码时的前缀降级方案，具体写入哪些补零码及其允许范围仍由 Q01 决定。

| 评审项 | 候选处理 | 需要确认的具体决定 |
|---|---|---|
| Q01 地理及历史 | 采用已逐项对照的区划库。对县、乡、跨县统计保存原始地理范围。样本 `md-early-01` 覆盖玛多县和玛沁县 | A/B 确认字典历史适用范围，以及县级、乡级和跨县统计采用合法专用码还是暂存。跨县累计不得复制为各县独立值 |
| Q02 时间精度 | 保留原始时区、精度、事件时点和统计截至。样本截至 2021-05-22 10 时 | A/B 确认 14 位时间选择、时区、低精度补位策略以及未知时间的拒绝规则 |
| Q03 来源码 | 保留青海省政府通报会和新华社载体、网址与文件哈希 | A/B 确认外部官方来源的三位映射。300 作为讨论项 |
| Q04 记录身份 | 暂存 ID 仅用于溯源及比对。正式迁移保持独立主键、来源及版本关联 | A/B/C 确认业务身份、重复导入、跨源记录区分、冲突返回、并发测试用例及旧库迁移 |
| Q06 指标和单位 | 轻伤 8 人符合人员受伤人数候选。黄河乡房损 625 间保留原单位并暂存 | A/B 确认 202001 对应指标和编码适用范围，明确无可用指标的房屋间数如何保留。C 确认单位展示 |
| Q07 存储和 API | 文字导入输入保持文本 ID 和描述。暂存输出保留原始记录 ID、来源、范围和原始统计时间 | A/B/C 确认来源清单透传字段、导入结果、详情查询契约与兼容方案 |

## 真实文字的离线验证

本地保存的新华社报道 `md-early-01` 从 HTML 正文重新提取为“玛多县、玛沁县，轻伤 8 人”，原始统计时点为 2021-05-22 10 时。用单独的审核库保存并在关闭连接后通过只读 SQLite 重新查询。入库前按 SHA-256 校验每个原始文件。实际结果为 7 个来源文件、31 条暂存观察，其中汶川 19 条、玛多 12 条。

```powershell
python -B scripts/stage_disaster_sources.py tmp/m0-source-review docs/baseline/B-M0-observation-sources.json tmp/m0-source-review/disaster-observations.csv
python -B scripts/check_disaster_staging.py tmp/m0-source-review tmp/m0-source-review/disaster-observations.csv tmp/m1-review.sqlite
```

审核库输出必须是新路径。上述脚本围绕当前项目的 M0/M1 数据检查，正式编码及公开接口由批准后的契约实现。正式 36 位业务记录仍为 0。

## 实际测试与验收门禁

### M1 预验收补充

团队评审尚未开展（用户确认）。本轮用临时目录中的 A 分支快照 `b3f03fe` 验证可执行范围，未将架构重组写入 `B-cyc`。

- **B-04 字典重建**。运行 `python -B scripts/audit_region_workbook.py 'region_code(1) (1).xls' data/regions.db tmp/m1-rebuilt-audit.json --lookup-output tmp/m1-regions-rebuilt.db`，从原 XLS 生成独立查询库。唯一编码 589,096，SQLite `quick_check` 为 `ok`，与现有快照双向差异均为 0。A 快照用 `MSHD_REGIONS_DB` 指向重建库复测，原字典未被替换。
- **B-05 真实记录编码预检**。31 条观察中，8 条只到小时，3 条只到日期，20 条无明示统计截至时间。A 快照的现有查询对 `632626000000`、`632626200000`、`513221000000` 均返回未命中，老师示例村码 `632626200206` 可正常解析。31 个暂存 ID 经 `POST /api/codec/validate` 均被正确识别为非业务编码。正式编码产量为 0，地理、时间、来源和指标映射待评审。
- **B-06 兼容性预检**。安装 A 分支锁定的 `filetype==1.2.0` 到临时依赖目录。A 快照的 `python -B tests/test_system.py` 分别使用原字典和重建字典运行，均为 23 项通过。另以旧版应用写入一条 `TEST_ONLY` 教师示例编码记录，使用 A 快照重新打开同一隔离库，详情返回 HTTP 200，描述保持一致。此检查覆盖现有路由和旧记录读取兼容性，正式的新业务 DDL/API 依然待评审。
- 证据建议：T02-06 保存重建审计 JSON 和只读查询结果，T02-07/08 保存候选记录的原值、统计精度及编码阻塞，T05-03 保存 A 快照两次系统测试与旧库兼容结果。M1 正式迁移、真实记录业务导入、前端和部署验收仍待执行。

### 先前验证

- 临时环境安装项目锁定的五个直接依赖。使用 `PYTHONPATH` 指向 `tmp/m1-deps` 后，`python -B -m unittest discover -s tests -p 'test_*.py' -v` 共 23 项通过，包括 19 个已有应用系统用例及 4 个离线验证用例。新增用例验证来源被改动时拒绝入库、重新打开可查询并且拒绝覆盖既有数据库。
- M0 成员 B 已完成公开资料及缺口记录、老师 XLS 全量核查、设计与契约草稿。仍需 A/B/C 评审及确认 Q01 等隔离规则。本机 GitHub CLI 无法连接服务器查看 Issue，未核实远程批准。
- M1 已核对既有字典，并验证真实来源到暂存查询。公共迁移、正式编码、通过业务路由导入真实资料以及 UI 联调、Compose 与 CI 验收仍待完成。
- 素材证据可按 T02-05/06 保存逐表审计及 SQLite 对比报告，按 T02-07/08 保存同一条原文与暂存结果，按 T05-03 区分离线、原有应用用例和待执行的正式业务闭环。

PR 草案摘要：逐表校验老师区划工作簿，为两次地震文字材料提供可追溯的隔离存储与查询；提交首批正式映射和数据库迁移的评审问题。
