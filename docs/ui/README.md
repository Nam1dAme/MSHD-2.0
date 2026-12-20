# M0 · 震情台总览、灾情地图与明细

[成员 C · #7](https://github.com/Nam1dAme/MSHD-2.0/issues/7) · 原型基线为 `0ba12d1`。同步 [#13](https://github.com/Nam1dAme/MSHD-2.0/pull/13) 后以 `067b043` 的 web 目录检查源码，浏览器仍通过 `/static/` 访问资源。保留原型首页和原生 ES Modules，在这里单独维护 [页面](index.html)、[样式](style.css)、[交互](review.js) 与 [地图](map.js)。设计预览仅在本机加载，采用临时 SQLite 和原有模拟夹具，不连接已有业务库。演示数据不得作为官方样本。

## 预览

按 [README](../../README.md) 准备依赖、Git LFS 和真实区划库。运行以下命令后访问 [管理页与态势页](http://127.0.0.1:8077/design/index.html)。同一进程的 [当前工作台](http://127.0.0.1:8077/) 供对比。两个入口均禁用写操作，Ctrl+C 停止。端口冲突时追加 `--port 其他端口号`。

```bash
python -B docs/ui/preview.py
```

1. 默认打开灾情总览。使用固定在 `8932b0f` 的 [原版样式](baseline.css)、[统计图](charts.js)、[分类及明细表](table.js)、[状态及图标](state.js) 和 [标识](mark.svg)，避免工作台更新后影响 #11 设计稿。点击折线图日期、环形图图例或侧栏分类筛选。统计沿用原型口径，地震事件数尚未按正式规则核实。
2. 选择灾情明细或点击总览的详情按钮。展开筛选可查询地区、类别、载体与日期。选择记录核对编码、时间、来源、坐标与附件。附件加载失败可重选该行。修改条件后先查询再导出 CSV，下载失败可原页重试。
3. 选择灾情地图查看深蓝底图、分类与趋势。数字为同一位置的报送数量，选择点位查看该位置最新报送。窄屏在地图下方单列可点击的地名，避免遮挡。重置筛选恢复全部范围。
4. 左侧导航底部可切换空数据、加载、失败、无权限和缺坐标。前四种状态隐藏旧结果并禁用导出。缺坐标保留列表与统计，不补坐标。刷新退出模拟状态。
5. 接入数据、编码工具、版本与归档仅提供只读说明。无权限场景只演示界面，实际权限必须由后端执行。原型的删除与清理功能不作为正式生命周期设计。

## 现有调用与缺口

以下是对 [原型入口](../../web/js/main.js)、[弹窗模块](../../web/js/modals.js)、[接口封装](../../web/js/api.js) 与 [路由](../../gateways/internal-gateway/src/internal_gateway/routing.py) 的实查。表内路径省略 /api。写操作只在原始系统或专用回归库中验证。

| 位置与需求 | 原型调用 | 界面依赖与差距 |
|---|---|---|
| main.init / F17 | GET config | categories、sources、carriers、days、demo。当前是共享令牌，缺账号、角色及能力范围 |
| main.load / F07、F08、F12 | GET reports | page、size、map=1、q、province、source、carrier、category、start、end。读取 summary、items、kinds、areas、days。待独立事件标识、有效版本与跨源统计口径 |
| map.show / F13 | GET reports?map=1、静态 /static/atlas.json | points 中的 id、location、lon、lat、n、radii、simulated。待坐标来源、精度、基准和缺失原因 |
| openDetail / F09、F11 | GET reports/{code}、GET files/{code} | id、occurred、location、kind、subtype、metric、desc、carrier、form、source、origin、geo 和媒体字节。缺原始机构、URL、发布时间、单位、授权与版本标识 |
| openAdd / F04、F05、F15 | POST reports、POST import | 单条 id、desc、geo；批量 mode、file、desc。批量导入通过 on_error 区分整批回滚与逐行隔离。需核查批次报告、重试和行级错误表达 |
| openCodecTool / F02、F03 | GET regions?q=、POST codec | 返回 code、location 等，编码传 id 或各分段。未知区划与错误组合需明确原因 |
| openDetail、openAudit / F10、F18 | PATCH、DELETE reports/{code}，GET audit，POST expire | 原型直接修订、删除与过期清理。日志有 action、amount、target、stamp，待授权主体、结果、版本和归档原因 |
| main.export / F19 | GET export | 当前筛选条件导出 CSV。Excel 需确认 ID 文本保真、公式防护与权限策略 |

## 提交给 A/B 的评审项

- **A · [#3](https://github.com/Nam1dAme/MSHD-2.0/issues/3) / Q07**　明确整批与部分提交的默认策略。批次号、成功和失败数需独立于报告下载结果。请提供行号、原值、字段、原因、修复建议及可重新下载的引用。校验单值、批量和空输入的请求结构应互斥。
- **B · [#6](https://github.com/Nam1dAme/MSHD-2.0/issues/6) / Q02–Q06**　核对独立事件、记录和版本标识，区分原始机构与来源码、发生与发布时间，明确精度、单位、状态、历史可见性和列表统计口径。保留未知值，不能将缺失统计为零。
- **A/B/C · [#9](https://github.com/Nam1dAme/MSHD-2.0/issues/9)**　确认 viewer 只读、管理员写入、媒体和导出授权、401 与 403 的交互。目录迁移已合入 main，错误报告和 OpenAPI 仍需对照最新实现复核 GeoView 的 simulated 字段、批次原子性及严格模式错误行。
- **Q09**　使用原型 [本地地图来源及许可说明](../../web/map-sources.txt) 和 Leaflet。AreaCity 区县中心为 GCJ-02 参考位置，不能代替实测震中。此设计只绘制夹具已有的明确模拟坐标，不做村级补点或无依据的影响范围推算。正式地图数据、坐标转换与授权仍需 B/C 核实。

## 验证和证据

在已安装 Chrome 与 Playwright 的环境运行以下命令，检查器自动创建临时库、选择回环端口、关闭实例并输出本机截图。可设置 PLAYWRIGHT_CHANNEL 为已安装的浏览器渠道。

```bash
node --check docs/ui/review.js
node --check docs/ui/map.js
node --check tests/prototype.cjs
python -B docs/ui/preview.py --check
ruff check docs/ui/preview.py
ruff format --check docs/ui/preview.py
```

在 WSL2 上使用 Ruff 0.14.10 检查预览脚本，整理导入顺序后两项均通过。更新 [CI](../../.github/workflows/ci.yml) 后在 Node 22.23.2 逐项执行同一语法检查循环，14 个文件均通过，其中包含两个设计稿模块。浏览器回归在本机另行执行。

2026-12-18，Windows、Python 3.13.9、Node 24.12.0、Playwright 1.66.0，无头 Chrome。用 python -B -S 和已核验的 lib/vendor 隔离执行。实测 97 条原型夹具，管理页总数和编码分段、翻页、图像预览、日志、筛选导出、地图 6 组点位及跳转、五种状态、拒绝写入和拦截外部请求均通过。1920×1080 核对总览、地图、明细截图，1366×844、390×844 核对整页宽度，复测趋势日期与图例筛选、窄屏位置列表跳转。移动端表格允许局部横向滚动。

附加回归通过。用 Playwright 拦截单次请求模拟列表 401、图片 404、导出 403、503 和成功状态返回 HTML，验证操作禁用、错误提示与原页重试。恢复后检查真实夹具图片尺寸、音视频元数据与仅含所选图片记录的 CSV。未验证连续播放或正式环境的权限策略。

T01-10 的原型首页、灾情总览、报送管理、综合态势 PNG 由检查器存至本地 tmp/c07。恢复原版风格后的截图从总览 v1、明细和地图 v4 开始，文件名如 `T01-10_C_M0_综合态势_20261218_v4.png`。T03-05 仅具备早期版本，待可运行的新阶段版本按同一筛选条件复截。原始截图需在受控空间保留，公开仓库仅保留可复现源码与索引。未核实正式角色登录、Excel、两事件官方数据、真实统计或新生命周期。
