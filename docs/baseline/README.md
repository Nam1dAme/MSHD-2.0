# MSHD2.0 团队共享开发包 v1.2（基于已有原型增量重构）

本包替代v1.1，属于开发基准及协作指引，不是修改后的可运行系统。保持19项需求、M0–M4、三人职责、真实官方数据、本机Docker；技术路线改为沿用现有Flask/Waitress/SQLite/原生JS，原46项证据编号保留并增加4项AI证据。PPT按照用户确认的七部分结构。新增细节为建议，M0评审确认。

## 快速入口

- [原型实测、资料差异与 M0 任务](M0-HANDOVER.md) · [根目录协作规范](../../CONTRIBUTING.md) · [团队素材目录](../../evidence/team/README.md)

- 仓库所有者一次性接管：[OWNER-SETUP.md](OWNER-SETUP.md)
- 三名成员 Clone 后：[START-HERE.md](START-HERE.md)

## 使用方式
1. 仓库所有者与 A 核对现有GitHub仓库（上传快照CONTRIBUTING指向 `https://github.com/Nam1dAme/MSHD-2.0.git`，远端权限及最新状态需成员核实），邀请成员、保留现有历史及原型commit/tag。不要重建仓库或覆盖main。
2. 三人clone实际仓库并执行 `git lfs install`、`git lfs pull`（需要权限）；若区划文件不可取，按老师原XLS重建。保留原型实际运行/测试基线，不删除历史证据。先备份实际数据库与媒体。
3. 仓库所有者与 A 在文档分支将 `AGENTS.md` 放根目录，其余本包文件放 `docs/baseline/`，同步现有README、CONTRIBUTING，提交PR评审；旧基准由Git保留。
4. GPT提供全套基准与对应成员文档及原始材料，Codex在本地仓库读取AGENTS、当前Issue、代码和契约；以最新合并版为准。M0共同评估原型、数据身份与API，再开始依赖任务。无依赖数据调研、原型UI和部署试验可并行。
5. 所有功能/测试/下载/部署状态以实际证据为准。此包不含原始XLS、真实灾情数据或改造后的代码。

## 文件导航
| 文件 | 内容 |
|---|---|
| [00-PROJECT-BASELINE.md](00-PROJECT-BASELINE.md) | 基准决策、技术栈、未决问题 |
| [01-REQUIREMENTS.md](01-REQUIREMENTS.md) | 19项需求及验收 |
| [02-ARCHITECTURE.md](02-ARCHITECTURE.md) | 现有目录、模块责任、数据和API契约 |
| [03-DATA-STANDARD.md](03-DATA-STANDARD.md) | 编码、官方数据、字典与转换 |
| [04-TEAM-PLAN.md](04-TEAM-PLAN.md) | M0–M4、交付依赖与验收门禁 |
| [05-ENGINEERING-STANDARD.md](05-ENGINEERING-STANDARD.md) | Git、质量、测试及AI使用记录 |
| [06-DEPLOYMENT.md](06-DEPLOYMENT.md) | 单应用容器及SQLite持久化部署 |
| [07-EVIDENCE-GUIDE.md](07-EVIDENCE-GUIDE.md) | 七部分PPT、50项素材 |
| [A](MEMBER-A.md) / [B](MEMBER-B.md) / [C](MEMBER-C.md) | 各自开发任务与素材 |
| [AGENTS.md](../../AGENTS.md) | 根目录Codex约束 |
| [AI-PROMPT-HANDBOOK.md](AI-PROMPT-HANDBOOK.md) | 14套Prompt |
| [AI-USAGE-LOG.md](AI-USAGE-LOG.md) | 真实 AI 任务与记录模板 |
| [EVIDENCE-MANIFEST.csv](EVIDENCE-MANIFEST.csv) | 50项素材登记模板 |

## 原始资料登记（不随 ZIP 重复分发）
| 文件 | SHA-256 |
|---|---|
| 实验项目需求-MSHD2.0.docx | `a24034f3b06364bfc43bf775c569de0a9f1c787dec1c8e2c0b81838c1907c2a8` |
| MSHD-2.0-main.zip（本次原型快照） | `500c93167ba9c2efcb10a3d78f8303054777b70d83fa49c643730a925996c17e` |
| region_code(1).xls | `637067625feba51e3d9aca50a964a8de9cd70350b734b068537bd24fb2f265c7` |

**版本待核实**　[接管检查](M0-HANDOVER.md)发现本机同名 XLS 与上表登记值不同，保留原始登记，交由 [B-02](https://github.com/Nam1dAme/MSHD-2.0/issues/5) 核查。

本包沿用已核对的原始需求与行政区划资料登记；行政区划 XLS 文件存在且已计算哈希，未在本次重新逐行校验。B 应使用 xlrd 核实工作表、记录数、唯一性、年份及是否支持县级缺省编码。官方候选数据尚未形成实际下载验收清单。
