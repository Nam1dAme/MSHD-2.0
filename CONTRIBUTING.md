# 团队协作指南

欢迎参与 **MSHD 2.0** 协作开发。为了保持仓库整洁、减少合并冲突，请遵循以下约定。

## 1. 环境准备

```bash
git lfs install
git clone https://github.com/Nam1dAme/MSHD-2.0.git
cd MSHD-2.0
git lfs pull

python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
```

如需运行文档构建脚本或浏览器端到端测试：

```bash
pip install -r requirements-dev.txt
npm install
```

## 2. 分支与提交规范

- `main` 分支保持随时可运行、CI 全部通过；请勿直接推送未验证的修改到 `main`。
- 开发新功能或修复问题请拉取特性分支：`feat/<主题>`、`fix/<主题>`、`docs/<主题>`、`refactor/<主题>`。
- 提交信息使用简明中文前缀：`feat:`、`fix:`、`docs:`、`refactor:`、`test:`、`chore:`。

## 3. 代码结构与约束

- **后端代码**统一放在 `mshd/` 包内，路由按业务拆分为 `mshd/routes/` 下的 Flask Blueprint；新增函数请补充 Python Type Hints 与简要中文说明。
- **前端代码**采用原生 ES Modules（`static/js/`），禁止新增隐式全局变量；所有用户输入拼接到 HTML 前必须通过 `esc()` 转义。
- **大文件与运行数据**：`data/regions.db` 由 Git LFS 托管；切勿提交 `*.db`（业务/演示库）、`lib/vendor/`、`backups/`、`tmp/`、`dist/` 或本机绝对路径。
- **代码风格**：遵循 `.editorconfig`（UTF-8、LF 换行；Python 4 空格，前端 JS/CSS/HTML 2 空格）与 `pyproject.toml` 中的 Ruff 规则。

## 4. 提交 PR 前自检

```bash
# 1. 后端 19 组隔离测试
python -B tests/test_system.py

# 2. 性能基准检查（默认输出到 tmp/perf.json，不污染仓库）
python -B tests/perf.py

# 3. 前端脚本语法检查
node --check static/js/main.js
```

如修改了 `docs/0*.md` 或 `scripts/docs/diagrams.py`，请同步运行 `python -B scripts/docs/diagrams.py` 与文档校验脚本。
