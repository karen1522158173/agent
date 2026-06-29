# Hello Agent

一个面向中文开发者的 AI Agent 学习与实验项目。项目从最基础的 LLM 调用、工具注册、ReAct 推理循环开始，逐步扩展到 Plan-and-Solve、LangGraph、AutoGen、AgentScope 等多智能体实践，适合用来学习 Agent 的核心工作流、工具调用、搜索增强和多角色协作模式。

## 项目亮点

- 从零实现一个简洁的 ReAct Agent，支持 `Thought / Action / Observation / Finish` 推理流程。
- 提供统一工具抽象，包括工具注册、工具描述导出和工具执行器。
- 内置网页搜索工具与安全数学计算工具，便于理解 Agent 如何调用外部能力。
- 实现 Plan-and-Solve 范式：先规划任务步骤，再逐步执行。
- 包含 LangGraph + Tavily 的真实搜索助手示例。
- 包含 AutoGen 多智能体软件开发团队示例，支持产品、开发、审查、用户代理协作。
- 包含 AgentScope 中文三国狼人杀多智能体游戏示例，展示角色扮演、结构化输出和多 Agent 交互。

## 目录结构

```text
.
├── LLM.py                         # OpenAI 兼容大模型客户端封装
├── ReActAgent.py                  # 手写 ReAct Agent 实现
├── Plan-and-Solve.py              # Plan-and-Solve Agent 实现
├── main.py                        # ReAct Agent 示例入口
├── requirements.txt               # 基础依赖
├── tool/
│   ├── base.py                    # ToolSpec / ToolResult 数据结构
│   ├── ToolExecutor.py            # 工具注册与执行器
│   ├── search.py                  # SerpApi 网页搜索工具
│   └── calculator.py              # 安全数学表达式计算工具
├── Langgraph/
│   └── Dialogue_System.py         # LangGraph + Tavily 智能搜索助手
├── autogen/
│   ├── autogen_software_team.py   # AutoGen RoundRobin 软件团队示例
│   ├── autogen_software_team_graph.py # 带动态路由/回退的软件团队示例
│   └── app/app.py                 # AutoGen 生成的 Flask 汇率应用示例
└── AgentScope/
    ├── main.py                    # 三国狼人杀游戏主入口
    ├── game_roles.py              # 狼人杀角色与三国人物定义
    ├── prompt.py                  # 中文角色提示词
    └── utils.py                   # 游戏流程辅助函数
```

## 环境要求

- Python 3.10+
- 一个兼容 OpenAI Chat Completions API 的大模型服务
- 可选：SerpApi、Tavily、通义千问或其他用于多模型协作的 API Key

## 快速开始

1. 克隆项目并进入目录：

```bash
git clone <your-repo-url>
cd hello-agent
```

2. 创建虚拟环境：

```bash
python -m venv .venv
```

Windows PowerShell：

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux：

```bash
source .venv/bin/activate
```

3. 安装基础依赖：

```bash
pip install -r requirements.txt
```

如果要运行 LangGraph、AgentScope 或 Flask 示例，还需要安装对应扩展依赖：

```bash
pip install langgraph langchain-openai langchain-core tavily-python
pip install agentscope pydantic
pip install flask requests
```

## 配置环境变量

在项目根目录创建 `.env` 文件：

```env
LLM_MODEL_ID=your-model-name
LLM_API_DEEPSEEK_KEY=your-api-key
LLM_BASE_URL=https://your-openai-compatible-endpoint/v1
LLM_TIMEOUT=60

# 根目录 LLM.py 当前读取的是这个变量名，为兼容手写 ReAct/Plan-and-Solve 示例建议同时配置
LLM_API_DEEPLEEK_KEY=your-api-key

# tool/search.py 使用的 SerpApi Key
SERP_API_KEY=your-serpapi-key

# LangGraph 搜索助手使用
TAVILY_API_KEY=your-tavily-api-key

# AutoGen 多模型协作示例使用
LLM_MODEL_QIANWEN_ID=your-qwen-model-name
LLM_API_QIANWEN_KEY=your-qwen-api-key
LLM_BASE_QIANWEN_URL=https://your-qwen-endpoint/v1
```

> 注意：请不要把 `.env` 提交到公开仓库。开源前建议提供 `.env.example`，只保留变量名，不包含真实密钥。

## 运行示例

### 1. 手写 ReAct Agent

```bash
python main.py
```

该示例会创建一个 ReAct Agent，并注册搜索工具与计算器工具。Agent 会根据问题自行决定是否调用工具，然后输出最终答案。

### 2. Plan-and-Solve Agent

```bash
python Plan-and-Solve.py
```

该示例先让模型把复杂问题拆解为步骤列表，再按步骤逐一执行，适合观察“先规划、后求解”的 Agent 思路。

### 3. LangGraph 智能搜索助手

```bash
python Langgraph/Dialogue_System.py
```

该示例使用 LangGraph 构建三阶段流程：

1. 理解用户问题并生成搜索词
2. 调用 Tavily 获取实时搜索结果
3. 基于搜索结果生成结构化回答

### 4. AutoGen 软件开发团队

```bash
python autogen/autogen_software_team.py
```

或运行带动态路由和需求回退逻辑的版本：

```bash
python autogen/autogen_software_team_graph.py
```

该示例模拟产品经理、开发工程师、代码审查员和用户代理之间的软件开发协作。模型会尝试输出代码文件，并保存到 `autogen/app/` 目录下。

### 5. AutoGen 生成的 Flask 应用示例

```bash
python autogen/app/app.py
```

启动后访问：

```text
http://127.0.0.1:5000
```

这是一个人民币兑美元汇率显示与换算示例应用。

### 6. AgentScope 三国狼人杀

```bash
python AgentScope/main.py
```

该示例会创建多个三国人物 Agent，并分配狼人杀身份，通过夜晚行动、白天发言、投票和胜负判定来模拟一局中文多智能体游戏。

## 核心设计

### LLM 客户端

`LLM.py` 中的 `HelloAgentsLLM` 封装了兼容 OpenAI SDK 的聊天补全接口，统一负责读取模型配置、发起流式请求并返回完整文本。

### 工具系统

`tool/base.py` 定义工具元信息和执行结果，`tool/ToolExecutor.py` 负责注册工具、导出工具描述、执行工具函数并处理异常。

当前内置工具：

- `Search`：基于 SerpApi 的 Google 搜索工具
- `Calculator`：基于 Python AST 的安全数学表达式计算工具

### ReAct Agent

`ReActAgent.py` 通过提示词约束模型输出：

```text
Thought: ...
Action: ToolName[input] 或 Finish[最终答案]
```

Agent 会解析模型输出，调用对应工具，把观察结果写入历史，再进入下一轮推理，直到模型输出 `Finish[...]` 或达到最大步数。

### Plan-and-Solve Agent

`Plan-and-Solve.py` 将任务分成两个阶段：

- `Planner`：把用户问题拆解成 Python 列表形式的步骤
- `Executor`：按步骤逐轮调用模型，累积历史结果并输出最终答案


## 适合人群

- 正在学习 AI Agent 工作流的开发者
- 想理解 ReAct、Plan-and-Solve、多智能体协作的同学
- 想快速搭建中文 Agent 教学 Demo 的团队
- 想比较手写 Agent 与 LangGraph、AutoGen、AgentScope 等框架差异的研究者

