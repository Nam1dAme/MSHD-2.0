# A 架构分支合并前审查

成员 B，M1，B-04～06，F04/F06/F07/F08/F15，关联 #3/#6/#9。已从 origin 拉取 `refactor/architecture-alignment`，FETCH_HEAD 为 `b3f03fe8cb91b04e37045b8b3aa9d9644269aaef`。当前 `B-cyc` 已提交的 HEAD `0ba12d1` 是该提交的祖先，提交历史满足快进条件。当前工作区的 `docs/baseline/AI-USAGE-LOG.md` 有本地修改，A 也改了该文件。集成前需保留两边记录。区划文件及未跟踪原始资料继续留存，团队审批后再安排集成。

## 审查发现

- **阻塞正式数据导入。** `services/ingestion-service/src/ingestion_service/orchestrator/batch_orchestrator.py:103` 先提交灾情写入，:134 再保存导入批次。部分成功模式在 :156 和 :160 有同样的事务边界。隔离库对 `import_batch` 注入写入失败，接口返回 HTTP 500，库里仍有 1 条报送及 0 条批次。调用方重试前无法通过批次追溯首次写入。建议由编排层统一成功路径的事务，或先持久化可恢复批次并明确重试语义，增加失败注入回归。
- **需要确认基线用途。** `services/disaster-lifecycle-service/migrations/001_lifecycle.sql:2` 保留 36 位编码主键，`lifecycle_engine/retention.py:17` 仍物理删除过期灾情。这延续原型行为。仅用于原型组织重构时应明确范围。接收正式历史数据前需评审独立记录身份、来源关联和归档规则。
- **迁移范围有限。** `libs/mshd_shared/src/mshd_shared/database.py:60` 按顺序执行建表脚本。运行预检已确认可打开一条旧版测试记录，但尚未覆盖新列或主键转换、失败回滚及持久化来源迁移。

## 合并准备

在隔离目录用 A 的同一提交及重建区划库执行 `python -B tests/test_system.py`，23 项通过。失败注入在 abort 和 continue 模式均复现 HTTP 500、1 条报送、0 条批次。正式合入前，建议记录 #9 的三人结论，处理批次一致性，保留两边的 AI 使用记录，并让 C 在集成提交上复查前端路径与 Compose。PR 草案可写为“将原型按六个业务域与双网关重组，保持单进程部署及已有调用，验证现有导入查询与旧库兼容”。仓库未执行合并或推送。可将通过的系统测试与批次失败注入分别记录在 T05-03/04。
