# AI 使用记录

全员维护；仅记录真实有代表性任务，不要求保存全部AI对话，不要求聊天截图。原型阶段的AI参与情况由实际作者说明并提供证据；无法核验则注明。未完成的人工评审与决策单独标明。

| 日期/成员 | Milestone/Issue | AI工具与任务 | 输入约束/建议摘要 | 人工判断及修改 | 验证方法与实际结果 | 证据路径/PR | 体会/限制 |
|---|---|---|---|---|---|---|---|
| 2026-12-17 / 仓库初始化 | M0 [#1](https://github.com/Nam1dAme/MSHD-2.0/issues/1) | Codex 核查原型，整合文档、模板和 GitHub 任务 | 按所有者要求保留代码与历史，隔离复测，登记 XLS 哈希差异 | 用户明确仅初始化，团队分工、依赖锁定和共同评审待确认 | LFS、后端 19 项、JS 11 项、性能及离线包通过。浏览器首轮 CSP 报错，换用 Playwright 1.66.0 后三组通过 | [接管记录](M0-HANDOVER.md)及 [PR #10](https://github.com/Nam1dAme/MSHD-2.0/pull/10) | 单机结果仅用于原型评估，不能证明 M0 已验收 |
| 2026-12-18 / 架构重构与接入增强 | M1 A-04/A-05/A-06（待建 Issue） | DeepSeek V4.1 (OpenCode) 按 `architecture_design.md` 重组目录为六大服务包与双网关；完善 36 位编码可诊断校验、导入错误隔离与报告 | 约束：保持 `python -m mshd`、全部 `/api/*` 与 `/static/*` 兼容，功能不变；调研 GitHub 开源项目，复用 `h2non/filetype.py` 魔数识别，未引入过重的 frictionless 校验框架 | AI 提出目录边界、SAVEPOINT 逐行隔离、错误码目录与报告导出方案；采用前经本地测试验证；团队/仓库所有者人工评审待完成 | `python -B tests/test_system.py`：23 组通过；`python -B tests/perf.py` P95 达标；编码语法与 OpenAPI YAML 校验通过；未运行 Playwright（本机无 node_modules）与离线打包测试 | 分支 `refactor/architecture-alignment`，提交 `0caa9d7`、`b952e82` | 结果是单进程模块化单体，未引入网络微服务/事件总线；报告与校验规则需与 B/C 成员按公共契约评审 |
| 2026-12-18 / C | M0 [#8](https://github.com/Nam1dAme/MSHD-2.0/issues/8) | Codex 编写单容器配置、回归与部署图 | 保留非回环鉴权，单独挂载区划库，使用独立项目验证重启 | 用户确认角色 C，部署主机和版本锁定待团队复核 | Compose 配置、Windows 与 WSL2 原生进程重启及 Windows 浏览器回归通过，本机缺少 Docker 引擎 | [环境与用例](../deployment/m0.md) | 原生进程重启与容器卷重建分开验收 |
| 2026-12-19 / C | M0 [#8](https://github.com/Nam1dAme/MSHD-2.0/issues/8) | Codex 修复镜像构建 | 同步 #13 后 COPY static 失败 | 按已合入目录保留单容器和原静态 URL，恢复同步时遗漏的团队记录 | 临时运行目录核对 3 份迁移、原生启动及重启，容器以 CI 为准 | [PR #12](https://github.com/Nam1dAme/MSHD-2.0/pull/12) | 打包路径与网关 URL 分别检查 |

## 典型案例记录模板
- 任务及需求编号：
- AI参与范围、输入材料、建议或生成结果摘要：
- 实际发现的问题（若无问题就记录有效使用，不编造）：
- 人工如何判断，依据哪些需求、源文件、测试：
- 人工/AI修正内容及实际diff、PR：
- 测试命令、结果、commit、尚未验证事项：
- 经验与局限：

M4由A汇总为AI使用方法、实际问题及体会两页；如要提供效率或质量数字，必须有真实测量依据。可用架构决策、修复diff和回归测试呈现，不使用会议照片或聊天截图。T07-01~04对应本记录。

## 2026-12-18 · C · M0 [#7](https://github.com/Nam1dAme/MSHD-2.0/issues/7)

用户明确承担 C 角色。Codex 对照 main 0ba12d1 清点原型调用，编写[可编辑设计稿与字段需求](../ui/README.md)和只读预览测试。仅复用隔离夹具，不变更产品 API。首次截图中两个点都显示“城关区”，调整为市、区县联合标签并增加唯一性检查。在无头 Chrome 复测通过，证据为 T01-10 三张本机截图和 tests/prototype.cjs。具体交互、权限与跨模块字段仍待人工评审。

复查发现直接跳转 CSV 地址时，错误响应可能替换当前页面。改为校验响应后再下载，并验证筛选变动、权限错误、异常响应、原页重试和媒体加载。故障由浏览器拦截模拟，仅用于检验前端行为。

成员 C 要求恢复原版视觉风格。Codex 在 #7 预览复用震情台的样式、导航、统计图与明细表，将深蓝底图保留在灾情地图内。390 像素宽截图显示长地名遮挡相邻点位，改用地图下方的可点击位置列表，实测可进入对应记录。T01-10 保留前后截图，等待界面确认与团队评审。

2026-12-19 · [PR #11](https://github.com/Nam1dAme/MSHD-2.0/pull/11) 同步 #13 后，[CI 日志](https://github.com/Nam1dAme/MSHD-2.0/actions/runs/50499134353) 显示 Node 找不到 static/js。Codex 依据网关配置区分 web 源目录和 /static/ 资源 URL，修复 CI 与源码链接，保留设计稿检查。隔离副本验证 14 个脚本及 Chrome 预览通过。
