# 架构说明

## 分层边界

后端依赖方向固定为 `API → application → domain/orchestration → infrastructure`：

- `vulnagent/api`：HTTP、Cookie、WebSocket、请求/响应转换，不写业务规则。
- `vulnagent/application`：项目、用户、配置等用例编排和权限判断。
- `vulnagent/domain`：枚举与 Pydantic 契约，不依赖 FastAPI、数据库或执行器。
- `vulnagent/orchestration`：Celery 入口、阶段状态机、Worker 生命周期和停止检查。
- `vulnagent/agents`：角色定义、Agent Factory/Wrapper/Registry 和最小工具集合。
- `vulnagent/infrastructure`：SQLAlchemy、认证、文件存储、源码执行边界、扫描器、事件和报告。

前端使用组件级模块组织界面；服务端状态由 TanStack Query 管理，当前用户和页面选择由 Zustand 管理，Ant Design 提供全局设计 Token，ECharts 负责资源趋势。

## 运行链路

1. 用户创建项目，系统只保存源码位置和评估目标。
2. 启动时创建 `project_run` 及五个 `runtime_stage`，写入第一条 Outbox 事件。
3. Celery Worker 创建受控源码快照并识别语言/清单。
4. 静态分析 Worker 执行内置规则，并按配置调用 Semgrep/Trivy 适配器。
5. 验证 Worker 只做确定性断言，不执行攻击载荷；确认项落入漏洞表。
6. 高风险漏洞通过有序节点形成攻击路径。
7. 报告 Worker 使用持久化证据生成 Markdown 与 HTML。
8. WebSocket 从 Outbox 按 `event_seq` 增量推送；Redis Streams 用于生产广播与回放扩展。

## 数据真实性

数据库是业务状态唯一真相，进程内 Registry 只缓存正在运行的 Wrapper。模型只参与受限推理，不负责伪造扫描结果，也不能直接访问数据库、Docker Socket 或任意 Shell。即使关闭模型，整个确定性链路仍可完成。

## 状态与停止

项目状态包含 `created/running/completed/failed/stopped`；阶段包含 `idle/running/success/failed/stopped`。每个阶段启动前重新刷新 `stop_requested`，停止属于协作式取消：保存已经提交的结果，并在下一检查点停止后续阶段。

## 存储

业务表包括用户、会话、项目、运行、阶段、Worker、漏洞、攻击路径、聊天、日志、资源、报告、Outbox、系统配置和隔离环境。它们存放在既有 MySQL `customer_service` 库中，并统一使用 `va_` 前缀隔离原项目表。项目文件位于 `DATA_ROOT/{sources,runtime_logs,reports,workspace}/{project_id}`，删除项目时只清理对应项目目录。
