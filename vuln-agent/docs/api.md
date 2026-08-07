# API 与权限

Swagger UI：`GET /docs`，OpenAPI：`GET /openapi.json`。

## 系统与认证

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/system/init-status` | 公开 | 判断是否已初始化 |
| POST | `/api/system/init` | 初始化令牌 | 创建唯一的首个管理员 |
| POST | `/api/system/login` | 公开 | 登录并设置 HttpOnly Cookie |
| POST | `/api/system/logout` | 登录 | 撤销服务器会话 |
| GET | `/api/system/me` | 登录 | 当前用户 |
| GET/POST | `/api/system/users` | 管理员 | 查询/创建用户 |
| PATCH | `/api/system/users/{id}/status` | 管理员 | 启用或停用用户 |
| GET | `/api/system/tools` | 登录 | 查看扫描工具可用状态 |
| GET/PUT | `/api/config` | 管理员 | 系统参数 |

## 项目

`POST /api/projects` 创建项目；`GET /api/projects` 只返回当前用户有权访问的项目。管理员可查看全部项目，普通用户仅可访问自己的项目。

项目动作与结果接口：

- `POST /api/projects/{id}/start`
- `POST /api/projects/{id}/stop`
- `DELETE /api/projects/{id}`
- `GET /api/projects/{id}/stages`
- `GET /api/projects/{id}/workers`
- `GET /api/projects/{id}/vulnerabilities`
- `GET /api/projects/{id}/attack-paths`
- `GET /api/projects/{id}/logs`
- `GET /api/projects/{id}/resources`
- `GET /api/projects/{id}/report`
- `GET /api/projects/{id}/report/download`
- `WS /api/projects/{id}/stream?last_event_seq=0`

WebSocket 使用同一 Session Cookie 做握手鉴权。统一事件包含 `event_id`、`event_seq`、`event_type`、`project_id`、`occurred_at` 和 `payload`。
