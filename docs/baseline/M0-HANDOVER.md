# M0 原型接管记录

2026-12-17 · [原型标签 prototype-99880d1](https://github.com/Nam1dAme/MSHD-2.0/tree/prototype-99880d1) · `99880d14e5409d23161e54fd1b32733034d65a56`

本次范围为仓库初始化、基准文档、协作配置和隔离验证。保留原型代码与提交历史。v1.2 的需求、设计及 [Q01–Q10](00-PROJECT-BASELINE.md) 由团队对照实际实现逐项评审。尚未冻结公共契约或通过 [M0 验收](04-TEAM-PLAN.md)。

## 首批任务

[初始化 PR #10](https://github.com/Nam1dAme/MSHD-2.0/pull/10) · [任务清单](https://github.com/users/Nam1dAme/projects/1/views/1) · [团队看板](https://github.com/users/Nam1dAme/projects/1/views/2)

看板仅对获授权的成员开放。请用对应 GitHub 账号接受仓库和看板邀请，核对 Assignees、Milestone、Priority 和 Status。

[Milestones](https://github.com/Nam1dAme/MSHD-2.0/milestones) 按 [所有者指引](OWNER-SETUP.md) 命名，用 M0–M4 对应 [团队计划](04-TEAM-PLAN.md) 的同编号阶段。角色见 [A](MEMBER-A.md)、[B](MEMBER-B.md)、[C](MEMBER-C.md)。优先级为建议，P0 优先解除依赖，P1 可并行启动。实际分配和状态以 GitHub 为准。

| Issue | 负责 | 交付 | 优先级 |
|---|---|---|---|
| [#1 A-01](https://github.com/Nam1dAme/MSHD-2.0/issues/1) | A | 原型接管、仓库协作与重构评估 | P0 |
| [#2 A-02](https://github.com/Nam1dAme/MSHD-2.0/issues/2) | A | 澄清需求并建立 F01–F19 追溯矩阵 | P0 |
| [#3 A-03](https://github.com/Nam1dAme/MSHD-2.0/issues/3) | A | 起草编码规则、OpenAPI 和错误契约 | P0 |
| [#4 B-01](https://github.com/Nam1dAme/MSHD-2.0/issues/4) | B | 验证汶川、玛多官方数据可得性与授权 | P0 |
| [#5 B-02](https://github.com/Nam1dAme/MSHD-2.0/issues/5) | B | 核对区划 LFS、老师 XLS 版本和地理缺省规则 | P0 |
| [#6 B-03](https://github.com/Nam1dAme/MSHD-2.0/issues/6) | B | 设计 ER、数据契约及 SQLite 迁移方案 | P0 |
| [#7 C-01](https://github.com/Nam1dAme/MSHD-2.0/issues/7) | C | 验证原型界面并设计管理端与态势大屏 | P1 |
| [#8 C-02](https://github.com/Nam1dAme/MSHD-2.0/issues/8) | C | 复核三人运行环境、CI 与 Docker Compose 基础 | P0 |
| [#9 M0-REVIEW](https://github.com/Nam1dAme/MSHD-2.0/issues/9) | A 召集，A/B/C 共同确认 | 三人评审公共契约与 M1 依赖 | P0 |

先并行清点接口、调研数据、核查字典和验证运行环境。#3 与 #6 共同对齐读写接口，#7 反馈前端需求，#9 汇总真实评审结论。三人分别确认仓库写入、[团队看板](https://github.com/users/Nam1dAme/projects/1/views/2) 编辑、LFS 拉取与运行情况，并把结果记入 #1 和 #8。公共 PR 需作者确认和其余两人批准，CI 通过后 squash 合并。

## 原型评估初稿

| 范围 | 保留的起点 | 需设计或核实的差异 |
|---|---|---|
| 接入 | Flask 蓝图、`codec.py`、`ingest.py`、原型测试 | 错误结构、来源清单、批次及媒体规则由 #3 与 #6 对齐 |
| 存储与权限 | SQLite、`store.py`、在线快照 | `schema.sql` 用编码作主键且附件存为 BLOB，过期时物理删除。独立身份、跨源、版本、归档、文件一致性和后端角色权限均待设计 |
| 展示 | 原生 ES Modules、Leaflet、列表与预览 | 核查地图精度、许可、来源与版本，补登录、日志、Excel 导出及态势展示。原型 CSV 与共享令牌仅供验证 |
| 运行与部署 | Waitress、`/api/health`、CI 的 test 作业 | 评审依赖版本与 Compose 基础。正式部署、LAN 和容器持久化仍待实测 |

## 数据检查与备份

- `git lfs fsck` 通过。另用空 LFS 缓存从 origin 拉取 main 的 `data/regions.db` 并通过对象校验。工作文件 63,160,320 字节，SHA-256 为 `851a42b47c211226ae66547f84a2f9c0988a98d19fcef66943884703830781bd`，与指针一致。SQLite 只读 `PRAGMA quick_check` 返回 `ok`，存在 regions 表。
- 本机需求原文 SHA-256 与[登记值](README.md)一致。区划 XLS 实测为 `15fcab35247eaed2073ea049e25b9707fe6a9d364b362887556fca638ddcecbd`，与[原型建库记录](../../evidence/regions.json)一致，和 v1.2 登记的 `63706762…` 有差异。#5 待核查来源、年份和逐表内容。未替换字典。若 LFS 不可用，由 B 在隔离副本验证 `python -B scripts/regions.py "<授权 XLS 路径>"`，该脚本会替换区划库和建库记录。
- 默认目录未发现 reports.db 或独立业务媒体目录。执行 `python -B scripts/backup.py --demo`，97 条演示记录及库内附件随 SQLite 快照保存，完整性检查通过。备份、老师原文和 XLS 均不纳入提交。

## 单机实测

Windows、Python 3.13.9、Node.js 24.12.0、Git LFS 3.6.1。通过 PYTHONPATH 优先加载本地 lib/vendor，逐项核对 requirements.txt 中五个直接依赖。使用隔离库与原型夹具，性能、浏览器和发布测试在原型副本执行。现有 CI 使用 Python 3.13 和 Node.js 22，仅检查后端测试和脚本语法。

| 命令或检查 | 实际结果 |
|---|---|
| `python -B tests/test_system.py` | 19/19 通过 |
| `node --check` 逐个检查 static/js/*.js、tests/*.cjs 和 scripts/docs/figures.cjs | 11 个文件通过 |
| `python -B tests/perf.py` | Waitress 本机回环，8 并发，每组 200 请求，0 错误。列表、组合查询、详情 p95 分别为 50.52、48.34、26.38 ms |
| `python -B tests/workflow.py`、`python -B tests/map_ui.py`、`node tests/ui.cjs` | Chrome 159.0.8154.60，Playwright 1.50.0 三组均在 waitForFunction 遇到 CSP EvalError。仅在副本换用 1.66.0 后三组通过。UI 脚本用 BASE_URL 指向临时演示实例，健康检查 HTTP 200。保留原 CSP 及断言，#8 复核版本 |
| `python -B scripts/package.py`、`python -B tests/release.py` | 首次副本缺根目录打包文件，补齐原型输入后打包通过，CRC、空库写入、在线备份、恢复重启、演示库隔离通过 |

以上仅覆盖原型。未验证三人环境、正式数据集、Docker、局域网部署或新版业务验收。技术资料按 [素材目录](../../evidence/team/README.md) 登记。
