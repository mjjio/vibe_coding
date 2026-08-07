# VulnAgent

VulnAgent 是根据《技术选型文档.md》实现的源码安全评估系统。当前版本提供可独立运行的完整 MVP：用户与权限、项目管理、阶段状态机、角色 Worker、源码快照、静态分析、确定性验证、攻击路径、实时事件、资源数据和报告导出。

## 已实现能力

- React + TypeScript + Vite 管理端，接入 Ant Design 主题、TanStack Query、Zustand 和 ECharts。
- FastAPI 分层后端，使用 Pydantic 契约和 SQLAlchemy 异步数据访问。
- Argon2id 密码、数据库会话、HttpOnly Cookie、管理员/普通用户 RBAC 和项目所有权检查。
- Celery + Redis 生产任务队列；本地开发使用 eager 模式，无需先安装 Redis。
- 复用 `192.168.10.150` 上的 MySQL 8.4，自动使用 `va_` 表名前缀隔离原有业务表；SQLite 仅用于自动测试。
- Transactional Outbox + Redis Streams + WebSocket 实时通知。
- 八类 Agent 角色定义与最小工具白名单；可选 DeepAgents/LangChain/LangGraph 模型运行时。
- 内置确定性扫描器，并提供 Semgrep CE、Trivy 命令适配器。
- 内置故意脆弱的 Python 测试项目和完整 API 端到端测试。

## 方式一：本地快速启动（推荐开发使用）

环境要求：Python 3.12、uv、Node.js 22+。

```powershell
cd E:\project\analysis\vuln-agent
Copy-Item .env.example .env
# 将 .env 中 DATABASE_URL 的 CHANGE_ME 替换为实际 MySQL 密码
uv sync --extra dev
cd frontend
npm install
npm run build
cd ..
uv run python scripts/init_db.py
uv run python run.py
```

本地热重载只监听 `vulnagent` 源码目录，不监听 `data` 中的源码快照；否则复制待分析的 `.py` 文件会误触发服务重启并中止评估。

访问 <http://localhost:7400>。首次打开会进入管理员初始化页：

- 初始化令牌默认是 `change-this-bootstrap-token`，它来自 `.env` 的 `BOOTSTRAP_TOKEN`。
- 管理员密码至少 10 位。
- 初始化完成后使用刚创建的管理员账户登录。

创建演示项目时填写：

- 项目名称：`内置漏洞样例`
- 源码类型：`本地目录`
- 源码位置：`E:\project\analysis\vuln-agent\examples\vulnerable_app`

本地默认只允许读取 `.env` 中 `SOURCE_ROOTS=./examples` 下的目录。扫描其他开发目录时，请由管理员把 `SOURCE_ROOTS` 改为允许的根目录；Windows 多个目录使用分号分隔，Linux 使用冒号分隔。

点击“开始评估”，数秒内可以在各页签看到阶段、Worker、漏洞、攻击路径、日志和报告。

前端开发模式可另开终端运行：

```powershell
cd frontend
npm run dev
```

Vite 会把 `/api` 和 WebSocket 代理到 `http://localhost:7400`。

## 方式二：Docker Compose 部署

```powershell
cd E:\project\analysis\vuln-agent
Copy-Item .env.example .env
$env:BOOTSTRAP_TOKEN="请替换为随机长令牌"
docker compose up -d --build
docker compose ps
```

访问 <http://localhost:7400>。Compose 会启动 `api`、`worker`、`redis` 三个服务，并直接连接虚拟机 `192.168.10.150:3306` 上已有的 MySQL。容器中的本地源码根目录为 `/sources`，默认映射项目的 `examples` 目录；因此演示项目源码位置填写 `/sources/vulnerable_app`。若要扫描其他宿主机目录：

```powershell
$env:SOURCE_MOUNT="E:\projects"
docker compose up -d
```

然后在页面填写 `/sources/目标项目目录名`。生产环境请把 `COOKIE_SECURE=true` 并通过 HTTPS 反向代理访问。

## 可选模型与安全工具

默认 `AGENT_ENABLED=false`，不配置模型也能跑通全部验收链路。启用模型时：

本地环境先执行 `uv sync --extra dev --extra agent`；Docker 镜像已包含 Agent 可选依赖。然后配置：

```dotenv
AGENT_ENABLED=true
MODEL_NAME=deepseek-chat
MODEL_BASE_URL=https://api.deepseek.com
MODEL_API_KEY=请填写密钥
```

请勿把真实密钥提交到 Git。启用 Semgrep/Trivy 前，需要先在 API/Worker 运行环境安装对应命令，并设置：

```dotenv
SEMGREP_ENABLED=true
TRIVY_ENABLED=true
```

未启用或未安装时，系统会使用内置确定性规则完成演示，不会伪造外部工具结果。

## 验证

```powershell
uv run ruff check .
uv run pytest -q
cd frontend
npm run build
```

测试数据见 [examples/vulnerable_app](examples/vulnerable_app)，测试链路见 [tests/test_full_flow.py](tests/test_full_flow.py)。更多说明：

- [架构说明](docs/architecture.md)
- [API 与权限](docs/api.md)
- [部署与运维](docs/deployment.md)
- [测试与验收](docs/testing.md)

## 安全边界

默认 `EXECUTOR_MODE=safe_demo` 只复制并静态读取源码，不执行目标项目或攻击载荷。当前仓库是可验收 MVP，不应直接用来分析不可信恶意代码。生产漏洞验证必须部署在独立 Rootless Docker 执行节点，使用只读源码挂载、断网、非 root 用户、能力清空、资源限额和超时回收。
