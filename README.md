# MSHD 2.0

地震灾情数据编码管理与展示系统。每条灾情（文字、图片、音频、视频或其他文件）对应一个 36 位数字编码（`12 位区划 + 14 位时间 + 3 位来源 + 1 位载体 + 6 位灾情分类与指标`），系统负责解码入库、检索统计、地图展示与数据导出。

代码已按 [`architecture_design.md`](architecture_design.md) 的六个业务域重组到 `services/` 下的独立服务包，`gateways/` 负责接入装配与请求治理，原有单进程启动方式（`python -m mshd`）与接口行为保持不变；目录映射与模块边界见 [`docs/architecture/README.md`](docs/architecture/README.md)。

## 团队开发入口 · v1.2

**当前处于 M0 原型接管与设计阶段。** [v1.2 公共基准](docs/baseline/README.md)规定后续开发与验收要求，文档版本独立于软件版本。首次参与请先读 [START-HERE](docs/baseline/START-HERE.md)、[AGENTS.md](AGENTS.md) 和 [协作指南](CONTRIBUTING.md)。

- [M0 首批任务与原型实测](docs/baseline/M0-HANDOVER.md) · [GitHub Issues](https://github.com/Nam1dAme/MSHD-2.0/issues) · [里程碑](https://github.com/Nam1dAme/MSHD-2.0/milestones) · [团队看板](https://github.com/users/Nam1dAme/projects/1/views/2)
- [F01–F19 验收标准](docs/baseline/01-REQUIREMENTS.md) · [M0–M4 门禁](docs/baseline/04-TEAM-PLAN.md) · [公共契约评审](https://github.com/Nam1dAme/MSHD-2.0/issues/9)

> **运行前请注意**　[原型快照](https://github.com/Nam1dAme/MSHD-2.0/tree/prototype-99880d1)的演示数据、地图影响半径和物理删除仅供原型验证。正式样本须来自可追溯的官方资料。旧课程报告和截图只作历史参考。

## 原型已有功能

- **编码与解码**：内置全国五级行政区划（`data/regions.db`），支持把 36 位编码还原为具体地名、时间、来源和灾情指标，也可以按字段反向生成编码；`POST /api/codec/validate` 支持单条/批量校验并一次返回全部错误码与修复建议。
- **多种方式录入**：支持单条文字录入、Excel / CSV 表格批量导入，以及按 36 位编码命名的图片、音频、视频等附件上传；上传支持 `on_error=continue` 部分成功（合法记录照常入库，错误行逐条隔离），并生成可查询、可下载（CSV/XLSX）的结构化错误报告（行号/文件名、错误码、原因、修复建议）。
- **统计与地图展示**：以离线地形地图浏览报送位置，点选地区打开区域档案。支持按发生日、类别、省份和载体筛选，查看统计、资料、附件与记录明细。见[工作台说明与验收边界](docs/architecture/atlas-workspace.md)。
- **生命周期与导出**：按入库时间标记失效，可归档并查看历史版本。支持操作日志、按筛选条件导出 Excel 或 CSV、数据库备份恢复和管理员／只读访问令牌。

## 在本机验证原型

需要 Python 3.11+ 和 Git LFS。

```bash
# 1. 拉取代码和区划库
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull
git lfs fsck
python -c "import sqlite3; db=sqlite3.connect('file:data/regions.db?mode=ro',uri=True); print(db.execute('PRAGMA quick_check').fetchone(), db.execute('SELECT COUNT(*) FROM regions').fetchone())"

# 2. 安装依赖
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

# 3. 二选一，优先用隔离演示库
python -B -m mshd --demo   # 演示模式（自带 97 条模拟数据）
python -B -m mshd          # 普通业务库，启动时检查到期记录
```

若区划库校验报错，停止启动并反馈至 [B-02](https://github.com/Nam1dAme/MSHD-2.0/issues/5)。使用非演示模式前请备份已有数据库及媒体，或将 `MSHD_DB` 指向全新测试路径。`--demo` 固定使用 `data/demo.db`。

启动后访问 `http://127.0.0.1:8066/`，按 `Ctrl+C` 停止。也可以直接运行 `scripts/launch/` 下的 `.cmd` 或 `.sh` 脚本。

在普通服务使用「接入数据 → 导入表格」，可分别上传金川县 [jinchuan-2008.csv](data/imports/jinchuan-2008.csv) 和汉中、果洛州 [prefecture-loss-verified.csv](data/imports/prefecture-loss-verified.csv)。在主导航打开「原始资料」，可查询 801 条 USGS 目录和 24 条待映射灾损。 [新增业务记录与来源](docs/baseline/B-prefecture-compatibility.md)

## 目录结构

```text
MSHD-2.0/
├── architecture_design.md   # 纯业务驱动架构设计 v2.0（六大微服务 + 双网关 + CQRS/EDA）
├── contracts/               # OpenAPI 接口契约（契约先行）
├── services/                # 六大 DDD 限界上下文，按 architecture_design.md 划分模块目录
│   ├── ingestion-service/           # 接入通道、载体解析、36 位编解码、批次编排
│   ├── standard-geo-service/        # 编码规范字典、五级行政区划只读检索
│   ├── disaster-lifecycle-service/  # 灾情聚合根写入、时效淘汰、审计记录
│   ├── situation-analytics-service/ # 五类专题检索、统计分组、地图点位聚合
│   ├── open-distribution-service/   # CSV 与 Excel 导出（export_worker）
│   └── iam-audit-service/           # Bearer 访问令牌校验、全局审计日志
├── gateways/                # 南北向网关（单进程部署时作为装配与请求治理层）
│   ├── internal-gateway/    # 应用工厂、CSRF/令牌校验、路由装配、静态资源与异常处理
│   └── open-gateway/        # 对外数据输出边界（/api/export）
├── web/                     # 前端页面、样式、离线底图和 JS 模块（web/js/，浏览器路径仍为 /static/）
├── libs/mshd_shared/        # 共享配置、SQLite 连接/事务/建表、时钟与查询列清单
├── mshd/                    # 兼容启动入口（python -m mshd [--demo]）与演示数据
├── scripts/                 # 启动脚本、备份恢复、区划建库、打包和文档工具
├── tests/                   # 隔离验收测试、性能测试和界面测试
├── docs/                    # architecture/ 为重构说明，baseline/ 为团队基准，其余为原型材料
├── data/                    # 区划库 regions.db（Git LFS）和运行期数据库
└── samples/                 # 测试用表格与多媒体样例
```

目录与架构设计的逐项对应、依赖规则及扩展方式见 [`docs/architecture/README.md`](docs/architecture/README.md)。

## 常用环境变量

| 变量 | 默认值 | 用途 |
|---|---|---|
| `MSHD_HOST` | `127.0.0.1` | 监听地址 |
| `MSHD_PORT` | `8066` | 服务端口 |
| `MSHD_DAYS` | `180` | 正式库记录自入库起的有效天数 |
| `MSHD_TOKEN` | 空 | 管理员令牌（非回环监听至少 24 字符） |
| `MSHD_VIEWER_TOKEN` | 空 | 可选只读令牌，须与管理员令牌不同（非回环监听至少 24 字符） |
| `MSHD_DB` | `data/reports.db` | 自定义业务库路径 |
| `MSHD_REGIONS_DB` | `data/regions.db` | 自定义区划库路径 |
| `MSHD_EXTRA_SOURCES` | 空 | 扩展来源码的 JSON 配置文件路径 |

## 常用命令

```bash
# 运行测试
python -B tests/test_system.py
python -B tests/perf.py

# 备份与恢复默认路径数据库（演示库加 --demo，脚本不读取 MSHD_DB，恢复目标必须不存在）
python -B scripts/backup.py
python -B scripts/backup.py --restore <备份文件路径>

# 制作离线压缩包（输出到 dist/）
pip install -r requirements.txt -t lib/vendor
python -B scripts/package.py
python -B tests/release.py
python -B scripts/bundle.py
```

更多说明见 [`docs/`](docs/) 和 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
