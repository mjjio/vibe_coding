# Insight Agent

面向经营分析场景的多轮归因分析系统。项目提供会话、附件、实时任务、工具过程、六部分结构化结果、HTML/Markdown 报告，以及可选的 DeepAgents/Data Agent/MCP 集成。

## 快速启动（无外部模型）

```powershell
Copy-Item .env.example .env
# 编辑 .env，将 CHANGE_ME 替换为虚拟机 MySQL 用户的实际密码
uv sync --extra dev
uv run python scripts/init_remote_db.py
uv run python run.py
```

打开 <http://localhost:7300> 使用工作台，或打开 <http://localhost:7300/docs> 调试 API。默认数据库连接指向虚拟机 `192.168.10.150:3306`；测试套件仍使用独立 SQLite，不会修改远程数据。

## Docker Compose

```bash
docker compose up --build
```

Compose 使用虚拟机 `192.168.10.150` 上的 MySQL，并在本机容器运行 Redis。`./data` 会绑定到容器 `/app/data`，因此本机与 Docker 会共用上传附件、工作区和导出文件；不要再为同一路径另建 Docker 命名卷。首次启动自动建表；启动前必须从 `.env.example` 创建 `.env`。生产环境应使用 Alembic 迁移、强密码和外部密钥管理。

首次本地登录可使用 `.env` 中配置的 `AUTH_ADMIN_USERNAME` / `AUTH_ADMIN_PASSWORD` 或分析员账号。管理员可以访问系统配置接口，分析员只能访问本人拥有的会话、附件、任务和报告。认证令牌保存在 HttpOnly Cookie 中，前端代码无法直接读取。

## 目录

- `app/api/`：纯 HTTP/WebSocket 接口层，不访问数据库和文件系统。
- `app/application/`：业务用例与依赖端口，不依赖 FastAPI/SQLAlchemy。
- `app/infrastructure/`：数据库、存储、认证、模型、Data Agent 和报告适配。
- `fd/`：React/Vite/shadcn 风格前端。
- `.deepagents/skills/insight/`：归因分析 Skill。
- `examples/`：两个可重复演示的数据场景。
- `tests/`：API、WebSocket、权限、存储和完整分析链路测试。
- `docs/`：架构、接口协议、部署和演示手册。

## 运行模式

| 模式 | 配置 | 用途 |
|---|---|---|
| 演示模式 | `MODEL_PROVIDER=demo` | 无模型密钥也可稳定跑通验收链路 |
| DeepSeek 模式 | `MODEL_PROVIDER=deepseek`、`MODEL_NAME=deepseek-v4-flash` | 通过 OpenAI 兼容接口启用 DeepAgents 适配器 |
| Data Agent | `DATA_AGENT_ENABLED=true` | `db_query` 通过 SSE 查询外部业务数据 |

详细说明见 [docs/三层架构说明.md](docs/三层架构说明.md)、[docs/开发与部署手册.md](docs/开发与部署手册.md)、[docs/接口与实时协议.md](docs/接口与实时协议.md) 和 [docs/需求覆盖与迭代清单.md](docs/需求覆盖与迭代清单.md)。
