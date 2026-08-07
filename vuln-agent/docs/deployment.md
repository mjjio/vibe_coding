# 部署与运维

## Compose 服务

- `api`：FastAPI、静态前端和 WebSocket，暴露 7400。
- `worker`：Celery Worker，不暴露端口。
- `redis`：Celery Broker 和事件 Streams。

业务数据不再由 Compose 创建数据库容器，而是连接 `192.168.10.150:3306/customer_service` 上已有的 MySQL 8.4。VulnAgent 表统一使用 `va_` 前缀，不会覆盖 InsightAgent 已有的 `users`、`system_configs` 等表。

`api` 与 `worker` 必须挂载相同的 `./data:/app/data`，否则 Worker 生成的报告无法由 API 下载。源码只读挂载到 `/sources`。

## 必须替换的配置

- `BOOTSTRAP_TOKEN`：首次初始化凭证，初始化后仍建议轮换。
- `DATABASE_URL`：现有 MySQL 的完整异步连接串，驱动必须为 `mysql+asyncmy`。
- `COOKIE_SECURE=true`：HTTPS 环境必须开启。
- `MODEL_API_KEY`：仅通过环境变量或密钥管理系统注入。
- `SOURCE_ROOTS`：本地源码的允许根目录；容器固定为 `/sources`。
- `GIT_ALLOWED_HOSTS`：允许克隆的 Git 主机，避免任意网络地址访问。

不要把 `.env`、`data` 或源码快照提交到仓库。

## 常用命令

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f api worker
docker compose restart api worker
docker compose down
```

`docker compose down` 不会影响虚拟机上的 MySQL；显式添加 `-v` 只会删除 Compose 的 Redis 卷，请谨慎使用。

## 健康检查与排障

- `GET /health` 返回 API 健康状态和执行器模式。
- `GET /api/system/tools` 显示内置扫描器、Semgrep、Trivy 是否可用。
- 项目失败原因记录在 `project_runs.error_message`，Worker 错误记录在 `worker_tasks.error_message`。
- 页面“运行日志”最多显示最近 500 条项目日志。

## 生产安全加固

反向代理应启用 TLS、安全响应头和请求体上限。漏洞验证执行节点需与控制面隔离；Rootless Docker 容器默认断网，使用只读源码、临时可写工作目录、非 root UID、`cap-drop=ALL`、`no-new-privileges`、CPU/内存/PID/时间/输出限额。不要把 Docker Socket 暴露给 API 或 Agent。
