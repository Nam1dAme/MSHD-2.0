# M3 · 成员 B 数据质量与系统验证

2026-12-20 在 Windows x64 复测成员 B 的 B-10。验证代码为 `B-cyc@4c27340`，已合入 `main@6f10f14` 的新版工作台和接入修复。环境使用 Python 3.15.1、Node 24.15.0、Playwright 及本机 Edge、Waitress、SQLite 和 Docker Linux 引擎 29.7.2。涉及 F01、F04、F06–F12、F14、F16–F19 的现有功能。

## 数据质量

| 数据 | 汶川 | 玛多 | 验证结果 |
|---|---:|---:|---|
| USGS 目录原始行 | 740 | 61 | 801 个不同的目录 ID，UTC 时间与经纬度均可解析，原始文件哈希一致 |
| 主震文字业务记录 | 3 | 3 | 主震时间、震级、深度共六条，复核来源和原值 |
| 已核验灾损 | 19 | 12 | 7 份来源共 31 条，回跑提取和映射 |
| 可导入灾损 | 3 | 0 | 金川县三条，本机普通业务批次 `imp_280b86dec33a`，来源、原始单位与统计截至缺失标记保真 |
| 待映射灾损 | 16 | 12 | 28 条保持原值、单位、来源及未入库原因 |
| 两事件验证库记录 | 6 | 3 | 9 条均为真实业务记录 |

软件多媒体回归使用仓库独立夹具。汶川本地 MP3 和 MP4 已完成浏览器起播验证，玛多独立音频和视频仍各为 0。两地真实多媒体仍受授权及业务映射范围限制。 [逐条核对报告](B-disaster-observation-import.md)

## 实测验收

| 验证项 | 结果 | 本地证据 |
|---|---|---|
| T05-03/04 后端和异常 | 35 项全部通过，覆盖区划、SQLite 升级、查询、行级错误、空值、重复、角色、日期边界、归档和 Excel。导入失败注入触发预期回滚 | `tmp/m3-final-backend.log` |
| T05-03 OpenAPI | 17/17 项通过。首次核对旧契约仅 10/17，汇入 #3 的候选修正后回归通过 | `tmp/m3-final-openapi.log` |
| T02-09、T06-05 真实数据兼容 | 真实验证库备份恢复后详情逐条一致 9/9，保留两批导入、金川县 Excel 文本编码及 401/403/409。独立附件夹具的归档历史、操作日志和原始字节恢复一致。目标已存在时拒绝恢复覆盖 | `tmp/m3-data-smoke.json` |
| T06-05 普通库恢复 | 使用默认 `data/reports.db` 生成备份并恢复到新副本。完整性检查通过，原批次可查，金川县 3 条详情与标准 CSV 完全一致 | `tmp/m3-normal-backup-ado_0rm8/verification.json` |
| T06-05 原生进程 | 3 次启动普通 Waitress 并复用隔离库，角色、导出、归档历史与附件持续可查 | `tmp/m3-final-native.log` |
| T06-03/05 本机 Docker | 最终镜像构建、健康、角色、Excel、离线资产与归档通过。重启及强制重建后，历史和附件字节一致，测试容器与网络已移除 | `tmp/m3-final-compose.log` |
| T04-08/09 浏览器链路 | Edge 通过新版工作台、导入结果与错误报告、档案、地图离线、窄屏、修订、归档和导出。读取实际普通库恢复副本时，只读角色可查看金川县详情、来源和下载 Excel，管理和保存控件未出现 | `tmp/m3-final-workflow.log`、`tmp/m3-final-map.log`、`tmp/m3-final-viewer.log` |
| T05-06 集成缺陷 | 普通进程测试复用 Compose 校验函数时补齐只读令牌参数。档案初次回归未匹配默认详情 URL，恢复有效记录原路径后，迟到响应、附件重试、自动刷新均通过 | `4c27340`、`tmp/m3-final-native.log`、`tmp/m3-final-map.log` |
| T05-07 覆盖率 | 应用及服务 1,162 条可执行语句，覆盖 1,066 条，行覆盖率 91.74% | `tmp/m3-final-coverage.json` |

## T05-07 回环性能

使用独立 97 条夹具和真实 Waitress。每组 200 次、8 并发，合计 600 次、0 失败。三个场景均低于脚本阈值 P95 500 ms。以下是回环、小样本结果。

| 场景 | 平均延迟 | P95 | 最大延迟 | 请求每秒 |
|---|---:|---:|---:|---:|
| 列表与统计 | 40.87 ms | 52.00 ms | 81.68 ms | 193.00 |
| 组合查询 | 40.02 ms | 58.97 ms | 82.59 ms | 196.50 |
| 单条详情 | 45.11 ms | 67.56 ms | 84.97 ms | 174.95 |

逐请求结果为 `tmp/m3-final-perf.json`。T04-08 夹具历史和归档截图、T04-09 真实只读来源截图在 `tmp/m3-final-evidence/`。完整性能、备份及截图资料保留本地。

## 复现与交付边界

- 后端用项目虚拟环境执行 `python -B -m unittest discover -s tests -p 'test_*.py'`。覆盖率执行 `python -B -m coverage run --source=mshd,services,gateways,libs -m unittest discover -s tests -p 'test_*.py'`。契约执行 `python -B tests/check_openapi.py contracts/openapi.yaml`，需要临时的 PyYAML、jsonschema。
- 真实数据回归执行 `python -B tests/m3_data_smoke.py`，依赖本地保存的 USGS 与七份灾损原文，使用临时库。独立进程、Docker、性能分别执行 `tests/native_smoke.py`、`tests/compose_smoke.py`、`tests/perf.py`。Edge 设置 `PLAYWRIGHT_CHANNEL=msedge` 后运行 `tests/workflow.py` 及 `tests/map_ui.py`。
- T06-04 跨电脑 LAN 按用户安排延期。当前验收在本机回环和独立 Docker 测试项目执行，LAN 独立客户端与正式团队 RC 发布未验收。统一 PR 用于跨成员评审，公共接口与 SQLite 迁移须在合并前完成评审。
