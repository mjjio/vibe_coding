# 测试与验收

## 测试数据

`examples/vulnerable_app/app.py` 是专用的故意脆弱样例，覆盖以下规则：

- 动态 `eval`。
- `shell=True` 命令执行。
- SQL 字符串拼接。
- 硬编码凭证。

该样例只能用于本地/隔离测试，不得部署为真实服务。

## 自动测试

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest -q
cd frontend
npm install
npm run build
```

`tests/test_full_flow.py` 验证健康检查、一次性初始化、登录会话、完整评估状态机、至少三项漏洞、攻击路径、报告和下载，以及普通用户对管理员接口的越权拒绝。

## 手工验收

1. 首次访问显示初始化页，错误初始化令牌返回 403。
2. 管理员能创建普通用户，普通用户看不到系统配置入口。
3. 创建演示项目并启动；五个阶段从等待变为运行、完成。
4. Worker、漏洞、路径和日志随 WebSocket 事件刷新。
5. 完成后报告可预览并下载 Markdown。
6. 运行中的项目不能重复启动或删除；停止后保留已完成结果。
7. 普通用户无法访问其他用户项目；管理员可以查看全部项目。
