# VulnAgent 从零到一构建教程

> AI 驱动的自动化漏洞挖掘与验证系统 —— 完整构建指南

---

## 目录

- [第一部分：理论基础](#第一部分理论基础)
  - [第一章 AI Agent 与框架基础](#第一章-ai-agent-与框架基础)
  - [第二章 VulnAgent 项目总览](#第二章-vulnagent-项目总览)
- [第二部分：环境搭建](#第二部分环境搭建)
  - [第三章 环境准备与项目创建](#第三章-环境准备与项目创建)
- [第三部分：从零构建系统](#第三部分从零构建系统)
  - [第四章 数据层 -- 打地基](#第四章-数据层----打地基)
  - [第五章 LLM 集成层 -- 接大脑](#第五章-llm-集成层----接大脑)
  - [第六章 工具层 -- 装工具箱](#第六章-工具层----装工具箱)
  - [第七章 Agent 层 -- 造工人](#第七章-agent-层----造工人)
  - [第八章 DecisionBrain -- 建指挥部](#第八章-decisionbrain----建指挥部)
  - [第九章 Docker 沙箱 -- 造安全屋](#第九章-docker-沙箱----造安全屋)
  - [第十章 Web API 层 -- 开大门](#第十章-web-api-层----开大门)
  - [第十一章 总装与入口 -- 拧钥匙](#第十一章-总装与入口----拧钥匙)
  - [第十二章 启动运行与验证](#第十二章-启动运行与验证)

---


# 第一部分：理论基础

## 第一章 AI Agent 与框架基础

### 1.1 什么是 AI Agent？

**生活类比：装修公司**

想象你要装修一套新房子。你可以选择自己动手（传统编程），但更高效的方式是请一家装修公司：

| 装修公司角色 | AI Agent 对应概念 |
|---|---|
| 设计师 | LLM（大语言模型）—— 负责思考和决策 |
| 工具箱（电钻、锯子、刷子） | Tools（工具）—— Agent 可以调用的能力 |
| 施工队长 | Agent Framework —— 协调整个工作流程 |
| 施工图纸 | Prompt（提示词）—— 告诉 Agent 要做什么 |
| 监理 | Human-in-the-Loop —— 人类监督和审批 |

传统的 LLM 对话就像你打电话咨询设计师："厨房怎么布局好？"——设计师给你建议，但不会动手。而 AI Agent 就像你把钥匙交给装修公司——它不仅能思考方案，还能拿起工具实际操作：读文件、执行命令、调用 API，并根据结果调整下一步计划。

**AI Agent 的核心循环：**

```text
感知 (Perceive) -> 思考 (Think) -> 行动 (Act) -> 观察 (Observe) -> 再思考...
```

```mermaid
graph LR
    A[接收任务] --> B[LLM 思考]
    B --> C{需要行动吗?}
    C -->|是| D[调用工具]
    D --> E[观察结果]
    E --> B
    C -->|否| F[返回答案]
```

### 1.2 三层框架：LangChain / LangGraph / DeepAgents

VulnAgent 的底层建立在三个框架之上，它们的关系就像**积木的三层**：

| 层级 | 框架 | 职责 | 类比 |
|---|---|---|---|
| 第一层 | **LangChain** | LLM 调用、工具绑定、消息格式化 | 基础动作——拿锤子、刷油漆 |
| 第二层 | **LangGraph** | 状态图、条件分支、循环控制 | 施工流程图——决定先做什么后做什么 |
| 第三层 | **DeepAgents** | 任务规划、子 Agent 生成、记忆管理 | 项目经理——拆分任务、分配施工队 |

**LangChain** 负责最基础的"动作"：调用 LLM、格式化消息、绑定工具。就像工人知道怎么拿锤子钉钉子。

**LangGraph** 负责"流程编排"：用状态图（StateGraph）定义工作流程。就像施工进度表——先水电、再瓦工、再油漆，每步完成后检查是否需要返工。核心概念是 **StateGraph**：

```python
from langgraph.graph import StateGraph, END

# 定义状态图
graph = StateGraph(MyState)
graph.add_node("plan", plan_fn)       # 添加处理节点
graph.add_node("execute", exec_fn)
graph.add_edge("plan", "execute")     # 固定边：plan -> execute
graph.add_conditional_edges(          # 条件边：根据状态决定走向
    "execute",
    should_continue,
    {"continue": "plan", "end": END}
)
compiled = graph.compile()            # 编译为可执行图
```

**DeepAgents** 负责"高层管理"：自动规划任务、生成子 Agent、管理上下文记忆。就像项目经理——接到"装修这套房"的需求后，自动拆分成水电、瓦工、油漆等子任务，分配给不同的施工队。

```python
from deepagents import create_deep_agent

agent = create_deep_agent(
    model=llm,                # LLM 实例
    tools=[tool1, tool2],     # 可用工具列表
    system_prompt="你是...",   # 系统提示词
)
result = agent.invoke({"messages": [HumanMessage(content="分析这段代码")]})
```

### 1.3 核心概念速查表

| 概念 | 解释 | 在 VulnAgent 中的体现 |
|---|---|---|
| **Agent** | 具备工具调用能力的 LLM 执行单元 | 6 种专业 Agent（侦察、分析、验证等） |
| **Tool** | Agent 可以调用的外部能力 | 命令执行、文件读写、容器管理等 7 类工具 |
| **StateGraph** | 有向图，节点是处理函数，边是状态流转 | DecisionBrain 的 plan->execute->persist 循环 |
| **State** | 在图中流转的数据 | BrainState（项目信息、漏洞发现、Agent 队列等） |
| **Middleware** | 拦截和修改 Agent 行为的中间件 | SummarizationMiddleware（上下文压缩） |
| **Memory** | Agent 的长期记忆 | brain_memory（JSON 持久化到数据库） |

---


## 第二章 VulnAgent 项目总览

### 2.1 VulnAgent 是什么？

VulnAgent 是一个 **AI 驱动的自动化漏洞挖掘与验证系统**。它的核心理念是：

> 用一个 AI "安全团队"替代人工安全评估的重复性工作。

就像一家虚拟的安全公司，VulnAgent 拥有：
- **侦察专家**（OpsEnvScout）：扫描目标环境，摸清技术栈
- **代码审计师**（AnalyzeCommon）：逐行审计源代码中的漏洞
- **渗透测试员**（VerifierCommon）：构造 PoC 验证漏洞是否可利用
- **报告编写员**（ReportCommon）：将发现整理成专业安全报告
- **运维工程师**（OpsCommon）：管理容器、部署环境
- **通用助手**（GeneralCommon）：处理杂项任务

而指挥这些"员工"的是 **DecisionBrain（决策大脑）**——它分析形势、分配任务、推进流程，就像安全团队的技术总监。

### 2.2 系统架构全景

```mermaid
graph TB
    subgraph "用户交互层"
        Web[Web 前端]
        API[FastAPI REST API]
        WS[WebSocket 实时通信]
    end

    subgraph "项目管理层"
        PM[ProjectManager]
    end

    subgraph "决策层"
        Brain[DecisionBrain<br>LangGraph StateGraph]
    end

    subgraph "Agent层"
        Factory[Agent Factory]
        Wrapper[Agent Wrapper]
        Registry[Agent Registry]
        DH[Digital Human]
    end

    subgraph "工具层"
        CMD[命令执行]
        FILE[文件操作]
        CTR[容器管理]
        BR[浏览器]
        RPT[报告生成]
        GH[GitHub]
        FS[飞书通知]
    end

    subgraph "基础设施层"
        LLM[LLM Client]
        DB[(MySQL)]
        Docker[Docker 沙箱]
        Token[Token 追踪]
    end

    Web --> API
    Web --> WS
    API --> PM
    PM --> Brain
    Brain --> Factory
    Factory --> Wrapper
    Wrapper --> Registry
    Brain --> DH
    Wrapper --> CMD & FILE & CTR & BR & RPT & GH & FS
    Factory --> LLM
    PM --> DB
    Brain --> DB
    CMD --> Docker
    Token --> DB
```

### 2.3 项目目录结构

```text
VulnAgent/
+-- vulnagent/                  # Python 主包
|   +-- __init__.py
|   +-- main.py                 # FastAPI 应用入口
|   +-- database.py             # ORM 模型 + 数据库引擎
|   +-- config.py               # 数据库驱动的配置管理
|   +-- models.py               # Pydantic 数据传输模型
|   +-- sandbox.py              # Docker 沙箱管理
|   +-- project_manager.py      # 项目生命周期管理
|   +-- llm/                    # LLM 集成层
|   |   +-- client.py           # LLM 客户端工厂（多密钥轮询）
|   |   +-- token_utils.py      # Token 计数与截断
|   |   +-- token_usage.py      # Token 使用量追踪
|   |   +-- brain_memory.py     # Brain 记忆持久化
|   +-- tools/                  # 工具层
|   |   +-- tool_manager.py     # 工具注册表与工厂
|   |   +-- cmd_tools.py        # 命令执行工具
|   |   +-- file_tools.py       # 文件操作工具
|   |   +-- container_tools.py  # 容器管理工具
|   |   +-- browser_tools.py    # 网页抓取工具
|   |   +-- report_tools.py     # 报告生成工具
|   |   +-- github_tools.py     # GitHub 集成工具
|   |   +-- feishu_tools.py     # 飞书通知工具
|   +-- agents/                 # Agent 层
|   |   +-- factory.py          # Agent 创建工厂
|   |   +-- wrapper.py          # Agent 生命周期包装器
|   |   +-- registry.py         # Agent 实例注册表
|   +-- brain/                  # 决策大脑层
|   |   +-- state.py            # BrainState 状态定义
|   |   +-- tools.py            # Brain 决策工具
|   |   +-- exploit_store.py    # 漏洞存储 CRUD
|   |   +-- chat.py             # 团队聊天管理
|   |   +-- digital_human.py    # 数字人角色分配
|   |   +-- graph.py            # StateGraph 核心编排
|   +-- api/                    # Web API 层
|       +-- auth.py             # JWT 认证
|       +-- router.py           # 主路由汇总
|       +-- projects.py         # 项目管理 API
|       +-- config_api.py       # 配置管理 API
|       +-- digital_human_api.py # 数字人管理 API
|       +-- websocket.py        # WebSocket 实时推送
+-- dockerfile/                 # Docker 沙箱镜像定义
|   +-- dockerfile.aisandbox/   # 通用渗透测试工具箱
|   +-- dockerfile.java_env/    # Java 审计环境
+-- frontend/                   # Web 前端（预编译）
+-- requirements.txt            # Python 依赖
+-- .env.example                # 环境变量模板
+-- docs/                       # 文档目录
```

### 2.4 数据流：一次完整的漏洞挖掘过程

让我们跟踪一次完整的漏洞挖掘流程，理解数据是如何在各层之间流转的：

```mermaid
sequenceDiagram
    participant U as 用户
    participant API as FastAPI
    participant PM as ProjectManager
    participant Brain as DecisionBrain
    participant Agent as Agent团队
    participant Sandbox as Docker沙箱
    participant DB as MySQL

    U->>API: POST /api/projects 创建项目
    API->>PM: create_project
    PM->>DB: 写入项目记录
    PM->>Sandbox: start_sandbox 启动容器

    U->>API: POST /api/projects/name/start
    API->>PM: start_brain
    PM->>Brain: run_brain 后台任务

    loop Brain 循环
        Brain->>Brain: plan_node LLM决策
        Brain->>Agent: dispatch_agent 派发任务
        Agent->>Sandbox: exec_command
        Sandbox-->>Agent: 执行结果
        Agent-->>Brain: 返回结果
        Brain->>DB: save_finding 保存漏洞
        Brain->>DB: persist 保存记忆
    end

    Brain->>DB: 更新状态为 completed
    U->>API: GET /api/projects/name
    API-->>U: 漏洞列表和报告
```

### 2.5 Brain 阶段流转

DecisionBrain 按照固定的阶段顺序推进漏洞挖掘流程：

```mermaid
graph LR
    S[scout<br>环境侦察] --> A[analyze<br>代码分析]
    A --> V[verify<br>漏洞验证]
    V --> R[report<br>报告生成]
    R --> D[done<br>完成]
```

每个阶段有对应的 Agent 类型：

| 阶段 | Agent 类型 | 职责 |
|---|---|---|
| scout | OpsEnvScoutAgent | 扫描目标环境的技术栈、端口、目录结构 |
| analyze | AnalyzeCommonAgent | 审计源代码中的安全漏洞 |
| verify | VerifierCommonAgent | 通过 PoC 验证漏洞可利用性 |
| report | ReportCommonAgent | 整理发现，生成专业安全报告 |

### 2.6 构建路线图

接下来的章节将按照**依赖顺序**从底向上构建整个系统。每一章我们都会：
1. 解释该模块的**职责和设计思路**
2. 给出**完整可运行的代码**（带详细注释）
3. 用**图表**展示关键流程
4. 说明与其他模块的**依赖关系**

---


# 第二部分：环境搭建

## 第三章 环境准备与项目创建

> 本章内容整合自《部署运行教程》，帮助你从零搭建开发和运行环境。

### 3.1 环境要求

| 组件 | 版本要求 | 用途 |
|---|---|---|
| Python | >= 3.10 | 运行 VulnAgent 后端 |
| MySQL | >= 5.7 | 存储项目数据、配置、漏洞发现 |
| Docker | >= 20.0 | 运行沙箱容器（安全工具执行环境） |
| Node.js | >= 16（可选） | 前端开发（如需修改前端） |
| Git | 任意版本 | 克隆项目代码 |

### 3.2 数据库准备

#### 方式一：直接安装 MySQL

```bash
# Ubuntu / Debian
sudo apt update
sudo apt install mysql-server -y
sudo systemctl start mysql

# macOS (Homebrew)
brew install mysql
brew services start mysql
```

#### 方式二：使用 Docker 运行 MySQL（推荐）

```bash
docker run -d \
  --name vulnagent-mysql \
  -e MYSQL_ROOT_PASSWORD=root \
  -e MYSQL_DATABASE=vulnagent \
  -e MYSQL_CHARSET=utf8mb4 \
  -p 3306:3306 \
  mysql:8.0
```

#### 创建数据库

```sql
-- 连接 MySQL
mysql -u root -p

-- 创建数据库
CREATE DATABASE IF NOT EXISTS vulnagent
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- 验证
SHOW DATABASES;
```

> **说明**：VulnAgent 启动时会自动建表和写入种子数据，你只需要确保数据库存在即可。

### 3.3 获取项目代码

```bash
# 克隆项目
git clone <项目仓库地址>
cd VulnAgent
```

### 3.4 Python 环境配置

```bash
# 创建虚拟环境（推荐）
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

`requirements.txt` 中的核心依赖：

```text
fastapi          # Web 框架
uvicorn          # ASGI 服务器
sqlalchemy       # ORM 框架
aiomysql         # MySQL 异步驱动
langchain-openai # LangChain OpenAI 集成
langgraph        # 状态图编排
deepagents       # Agent 框架
python-jose      # JWT 令牌
tiktoken         # Token 计数
python-dotenv    # 环境变量管理
pydantic         # 数据验证
```

### 3.5 环境变量配置

复制模板并编辑：

```bash
cp .env.example .env
```

`.env` 文件内容：

```env
# 数据库连接（必填）
VULNAGENT_DATABASE_URL=mysql+aiomysql://root:123321@localhost:3306/vulnagent?charset=utf8mb4

# 数据文件目录
VULNAGENT_DATA_DIR=./data

# 服务监听配置
VULNAGENT_HOST=0.0.0.0
VULNAGENT_PORT=9999
```

### 3.6 Docker 沙箱镜像构建

VulnAgent 使用两个 Docker 沙箱镜像来隔离安全工具的执行：

| 镜像名 | 用途 | 包含的工具 |
|---|---|---|
| `aisandbox` | 通用渗透测试工具箱 | nmap、sqlmap、dirsearch、phpggc 等 |
| `java_env` | Java 项目审计环境 | JDK 8/11/17/21/24、Maven、Gradle、Tomcat |

```bash
# 构建通用沙箱镜像
cd dockerfile/dockerfile.aisandbox
docker build -t aisandbox .

# 构建 Java 环境镜像
cd ../dockerfile.java_env
docker build -t java_env .

# 验证镜像
docker images | grep -E "aisandbox|java_env"
```

> **提示**：首次构建可能需要 10-30 分钟（取决于网络速度）。也可以在启动服务后通过 Web 界面的初始化向导来构建。

也可以使用资料提供的构建好的镜像直接使用：

**导入镜像（在目标机器上）：**

```powershell
docker load -i aisandbox.tar
docker load -i java_env.tar
```

### 3.7 快速启动服务

```bash
# 确保在项目根目录，虚拟环境已激活
python -m vulnagent.main
```

启动成功后你会看到：

```text
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     VulnAgent started
INFO:     Uvicorn running on http://0.0.0.0:9999
```

打开浏览器访问 `http://localhost:9999`，进入初始化向导：

1. **创建管理员账号**：设置用户名和密码
2. **配置 LLM**：填入 OpenAI API Key（或兼容的 API 地址）
3. **构建沙箱镜像**：点击"构建"按钮（如果还没手动构建）

### 3.8 LLM 配置说明

VulnAgent 支持任何兼容 OpenAI API 格式的大模型服务：

| 配置项 | 说明 | 示例值 |
|---|---|---|
| `LLM_API_KEY` | API 密钥（支持多个，逗号分隔） | `sk-xxx,sk-yyy` |
| `LLM_BASE_URL` | API 地址 | `https://api.openai.com/v1` |
| `LLM_MODEL_NAME` | 模型名称 | `gpt-4o` |
| `LLM_MAX_REQUEST` | 最大并发请求数 | `5` |

**多密钥轮询**：如果填入多个 API Key（用逗号分隔），系统会自动轮询使用，避免单个 Key 的速率限制。

配置完成后，整个环境就准备好了。接下来我们开始逐层构建系统代码。

---

# 第三部分：从零构建系统

## 第四章 数据层 —— 打地基

> **生活类比**：数据层就像房子的地基和管道系统。没有地基，上面的一切都站不住；没有管道，水电气都无法流通。在 VulnAgent 中，数据层负责定义"数据长什么样"（ORM 模型）、"数据怎么存取"（数据库引擎）、以及"数据怎么在模块间传递"（Pydantic 模型）。

本章涉及 3 个文件：
- `vulnagent/database.py` —— ORM 模型 + 数据库引擎 + 种子数据
- `vulnagent/config.py` —— 数据库驱动的配置管理
- `vulnagent/models.py` —— Pydantic 数据传输模型

### 4.1 database.py —— 数据库引擎与 ORM 模型

这是整个系统的根基。我们使用 **SQLAlchemy 2.0 + aiomysql** 实现异步数据库操作。

#### 设计思路

```mermaid
graph LR
    A[init_engine] -->|创建| B[AsyncEngine]
    B -->|绑定| C[async_sessionmaker]
    C -->|生产| D[AsyncSession]
    D -->|操作| E[(MySQL)]
    F[create_tables] -->|建表| E
    G[seed_default_data] -->|写入默认数据| E
```

#### 核心代码

```python
# vulnagent/database.py
# ORM 模型 + 异步数据库引擎 + 会话工厂 + 种子数据

from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

# 全局引擎和会话工厂（模块级单例）
_engine = None
_session_factory = None

def init_engine(database_url: str) -> None:
    # 初始化异步数据库引擎，整个应用只调用一次
    global _engine, _session_factory
    _engine = create_async_engine(
        database_url,
        echo=False,          # 关闭 SQL 日志
        pool_size=10,        # 连接池大小
        max_overflow=20,     # 额外连接数
        pool_recycle=3600,   # 连接回收（秒）
    )
    _session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,  # 提交后不过期对象
    )

def get_session_factory():
    # 获取会话工厂（供后台任务使用）
    return _session_factory

async def get_session():
    # FastAPI 依赖注入的会话生成器
    # 用法: session: AsyncSession = Depends(get_session)
    async with _session_factory() as session:
        yield session

async def create_tables():
    # 自动建表（已有则跳过）
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

#### ORM 模型定义

系统共定义了 **11 个数据表**，覆盖配置、用户、项目、漏洞、聊天等全部业务数据：

| 模型类 | 表名 | 用途 |
|---|---|---|
| `ConfigModel` | config | 系统配置（section + key + value） |
| `UserModel` | users | 管理员账号 |
| `DigitalHumanModel` | digital_humans | AI Agent 的数字人角色 |
| `ProjectModel` | projects | 安全评估项目 |
| `ExploitIdeaModel` | exploit_ideas | 漏洞发现记录 |
| `ExploitChainModel` | exploit_chains | 攻击链记录 |
| `ExploitChainIdeaModel` | exploit_chain_ideas | 攻击链-漏洞关联 |
| `ChatMessageModel` | chat_messages | 团队聊天消息 |
| `BrainMemoryModel` | brain_memory | Brain 工作记忆 |
| `EventModel` | events | 系统事件日志 |
| `ReportTemplateModel` | report_templates | 报告模板 |

```python
# 以 ProjectModel 为例展示 ORM 模型定义
class ProjectModel(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_name = Column(String(200), unique=True, nullable=False)
    task_content = Column(Text, default="")
    source_code_dir = Column(String(500), default="")
    sandbox_id = Column(String(200), default="")
    status = Column(String(50), default="created")
    # status 取值: created / running / completed / failed / stopped
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    env_info_json = Column(Text, default="")
    token_usage_json = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
```

#### 种子数据

首次启动时自动写入：
- **默认配置项**：LLM API Key、模型名称、数据目录等
- **10 个数字人角色**：每个 Agent 类型都有独特的虚拟人设（如"陈星河"——冷静高效的侦察专家）

```python
async def seed_default_data(session: AsyncSession) -> None:
    # 检查表是否为空，为空则写入默认数据
    count = await session.scalar(select(func.count()).select_from(ConfigModel))
    if count == 0:
        for item in ALL_DEFAULTS:
            session.add(ConfigModel(
                section=item["section"], key=item["key"],
                value=item.get("default", ""),
            ))

    count = await session.scalar(select(func.count()).select_from(DigitalHumanModel))
    if count == 0:
        _seed_digital_humans(session)  # 写入 10 个预设角色

    await session.commit()
```

**关键设计要点：**

1. **模块级单例**：`_engine` 和 `_session_factory` 是模块级变量，整个应用共享一个连接池
2. **异步优先**：使用 `create_async_engine` + `aiomysql`，与 FastAPI 完美配合
3. **会话双模式**：`get_session()` 给 API 请求用，`get_session_factory()` 给后台任务用

### 4.2 config.py —— 数据库驱动的配置管理

#### 为什么不用配置文件？

VulnAgent 把配置存在数据库而非文件，好处是：
- 用户可以通过 Web 界面实时修改（不用重启服务）
- 支持 Agent 级别的独立配置（不同 Agent 可以用不同的 LLM）

#### 核心代码

```python
# vulnagent/config.py
# 配置按 section + key 二级组织

ALL_DEFAULTS = [
    {"section": "main_setting", "key": "LLM_API_KEY", "default": "",
     "required": True, "label": "LLM API 密钥"},
    {"section": "main_setting", "key": "LLM_BASE_URL",
     "default": "https://api.openai.com/v1", "required": True},
    {"section": "main_setting", "key": "LLM_MODEL_NAME",
     "default": "gpt-4o", "required": True},
    {"section": "misc", "key": "DATA_DIR", "default": "./data"},
    {"section": "misc", "key": "PROJECT_TASK_MAX_CONCURRENCY", "default": "2"},
]

async def get_config(session, section, key, default="") -> str:
    # 读取单个配置值
    result = await session.execute(
        select(ConfigModel.value).where(
            ConfigModel.section == section,
            ConfigModel.key == key,
        )
    )
    row = result.scalar_one_or_none()
    return row if row is not None else default

async def get_config_with_fallback(session, key, agent_sections=None) -> str:
    # 带降级的配置读取：
    # 1. 先找 Agent 专属 section
    # 2. 找不到则用 main_setting section
    if agent_sections:
        for section in agent_sections:
            val = await get_config(session, section, key)
            if val:
                return val
    return await get_config(session, "main_setting", key)

async def check_required_config(session) -> list[str]:
    # 检查必填配置项，返回缺失项列表
    missing = []
    for item in ALL_DEFAULTS:
        if item.get("required"):
            val = await get_config(session, item["section"], item["key"])
            if not val:
                missing.append(item["key"])
    return missing
```

**配置降级（Fallback）示例：**

```text
查找 Agent-Analyze 的 LLM_API_KEY：
  Agent-Analyze section → main_setting section → 空字符串

这样你可以给特定 Agent 配置独立的 LLM，而其他 Agent 共用全局配置。
```

### 4.3 models.py —— Pydantic 数据传输模型

ORM 模型管"存储"，Pydantic 模型管"传输"——定义 API 请求/响应的数据结构。

```python
# vulnagent/models.py - 核心模型

# 漏洞利用点
class ExploitPoint(BaseModel):
    title: str = ""                   # 漏洞标题
    type: str = ""                    # 类型（SQL Injection, XSS 等）
    file: str = ""                    # 所在文件
    function_or_method: str = ""      # 所在函数
    confidence: str = "medium"        # 置信度: low/medium/high

# 漏洞发现
class ExploitIdea(BaseModel):
    exploit_idea_id: str = ""         # 编号: E.0, E.1, ...
    harm: str = ""                    # 危害描述
    condition: str = ""               # 触发条件
    state: str = "unverified"         # 状态
    exploit_point: Optional[ExploitPoint] = None
    evidence: str = ""                # 验证证据
    poc: str = ""                     # PoC 代码

# 统一 API 响应格式
class ApiResponse(BaseModel):
    success: bool = True
    message: str = ""
    result: Any = None

# 项目创建请求
class ProjectCreateRequest(BaseModel):
    project_name: str
    task_content: str = ""
    source_type: str = "file"         # file / git
    source_url: str = ""
    sandbox_image: str = "aisandbox"

# 数字人角色信息
class AgentProfile(BaseModel):
    digital_human_id: str = ""
    persona_name: str = ""
    gender: str = "male"
    avatar_file: str = ""
    personality: str = ""
    extra_sys_prompt: str = ""
```

**漏洞状态机：**

```mermaid
graph LR
    U[unverified] -->|开始验证| V[verifying]
    V -->|验证成功| E[exploitable]
    V -->|验证失败| VF[verification_failed]
    U -->|审核不通过| RF[review_failed]
```

### 4.4 本章小结

| 文件 | 职责 | 关键设计 |
|---|---|---|
| `database.py` | 定义数据表结构，管理数据库连接 | 异步引擎 + 模块级单例 + 自动建表 |
| `config.py` | 数据库驱动的配置管理 | section+key 二级组织 + Agent 级降级 |
| `models.py` | 定义数据传输格式 | ORM 模型管存储，Pydantic 模型管传输 |

---

## 第五章 LLM 集成层 —— 接大脑

> **生活类比**：如果数据层是房子的地基和管道，那 LLM 层就是接入的"电力系统"。Agent 的一切智能行为都来自 LLM，就像电器靠电力驱动一样。本章要做的就是把"电线"接好。

本章涉及 4 个文件：
- `vulnagent/llm/client.py` —— LLM 客户端工厂（多密钥轮询）
- `vulnagent/llm/token_utils.py` —— Token 计数与截断
- `vulnagent/llm/token_usage.py` —— Token 使用量追踪
- `vulnagent/llm/brain_memory.py` —— Brain 记忆持久化

### 5.1 client.py —— LLM 客户端工厂

#### 多密钥轮询

当你有多个 API Key 时，系统自动轮流使用，避免限速：

```mermaid
graph LR
    A[Key1] --> B[Key2] --> C[Key3] --> A
```

#### 核心代码

```python
# vulnagent/llm/client.py
import itertools, threading
from langchain_openai import ChatOpenAI

class _KeyPool:
    # 线程安全的 API Key 轮询池
    # keys = "sk-a,sk-b,sk-c"
    # 连续 next() 返回: sk-a -> sk-b -> sk-c -> sk-a -> ...
    def __init__(self, keys_csv: str):
        keys = [k.strip() for k in keys_csv.split(",") if k.strip()]
        if not keys:
            raise ValueError("No API keys provided")
        self._cycle = itertools.cycle(keys)
        self._lock = threading.Lock()

    def next(self) -> str:
        with self._lock:
            return next(self._cycle)

_pool = None  # 全局 Key 池（延迟初始化）

async def create_chat_model(session, *, agent_sections=None, temperature=0.0):
    global _pool
    # 从数据库读取配置（支持 Agent 级别降级到全局）
    api_key = await get_config_with_fallback(session, "LLM_API_KEY", agent_sections)
    base_url = await get_config_with_fallback(session, "LLM_BASE_URL", agent_sections)
    model_name = await get_config_with_fallback(session, "LLM_MODEL_NAME", agent_sections)

    # 多个 Key 用逗号分隔 -> 使用轮询池
    if "," in api_key:
        if _pool is None:
            _pool = _KeyPool(api_key)
        actual_key = _pool.next()
    else:
        actual_key = api_key

    return ChatOpenAI(
        model=model_name or "gpt-4o",
        api_key=actual_key,
        base_url=base_url or None,
        temperature=temperature,
    )
```

### 5.2 token_utils.py —— Token 计数与截断

```python
# vulnagent/llm/token_utils.py
import tiktoken

def count_tokens(text: str, model: str = "gpt-4o") -> int:
    # 使用 tiktoken 精确计算 Token 数
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))

def truncate_messages(messages, max_tokens=100000, model="gpt-4o"):
    # 智能截断：保留 system 消息 + 最后一条，从中间删
    if not messages:
        return messages
    total = sum(count_tokens(str(getattr(m, 'content', m)), model) for m in messages)
    if total <= max_tokens:
        return messages
    result = list(messages)
    while len(result) > 2:
        total = sum(count_tokens(str(getattr(m, 'content', m)), model) for m in result)
        if total <= max_tokens:
            break
        result.pop(1)  # 删第二条（保首尾）
    return result
```

**截断策略图解：**

```text
原始消息: [System, User1, AI1, User2, AI2, User3]
                     ↑ 从这里开始删除
截断后:   [System, AI2, User3]  ← 保留首尾
```

### 5.3 token_usage.py —— Token 使用量追踪

```python
# vulnagent/llm/token_usage.py
class TokenUsageTracker:
    def __init__(self, project_id: int):
        self.project_id = project_id
        self.total_prompt = 0        # 累计输入 Token
        self.total_completion = 0    # 累计输出 Token
        self.by_agent = {}           # 按 Agent 分组统计

    async def add(self, prompt, completion, agent_id=""):
        self.total_prompt += prompt
        self.total_completion += completion
        if agent_id:
            if agent_id not in self.by_agent:
                self.by_agent[agent_id] = {"prompt": 0, "completion": 0}
            self.by_agent[agent_id]["prompt"] += prompt
            self.by_agent[agent_id]["completion"] += completion

    def to_snapshot(self):
        # 生成快照（用于 API 响应和 WebSocket 推送）
        return TokenUsageSnapshot(
            total_prompt=self.total_prompt,
            total_completion=self.total_completion,
            total_tokens=self.total_prompt + self.total_completion,
            by_agent=self.by_agent,
        )

# 全局注册表: project_id -> TokenUsageTracker
_trackers = {}

async def get_tracker(session, project_id):
    # 获取追踪器（不存在则从数据库加载）
    if project_id not in _trackers:
        tracker = TokenUsageTracker(project_id)
        # 尝试从数据库恢复已有数据
        # ...
        _trackers[project_id] = tracker
    return _trackers[project_id]
```

### 5.4 brain_memory.py —— Brain 记忆持久化

```python
# vulnagent/llm/brain_memory.py
# 用途: 支持 Brain 断点续跑

async def load_brain_memory(session, project_id) -> dict:
    # 从数据库加载 Brain 记忆，找不到返回空字典
    result = await session.execute(
        select(BrainMemoryModel).where(BrainMemoryModel.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row and row.memory_json:
        return json.loads(row.memory_json)
    return {}

async def save_brain_memory(session, project_id, memory: dict):
    # 保存 Brain 记忆到数据库（存在则更新）
    result = await session.execute(
        select(BrainMemoryModel).where(BrainMemoryModel.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    json_str = json.dumps(memory, ensure_ascii=False)
    if row:
        row.memory_json = json_str
    else:
        session.add(BrainMemoryModel(project_id=project_id, memory_json=json_str))
```

### 5.5 本章小结

| 文件 | 职责 | 关键设计 |
|---|---|---|
| `client.py` | 创建 LLM 客户端 | 多密钥轮询 + Agent 级独立配置 |
| `token_utils.py` | Token 计数与截断 | tiktoken 精确计数 + 保首尾删中间 |
| `token_usage.py` | Token 使用量追踪 | 按 project+agent 维度 + 全局注册表 |
| `brain_memory.py` | Brain 记忆持久化 | JSON 存数据库 + 支持断点续跑 |

---

## 第六章 工具层 —— 装工具箱

> **生活类比**：工具层就是工人的工具箱。施工队长告诉工人"去装个水龙头"，工人打开工具箱取出工具完成任务。每种工人的工具箱不一样——水电工有电钻，油漆工有刷子。

本章涉及 8 个文件，其中 `tool_manager.py` 是核心管理器，其余 7 个是具体工具实现。

### 6.1 tool_manager.py —— 工具注册表与工厂

使用**工厂模式 + 注册表模式**，实现工具的自动注册和按需构建。

```mermaid
graph TB
    subgraph "注册阶段-导入时"
        CMD[cmd_tools.py] -->|register| R[_TOOL_BUILDERS]
        FILE[file_tools.py] -->|register| R
        CTR[container_tools.py] -->|register| R
    end

    subgraph "构建阶段-创建Agent时"
        F[build_tools_for_agent] -->|查表| MAP[AGENT_TOOL_MAP]
        MAP -->|工具名列表| F
        F -->|逐个构建| R
    end
```

```python
# vulnagent/tools/tool_manager.py

# 工具构建器注册表: tool_name -> builder_function
_TOOL_BUILDERS = {}

def register_tool_builder(name, builder):
    # 注册工具构建器，各工具模块在导入时调用
    _TOOL_BUILDERS[name] = builder

# Agent 类型 -> 可用工具列表
AGENT_TOOL_MAP = {
    "Agent-Ops-OpsEnvScoutAgent": [
        "exec_command", "read_file", "search_files",
        "list_directory", "container_manage", "browser_fetch",
    ],
    "Agent-Analyze": [
        "exec_command", "read_file", "search_files",
        "list_directory", "browser_fetch",
    ],
    "Agent-Verifier": [
        "exec_command", "read_file", "search_files",
        "list_directory", "container_manage", "browser_fetch",
    ],
    "Agent-Report": [
        "report_generate", "read_file", "search_files",
    ],
    "Agent-General": [
        "exec_command", "read_file", "search_files",
        "list_directory", "browser_fetch", "github_mcp", "feishu_notify",
    ],
}

def build_tools_for_agent(agent_type, context):
    # 确保所有工具模块已导入（触发注册）
    _ensure_imports()
    # 按前缀匹配找到工具名列表
    tool_names = []
    for prefix, names in AGENT_TOOL_MAP.items():
        if agent_type.startswith(prefix):
            tool_names = names
            break
    # 逐个调用构建器，注入 context
    tools = []
    for name in tool_names:
        builder = _TOOL_BUILDERS.get(name)
        if builder:
            tools.append(builder(context))
    return tools
```

### 6.2 cmd_tools.py —— 命令执行工具

Agent 最核心的工具——在 Docker 沙箱中执行命令：

```python
# vulnagent/tools/cmd_tools.py
# 安全设计: 命令在隔离的 Docker 容器中执行

class ExecCommandInput(BaseModel):
    command: str = Field(description="要执行的 Shell 命令")
    timeout: int = Field(default=60, description="超时时间(秒)")

def _exec_command_impl(command, timeout, *, sandbox_id):
    timeout = max(5, min(timeout, 300))  # 限制 5-300 秒
    if not sandbox_id:
        return "Error: No sandbox container available"
    try:
        result = subprocess.run(
            ["docker", "exec", sandbox_id, "bash", "-c", command],
            capture_output=True, text=True, timeout=timeout,
        )
        output = result.stdout + result.stderr
        if len(output) > 50000:
            output = output[:50000] + "\n...(truncated)"
        return output if output.strip() else "(no output)"
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s"

def _build_exec_command(context):
    sandbox_id = context.get("sandbox_id", "")
    def run(command, timeout=60):
        return _exec_command_impl(command, timeout, sandbox_id=sandbox_id)
    return StructuredTool.from_function(
        func=run, name="exec_command",
        description="在 Docker 沙箱中执行 Shell 命令",
        args_schema=ExecCommandInput,
    )

register_tool_builder("exec_command", _build_exec_command)
```

### 6.3 file_tools.py —— 文件操作工具

提供 3 个文件工具：`read_file`、`search_files`、`list_directory`

```python
# vulnagent/tools/file_tools.py

def _safe_join(base, path):
    # 防止目录穿越攻击（../../../etc/passwd）
    full = os.path.normpath(os.path.join(base, path))
    if not full.startswith(os.path.normpath(base)):
        raise ValueError(f"Path traversal detected: {path}")
    return full

# read_file: 读取源码文件（限制 200KB）
# search_files: 正则/子串搜索源码（限制 50 条结果）
# list_directory: 列出目录内容

# 每个工具都遵循相同模式:
# 1. 定义 Input Schema (Pydantic BaseModel)
# 2. 实现核心逻辑函数
# 3. 定义构建器函数（闭包捕获 context）
# 4. register_tool_builder("xxx", _build_xxx)
```

### 6.4 其他工具一览

| 工具文件 | 工具名 | 功能 | 使用者 |
|---|---|---|---|
| `container_tools.py` | `container_manage` | 容器状态/重启/日志/检查 | OpsAgent, VerifierAgent |
| `browser_tools.py` | `browser_fetch` | 抓取 URL 内容 | ScoutAgent, AnalyzeAgent |
| `report_tools.py` | `report_generate` | 生成 Markdown/JSON 报告 | ReportAgent |
| `github_tools.py` | `github_mcp` | GitHub API（搜索代码/Issue/PR） | GeneralAgent |
| `feishu_tools.py` | `feishu_notify` | 飞书 Webhook 通知 | GeneralAgent |

**工具统一代码结构：**

```python
# 每个工具文件都遵循这个模式:

# 1. 定义 Input Schema
class MyToolInput(BaseModel):
    param: str = Field(description="参数说明")

# 2. 实现核心逻辑
def _my_tool_impl(param, *, context_var):
    # 实际业务逻辑
    return "result"

# 3. 定义构建器（闭包捕获 context）
def _build_my_tool(context):
    context_var = context.get("some_key", "")
    def run(param):
        return _my_tool_impl(param, context_var=context_var)
    return StructuredTool.from_function(
        func=run, name="my_tool",
        description="工具描述",
        args_schema=MyToolInput,
    )

# 4. 注册
register_tool_builder("my_tool", _build_my_tool)
```

### 6.5 本章小结

工具层的设计精髓在于**解耦**：

1. **工具不知道谁调用它**：每个工具只关心输入和输出
2. **Agent 不知道工具怎么构建**：通过 `build_tools_for_agent()` 自动获取
3. **注册表解耦导入**：各工具模块在导入时自注册

```mermaid
graph LR
    A[Agent Factory] -->|agent_type| B[tool_manager]
    B -->|查 AGENT_TOOL_MAP| C{哪些工具?}
    C --> D[exec_command]
    C --> E[read_file]
    C --> F[container_manage]
    D & E & F -->|注入 context| G[工具实例列表]
    G -->|返回| A
```

---

## 第七章 Agent 层 —— 造工人

> **生活类比**：前面我们准备好了地基（数据层）、电力（LLM 层）和工具箱（工具层）。现在要"造工人"了——把 LLM、工具和任务描述组装成一个能干活的 Agent。就像给工人分配工种、发工具、交代任务。

本章涉及 3 个文件：
- `vulnagent/agents/factory.py` —— Agent 创建工厂
- `vulnagent/agents/wrapper.py` —— Agent 生命周期包装器
- `vulnagent/agents/registry.py` —— Agent 实例注册表

### 7.1 factory.py —— Agent 创建工厂

每个 Agent 由**三部分**组装而成：

```mermaid
graph LR
    LLM[LLM 模型<br>client.py] --> Agent
    Tools[工具集<br>tool_manager.py] --> Agent
    Prompt[系统提示词<br>角色+任务+环境] --> Agent
    Agent --> DA[deepagents 执行循环]
```

```python
# vulnagent/agents/factory.py

from deepagents import create_deep_agent
from vulnagent.llm.client import create_chat_model
from vulnagent.tools import build_tools_for_agent

def build_system_prompt(agent_type, task_content, persona=None, extra_context=""):
    # 为 Agent 构建完整的系统提示词
    # 拼接顺序: 角色描述 + 数字人人设 + 当前任务 + 环境信息
    parts = []

    # 每种 Agent 类型对应不同的角色描述
    role_map = {
        "Agent-General": "你是一个全能型安全工程助理...",
        "Agent-Ops-OpsCommonAgent": "你是一个运维安全工程师...",
        "Agent-Ops-OpsEnvScoutAgent": "你是一个环境侦察专家...",
        "Agent-Analyze": "你是一个代码安全分析专家...",
        "Agent-Verifier": "你是一个漏洞验证专家...",
        "Agent-Report": "你是一个安全报告编写专家...",
    }

    # 按前缀匹配角色描述
    role = ""
    for prefix, desc in role_map.items():
        if agent_type.startswith(prefix):
            role = desc
            break
    parts.append(role or "你是一个安全分析助理。")

    # 附加数字人人设（让 Agent 有独特的说话风格）
    if persona and persona.extra_sys_prompt:
        parts.append(f"\n## 角色设定\n你的名字是{persona.persona_name}。"
                     f"{persona.extra_sys_prompt}")

    if task_content:
        parts.append(f"\n## 当前任务\n{task_content}")
    if extra_context:
        parts.append(f"\n## 环境信息\n{extra_context}")

    return "\n".join(parts)


async def create_agent(session, *, agent_type, task_content="",
                       persona=None, context=None, temperature=0.0):
    ctx = context or {}
    agent_sections = [agent_type]  # Agent 级别独立配置

    # 1) 创建 LLM 模型
    model = await create_chat_model(
        session, agent_sections=agent_sections, temperature=temperature,
    )

    # 2) 构建工具集
    tools = build_tools_for_agent(agent_type, ctx)

    # 3) 组装系统提示词
    system_prompt = build_system_prompt(
        agent_type, task_content,
        persona=persona, extra_context=ctx.get("env_info", ""),
    )

    # 4) 使用 deepagents 创建 Agent（内置上下文压缩中间件）
    agent = create_deep_agent(
        model=model, tools=tools, system_prompt=system_prompt,
    )
    return agent
```

### 7.2 wrapper.py —— Agent 生命周期包装器

工厂创建的是"裸"Agent，Wrapper 在外面包了一层业务逻辑：

```mermaid
graph TB
    subgraph "AgentWrapper"
        A[run] --> B{重试循环}
        B -->|调用| C[_invoke: deepagents 执行]
        C -->|成功| D[_track_usage: Token 统计]
        D --> E[_log_chat: 聊天记录]
        E --> F[_log_event: 事件日志]
        C -->|失败| G[指数退避重试]
        G -->|2^n 秒| B
        B -->|3次失败| H[标记 error]
    end
```

```python
# vulnagent/agents/wrapper.py

class AgentWrapper:
    # deepagents 编译图的包装器，添加业务逻辑
    # 职责: Token追踪、事件日志、聊天记录、错误重试、状态管理

    def __init__(self, agent, *, agent_id, agent_type,
                 project_id, persona=None, max_retries=3):
        self.agent = agent          # deepagents 编译图
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.project_id = project_id
        self.persona = persona
        self.max_retries = max_retries
        self.state = "idle"         # idle / running / done / error

    async def run(self, task: str) -> str:
        self.state = "running"
        await self._log_event(f"Agent {self.agent_id} started")

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                result = await self._invoke(task)
                self.state = "done"

                await self._track_usage(result)   # Token 统计
                await self._log_chat(result)      # 聊天记录
                await self._log_event(f"Agent {self.agent_id} completed")
                return result

            except Exception as e:
                last_error = e
                if attempt < self.max_retries:
                    await self._log_event(
                        f"Retry {attempt}/{self.max_retries}: {e}")
                    await asyncio.sleep(2 ** attempt)  # 指数退避

        self.state = "error"
        return f"Failed after {self.max_retries} retries: {last_error}"

    async def _invoke(self, task: str) -> str:
        # 调用 deepagents 图，在线程池中执行同步的 invoke
        messages = [HumanMessage(content=task)]
        result = await asyncio.to_thread(
            self.agent.invoke, {"messages": messages},
        )
        # 从输出中倒序查找最后一条 AI 消息
        for msg in reversed(result.get("messages", [])):
            if isinstance(msg, AIMessage) and msg.content:
                return msg.content
        return "(no response)"
```

### 7.3 registry.py —— Agent 实例注册表

按项目维度管理所有 Agent 实例的生命周期：

```python
# vulnagent/agents/registry.py
# 数据结构: _registry[project_id][agent_id] = AgentWrapper

_registry = {}     # 全局注册表
_lock = asyncio.Lock()  # 异步锁

async def register_agent(session, *, project_id, agent_id, agent_type,
                         task_content="", persona=None, context=None):
    # 创建 Agent 并注册到全局注册表
    agent = await create_agent(
        session, agent_type=agent_type,
        task_content=task_content, persona=persona, context=context,
    )
    wrapper = AgentWrapper(
        agent=agent, agent_id=agent_id, agent_type=agent_type,
        project_id=project_id, persona=persona,
    )
    async with _lock:
        if project_id not in _registry:
            _registry[project_id] = {}
        _registry[project_id][agent_id] = wrapper
    return wrapper

def get_agent(project_id, agent_id):
    return _registry.get(project_id, {}).get(agent_id)

def list_agents(project_id):
    # 列出项目下所有 Agent 的运行时状态
    agents = _registry.get(project_id, {})
    return [w.to_runtime() for w in agents.values()]

def remove_all_agents(project_id):
    # 项目关闭时清理所有 Agent
    _registry.pop(project_id, None)

def get_running_count(project_id):
    agents = _registry.get(project_id, {})
    return sum(1 for w in agents.values() if w.state == "running")
```

### 7.4 本章小结

Agent 层的三个文件形成了清晰的**创建-包装-管理**链条：

```mermaid
graph LR
    F[factory.py<br>创建裸Agent] --> W[wrapper.py<br>包装业务逻辑]
    W --> R[registry.py<br>注册管理]
    Brain[DecisionBrain] -->|register_agent| R
    R -->|wrapper.run| W
    W -->|agent.invoke| F
```

| 文件 | 职责 | 关键设计 |
|---|---|---|
| `factory.py` | 组装 LLM+工具+提示词 | 系统提示词按 Agent 类型定制 |
| `wrapper.py` | 添加重试/日志/Token 追踪 | 指数退避重试 + 状态机管理 |
| `registry.py` | 按项目维度管理实例 | 全局字典 + 异步锁 |

---

## 第八章 DecisionBrain —— 建指挥部

> **生活类比**：Agent 层造好了"工人"，但工人不知道该干什么——需要一个"指挥部"来发号施令。DecisionBrain 就是这个指挥部：它分析战场形势、制定作战计划、派遣合适的部队、根据战果调整策略。这是整个系统最核心、最复杂的部分。

本章涉及 6 个文件：
- `vulnagent/brain/state.py` —— BrainState 状态定义
- `vulnagent/brain/tools.py` —— Brain 决策工具
- `vulnagent/brain/exploit_store.py` —— 漏洞存储 CRUD
- `vulnagent/brain/chat.py` —— 团队聊天管理
- `vulnagent/brain/digital_human.py` —— 数字人角色分配
- `vulnagent/brain/graph.py` —— StateGraph 核心编排（核心中的核心）

### 8.1 state.py —— BrainState 状态定义

BrainState 是在 LangGraph StateGraph 中流转的状态数据，包含了 Brain 工作所需的全部信息：

```python
# vulnagent/brain/state.py
from typing_extensions import TypedDict

class BrainState(TypedDict):
    # ---- 项目上下文 ----
    project_id: int
    project_name: str
    task_content: str              # 总体任务描述
    source_code_dir: str           # 源码目录
    sandbox_id: str                # Docker 沙箱容器 ID
    containers: list               # 关联容器列表
    env_info: str                  # 环境信息
    data_dir: str                  # 数据文件目录

    # ---- 阶段管理 ----
    phase: str                     # 当前阶段: scout/analyze/verify/report/done
    iteration: int                 # 当前迭代次数
    max_iterations: int            # 最大迭代次数

    # ---- 漏洞发现 ----
    exploit_ideas: list            # 已发现的漏洞（跨迭代累积）
    exploit_chains: list           # 已发现的攻击链

    # ---- Agent 调度 ----
    pending_tasks: list            # 待派发任务队列
    active_agents: list            # 运行中的 Agent ID
    completed_results: list        # 已完成的任务结果（自动合并）

    # ---- 记忆与消息 ----
    brain_memory: dict             # 持久化记忆（支持断点续跑）
    messages: list                 # Brain LLM 的对话消息

    # ---- 控制标志 ----
    should_stop: bool              # 是否结束评估
    error: str                     # 错误信息

# 阶段定义
PHASES = ["scout", "analyze", "verify", "report", "done"]

# 每个阶段默认使用的 Agent 类型
PHASE_AGENT_MAP = {
    "scout":   ["Agent-Ops-OpsEnvScoutAgent"],
    "analyze": ["Agent-Analyze-AnalyzeCommonAgent"],
    "verify":  ["Agent-Verifier-VerifierCommonAgent"],
    "report":  ["Agent-Report-ReportCommonAgent"],
}

def initial_state(*, project_id, project_name, task_content, **kwargs):
    # 创建全新的初始状态，phase 从 "scout" 开始
    return BrainState(
        project_id=project_id,
        project_name=project_name,
        task_content=task_content,
        phase="scout", iteration=0, max_iterations=kwargs.get("max_iterations", 5),
        exploit_ideas=[], exploit_chains=[],
        pending_tasks=[], active_agents=[], completed_results=[],
        brain_memory={}, messages=[],
        should_stop=False, error="",
        # ... 其他字段
    )
```

### 8.2 tools.py —— Brain 决策工具

这些工具不直接执行操作，而是返回 JSON "行动指令"，由 execute_node 解析执行：

```python
# vulnagent/brain/tools.py
from langchain_core.tools import tool

@tool
def dispatch_agent(agent_type: str, task_content: str, priority: int = 0) -> str:
    # 派发一个 Agent 执行任务
    return json.dumps({
        "action": "dispatch_agent",
        "agent_type": agent_type,
        "task_content": task_content,
        "priority": priority,
    })

@tool
def advance_phase(next_phase: str, reason: str) -> str:
    # 推进到下一阶段
    return json.dumps({
        "action": "advance_phase",
        "next_phase": next_phase,
        "reason": reason,
    })

@tool
def save_finding(exploit_idea_id: str, harm: str, condition: str, **kwargs) -> str:
    # 保存一条漏洞发现
    return json.dumps({"action": "save_finding", ...})

@tool
def update_finding_state(exploit_idea_id: str, state: str, **kwargs) -> str:
    # 更新漏洞状态（如 unverified -> exploitable）
    return json.dumps({"action": "update_finding_state", ...})

@tool
def save_chain(exploit_chain_id: str, idea: str, linked_ideas: list) -> str:
    # 保存攻击链
    return json.dumps({"action": "save_chain", ...})

@tool
def finish_assessment(summary: str) -> str:
    # 结束评估
    return json.dumps({"action": "finish", "summary": summary})

# 所有 Brain 决策工具的列表
BRAIN_TOOLS = [
    dispatch_agent, advance_phase, save_finding,
    update_finding_state, save_chain, finish_assessment,
]
```

### 8.3 graph.py —— StateGraph 核心编排（重点）

这是整个系统最核心的文件。它用 LangGraph 的 StateGraph 实现了 Brain 的决策循环：

```mermaid
graph LR
    P[plan<br>LLM 规划] --> E[execute<br>执行指令]
    E --> S[persist<br>保存记忆]
    S --> C{should_continue?}
    C -->|continue| P
    C -->|end| END[END]
```

```python
# vulnagent/brain/graph.py

# Brain 系统提示词 —— 告诉 LLM 它是决策大脑
BRAIN_SYSTEM_PROMPT = (
    "你是 VulnAgent 的 DecisionBrain（决策大脑）。\n"
    "你负责指挥一个由多个专业 AI Agent 组成的安全评估团队。\n"
    "## 评估阶段\n"
    "- scout: 环境侦察\n"
    "- analyze: 代码分析\n"
    "- verify: 漏洞验证\n"
    "- report: 报告生成\n"
    "- done: 评估完成\n"
    "## 规则\n"
    "- 每次最多同时调度 {max_concurrency} 个 Agent\n"
    "- 发现漏洞时用 save_finding 工具记录\n"
    "- 所有工作完成后用 finish_assessment 结束\n"
)


async def plan_node(state: BrainState) -> dict:
    # 规划节点: LLM 根据当前状态规划下一步
    factory = get_session_factory()
    async with factory() as session:
        model = await create_chat_model(session, temperature=0.0)
        model_with_tools = model.bind_tools(BRAIN_TOOLS)  # 绑定决策工具

        # 组装上下文（项目状态 + Agent 结果 + 已有漏洞）
        context_msg = _build_context(state)
        messages = [
            SystemMessage(content=BRAIN_SYSTEM_PROMPT),
            HumanMessage(content=context_msg),
        ]

        response = await model_with_tools.ainvoke(messages)
    return {"messages": [response]}


async def execute_node(state: BrainState) -> dict:
    # 执行节点: 解析 LLM 的工具调用，执行实际操作
    last_msg = state["messages"][-1]
    if not isinstance(last_msg, AIMessage) or not last_msg.tool_calls:
        return {}

    for tc in last_msg.tool_calls:
        name, args = tc["name"], tc["args"]

        if name == "dispatch_agent":
            # 创建 Agent 并执行任务
            result = await _dispatch_and_run(
                agent_type=args["agent_type"],
                task_content=args["task_content"],
                state=state,
            )

        elif name == "advance_phase":
            # 推进阶段
            next_phase = args["next_phase"]

        elif name == "save_finding":
            # 保存漏洞发现到数据库
            idea = ExploitIdea(...)
            await save_exploit_idea(session, state["project_id"], idea)

        elif name == "finish_assessment":
            # 结束评估
            should_stop = True

    return {"completed_results": new_results, "phase": next_phase, ...}


async def persist_node(state: BrainState) -> dict:
    # 持久化节点: 保存 Brain 记忆到数据库
    factory = get_session_factory()
    async with factory() as session:
        await save_brain_memory(session, state["project_id"], state["brain_memory"])
        await session.commit()
    return {}


def should_continue(state: BrainState) -> str:
    # 判断是否继续循环
    if state.get("should_stop") or state["phase"] == "done":
        return "end"
    if state["iteration"] >= state["max_iterations"]:
        return "end"
    return "continue"


# ---- 图构建器 ----
def build_brain_graph():
    graph = StateGraph(BrainState)

    # 添加 3 个节点
    graph.add_node("plan", plan_node)
    graph.add_node("execute", execute_node)
    graph.add_node("persist", persist_node)

    # 设置入口和边
    graph.set_entry_point("plan")
    graph.add_edge("plan", "execute")
    graph.add_edge("execute", "persist")

    # 条件边: persist 后判断是否继续
    graph.add_conditional_edges(
        "persist", should_continue,
        {"continue": "plan", "end": END},
    )

    return graph.compile()


# ---- 高级运行入口 ----
async def run_brain(project_id, project_name, task_content, **kwargs):
    # 1) 加载数字人角色
    await load_personas(session)
    reset_assignments()

    # 2) 加载已有记忆（支持断点续跑）
    memory = await load_brain_memory(session, project_id)

    # 3) 创建初始状态
    state = initial_state(...)
    state["brain_memory"] = memory

    # 4) 构建并运行图
    graph = build_brain_graph()
    final_state = await graph.ainvoke(state)

    # 5) 清理 Agent + 最终持久化
    remove_all_agents(project_id)
    await save_brain_memory(session, project_id, final_state["brain_memory"])
    return final_state
```

### 8.4 exploit_store.py / chat.py / digital_human.py

这三个模块为 Brain 提供支撑服务：

| 模块 | 职责 | 核心函数 |
|---|---|---|
| `exploit_store.py` | 漏洞 CRUD | `save_exploit_idea()`, `load_exploit_ideas()`, `update_idea_state()` |
| `chat.py` | 团队聊天 | `add_chat_message()`, `get_chat_messages()`, `add_system_message()` |
| `digital_human.py` | 数字人分配 | `load_personas()`, `assign_persona()` (轮询分配) |

**数字人轮询分配：**

```text
Agent-Analyze 类型有 3 个角色:
  林辰宇(严谨) → 苏晚晴(敏锐) → 张泽远(大胆) → 林辰宇(循环)

assign_persona() 每次调用返回下一个，确保角色多样性。
```

### 8.5 本章小结

DecisionBrain 是系统的"心脏"，其 StateGraph 循环驱动了整个漏洞挖掘流程：

```text
plan_node (LLM 决策) → execute_node (执行指令)
    → persist_node (保存记忆) → should_continue? (继续/结束)
```

| 文件 | 职责 |
|---|---|
| `state.py` | 定义 BrainState + 阶段/Agent 映射 |
| `tools.py` | 6 个决策工具（dispatch/advance/save/update/chain/finish） |
| `graph.py` | StateGraph 编排（plan->execute->persist 循环） |
| `exploit_store.py` | 漏洞和攻击链的数据库 CRUD |
| `chat.py` | 团队聊天消息管理 |
| `digital_human.py` | 数字人角色轮询分配 |

---

## 第九章 Docker 沙箱 —— 造安全屋

> **生活类比**：安全评估中经常需要执行危险操作——运行漏洞利用代码、扫描目标端口、编译可疑项目。这些操作如果直接在主机上运行，可能损坏系统。Docker 沙箱就是一间"安全屋"——在里面随便折腾，不会影响外面的世界。

本章涉及 1 个文件：
- `vulnagent/sandbox.py` —— Docker 沙箱管理（镜像检测/构建/容器启停）

### 9.1 两个沙箱镜像

| 镜像名 | 用途 | 包含的工具 |
|---|---|---|
| `aisandbox` | 通用渗透测试工具箱 | nmap, sqlmap, dirsearch, phpggc, Python 等 |
| `java_env` | Java 项目审计环境 | JDK 8/11/17/21/24, Maven, Gradle, Tomcat |

### 9.2 核心代码

```python
# vulnagent/sandbox.py

SANDBOX_IMAGES = {
    "aisandbox": {
        "name": "aisandbox",
        "label": "通用渗透测试工具箱",
        "dockerfile_subdir": "dockerfile.aisandbox",
    },
    "java_env": {
        "name": "java_env",
        "label": "Java 项目审计环境",
        "dockerfile_subdir": "dockerfile.java_env",
    },
}


def check_docker_available() -> dict:
    # 检测 Docker 是否安装且可用
    try:
        result = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            return {"available": True, "version": result.stdout.strip(), "error": ""}
        return {"available": False, "version": "", "error": result.stderr.strip()}
    except FileNotFoundError:
        return {"available": False, "version": "", "error": "Docker 未安装"}


def check_images_status() -> dict:
    # 检查所有沙箱镜像的构建状态
    status = {}
    for key, info in SANDBOX_IMAGES.items():
        entry = {"name": info["name"], "built": False, "image_id": ""}
        try:
            result = subprocess.run(
                ["docker", "images", "-q", info["name"]],
                capture_output=True, text=True, timeout=10,
            )
            image_id = result.stdout.strip()
            if image_id:
                entry["built"] = True
                entry["image_id"] = image_id.split("\n")[0]
        except Exception:
            pass
        status[key] = entry
    return status


async def build_image(image_key: str) -> dict:
    # 异步构建沙箱镜像（使用 asyncio.create_subprocess_exec）
    info = SANDBOX_IMAGES[image_key]
    context_dir = os.path.join(dockerfile_dir, info["dockerfile_subdir"])
    process = await asyncio.create_subprocess_exec(
        "docker", "build", "-t", info["name"],
        "-f", os.path.join(context_dir, "Dockerfile"), context_dir,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
    )
    stdout, _ = await process.communicate()
    if process.returncode == 0:
        return {"success": True, "message": f"镜像 {info['name']} 构建成功"}
    return {"success": False, "message": f"构建失败:\n{stdout.decode()[-2000:]}"}


def start_sandbox(image_name="aisandbox", project_name="", source_code_dir=""):
    # 为项目启动一个沙箱容器
    container_name = f"vulnagent-sandbox-{project_name}" if project_name else ""
    cmd = ["docker", "run", "-d"]
    if container_name:
        cmd.extend(["--name", container_name])
    # 挂载源码目录到容器的 /src（只读）
    if source_code_dir and os.path.isdir(source_code_dir):
        cmd.extend(["-v", f"{os.path.abspath(source_code_dir)}:/src:ro"])
    cmd.append(image_name)

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode == 0:
        return {"success": True, "container_id": result.stdout.strip(), ...}
    return {"success": False, ...}


def stop_sandbox(container_id: str) -> dict:
    # 停止并移除沙箱容器
    result = subprocess.run(
        ["docker", "rm", "-f", container_id],
        capture_output=True, text=True, timeout=15,
    )
    return {"success": result.returncode == 0, ...}


def is_container_running(container_id: str) -> bool:
    # 检查容器是否在运行
    result = subprocess.run(
        ["docker", "inspect", "--format", "{{.State.Running}}", container_id],
        capture_output=True, text=True, timeout=10,
    )
    return result.stdout.strip().lower() == "true"
```

### 9.3 沙箱与 Agent 的交互

```mermaid
graph LR
    Agent[Agent] -->|exec_command| CT[cmd_tools.py]
    CT -->|docker exec sandbox_id bash -c cmd| S[沙箱容器]
    S -->|stdout + stderr| CT
    CT -->|输出文本| Agent

    PM[ProjectManager] -->|start_sandbox| S
    PM -->|stop_sandbox| S
```

**安全边界**：
- 源码以**只读**方式挂载到容器（`:ro`）
- 命令有**超时限制**（5-300 秒）
- 输出有**长度限制**（50000 字符）
- 每个项目有**独立的容器**，互不干扰

### 9.4 本章小结

| 功能 | 函数 | 说明 |
|---|---|---|
| Docker 检测 | `check_docker_available()` | 检测是否安装且可用 |
| 镜像状态 | `check_images_status()` | 检查沙箱镜像是否已构建 |
| 镜像构建 | `build_image()` / `build_all_images()` | 异步构建沙箱镜像 |
| 容器启动 | `start_sandbox()` | 为项目启动隔离容器 |
| 容器停止 | `stop_sandbox()` | 停止并移除容器 |

---

## 第十章 Web API 层 —— 开大门

> **生活类比**：房子已经建好、水电气都通了、施工队也到位了。但外人怎么进来使用呢？需要开一扇大门，配上门禁系统。Web API 层就是这扇门——用户通过 HTTP 请求和 WebSocket 连接来操控整个系统。

本章涉及 6 个文件：
- `vulnagent/api/auth.py` —— JWT 认证
- `vulnagent/api/router.py` —— 主路由汇总
- `vulnagent/api/projects.py` —— 项目管理 API
- `vulnagent/api/config_api.py` —— 配置管理 API
- `vulnagent/api/digital_human_api.py` —— 数字人管理 API
- `vulnagent/api/websocket.py` —— WebSocket 实时推送

### 10.1 auth.py —— JWT 认证

```python
# vulnagent/api/auth.py
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer

SECRET_KEY = "vulnagent-jwt-secret-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7

security = HTTPBearer(auto_error=False)

def create_access_token(username: str) -> str:
    # 生成 JWT（有效期 7 天）
    expire = datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_access_token(token: str):
    # 解码 JWT，返回用户名（无效则返回 None）
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None

async def get_current_user(credentials=Depends(security)) -> str:
    # FastAPI 依赖注入: 验证 JWT 并返回用户名
    # 用法: user: str = Depends(get_current_user)
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    username = decode_access_token(credentials.credentials)
    if username is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    return username
```

### 10.2 router.py —— 主路由汇总

```python
# vulnagent/api/router.py
from fastapi import APIRouter

# 总路由器，所有端点都在 /api 前缀下
api_router = APIRouter(prefix="/api")

# 挂载子路由
api_router.include_router(config_router)          # /api/config/...
api_router.include_router(digital_human_router)    # /api/digital-humans/...
api_router.include_router(project_router)          # /api/projects/...
api_router.include_router(ws_router)               # /api/ws/...

# 直接挂载在 /api 下的端点
@api_router.get("/healthz")
async def healthz():
    return ApiResponse(success=True, message="ok")

@api_router.get("/init_status")
async def init_status(session=Depends(get_session)):
    # 检查系统是否已初始化（是否有用户 + Docker 状态）
    ...

@api_router.post("/init")
async def init_system(req: InitRequest, session=Depends(get_session)):
    # 首次初始化: 创建管理员账号
    ...

@api_router.post("/login")
async def login(req: LoginRequest, session=Depends(get_session)):
    # 登录: 验证用户名密码，返回 JWT
    ...

# Docker 沙箱镜像管理
@api_router.get("/docker/status")    # 查询镜像状态
@api_router.post("/docker/build")    # 构建指定镜像
@api_router.post("/docker/build_all") # 一键构建全部
```

### 10.3 projects.py —— 项目管理 API

```text
API 端点列表:
GET    /api/projects                     - 获取项目列表
POST   /api/projects                     - 创建新项目
GET    /api/projects/{project_name}      - 获取项目详情
DELETE /api/projects/{project_name}      - 删除项目
POST   /api/projects/{project_name}/start - 启动 Brain
POST   /api/projects/{project_name}/stop  - 停止 Brain
GET    /api/projects/{project_name}/chat  - 获取聊天记录
POST   /api/projects/{project_name}/chat  - 发送聊天消息
```

```python
# vulnagent/api/projects.py
project_router = APIRouter(prefix="/projects", tags=["projects"])

@project_router.post("")
async def api_create_project(req: ProjectCreateRequest,
                             session=Depends(get_session),
                             _user=Depends(get_current_user)):
    # 检查名称唯一性 -> 创建项目 -> 返回 project_name + id
    existing = await get_project_by_name(session, req.project_name)
    if existing:
        raise HTTPException(400, "Project name already exists")
    project = await create_project(session, req)
    await session.commit()
    return ApiResponse(result={"project_name": project.project_name, "id": project.id})

@project_router.post("/{project_name}/start")
async def api_start_brain(project_name: str,
                          session=Depends(get_session),
                          _user=Depends(get_current_user)):
    project = await get_project_by_name(session, project_name)
    if project is None:
        raise HTTPException(404, "Project not found")
    if is_brain_running(project.id):
        return ApiResponse(success=False, message="Brain is already running")
    ok = await start_brain(session, project.id)
    return ApiResponse(success=ok)
```

### 10.4 websocket.py —— WebSocket 实时推送

```mermaid
graph TB
    C[客户端] -->|ws://host/api/ws/project?token=jwt| S[WebSocket 端点]
    S -->|认证 JWT| A{认证通过?}
    A -->|是| R[注册连接]
    A -->|否| X[关闭 4001]
    R --> P[启动 _poll_updates]
    P -->|每 2 秒| DB[(数据库)]
    DB --> P
    P -->|推送| C
```

推送的 4 种消息类型：

| 类型 | 内容 | 说明 |
|---|---|---|
| `chat_messages` | 新聊天消息 | 增量推送（通过 last_msg_id 去重） |
| `agent_status` | Agent 运行状态 | 所有 Agent 的 state/task/persona |
| `project_status` | 项目状态 | status + is_running 标志 |
| `token_usage` | Token 使用量 | 总量 + 按 Agent 分组统计 |

```python
# vulnagent/api/websocket.py

_connections = {}  # project_name -> set[WebSocket]

@ws_router.websocket("/ws/{project_name}")
async def websocket_endpoint(websocket, project_name):
    # 1. JWT 认证（从 URL query 参数获取 token）
    token = websocket.query_params.get("token", "")
    user = decode_access_token(token)
    if user is None:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    # 2. 接受连接并注册
    await websocket.accept()
    _connections.setdefault(project_name, set()).add(websocket)

    try:
        # 3. 启动后台轮询任务
        poll_task = asyncio.create_task(_poll_updates(websocket, project_name))

        # 4. 监听客户端消息（聊天输入）
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("type") == "chat":
                # 写入数据库
                await add_chat_message(session, project.id,
                                       role="user", text=msg["text"])
    finally:
        # 5. 清理: 取消轮询 + 移除连接
        poll_task.cancel()
        _connections.get(project_name, set()).discard(websocket)


async def _poll_updates(websocket, project_name):
    last_msg_id = 0
    while True:
        # 每 2 秒查询数据库，推送 4 种更新
        # chat_messages, agent_status, project_status, token_usage
        await asyncio.sleep(2)


async def broadcast(project_name, msg_type, data):
    # 向项目的所有客户端广播消息
    clients = _connections.get(project_name, set())
    for ws in list(clients):
        try:
            await ws.send_json({"type": msg_type, "data": data})
        except Exception:
            clients.discard(ws)  # 自清理失效连接
```

### 10.5 config_api.py 和 digital_human_api.py

```text
配置管理 API:
GET  /api/config       - 读取全部配置
POST /api/config       - 批量保存配置
GET  /api/config/check - 检查必填项

数字人管理 API:
GET    /api/digital-humans           - 获取所有数字人
POST   /api/digital-humans           - 新增/更新数字人
DELETE /api/digital-humans/{human_id} - 删除数字人
```

### 10.6 本章小结

| 文件 | 职责 | 关键端点 |
|---|---|---|
| `auth.py` | JWT 认证 | `create_access_token`, `get_current_user` |
| `router.py` | 路由汇总 + 认证/Docker 端点 | `/api/login`, `/api/init`, `/api/docker/*` |
| `projects.py` | 项目 CRUD + Brain 控制 | `/api/projects/*` (8 个端点) |
| `websocket.py` | 实时推送 | `ws://host/api/ws/{name}` (4 种消息) |
| `config_api.py` | 配置管理 | `/api/config` (3 个端点) |
| `digital_human_api.py` | 数字人管理 | `/api/digital-humans` (3 个端点) |

---

## 第十一章 总装与入口 —— 拧钥匙

> **生活类比**：所有的零件都造好了——现在要把它们组装起来。就像汽车工厂的最后一道工序：把发动机（Brain）、变速箱（Agent 层）、轮子（工具层）、仪表盘（API 层）装到车架上，然后插上钥匙。

本章涉及 2 个文件：
- `vulnagent/project_manager.py` —— 项目全生命周期管理
- `vulnagent/main.py` —— FastAPI 应用入口

### 11.1 project_manager.py —— 项目全生命周期

这个模块位于 API 层和底层服务之间，是系统的"中枢调度"：

```mermaid
graph TB
    API[API 层] --> PM[ProjectManager]
    PM --> Brain[DecisionBrain]
    PM --> Sandbox[Docker 沙箱]
    PM --> DB[(数据库)]
    PM --> Registry[Agent 注册表]
    PM --> Token[Token 追踪]
```

```python
# vulnagent/project_manager.py

# 活跃的 Brain 任务注册表: project_id -> asyncio.Task
_brain_tasks = {}


async def create_project(session, req: ProjectCreateRequest):
    # 1. 创建项目记录
    project = ProjectModel(
        project_name=req.project_name,
        task_content=req.task_content,
        source_code_dir=req.source_url if req.source_type == "file" else "",
        status="created",
    )
    session.add(project)
    await session.flush()

    # 2. 自动启动沙箱容器
    sandbox_result = start_sandbox(
        image_name=req.sandbox_image or "aisandbox",
        project_name=req.project_name,
        source_code_dir=project.source_code_dir,
    )
    if sandbox_result["success"]:
        project.sandbox_id = sandbox_result["container_id"]
    return project


async def start_brain(session, project_id, **kwargs):
    # 防止重复启动
    if project_id in _brain_tasks and not _brain_tasks[project_id].done():
        return False

    project = await get_project_by_id(session, project_id)
    project.status = "running"
    project.start_time = datetime.now(timezone.utc)
    await session.commit()

    # 创建后台异步任务运行 Brain
    task = asyncio.create_task(
        _run_brain_task(
            project_id=project.id,
            project_name=project.project_name,
            task_content=project.task_content,
            source_code_dir=project.source_code_dir,
            sandbox_id=project.sandbox_id,
            ...
        )
    )
    _brain_tasks[project_id] = task
    return True


async def stop_brain(project_id):
    task = _brain_tasks.pop(project_id, None)
    if task and not task.done():
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass
    remove_all_agents(project_id)
    return True


def is_brain_running(project_id):
    task = _brain_tasks.get(project_id)
    return task is not None and not task.done()


async def _run_brain_task(project_id, project_name, task_content, **kwargs):
    # 后台任务: 运行 DecisionBrain + 更新项目状态
    try:
        final_state = await run_brain(
            project_id=project_id,
            project_name=project_name,
            task_content=task_content,
            ...
        )
        # 正常结束 -> status = "completed" or "failed"
        async with factory() as session:
            project = await get_project_by_id(session, project_id)
            project.status = "completed" if not final_state.get("error") else "failed"
            project.end_time = datetime.now(timezone.utc)
            # 持久化 Token 使用量
            tracker = await get_tracker(session, project_id)
            project.token_usage_json = tracker.to_json()
            await session.commit()

    except asyncio.CancelledError:
        # 用户手动停止 -> status = "stopped"
        ...

    except Exception as e:
        # 异常退出 -> status = "failed"
        ...


async def get_project_detail(session, project_id):
    # 聚合多个数据源返回项目综合视图
    project = await get_project_by_id(session, project_id)
    ideas = await load_exploit_ideas(session, project_id)
    chains = await load_exploit_chains(session, project_id)
    agent_runtimes = list_agents(project_id)
    token_usage = (await get_tracker(session, project_id)).to_snapshot()

    return ProjectDetailResponse(
        project_name=project.project_name,
        exploit_ideas=ideas, exploit_chains=chains,
        agent_runtimes=agent_runtimes, token_usage=token_usage,
        ...
    )
```

**项目状态机：**

```mermaid
graph LR
    C[created] -->|start_brain| R[running]
    R -->|正常结束| CO[completed]
    R -->|异常退出| F[failed]
    R -->|手动停止| S[stopped]
    S -->|重新启动| R
```

### 11.2 main.py —— FastAPI 应用入口

```python
# vulnagent/main.py

from dotenv import load_dotenv
load_dotenv()  # 加载 .env 环境变量

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- 启动阶段 ----
    database_url = os.getenv("VULNAGENT_DATABASE_URL",
        "mysql+aiomysql://root:root@localhost:3306/vulnagent?charset=utf8mb4")
    init_engine(database_url)       # 初始化数据库
    await create_tables()           # 自动建表

    # 写入种子数据
    factory = get_session_factory()
    async with factory() as session:
        await seed_default_data(session)

    # 确保数据目录存在
    data_dir = os.getenv("VULNAGENT_DATA_DIR", "./data")
    os.makedirs(data_dir, exist_ok=True)

    # 检测 Docker 沙箱状态（仅提示，不阻塞启动）
    docker_info = check_docker_available()
    if docker_info["available"]:
        images = check_images_status()
        for key, status in images.items():
            if status["built"]:
                logger.info(f"  沙箱镜像 {status['name']}: 已构建")
            else:
                logger.warning(f"  沙箱镜像 {status['name']}: 未构建")
    else:
        logger.warning(f"Docker 不可用: {docker_info['error']}")

    logger.info("VulnAgent started")
    yield
    # ---- 关闭阶段 ----
    logger.info("VulnAgent shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title="VulnAgent",
        description="AI-powered vulnerability mining system",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS 配置（开发阶段允许所有来源）
    app.add_middleware(CORSMiddleware, allow_origins=["*"],
                       allow_credentials=True, allow_methods=["*"],
                       allow_headers=["*"])

    # 注册 API 路由
    app.include_router(api_router)

    # 挂载前端静态文件 + SPA 回退路由
    frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
    if os.path.isdir(frontend_dir):
        app.mount("/js", StaticFiles(directory=...))
        app.mount("/css", StaticFiles(directory=...))
        app.mount("/assets", StaticFiles(directory=...))

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            return FileResponse(os.path.join(frontend_dir, "index.html"))

    return app

app = create_app()

def main():
    host = os.getenv("VULNAGENT_HOST", "0.0.0.0")
    port = int(os.getenv("VULNAGENT_PORT", "9999"))
    uvicorn.run("vulnagent.main:app", host=host, port=port, reload=False)

if __name__ == "__main__":
    main()
```

### 11.3 启动流程全景

```mermaid
graph TB
    A[python -m vulnagent.main] --> B[load_dotenv]
    B --> C[create_app]
    C --> D[FastAPI + CORS + Router]
    D --> E[uvicorn.run]
    E --> F[lifespan 启动]
    F --> G[init_engine: 初始化数据库]
    G --> H[create_tables: 自动建表]
    H --> I[seed_default_data: 种子数据]
    I --> J[check_docker: 检测沙箱]
    J --> K[VulnAgent started!]
    K --> L[等待 HTTP/WS 请求...]
```

### 11.4 本章小结

| 文件 | 职责 | 关键设计 |
|---|---|---|
| `project_manager.py` | 项目全生命周期 + Brain 任务管理 | `_brain_tasks` 字典 + asyncio.Task |
| `main.py` | FastAPI 入口 + 启动初始化 | lifespan 上下文 + SPA 回退路由 |

---

## 第十二章 启动运行与验证

> 经过前面 11 章的构建，我们的系统已经完整了。本章带你走通从启动到完成一次漏洞评估的全流程。

### 12.1 启动前检查清单

| 检查项 | 命令 | 期望结果 |
|---|---|---|
| Python 版本 | `python --version` | >= 3.10 |
| MySQL 运行中 | `mysql -u root -p -e "SELECT 1"` | 返回 1 |
| Docker 可用 | `docker version` | 显示版本号 |
| 数据库已创建 | `mysql -e "SHOW DATABASES"` | 包含 vulnagent |
| 依赖已安装 | `pip list \| grep fastapi` | 显示版本 |
| .env 已配置 | `cat .env` | 包含 DATABASE_URL |

### 12.2 启动服务

```bash
# 确保在项目根目录，虚拟环境已激活
python -m vulnagent.main
```

启动成功日志：

```text
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Docker 可用 (版本 24.0.7)
INFO:       沙箱镜像 aisandbox: 已构建
INFO:       沙箱镜像 java_env: 已构建
INFO:     VulnAgent started
INFO:     Uvicorn running on http://0.0.0.0:9999
```

### 12.3 首次初始化

#### 步骤 1：检查初始化状态

```bash
curl http://localhost:9999/api/init_status
```

响应（未初始化）：

```json
{
  "success": true,
  "result": {
    "initialized": false,
    "docker": {
      "available": true,
      "version": "24.0.7",
      "images": {
        "aisandbox": {"built": true},
        "java_env": {"built": true}
      }
    }
  }
}
```

#### 步骤 2：创建管理员账号

```bash
curl -X POST http://localhost:9999/api/init \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_password"}'
```

响应：

```json
{
  "success": true,
  "result": {"token": "eyJhbGciOiJIUzI1NiIs..."}
}
```

保存返回的 JWT Token，后续请求都需要带上。

#### 步骤 3：配置 LLM

```bash
TOKEN="eyJhbGciOiJIUzI1NiIs..."

curl -X POST http://localhost:9999/api/config \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "data": {
      "main_setting": {
        "LLM_API_KEY": "sk-your-api-key",
        "LLM_BASE_URL": "https://api.openai.com/v1",
        "LLM_MODEL_NAME": "gpt-4o"
      }
    }
  }'
```

#### 步骤 4：验证配置

```bash
curl http://localhost:9999/api/config/check \
  -H "Authorization: Bearer $TOKEN"
```

### 12.4 创建项目并运行漏洞评估

#### 创建项目

```bash
curl -X POST http://localhost:9999/api/projects \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "project_name": "test-vuln-app",
    "task_content": "对 /src 目录下的 Web 应用进行全面安全评估",
    "source_type": "file",
    "source_url": "/path/to/your/source/code",
    "sandbox_image": "aisandbox"
  }'
```

#### 启动 Brain

```bash
curl -X POST http://localhost:9999/api/projects/test-vuln-app/start \
  -H "Authorization: Bearer $TOKEN"
```

#### 实时监控（WebSocket）

```javascript
// 浏览器 JavaScript 示例
const ws = new WebSocket(
  "ws://localhost:9999/api/ws/test-vuln-app?token=" + TOKEN
);

ws.onmessage = function(event) {
  const msg = JSON.parse(event.data);
  switch(msg.type) {
    case "chat_messages":
      // 新的聊天消息（Agent 的分析发言）
      console.log("Chat:", msg.data);
      break;
    case "agent_status":
      // Agent 运行状态更新
      console.log("Agents:", msg.data);
      break;
    case "project_status":
      // 项目状态（is_running）
      console.log("Status:", msg.data);
      break;
    case "token_usage":
      // Token 消耗统计
      console.log("Tokens:", msg.data);
      break;
  }
};
```

#### 查看结果

```bash
# 获取项目详情（包含漏洞发现、攻击链、Token 统计等）
curl http://localhost:9999/api/projects/test-vuln-app \
  -H "Authorization: Bearer $TOKEN"
```

### 12.5 Brain 运行过程解读

当 Brain 启动后，你会在 WebSocket 中看到类似这样的消息流：

```text
[系统] DecisionBrain 启动 -- 任务: 对 /src 目录下的 Web 应用进行全面安全评估

[陈星河] (OpsEnvScoutAgent) 正在扫描目标环境...
  发现: Python 3.11 + Flask 2.3 + MySQL 8.0
  开放端口: 5000 (HTTP), 3306 (MySQL)
  目录结构: app.py, models.py, auth.py, ...

[系统] 阶段推进: scout -> analyze

[林辰宇] (AnalyzeCommonAgent) 正在审计 auth.py...
  发现潜在 SQL 注入: auth.py:42 login() 函数
  用户输入直接拼接到 SQL 查询中

[系统] 保存漏洞发现 E.0: SQL Injection in auth.py

[系统] 阶段推进: analyze -> verify

[张泽远] (VerifierCommonAgent) 正在验证 E.0...
  构造 PoC: username = "admin' OR '1'='1"
  验证结果: 成功绕过认证

[系统] 更新 E.0 状态: unverified -> exploitable

[系统] 阶段推进: verify -> report

[李雨桐] (ReportCommonAgent) 正在生成安全评估报告...
  报告已保存: data/reports/test-vuln-app/安全评估报告.md

[系统] DecisionBrain 结束 -- 发现: 3 个漏洞
```

### 12.6 常见问题排查

| 问题 | 可能原因 | 解决方法 |
|---|---|---|
| 数据库连接失败 | MySQL 未启动或配置错误 | 检查 `.env` 中的 `DATABASE_URL` |
| LLM 调用失败 | API Key 无效或地址错误 | 检查 `/api/config` 中的 LLM 配置 |
| Docker 不可用 | Docker 未安装或未启动 | `docker version` 确认 + 启动 Docker 服务 |
| 沙箱命令执行失败 | 镜像未构建或容器未启动 | 通过 `/api/docker/build_all` 构建镜像 |
| Agent 无响应 | Token 耗尽或模型过载 | 检查 Token 使用量，考虑增加 API Key |
| WebSocket 断开 | JWT 过期或网络问题 | 重新登录获取新 Token |

### 12.7 完整系统架构回顾

恭喜！你已经从零构建了完整的 VulnAgent 系统。让我们回顾一下整个架构：

```text
用户请求
    |
    v
[main.py] FastAPI 应用入口
    |
    v
[api/router.py] 路由分发
    |
    +---> [api/auth.py] JWT 认证
    +---> [api/projects.py] 项目管理
    +---> [api/websocket.py] 实时推送
    +---> [api/config_api.py] 配置管理
    |
    v
[project_manager.py] 项目生命周期
    |
    v
[brain/graph.py] DecisionBrain (plan -> execute -> persist)
    |
    +---> [brain/state.py] 状态定义
    +---> [brain/tools.py] 决策工具
    +---> [brain/exploit_store.py] 漏洞存储
    +---> [brain/digital_human.py] 角色分配
    |
    v
[agents/] Agent 层
    |
    +---> [agents/factory.py] 创建 Agent
    +---> [agents/wrapper.py] 生命周期管理
    +---> [agents/registry.py] 实例注册
    |
    v
[tools/] 工具层
    |
    +---> [tools/cmd_tools.py] --> [sandbox.py] --> Docker 容器
    +---> [tools/file_tools.py] --> 源码文件系统
    +---> [tools/report_tools.py] --> 报告目录
    |
    v
[llm/] LLM 层
    |
    +---> [llm/client.py] 多密钥轮询
    +---> [llm/token_utils.py] Token 管理
    |
    v
[database.py] + [config.py] + [models.py] 数据层
    |
    v
  MySQL 数据库
```

**层次依赖关系（从下到上）：**

| 层 | 依赖 | 被依赖 |
|---|---|---|
| 数据层 | MySQL | 所有其他层 |
| LLM 层 | 数据层（读配置） | Agent 层、Brain 层 |
| 工具层 | 数据层、Docker | Agent 层 |
| Agent 层 | LLM 层、工具层 | Brain 层 |
| Brain 层 | Agent 层、数据层 | 项目管理层 |
| 项目管理层 | Brain 层、数据层 | API 层 |
| API 层 | 项目管理层 | 用户 |

---

> **教程结束**
>
> 本教程带你从零构建了一个完整的 AI 驱动漏洞挖掘系统。
> 核心要点回顾：
> 1. **三层框架**：LangChain（动作） + LangGraph（流程） + DeepAgents（管理）
> 2. **分层架构**：数据层 -> LLM 层 -> 工具层 -> Agent 层 -> Brain 层 -> API 层
> 3. **Brain 循环**：plan（LLM 规划） -> execute（执行指令） -> persist（保存记忆）
> 4. **工厂模式**：工具注册表 + Agent 工厂 + 数字人轮询分配
> 5. **安全隔离**：Docker 沙箱 + JWT 认证 + 目录穿越防护
