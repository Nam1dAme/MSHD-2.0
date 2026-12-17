# 06 本机Docker部署（Flask + SQLite）

正式部署在一名成员的Windows电脑，WSL2 + Docker Desktop + Compose v2。无需云服务器、独立虚拟机或MySQL服务。建议16GB内存、40–60GB空闲磁盘，实际资源以测试为准。C在M0验证主机、网络、虚拟化；M1首次部署可运行数据闭环。最终关闭IDE仍可使用。

## 服务及配置
| 服务/资源 | 方案 |
|---|---|
| app | 一个Linux应用容器，锁定Python依赖，Flask + Waitress同时提供静态页面及API |
| 端口 | 建议主机8080→容器8066（沿用原应用默认端口），容器内监听0.0.0.0；受控LAN才开放主机端口 |
| 数据库 | SQLite业务库、WAL/SHM等同置本地命名卷目录；区划库实际文件只读挂载或镜像初始化 |
| 媒体 | 独立持久化目录/命名卷；数据库只存元数据和关联 |
| Nginx | 可选，非必需；若引入需评审代理头、文件大小及安全 |

新增Dockerfile、compose.yaml、.dockerignore、.env.example、健康检查及初始化/迁移说明。现有 `python -m mshd` 默认监听127.0.0.1:8066；需设置 `MSHD_HOST=0.0.0.0`，`MSHD_PORT=8066`，`MSHD_DB`/`MSHD_REGIONS_DB` 指向容器内实际文件。现有入口要求非回环监听时MSHD_TOKEN至少24字符：M0/M1若暂用原Token必须用安全注入并限制访问，M2完成正式角色认证、修改启动检查并明确外部API认证，禁止为启动容器绕过认证。正式环境不启用 `--demo`。禁止在正式容器挂载源码热更新。依赖锁定、镜像标签、实际启动命令记录；定时线程单进程运行，退出及重启行为测试。

初始化前验证 `data/regions.db` 文件头不是LFS指针，使用实际LFS对象或按老师XLS重建；记录哈希和来源。迁移前备份业务库和媒体；迁移幂等、失败可回滚，禁止容器每次启动清空数据。SQLite在线备份使用backup API或经验证的现有脚本，媒体一致性需协调；不要直接拷贝正在写入的主DB文件作为完整备份。

## 操作草案（待实际实现并验证）
```bash
docker compose version
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
docker compose logs --tail=100
```
访问 `http://localhost:8080`，另一台电脑使用实际LAN IP；防火墙仅开放必要端口，校园网隔离时试可信热点或记录限制。HTTP仅用于受控演示，公开部署需要HTTPS及额外安全检查。不要使用 `down -v` 删除数据。

## 验收
| 检查 | 证据 |
|---|---|
| 镜像构建 | build日志、镜像标签、commit |
| 运行健康 | compose ps、健康接口、必要日志 |
| 独立运行 | 关闭IDE后本机访问；另一电脑LAN访问 |
| 持久化 | 同一记录与媒体重启前后比对 |
| 复部署与恢复 | 另一电脑使用同配置/镜像、数据包复现；独立库恢复验证 |
| 离线 | 预拉取/导出镜像，准备本地地图及媒体，断网演练 |

C负责T06-01~05；B提供迁移/备份/数据证据，A提供接入与健康检查。所有命令为目标方案，不是已执行结果。答辩备用录像仅作故障兜底，不能冒充现场演示。
