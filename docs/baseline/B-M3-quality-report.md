# M3 · 成员 B 数据质量与系统验证

范围为 B-10，覆盖 F01、F04、F06–F08、F16–F18 的当前实现。基线为 `B-cyc@fd900b9` 加本地 M1 真实文字改动和本轮验证脚本。样本为 `m1-catalog-v1`，源文件哈希见 M1 清单。Windows、Python 3.15.1、Node 24.15.0、本地 Waitress 和独立 SQLite。本记录仅覆盖当前实现和实际样本。

| 验证项 | 结果 |
|---|---|
| 原始目录质量 | 汶川 740 行、玛多 61 行，合计 801 个不同的 USGS 事件 ID。全部时间可按 UTC 读取，经纬度可解析且在合法范围内 |
| 真实数据导入 | 两次主震的时间、震级和深度共 6 条。核对清单的源文件哈希及真实数据标记。第一次导入 HTTP 201，重复导入 HTTP 409 |
| 权限、备份与恢复 | 无令牌查询 HTTP 401。在线备份与恢复副本均通过 SQLite 完整性检查。恢复后两事件分别查回 3 条，6 条详情与原库完全一致，来源、批次可查。向已存在的目标恢复被拒绝 |
| 后端回归与覆盖率 | 29 项通过。应用及服务共 1,071 条可执行语句，覆盖 978 条，行覆盖率约 91% |
| 进程重启 | 启动 3 个独立 Waitress 进程复用同一隔离库。健康、鉴权、报送 ID 和测试附件字节验证通过 |
| Windows Docker Desktop | 启动 Desktop 后 Linux 引擎 29.7.2 可连接。隔离 Compose 项目构建、健康、鉴权、非演示模式、离线底图和夹具导入通过。重启并强制重建后，报送 ID 与原始附件字节一致 |
| 浏览器回归 | Playwright 1.66.0 在 Edge 运行 workflow 和 map 两组，均通过。测试覆盖 Excel 和媒体夹具导入、编辑、导出、删除、组合筛选、地图、空状态和窄屏 |

## 回环性能

已有性能脚本使用独立的 97 条演示报送，8 并发，每组 200 次请求。总计 600 次请求、0 错误。性能数字覆盖本机原型查询，尚无正式部署或更大数据规模性能结论。

| 场景 | 平均延迟 | P95 | 峰值延迟 | 请求每秒 |
|---|---:|---:|---:|---:|
| 列表与统计 | 36.07 ms | 49.76 ms | 72.88 ms | 218.78 |
| 组合查询 | 34.85 ms | 43.75 ms | 75.75 ms | 226.45 |
| 单条详情 | 46.14 ms | 64.72 ms | 78.97 ms | 170.05 |

## 复现命令和证据

- `python -B tests/m3_data_smoke.py`，结果写入 `tmp/m3-data-smoke.json`。依赖本地 M1 导入 Excel、来源清单和两份原始目录。脚本在临时目录创建业务库、备份及恢复副本。
- `python -B tests/perf.py`，逐请求结果在 `tmp/perf.json`。执行 `python -B tests/native_smoke.py` 验证独立进程和附件持久化。
- `python -B tests/compose_smoke.py`，完整日志为 `tmp/m3-compose-smoke.log`。隔离项目仅监听本机回环，结束后停止并移除测试容器和网络。
- 设置 `PLAYWRIGHT_CHANNEL=msedge` 后，执行 `python -B tests/workflow.py` 和 `python -B tests/map_ui.py`。
- `python -B -m coverage run --source=mshd,services,gateways,libs -m unittest discover -s tests -p 'test_*.py'`，详细覆盖率为 `tmp/m3-coverage.json`。导入失败注入用例会产生日志，回滚断言通过。
- 素材按 T02-09 保留数据质量结果，按 T05-03/04/07 保存集成、失败回滚及性能覆盖率结果，按 T06-05 保存重启和恢复结果。

本机 Compose 配置和容器冒烟验证通过。正式备份演练与 RC 发版仍待项目级验收。31 条灾损观察继续作为待映射素材。本报告中的性能和覆盖率为变更前基线。成员 B 后续历史版本、归档、只读角色和 Excel 的回归见 [M2 收尾记录](B-M2-closeout.md)。

## T06-04 跨电脑 LAN 验收准备

现场检查时主机 WLAN IPv4 为 `10.21.208.9/17`，Windows 网络配置文件为 Public。Docker Linux 引擎 29.7.2 可用。项目的默认端口绑定是回环地址。临时覆盖文件 `tmp/m3-lan-check/compose.lan.yaml` 已通过 Compose 配置解析，只生成指定主机地址的 `18066 → 8066/tcp` 映射。该检查只解析配置，尚未在当前 WLAN 发布端口或修改防火墙。按用户决定，T06-04 延期，优先完成[本机可汇报、可演示流程](B-project-presentation.md)。

1. 主机与另一台电脑接入同一个可信热点或受控局域网；分别用 `ipconfig` 记录实际物理网卡 IPv4。用新地址启动隔离项目 `mshd-m3-lan`，绑定主机物理网卡 IP 的 TCP 18066，使用独立 SQLite 卷和临时令牌。若需要防火墙放行，范围限于该端口、主机地址及指定客户端 IP。
2. 主机关闭 IDE 后，第二台电脑在 PowerShell 执行以下命令，并从浏览器打开同一主页地址：

   ```powershell
   $base = 'http://<主机IPv4>:18066'
   Test-NetConnection <主机IPv4> -Port 18066
   curl.exe -sS --max-time 8 -i "$base/api/health"
   curl.exe -sS --max-time 8 -o NUL -w "%{http_code}\n" "$base/"
   curl.exe -sS --max-time 8 -o NUL -w "%{http_code}\n" "$base/api/reports"
   ```

3. 通过条件为 TCP 可达、健康接口 HTTP 200 且状态为 `ok`、浏览器主页可打开、匿名报送查询 HTTP 401。保留第二台电脑发出的命令结果和浏览器截图，记录网络类型、主机与测试机、时间和提交版本，截图隐藏凭据。超时应结合主机自测、客户端 IP、防火墙及无线客户端隔离判别。测试后停止隔离项目并移除临时防火墙规则，保留测试卷。

PR 草案：验证两次地震首批真实文字数据的导入、鉴权、重复处理和备份恢复，并记录性能、覆盖率与部署验收缺口。
