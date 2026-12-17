# MSHD 2.0 · 多源异构灾情数据一体化编码管理系统

MSHD 2.0 面向震后多源异构灾情数据（文字、图像、音频、视频及其他文件）的统一编码管理与可视化研判。系统基于 **36 位一体化编码规范**（`12 位行政区划码 + 14 位发生时间码 + 3 位来源码 + 1 位载体码 + 6 位灾情分类与指标码`），提供多渠道数据接入、全量区划解码、时效淘汰、统计图表、离线灾情范围地图以及对外查询导出接口。

## 核心功能

- **一体化编解码与区划校验**：内置全国 589,096 条五级行政区划（`data/regions.db`），覆盖 3 大类 17 种数据来源（支持通过 `MSHD_EXTRA_SOURCES` 扩展）、5 类载体与 68 种合法灾情指标组合。
- **多源异构数据接入**：支持单条文字 JSON 录入、表格批量导入（UTF-8/GB18030 CSV、XLS、XLSX，兼容 `id/desc` 与 `id/description` 表头，整批事务原子回滚）以及按 36 位编码命名的多附件上传与魔数校验。
- **可视化总览与离线范围地图**：提供五类灾情侧栏导航、趋势图与类别分布环、分页明细表、音视频在线预览，以及基于 Canvas 离线矢量底图与 Leaflet 的三层影响半径叠加视图。
- **全周期治理与开放接口**：支持入库时效自动/手动淘汰、操作审计日志、SQLite 在线热备与不覆盖恢复、Bearer 令牌访问控制与条件筛选 CSV 导出。

## 目录结构

```text
MSHD-2.0/
├── mshd/                    # 核心后端包（Flask Blueprints + SQLite）
│   ├── app.py               # 应用工厂、鉴权/安全头、Waitress 入口
│   ├── codec.py             # 36 位编码字典与编解码校验
│   ├── config.py            # 路径、常量与环境变量配置
│   ├── ingest.py            # 表格与命名媒体适配、CSV 导出
│   ├── store.py             # 持久化、快照查询、空间聚合与淘汰
│   ├── seed.py              # 确定性演示数据集（97 条模拟报送）
│   ├── schema.sql           # 数据库建表与索引定义
│   └── routes/              # 接口路由（codec_api / reports / admin）
├── static/                  # 前端页面与离线资源（原生 ES Modules）
│   ├── index.html           # 主页面
│   ├── style.css            # 响应式布局与样式
│   ├── js/                  # main / api / state / charts / table / modals / map
│   ├── atlas.json           # 离线矢量底图与区县参考点
│   └── leaflet/             # 本地 Leaflet 1.9.4 资源
├── scripts/                 # 运维、数据构建、打包与文档工具
│   ├── launch/              # Windows (.cmd) 与 Linux/macOS (.sh) 启动脚本
│   ├── docs/                # SVG 图表、Word 分册与合订报告构建脚本
│   ├── backup.py            # 在线备份与不覆盖恢复
│   ├── regions.py           # 从课程区划表重建 data/regions.db
│   ├── package.py           # 构建离线运行包 dist/MSHD-2.0.zip
│   └── bundle.py            # 构建完整实验交付包 dist/MSHD-2.0-Lab.zip
├── tests/                   # 单元测试、性能基准、发布冒烟与浏览器 E2E
├── docs/                    # 7 册阶段文档（Markdown / Word / HTML / PDF / SVG）
├── data/                    # 只读区划库 regions.db（Git LFS 托管）
├── samples/                 # 可复用的表格与多媒体测试样例
└── evidence/                # 实测运行截图与原始测试输出
```

## 快速上手

### 1. 克隆仓库并拉取区划库

需要 **Python 3.11+**（已验证 Python 3.13）与 **Git LFS**：

```bash
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull
```

### 2. 创建虚拟环境并安装依赖

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. 启动服务

- **演示模式**（自动装载 97 条模拟记录与 6 组地图范围，写入独立 `data/demo.db`）：
  ```bash
  python -B -m mshd --demo
  ```
- **正式模式**（空库起步，写入 `data/reports.db`）：
  ```bash
  python -B -m mshd
  ```

启动后在浏览器访问 `http://127.0.0.1:8066/`，健康检查接口为 `http://127.0.0.1:8066/api/health`。按 `Ctrl+C` 停止服务。Windows 也可直接双击 `scripts/launch/demo.cmd` 或 `scripts/launch/start.cmd`（Linux/macOS 可运行 `scripts/launch/demo.sh`）。

## 常用配置（环境变量）

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `MSHD_HOST` | `127.0.0.1` | 监听地址；非本机地址必须配置 ≥ 24 字符的 `MSHD_TOKEN` |
| `MSHD_PORT` | `8066` | HTTP 端口（冲突时可改如 `8067`） |
| `MSHD_DAYS` | `180` | 正式库数据保留天数（1–36500） |
| `MSHD_TOKEN` | 空 | 可选 Bearer 访问令牌 |
| `MSHD_DB` | `data/reports.db` | 自定义正式业务库路径 |
| `MSHD_REGIONS_DB` | `data/regions.db` | 自定义只读区划库路径 |
| `MSHD_EXTRA_SOURCES` | 空 | 可选外部 JSON 路径，用于扩展自定义来源大类与来源码 |

## 测试与维护

```bash
# 运行 19 组隔离单元测试
python -B tests/test_system.py

# 运行并发性能基准（结果输出至 tmp/perf.json，追加 --update-evidence 更新 evidence/）
python -B tests/perf.py

# 在线备份与恢复（演示库追加 --demo）
python -B scripts/backup.py
python -B scripts/backup.py --restore <备份文件完整路径>

# 构建离线部署包与完整交付包（输出至 dist/）
pip install -r requirements.txt -t lib/vendor
python -B scripts/package.py
python -B tests/release.py
python -B scripts/bundle.py
```

## 文档与协作

- 完整工程文档（项目总览、需求规格、概要设计、详细设计、模块代码、测试报告、部署维护）见 [`docs/`](docs/)。
- 团队分工、分支规范与提交流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
