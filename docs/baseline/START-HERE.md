# START HERE — 三人开发入口（v1.2）

以当前仓库 main 中经评审的 v1.2 公共文档为准。沿用已有原型，采用 Flask / Waitress / SQLite / 原生 JS / Leaflet，增量重构，最终本机 Docker 部署。禁止新建另一套工程。

[首批 Issue 与实测结果](M0-HANDOVER.md) · [原型启动与测试](../../README.md) · [提交规范](../../CONTRIBUTING.md) · [公共文档索引](README.md) · [素材登记](EVIDENCE-MANIFEST.csv)

## 第一次 Clone

先安装 Git、Git LFS、兼容的 Python（初版要求 3.11+，团队最终版本由 M0 实测锁定）、VS Code/Codex；C 按需安装 Node.js、Docker Desktop/WSL2，其他成员按任务准备。确认接受仓库及 Project 邀请。

```bash
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull
git status
```

若所有者提供了不同实际仓库 URL，使用其地址。确认 `data/regions.db` 是真实 SQLite 文件而非 LFS 指针；失败先报告，不使用假数据库冒充。按根 README 建立隔离虚拟环境、安装依赖、运行原型及测试；模拟演示模式只用于原型验证，不是正式真实数据。Docker 正式交付尚待实现。B 从团队私有共享渠道取得老师原始 XLS 和需求，其他成员按需取原文。

## 打开 Codex 后的第一条指令

替换 `[A/B/C]` 为实际分配角色，三个成员共用这一段：

```text
我是 MSHD2.0 项目成员 [A/B/C]。请阅读仓库根 AGENTS.md、docs/baseline/README.md、00–07 公共文档、对应 MEMBER 文档及实际代码；根据 GitHub 当前 M0 Issue 和依赖，检查分支、工作区、环境、LFS 和可复用原型。列出我的下一项任务、允许修改文件、前置依赖、验收测试、需要采集的素材编号及 AI 使用记录。没有 Issue 或契约时先提出任务草案，不直接修改业务代码。本轮只做分析，不提交、不推送、不覆盖他人工作。后续严格遵守 v1.2 和经过评审的最新契约。
```

GPT 普通对话可使用同一套文档及 `AI-PROMPT-HANDBOOK.md` 中 P01；不能直接访问仓库时提供相关文件，不假设能读取最新源码。

## 每项任务如何开始

1. 在[团队看板](https://github.com/users/Nam1dAme/projects/1/views/2)认领依赖已满足的 Issue，确认所属 M0–M4、需求编号、验收及允许改动范围。
2. 确认工作区干净，切换 main、`git pull --ff-only origin main`，再创建对应功能分支；不在 main 上开发。
3. 使用 Prompt 手册 P04/P08 实施和测试；公共 API、数据库或业务规则变更按 P06 先共同确认。
4. 按 `07-EVIDENCE-GUIDE.md` 收集实际技术素材，更新登记表；按 `AI-USAGE-LOG.md` 记录真实 AI 案例，不收集会议或聊天截图。
5. 使用 P09 准备 PR，至少一名其他成员审查，公共变更三人确认，CI通过后合并。任务完成以验收为准。

## 分工与文件入口

- A：架构及编码接入 → [MEMBER-A.md](MEMBER-A.md)
- B：真实数据、数据库、数据管理 → [MEMBER-B.md](MEMBER-B.md)
- C：前端、可视化、CI及部署 → [MEMBER-C.md](MEMBER-C.md)
- 全员：`00-PROJECT-BASELINE.md`、`01-REQUIREMENTS.md`、`02-ARCHITECTURE.md`、`03-DATA-STANDARD.md`、`04-TEAM-PLAN.md`、`05-ENGINEERING-STANDARD.md`、`06-DEPLOYMENT.md`、`07-EVIDENCE-GUIDE.md`。

项目保留19项功能、五个里程碑、七部分汇报及50项素材。没有固定14天计划。M0 公共契约未冻结前，可并行推进无依赖的数据调研、编码检查、界面与部署验证。
