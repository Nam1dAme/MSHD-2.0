# MSHD 2.0

地震灾情数据编码管理与展示系统。每条灾情（文字、图片、音频、视频或其他文件）对应一个 36 位数字编码（`12 位区划 + 14 位时间 + 3 位来源 + 1 位载体 + 6 位灾情分类与指标`），系统负责解码入库、检索统计、地图展示与数据导出。

## 主要功能

- **编码与解码**：内置全国五级行政区划（`data/regions.db`），支持把 36 位编码还原为具体地名、时间、来源和灾情指标，也可以按字段反向生成编码。
- **多种方式录入**：支持单条文字录入、Excel / CSV 表格批量导入，以及按 36 位编码命名的图片、音频、视频等附件上传。
- **统计与地图展示**：按 5 大灾情类别筛选，提供趋势图、分类占比图、明细列表、附件预览，以及离线地图上的点位和影响半径展示。
- **数据清理与导出**：按保存天数自动清理过期记录，保留操作记录，支持按筛选条件导出 CSV、数据库备份恢复及接口访问令牌。

## 快速上手

需要 Python 3.11+ 和 Git LFS。

```bash
# 1. 拉取代码和区划库
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull

# 2. 安装依赖
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt

# 3. 启动服务
python -B -m mshd --demo   # 演示模式（自带 97 条模拟数据）
python -B -m mshd          # 正式模式（空库起步）
```

启动后访问 `http://127.0.0.1:8066/`，按 `Ctrl+C` 停止。也可以直接运行 `scripts/launch/` 下的 `.cmd` 或 `.sh` 脚本。

## 目录结构

```text
MSHD-2.0/
├── mshd/          # 后端代码（Flask + SQLite）
│   ├── routes/    # 接口路由
│   ├── codec.py   # 36 位编解码与字典
│   ├── ingest.py  # 表格与附件解析、CSV 导出
│   ├── store.py   # 数据库读写、查询与过期清理
│   └── seed.py    # 演示数据
├── static/        # 前端页面、样式、离线底图和 JS 模块（static/js/）
├── scripts/       # 启动脚本、备份恢复、区划建库、打包和文档工具
├── tests/         # 单元测试、性能测试和界面测试
├── docs/          # 课程阶段文档与实验报告
├── data/          # 区划库 regions.db（Git LFS）和运行期数据库
└── samples/       # 测试用表格与多媒体样例
```

## 常用环境变量

| 变量 | 默认值 | 用途 |
|---|---|---|
| `MSHD_HOST` | `127.0.0.1` | 监听地址 |
| `MSHD_PORT` | `8066` | 服务端口 |
| `MSHD_DAYS` | `180` | 正式库数据保留天数 |
| `MSHD_TOKEN` | 空 | 接口访问令牌（对外网监听时必填） |
| `MSHD_DB` | `data/reports.db` | 自定义业务库路径 |
| `MSHD_REGIONS_DB` | `data/regions.db` | 自定义区划库路径 |
| `MSHD_EXTRA_SOURCES` | 空 | 扩展来源码的 JSON 配置文件路径 |

## 常用命令

```bash
# 运行测试
python -B tests/test_system.py
python -B tests/perf.py

# 备份与恢复数据库（演示库加 --demo）
python -B scripts/backup.py
python -B scripts/backup.py --restore <备份文件路径>

# 制作离线压缩包（输出到 dist/）
pip install -r requirements.txt -t lib/vendor
python -B scripts/package.py
python -B tests/release.py
python -B scripts/bundle.py
```

更多说明见 [`docs/`](docs/) 和 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
