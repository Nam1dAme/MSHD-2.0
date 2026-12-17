# MSHD 2.0 多源异构灾情数据管理

一份报送使用一个 36 位编号。系统根据编号查出地点、发生时间、来源、载体和指标，保存文字或原件。用户可以按地区和日期查看图表，找到对应报送，再把选中的数据导出。

## 先看系统

支持 Windows、macOS 与 Linux，推荐 Python 3.11+（已验证 Windows x64 + Python 3.13）。从 Git 克隆后先拉取 LFS 区划库并安装依赖：

```bash
git lfs pull
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

安装完成后（若使用离线部署包 `MSHD-2.0.zip`，完整解压即可直接运行无需 `pip`），选择一种启动方式，保持窗口开启，打开 [本机页面](http://127.0.0.1:8066/)。

|用途|Windows 双击|跨平台命令|数据位置|
|---|---|---|---|
|查看 97 条模拟记录|demo.cmd|`python -B app.py --demo`（或 `./demo.sh`）|data/demo.db|
|从空库开始录入|start.cmd|`python -B app.py`（或 `./start.sh`）|data/reports.db|

按 Ctrl+C 停止。同一端口一次只能运行一个实例。若 8066 已占用，可先运行 `$env:MSHD_PORT='8067'`，再启动服务并访问 [备用地址](http://127.0.0.1:8067/)。

## 查看地图与分类

第一次演示请运行 demo.cmd。进入“灾情地图”，六个位置共 97 份模拟报送。点“全览”查看各组外圈，选右侧地名或地图标记查看分层距离、外圈面积及最新一份报送。左栏可直接在震情、人员伤亡及失踪、房屋破坏、生命线工程灾情和次生灾害之间切换。手机点顶部菜单显示左栏。总览、地图和明细共享当前条件。

start.cmd 启动正式库，首次没有记录。接入文字或打开详情时可在“位置与范围”填入 WGS84 经度、纬度和最多三个递增的半径（千米，逗号分隔）。旧记录没有坐标时仅显示可匹配的区县参考点。没有半径不会生成范围，表格和附件可从详情补录。模拟数据、区县近似位置和外圈几何面积仅供课程演示，不能当作实测灾情。离线图层来源和精度见 static/map-sources.txt。

## 用一组材料检查主要功能

1. 打开“编码工具”，解析默认编号 `632626200206202105220204001010302001`。结果中应出现`青海省 果洛藏族自治州 玛多县 黄河乡 果洛新村`、后方地震应急指挥部、砖木房屋一般损坏面积。
2. 在空库选择“接入数据 → 导入表格”，上传 samples/import.xlsx（兼容 `id,desc` 与需求文档示例的 `id,description` 表头，支持 UTF-8 / GB18030 CSV、XLS、XLSX）。应增加三条。再次提交相同表格，应提示重复且数量不变。
3. 在“上传附件”中多选 samples 里以 110101 开头的 PNG、MP3、MP4。搜索 110101001001，应看到六份报送，对应一次地震。
4. 在详情里修改说明，再点“导出数据”。CSV 包含符合当前条件的所有记录。用电子表格软件导入时把 id 列设为文本，避免长编号丢位。原始附件从详情另行下载。
5. 在练习库删除一条，检查余量和管理日志。删除会同时移除原件。

## 维护与检查

- [健康检查](http://127.0.0.1:8066/api/health) 应返回 ok。设置 MSHD_TOKEN 后，业务接口使用 Bearer 令牌。默认仅在本机使用。
- 系统按入库时间保存 180 天。可用 MSHD_DAYS 调整。启动及每十分钟检查到期数据，缩短期限前先备份。
- 在安装目录执行 `python -B scripts/backup.py` 备份正式库。演示库追加 `--demo`。建议在新解压、尚未启动的目录执行 `python -B scripts/backup.py --restore 快照完整路径`。恢复程序不会覆盖已有库。
- 执行 `python -B tests/test_system.py` 运行 19 组隔离测试。性能测试使用 `python -B tests/perf.py`（默认输出至 `tmp/perf.json`，追加 `--update-evidence` 更新 `evidence/perf.json`）。

## 完整实验目录

单独的运行安装包只保留运行和复验所需文件。下列内容随完整实验包和 Git 仓库提供。

|需要查看的内容|文件位置|
|---|---|
|各阶段文档|docs 下按 01 至 07 排列的 Markdown 和 docs/word 下的 Word 分册|
|完整报告|docs/实验报告.pdf、docs/实验报告.html|
|项目源码|根目录的 Python 文件、schema.sql 和 static、scripts、tests 目录，直接在代码里查看中文注释|
|原始运行结果|evidence 下的测试输出、截图和性能采样|
|构建与检查工具|tools 目录|

从 Git 获取项目后，按上文拉取 Git LFS 数据并安装依赖（开发与文档工具依赖见 `requirements-dev.txt` 与 `package.json`），在根目录执行 `python -B app.py --demo`。建议从 `codec.py` 的 `decode` 开始阅读，再看 `store.py` 的 `insert` 和 `app.py` 的上传接口。网页的查询和渲染逻辑在 `static/app.js` 中，范围绘制见 `static/map.js`。具备 Node.js 与 Playwright 时，运行 `python -B tests/map_ui.py` 可复验地图和分类导航（默认输出截图至 `tmp/screenshots`，设置 `UPDATE_EVIDENCE=1` 更新 `evidence/`）。

制作离线部署包时，先准备离线依赖 `pip install -r requirements.txt -t lib/vendor`，再在根目录依次运行 `python -B scripts/package.py`、`python -B tests/release.py`、`python -B tools/bundle.py`。得到的部署包和完整实验包都在 `dist/` 下。