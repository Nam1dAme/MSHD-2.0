# 团队协作指南

**现行协作基准为 [v1.2](docs/baseline/README.md)**。先读 [AGENTS.md](AGENTS.md)、[成员入口](docs/baseline/START-HERE.md) 和 [工程规范](docs/baseline/05-ENGINEERING-STANDARD.md)。按 [原型实测和首批任务](docs/baseline/M0-HANDOVER.md) 定位工作。旧的模拟数据、物理删除、过期清理及共享令牌仅限原型；正式数据、版本、权限和 Docker 交付按 [19 项需求](docs/baseline/01-REQUIREMENTS.md) 验收。

## 1. 环境准备

```bash
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull
git lfs fsck

python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
python -m pip install -r requirements.txt
```

如需运行文档构建脚本或浏览器端到端测试：

```bash
python -m pip install -r requirements-dev.txt
npm install
```

## 2. 分支与提交规范

1. 在 [Issues](https://github.com/Nam1dAme/MSHD-2.0/issues) 和 [团队看板](https://github.com/users/Nam1dAme/projects/1/views/2) 确认责任人、优先级、里程碑、依赖和验收标准。按实际状态维护 Backlog / Ready / In Progress / In Review / Testing / Done。阻塞原因写回 Issue。
2. 确认工作区干净，执行 `git switch main`、`git pull --ff-only origin main`，再从最新 main 创建短期分支，例如 `git switch -c docs/2-requirements`。禁止直推或强推 main。
3. PR 关联 Issue 和需求编号，说明测试、风险和证据。普通 PR 至少一名其他成员批准，公共基准、架构、接口、DDL 和编码规则变更须三人共同确认。涉及公共契约先在 Issue 提案，评审同意后实施，保留决策依据。
4. CI 通过、评审完成后使用 **Squash and merge**。分支保护只强制最低评审人数，公共变更另核对三人意见。按 [阶段门禁](docs/baseline/04-TEAM-PLAN.md) 独立验收里程碑。

- 开发新功能或修复问题请拉取特性分支：`feat/<主题>`、`fix/<主题>`、`docs/<主题>`、`refactor/<主题>`。
- 提交信息使用简明中文前缀：`feat:`、`fix:`、`docs:`、`refactor:`、`test:`、`chore:`。

## 3. 代码结构与约束

- **后端代码**按限界上下文拆分到 `services/<service>/src/` 下的六个微服务包（接入解码、编码标准与空间基准、灾情全周期治理、态势感知、开放分发、身份审计），模块目录与 `architecture_design.md` 保持一致；入站路由在各服务的 `api.py`，应用装配与请求治理在 `gateways/`，`mshd/` 仅保留 `python -m mshd` 兼容启动入口与演示数据装载。新增函数请补充 Python Type Hints 与简要中文说明。
- **前端代码**采用原生 ES Modules（`web/js/`），禁止新增隐式全局变量；所有用户输入拼接到 HTML 前必须通过 `esc()` 转义。浏览器访问路径仍为 `/static/...`（Flask 将 `web/` 目录映射到 `/static`）。
- **大文件与运行数据**：`data/regions.db` 由 Git LFS 托管；切勿提交 `*.db`（业务/演示库）、`lib/vendor/`、`backups/`、`tmp/`、`dist/` 或本机绝对路径。
- **代码风格**：遵循 `.editorconfig`（UTF-8、LF 换行；Python 4 空格，前端 JS/CSS/HTML 2 空格）与 `pyproject.toml` 中的 Ruff 规则。

**资料与素材**　受限原文、XLS、原始媒体和凭证仅留在授权空间。团队用 [素材目录](evidence/team/README.md) 登记脱敏技术证据，原型 `evidence/` 历史文件保持原样。代表性 AI 协作同步记入 [AI 使用记录](docs/baseline/AI-USAGE-LOG.md)。

## 4. 提交 PR 前自检

```bash
# 1. 后端 23 组隔离测试
python -B tests/test_system.py

# 2. 性能基准检查（默认输出到 tmp/perf.json，不污染仓库）
python -B tests/perf.py

# 3. 前端入口语法检查
node --check web/js/main.js
```

完整语法检查范围见 [CI](.github/workflows/ci.yml)，包括所有 `web/js/*.js`、`tests/*.cjs` 及 `scripts/docs/figures.cjs`。原型性能脚本会写入 `tmp/perf.json`，需要保留旧结果时请先另存。

如修改了 `docs/0*.md` 或 `scripts/docs/diagrams.py`，请同步运行 `python -B scripts/docs/diagrams.py` 与文档校验脚本。
