# 接口与页面联调记录

M0 · #3 / #7 / #9 · 2026-12-19 · `fix/3-ingestion-diagnostics`，基于 `41e49ab`。测试使用临时 SQLite、原型夹具与本机回环地址，未接触正式业务库。本记录供交叉评审使用，不表示 M0 已通过。

## 接入与错误报告

|动作|调用与结果|调用方应如何处理|
|---|---|---|
|解码与诊断|POST `/api/codec` 或 `/api/codec/validate`，单个 id、分段字段或仅诊断接口的 ids 数组|解码失败和校验结果分开展示。校验请求可能返回 HTTP 200 且 valid 为 false|
|单条报送|POST `/api/reports`，当前 JSON 字段为 id、desc、可选 geo|表格兼容 description，不能假定 JSON 也接受这个别名|
|表格或媒体|POST `/api/import`，multipart 的 file，mode 为 sheet 或 media|单次表格一个文件、首表前两列、最多 1000 条。媒体按原始选择顺序编号，整请求上限 25 MiB|
|严格模式|省略 on_error 或传 abort，写入失败回滚，校验错误 400、重复 409|显示整批未写入及首个错误。保留 error、batch_id、suggestion、report_url，不能按总条数减一推断成功数|
|部分模式|on_error=continue，逐项错误可隔离时返回 201|展示 inserted、failed、status 和 batch_id。全部失败也可返回 201。文件级解析失败单独处理|
|回查与下载|GET `/api/import/batches/{batch_id}` 及 `/report?format=csv` 或 `xlsx`|下载失败仅重试 GET，不重发导入。当前前端 api() 会加 /api/ 前缀，使用 report_url 时避免重复拼接|

原型网页默认勾选“遇错继续”，API 缺省为严格模式。默认策略、来源清单、媒体补偿和授权边界由 #3、#6、#9 确认。本轮维持现有行为，未改公开路径、DDL 或权限。

## OpenAPI 修正提案

[候选补丁](issue-3-openapi.patch) 只供评审。把单值诊断、分段编码和批量请求分开，明确单条和批量响应必填项。共享经纬度及半径定义，详情允许 simulated，写入仍禁止多余属性。需支持 JSON Schema 2020-12 的校验器。

[检查脚本](../../../tests/check_openapi.py) 用 Flask 测试客户端取回实际响应，另检查空响应、数组上限和坐标字段限制。覆盖选定样例，不代表穷尽每个接口。临时环境为 Python 3.11.16、项目 requirements.txt、PyYAML 和 jsonschema 4.26.0。以下在仓库根目录执行，候选版本始终写入临时目录。

```bash
python -B tests/check_openapi.py contracts/openapi.yaml
# 当前基线会报告不一致并返回非零。以下命令单独验证提案。
proposal="$PWD/docs/architecture/review/issue-3-openapi.patch"
scratch="$(mktemp -d)"
mkdir "$scratch/contracts"
cp contracts/openapi.yaml "$scratch/contracts/"
(cd "$scratch" && git apply "$proposal")
python -B tests/check_openapi.py "$scratch/contracts/openapi.yaml"
```

现行定义 10/17。未通过项为非法文本诊断、批量请求、空对象、缺段、错误数组类型、超限数组和含坐标的详情。候选补丁 17/17。#9 三人确认前保留原文件，批准后再同步 CI、客户端和公共版本。

## 页面复核与改进顺序

仅评估当前工作区 `web/`。C 的 [PR #11](https://github.com/Nam1dAme/MSHD-2.0/pull/11) 为另一份只读原型，联调前要核对静态资源路径。

|优先级与位置|观察|建议与验收|
|---|---|---|
|P0 · 导入结果，F15|在临时演示库勾选遇错继续，上传一条可写入夹具和一条非法编码，拦截报告 GET 返回 503。POST 返回 201、成功 1、失败 1。明细已更新，顶部只提示“报告暂不可用”|C 在关闭弹窗前显示持久批次摘要，下载单独重试。验证重试只发 GET、记录数不变，严格模式仍能看到批次号和建议|
|P0 · 事件卡片，F07/F12|查询按编码前 26 位去重，同一次地震的不同地区会产生多个组合|Q02/Q04 冻结前改为“区划与时间组合数”或隐藏。B 提供独立事件身份后再启用事件计数，按同一事件多地区回归|
|P1 · 趋势图，F12|只取最近 14 个有记录的发生日，横轴等距且省略年份。隔离夹具中 2021-05-22 和 2023-02-25 被连续连接|按事件筛选，跨年显示年份，断档用间隔标记或离散柱，不补零。提示明确单位为报送条数，点选后核对列表和地图|
|P1 · 地图，F13|已有未定位提示与区县参考点标签，但总数把参考点算入已定位。选中多条报送的组时，“查看详情”只开最新一条|分列报送坐标、区县参考、未定位，模拟范围独立标注。按钮改为“查看最新一条”，另提供组内列表，按全部匹配记录核对分组总数|
|P2 · 手机明细，F08/F09|390 像素视口无整页横向溢出，表格内容宽 889 像素，可见宽 338 像素|优先显示时间、地点、指标、详情，来源和原码在展开层查看。保留桌面密集表格，复测 390 像素及键盘操作|

## 复核记录

- 只读区划库 quick_check 返回 ok，SHA-256 与 M0 接管记录相符。本机缺 git-lfs 命令，未重新执行 LFS 对象检查。
- `python -B tests/test_system.py` 原有 24 项通过。修复前两项新增用例复现三处断言失败，涉及表头、空行与多文件错误。修复后 28 项通过，包括审计回滚、重试和导出。故障注入产生的两次 SQLite 异常是预期测试路径。
- 错误 XLSX 对 XML 禁止的字符显示转义值，原始值可在批次 JSON 核对。CSV 和 XLSX 对疑似公式前缀做文本保护。范围限导入错误报告，F19 业务导出仍需 B/C 实现。
- 浏览器采用 Node 24.22.3、Playwright 1.66.1 和 Chromium 158。临时演示库上 `node tests/ui.cjs` 通过，`python tests/workflow.py` 和 `python tests/map_ui.py` 通过。503 是额外故障演练中观察到的界面缺陷，未包含在这三套脚本里。
- 截图位于本次工作区 `tmp/screenshots/`，不纳入正式证据。T01-10 可复看 overview.png、map-all.png、a-mobile-viewport.png。T05-06 可复看 a-report-failure.png，修复后由 C 按同一场景补拍。T05-02 / T05-04 保留测试命令、断言和 `tmp/issue-3-backend.txt`。归档采用 `Txx-xx_成员_Milestone_内容_日期_vN.png` 并附对应提交与夹具版本。
- 未核验教师私有原件、真实数据集、角色与版本迁移、Compose、LAN、当前改动的远端 CI 或正式发布。
