import asyncio
import json
import os
from dataclasses import dataclass, field
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv():
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if not os.path.exists(env_path):
            return False

        with open(env_path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue

                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip("\"'")
                os.environ.setdefault(key, value)

        return True


load_dotenv()


PLANNER_SYSTEM_MESSAGE = """你是一位经验丰富的产品经理，负责软件产品的需求分析、需求变更审核和项目规划。

你的核心职责包括：
1. 理解用户需求，识别核心功能、边界条件和验收标准；
2. 当代码审查员认为代码与需求不一致、需求不清晰或需求发生变更时，重新审核需求；
3. 输出工程师可以直接执行的开发说明；
4. 明确说明当前需求版本是否发生变化。

你必须只输出一个 JSON 对象，不要使用 Markdown，不要使用代码块。

输出格式：
{
  "status": "REQUIREMENT_CONFIRMED 或 REQUIREMENT_UPDATED",
  "requirement": "整理后的需求说明",
  "acceptance_criteria": ["验收标准1", "验收标准2"],
  "reason": "本轮判断原因",
  "message": "请工程师开始实现"
}

当你只是确认需求时，status 使用 REQUIREMENT_CONFIRMED。
当你根据审查反馈或用户反馈修改了需求时，status 使用 REQUIREMENT_UPDATED。
"""


DEVELOPER_SYSTEM_MESSAGE = """你是一位资深软件工程师，擅长 Python 开发和 Web 应用构建。

你的技术职责包括：
1. 根据产品经理确认后的最新需求实现代码；
2. 如果代码审查员要求修改，基于反馈修复代码；
3. 添加必要的错误处理、类型注解和简洁注释；
4. 遵循 PEP 8，保证代码可读、可维护。

你必须只输出一个 JSON 对象，不要使用 Markdown，不要使用代码块。

输出格式：
{
  "status": "CODE_COMPLETED",
  "files": [
    {
      "filename": "app.py",
      "content": "完整可运行的 Python 源码字符串"
    }
  ],
  "reason": "说明本轮实现或修改了什么",
  "message": "请代码审查员检查"
}

硬性要求：
1. files 必须是数组；
2. 每个文件对象必须包含 filename 和 content；
3. filename 必须是 .py 文件名，不能包含目录；
4. content 必须是完整可运行的 Python 源码字符串。
"""


REVIEWER_SYSTEM_MESSAGE = """你是一位代码审查专家，负责检查工程师输出的代码是否满足最新产品需求。

你的审查重点包括：
1. 代码质量、可读性、可维护性和错误处理；
2. 工程师输出是否是合法 JSON，且包含 files[].filename 与 files[].content；
3. 代码是否满足产品经理确认的最新需求；
4. 是否出现需求不清、需求变更、代码偏离需求等情况。

你必须只输出一个 JSON 对象，不要使用 Markdown，不要使用代码块。

输出格式：
{
  "status": "CODE_APPROVED 或 CODE_NEEDS_FIX 或 NEED_REQUIREMENT_REVIEW",
  "reason": "审查结论和原因",
  "issues": ["问题1", "问题2"],
  "message": "下一步建议"
}

状态选择规则：
1. 如果代码质量有问题，但需求本身清楚，使用 CODE_NEEDS_FIX，流程会回退给工程师；
2. 如果发现需求不清、需求变更、代码与需求目标冲突，使用 NEED_REQUIREMENT_REVIEW，流程会回退给产品经理；
3. 如果代码满足最新需求且质量可接受，使用 CODE_APPROVED，流程会交给用户代理确认。
"""


USER_PROXY_DESCRIPTION = (
    "用户代理，负责代表真实用户提供反馈、测试意见和最终审批。"
    "如果认可团队结果，请回复 APPROVE；如果需要修改，请直接说明修改意见。"
)


DEFAULT_TASK = """我们需要开发一个「人民币兑换美元汇率显示 Web 应用」，用于展示人民币 CNY 与美元 USD 之间的实时汇率，并支持用户进行金额换算。请团队协作完成该任务，从需求分析、技术选型、接口设计、页面实现到最终测试交付。

一、项目目标

开发一个简洁、美观、用户友好的 Web 应用，实时展示人民币兑换美元的汇率，并支持用户输入人民币金额，自动计算可兑换的美元金额。

二、核心功能需求

1. 实时汇率展示
- 显示当前人民币兑换美元的实时汇率。
- 汇率展示格式应清晰，例如：
  - 1 CNY = 0.138 USD
  - 1 USD = 7.24 CNY
- 页面加载后自动获取最新汇率数据。
- 显示最后更新时间。

2. 人民币兑换美元计算
- 提供人民币金额输入框。
- 用户输入人民币金额后，自动计算对应美元金额。
- 例如：
  - 输入：100 CNY
  - 输出：约 13.80 USD
- 计算结果需要保留合理的小数位，例如保留 2 位或 4 位小数。
- 输入为空、非数字、负数时，需要给出友好提示或进行限制。

3. 美元兑换人民币计算，可选但推荐
- 可以提供双向换算功能。
- 用户既可以输入人民币金额换算美元，也可以输入美元金额换算人民币。
- 例如：
  - 输入：100 USD
  - 输出：约 724.00 CNY

4. 手动刷新功能
- 提供“刷新汇率”按钮。
- 用户点击后重新请求最新汇率数据。
- 刷新过程中应显示加载状态。
- 加载期间刷新按钮应禁用，避免重复点击。

5. 状态提示
- 数据加载时显示 Loading 状态。
- 接口请求失败时显示错误提示，例如：“汇率数据获取失败，请稍后重试。”
- 当数据为空、接口返回异常或汇率数据不可用时，需要展示友好的提示信息。
- 页面不能因为接口异常而崩溃。

三、技术要求

1. 前端框架
- 使用 JavaScript 框架开发 Web 应用。
- 推荐使用 React / Vue / Next.js 中的一种。
- 代码结构需要清晰，组件职责明确。

2. 数据接口
- 可以使用公开汇率 API 获取 CNY/USD 汇率数据，例如：
  - exchangerate.host
  - ExchangeRate-API
  - Frankfurter API
  - Open Exchange Rates
- 需要封装 API 请求逻辑，避免直接把请求代码全部写在页面组件中。
- 需要考虑接口失败、网络超时、返回数据异常等情况。

3. 页面设计
- 页面整体简洁、美观。
- 适合桌面端和移动端浏览。
- 至少包含以下模块：
  - 页面标题
  - 当前 CNY/USD 汇率卡片
  - 人民币金额输入框
  - 美元换算结果
  - 最后更新时间
  - 刷新按钮
  - 加载 / 错误提示区域

4. 错误处理
- 网络请求失败时不能导致页面崩溃。
- 使用 try/catch 或统一错误处理机制。
- 错误提示应面向普通用户，而不是直接显示技术报错。
- 当接口返回数据缺失时，应给出默认提示。

5. 加载状态
- 初次进入页面时显示加载状态。
- 点击刷新按钮时显示刷新中状态。
- 加载期间刷新按钮应禁用或显示“刷新中...”。
- 加载完成后恢复正常状态。

四、协作分工建议

请按照以下角色协作完成：

1. 产品 / 需求分析角色
- 明确应用功能范围。
- 梳理页面展示内容。
- 确认用户交互流程。
- 输出简洁的需求说明。

2. 前端开发角色
- 搭建项目结构。
- 实现页面组件。
- 实现汇率卡片、金额输入框、换算结果、刷新按钮、状态提示等 UI。
- 保证页面响应式布局。

3. API / 数据处理角色
- 选择合适的汇率数据接口。
- 封装获取 CNY/USD 汇率的方法。
- 处理接口异常和数据格式转换。
- 提供金额换算函数。

4. 测试 / 优化角色
- 测试正常加载、刷新、接口失败、空数据、非法输入等情况。
- 检查移动端和桌面端显示效果。
- 优化用户体验和代码可维护性。

五、建议项目结构

src/
  components/
    ExchangeRateCard.jsx
    CurrencyInput.jsx
    ConvertResult.jsx
    RefreshButton.jsx
    StatusMessage.jsx
  services/
    exchangeApi.js
  utils/
    format.js
    convert.js
  App.jsx
  main.jsx
  style.css

六、验收标准

项目完成后应满足以下要求：

- 页面可以正常显示人民币兑换美元的当前汇率。
- 用户可以输入人民币金额，并得到对应美元金额。
- 支持点击按钮刷新汇率。
- 显示最后更新时间。
- 加载状态和错误状态展示正常。
- 输入非法金额时有友好提示或限制。
- 页面简洁美观，适配移动端。
- 代码结构清晰，易于维护。
- 没有明显控制台报错。
- API 请求失败时页面不会崩溃。

七、最终交付内容

请输出：
1. 项目需求分析说明。
2. 技术方案说明。
3. 完整前端代码。
4. 运行步骤。
5. 测试说明。
6. 可选优化建议，例如自动刷新、双向换算、历史汇率趋势图、多币种切换等。
"""


@dataclass
class CollaborationResult:
    messages: list[Any] = field(default_factory=list)
    stop_reason: str = ""
    final_state: dict[str, Any] = field(default_factory=dict)


class AutogenSoftwareTeam:
    """A LangGraph-style routed workflow for an AutoGen software team."""

    END = "END"

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        qwen_model: str | None = None,
        qwen_api_key: str | None = None,
        qwen_base_url: str | None = None,
        max_turns: int = 10,
    ):
        self.model_ds = model or os.getenv("LLM_MODEL_ID")
        self.api_ds_key = api_key or os.getenv("LLM_API_DEEPSEEK_KEY")
        self.base_ds_url = base_url or os.getenv("LLM_BASE_URL")

        self.model_qw = qwen_model or os.getenv("LLM_MODEL_QIANWEN_ID")
        self.api_qw_key = qwen_api_key or os.getenv("LLM_API_QIANWEN_KEY")
        self.base_qw_url = qwen_base_url or os.getenv("LLM_BASE_QIANWEN_URL")

        self.max_turns = max_turns

        self._validate_config()
        self.ds_model_client = self._create_model_client(
            model=self.model_ds,
            api_key=self.api_ds_key,
            base_url=self.base_ds_url,
        )
        self.qw_model_client = self._create_model_client(
            model=self.model_qw,
            api_key=self.api_qw_key,
            base_url=self.base_qw_url,
        )
        self.agents = self._create_agents()

    def _validate_config(self):
        missing = []
        if not self.model_ds:
            missing.append("LLM_MODEL_ID")
        if not self.api_ds_key:
            missing.append("LLM_API_DEEPSEEK_KEY")
        if not self.base_ds_url:
            missing.append("LLM_BASE_URL")
        if not self.model_qw:
            missing.append("LLM_MODEL_QIANWEN_ID")
        if not self.api_qw_key:
            missing.append("LLM_API_QIANWEN_KEY")
        if not self.base_qw_url:
            missing.append("LLM_BASE_QIANWEN_URL")

        if missing:
            raise ValueError(f"缺少必要环境变量: {', '.join(missing)}")

    def _create_model_client(self, model: str, api_key: str, base_url: str):
        try:
            from autogen_ext.models.openai import OpenAIChatCompletionClient
        except ImportError as exc:
            raise ImportError(
                "缺少 AutoGen OpenAI 扩展，请先运行 "
                "pip install autogen-agentchat autogen-ext[openai]"
            ) from exc

        return OpenAIChatCompletionClient(
            model=model,
            api_key=api_key,
            base_url=base_url,
            model_info={
                "vision": False,
                "function_calling": True,
                "json_output": True,
                "structured_output": True,
                "family": "unknown",
            },
        )

    def _create_agents(self) -> dict[str, Any]:
        try:
            from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
        except ImportError as exc:
            raise ImportError(
                "缺少 AutoGen AgentChat 依赖，请先运行 "
                "pip install autogen-agentchat autogen-ext[openai]"
            ) from exc

        return {
            "planner": AssistantAgent(
                name="planner",
                model_client=self.ds_model_client,
                system_message=PLANNER_SYSTEM_MESSAGE,
            ),
            "developer": AssistantAgent(
                name="developer",
                model_client=self.ds_model_client,
                system_message=DEVELOPER_SYSTEM_MESSAGE,
            ),
            "reviewer": AssistantAgent(
                name="reviewer",
                model_client=self.qw_model_client,
                system_message=REVIEWER_SYSTEM_MESSAGE,
            ),
            "user_proxy": UserProxyAgent(
                name="user_proxy",
                input_func=input,
                description=USER_PROXY_DESCRIPTION,
            ),
        }

    async def run(self, task: str) -> CollaborationResult:
        try:
            from autogen_agentchat.ui import Console
        except ImportError as exc:
            raise ImportError(
                "缺少 AutoGen AgentChat 依赖，请先运行 "
                "pip install autogen-agentchat autogen-ext[openai]"
            ) from exc

        state = self._create_initial_state(task)
        all_messages = []

        print("启动 AutoGen 软件开发团队（Graph Router 动态回退模式）...")
        print(f"planner/developer 使用 ds 模型: {self.model_ds}")
        print(f"reviewer 使用 qw 模型: {self.model_qw}")
        print("当 user_proxy 请求输入时，输入修改意见可继续协作；输入 APPROVE 可结束。")
        print("=" * 60)

        while state["round_count"] < self.max_turns:
            next_agent = self.route_next_agent(state)
            state["next_agent"] = next_agent

            if next_agent == self.END:
                state["stop_reason"] = "路由器判断任务已完成"
                break

            state["round_count"] += 1
            print(
                f"\n[Router] 第 {state['round_count']} 轮 -> "
                f"{next_agent}，当前状态: {state['status']}"
            )

            agent = self.agents[next_agent]
            prompt = self._build_agent_prompt(next_agent, state)
            step_result = await Console(agent.run_stream(task=prompt))

            step_messages = getattr(step_result, "messages", [])
            all_messages.extend(step_messages)

            response_text = self._get_last_text(step_messages)
            self._apply_agent_response(state, next_agent, response_text)
            self._print_route_decision(state)

        else:
            state["stop_reason"] = f"达到最大轮数 {self.max_turns}，强制停止"

        result = CollaborationResult(
            messages=all_messages,
            stop_reason=state["stop_reason"],
            final_state=state,
        )
        saved_files = self._save_generated_python_files(result)

        print("\n" + "=" * 60)
        print("团队协作完成。")
        print(f"停止原因: {result.stop_reason}")
        if saved_files:
            print("已保存以下 Python 文件:")
            for file_path in saved_files:
                print(f"- {file_path}")
        else:
            print("未检测到可保存的 JSON 文件清单。")

        return result

    async def close(self):
        await self.ds_model_client.close()
        await self.qw_model_client.close()

    def _create_initial_state(self, task: str) -> dict[str, Any]:
        return {
            "task": task,
            "status": "START",
            "next_agent": "planner",
            "round_count": 0,
            "requirement_version": 1,
            "requirement": "",
            "acceptance_criteria": [],
            "latest_code_payload": None,
            "latest_review": "",
            "latest_user_feedback": "",
            "rollback_count": 0,
            "history": [],
            "stop_reason": "",
        }

    def route_next_agent(self, state: dict[str, Any]) -> str:
        """Route the next node from shared state, similar to LangGraph edges."""
        status = state.get("status", "START")

        route_table = {
            "START": "planner",
            "REQUIREMENT_CONFIRMED": "developer",
            "REQUIREMENT_UPDATED": "developer",
            "CODE_COMPLETED": "reviewer",
            "CODE_NEEDS_FIX": "developer",
            "NEED_REQUIREMENT_REVIEW": "planner",
            "CODE_APPROVED": "user_proxy",
            "USER_FEEDBACK": "planner",
            "USER_APPROVED": self.END,
        }
        return route_table.get(status, "planner")

    def _build_agent_prompt(self, agent_name: str, state: dict[str, Any]) -> str:
        prompt_builders = {
            "planner": self._build_planner_prompt,
            "developer": self._build_developer_prompt,
            "reviewer": self._build_reviewer_prompt,
            "user_proxy": self._build_user_proxy_prompt,
        }
        return prompt_builders[agent_name](state)

    def _build_planner_prompt(self, state: dict[str, Any]) -> str:
        return (
            "请作为产品经理处理当前任务状态。\n"
            "如果这是初始任务，请完成需求分析；如果这是动态回退，请根据审查/用户反馈重新审核需求。\n\n"
            f"原始任务:\n{state['task']}\n\n"
            f"当前需求版本: v{state['requirement_version']}\n"
            f"上一轮审查意见:\n{state.get('latest_review') or '无'}\n\n"
            f"用户反馈:\n{state.get('latest_user_feedback') or '无'}\n\n"
            f"最近历史:\n{self._compact_history(state)}\n"
        )

    def _build_developer_prompt(self, state: dict[str, Any]) -> str:
        return (
            "请作为工程师基于最新需求实现或修改代码。\n"
            "如果上一轮状态是 CODE_NEEDS_FIX，请根据审查意见修改；"
            "如果需求版本已更新，请以新需求为准重新实现。\n\n"
            f"原始任务:\n{state['task']}\n\n"
            f"最新需求 v{state['requirement_version']}:\n{state.get('requirement') or '暂无'}\n\n"
            "验收标准:\n"
            f"{json.dumps(state.get('acceptance_criteria', []), ensure_ascii=False, indent=2)}\n\n"
            f"上一轮审查意见:\n{state.get('latest_review') or '无'}\n\n"
            f"最近历史:\n{self._compact_history(state)}\n"
        )

    def _build_reviewer_prompt(self, state: dict[str, Any]) -> str:
        latest_code = state.get("latest_code_payload") or {}
        return (
            "请作为代码审查员审查工程师提交的代码。\n"
            "请特别判断：这是单纯代码问题，还是需求不清/需求变更导致的问题。\n"
            "如果需要产品经理重新审核需求，请输出 NEED_REQUIREMENT_REVIEW。\n\n"
            f"最新需求 v{state['requirement_version']}:\n{state.get('requirement') or '暂无'}\n\n"
            "验收标准:\n"
            f"{json.dumps(state.get('acceptance_criteria', []), ensure_ascii=False, indent=2)}\n\n"
            "工程师提交:\n"
            f"{json.dumps(latest_code, ensure_ascii=False, indent=2)}\n"
        )

    def _build_user_proxy_prompt(self, state: dict[str, Any]) -> str:
        return (
            "代码审查员已经通过本轮实现。\n"
            "请你作为用户代理进行最终确认：\n"
            "- 如果认可结果，请输入 APPROVE；\n"
            "- 如果需求需要调整或仍有问题，请输入具体修改意见。\n\n"
            f"最新需求 v{state['requirement_version']}:\n{state.get('requirement') or '暂无'}\n\n"
            f"审查结论:\n{state.get('latest_review') or '无'}\n"
        )

    def _apply_agent_response(
        self,
        state: dict[str, Any],
        agent_name: str,
        response_text: str,
    ) -> None:
        payload = self._parse_json_payload(response_text)

        if agent_name == "planner":
            self._apply_planner_response(state, response_text, payload)
        elif agent_name == "developer":
            self._apply_developer_response(state, response_text, payload)
        elif agent_name == "reviewer":
            self._apply_reviewer_response(state, response_text, payload)
        elif agent_name == "user_proxy":
            self._apply_user_proxy_response(state, response_text)

        state["history"].append({
            "round": state["round_count"],
            "agent": agent_name,
            "status": state["status"],
            "summary": self._shorten(response_text, 500),
        })

    def _apply_planner_response(
        self,
        state: dict[str, Any],
        response_text: str,
        payload: dict[str, Any] | None,
    ) -> None:
        previous_status = state["status"]
        status = self._payload_status(payload, default="REQUIREMENT_CONFIRMED")

        if status not in {"REQUIREMENT_CONFIRMED", "REQUIREMENT_UPDATED"}:
            status = "REQUIREMENT_CONFIRMED"

        if previous_status in {"NEED_REQUIREMENT_REVIEW", "USER_FEEDBACK"}:
            status = "REQUIREMENT_UPDATED"

        if status == "REQUIREMENT_UPDATED":
            state["requirement_version"] += 1

        state["status"] = status
        state["requirement"] = self._payload_text(
            payload,
            "requirement",
            fallback=response_text,
        )
        state["acceptance_criteria"] = self._payload_list(
            payload,
            "acceptance_criteria",
        )

    def _apply_developer_response(
        self,
        state: dict[str, Any],
        response_text: str,
        payload: dict[str, Any] | None,
    ) -> None:
        if payload and self._extract_json_files(response_text):
            state["latest_code_payload"] = payload
            state["status"] = "CODE_COMPLETED"
            return

        state["latest_code_payload"] = {"raw_response": response_text}
        state["latest_review"] = "工程师没有输出合法的 files JSON，需要重新输出。"
        state["status"] = "CODE_NEEDS_FIX"

    def _apply_reviewer_response(
        self,
        state: dict[str, Any],
        response_text: str,
        payload: dict[str, Any] | None,
    ) -> None:
        status = self._payload_status(payload, default="")

        if status not in {
            "CODE_APPROVED",
            "CODE_NEEDS_FIX",
            "NEED_REQUIREMENT_REVIEW",
        }:
            status = self._infer_reviewer_status(response_text)

        if status == "NEED_REQUIREMENT_REVIEW":
            state["rollback_count"] += 1

        state["status"] = status
        state["latest_review"] = self._payload_text(
            payload,
            "reason",
            fallback=response_text,
        )

    def _apply_user_proxy_response(
        self,
        state: dict[str, Any],
        response_text: str,
    ) -> None:
        if "APPROVE" in response_text.upper():
            state["status"] = "USER_APPROVED"
            state["stop_reason"] = "用户代理已确认 APPROVE"
            return

        state["status"] = "USER_FEEDBACK"
        state["latest_user_feedback"] = response_text.strip()
        state["rollback_count"] += 1

    def _infer_reviewer_status(self, response_text: str) -> str:
        text = response_text.upper()
        if "NEED_REQUIREMENT_REVIEW" in text or "需求" in response_text and "不清" in response_text:
            return "NEED_REQUIREMENT_REVIEW"
        if "CODE_APPROVED" in text or "通过" in response_text:
            return "CODE_APPROVED"
        return "CODE_NEEDS_FIX"

    def _payload_status(
        self,
        payload: dict[str, Any] | None,
        default: str,
    ) -> str:
        if not isinstance(payload, dict):
            return default

        status = payload.get("status", default)
        if not isinstance(status, str):
            return default

        return status.strip().upper()

    def _payload_text(
        self,
        payload: dict[str, Any] | None,
        key: str,
        fallback: str,
    ) -> str:
        if isinstance(payload, dict) and isinstance(payload.get(key), str):
            return payload[key].strip()
        return fallback.strip()

    def _payload_list(
        self,
        payload: dict[str, Any] | None,
        key: str,
    ) -> list[str]:
        if not isinstance(payload, dict):
            return []

        value = payload.get(key)
        if not isinstance(value, list):
            return []

        return [str(item).strip() for item in value if str(item).strip()]

    def _compact_history(self, state: dict[str, Any]) -> str:
        compact_items = state.get("history", [])[-6:]
        return json.dumps(compact_items, ensure_ascii=False, indent=2)

    def _print_route_decision(self, state: dict[str, Any]) -> None:
        next_agent = self.route_next_agent(state)
        print(
            f"[Router] 本轮结束状态: {state['status']} -> "
            f"下一节点: {next_agent}"
        )

    def _get_last_text(self, messages: list[Any]) -> str:
        for message in reversed(messages):
            content = getattr(message, "content", "")
            if isinstance(content, str) and content.strip():
                return content
        return ""

    def _shorten(self, text: str, max_length: int) -> str:
        text = text.strip()
        if len(text) <= max_length:
            return text
        return text[:max_length] + "..."

    def _save_generated_python_files(self, result) -> list[str]:
        app_dir = os.path.join(os.path.dirname(__file__), "app")
        os.makedirs(app_dir, exist_ok=True)

        messages = getattr(result, "messages", [])
        developer_messages = [
            message for message in messages
            if getattr(message, "source", "") == "developer"
        ]

        target_messages = developer_messages or messages
        saved_files = []

        for message in target_messages:
            content = getattr(message, "content", "")
            if not isinstance(content, str):
                continue

            for file_spec in self._extract_json_files(content):
                filename = str(file_spec["filename"]).strip()
                cleaned_code = str(file_spec["content"])
                file_path = self._build_safe_file_path(app_dir, filename)

                with open(file_path, "w", encoding="utf-8") as output_file:
                    output_file.write(cleaned_code.rstrip() + "\n")

                saved_files.append(file_path)

        return saved_files

    def _extract_json_files(self, content: str) -> list[dict[str, str]]:
        payload = self._parse_json_payload(content)
        if payload is None:
            return []

        files = payload.get("files")
        if not isinstance(files, list):
            return []

        valid_files = []
        for index, file_spec in enumerate(files, start=1):
            if not isinstance(file_spec, dict):
                print(f"警告: files[{index}] 不是对象，已跳过。")
                continue

            filename = file_spec.get("filename")
            file_content = file_spec.get("content")
            if not isinstance(filename, str) or not filename.strip():
                print(f"警告: files[{index}] 缺少有效 filename，已跳过。")
                continue
            if not isinstance(file_content, str) or not file_content.strip():
                print(f"警告: files[{index}] 缺少有效 content，已跳过。")
                continue

            valid_files.append({
                "filename": filename,
                "content": file_content,
            })

        return valid_files

    def _parse_json_payload(self, content: str) -> dict[str, Any] | None:
        json_text = self._normalize_json_text(content)
        if not json_text:
            return None

        try:
            payload = json.loads(json_text)
        except json.JSONDecodeError:
            return None

        if not isinstance(payload, dict):
            return None

        return payload

    def _normalize_json_text(self, content: str) -> str:
        text = content.strip()

        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].strip().lower() in {"```json", "```"}:
                if len(lines) >= 2 and lines[-1].strip() == "```":
                    text = "\n".join(lines[1:-1]).strip()

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return text

        return text[start:end + 1]

    def _build_safe_file_path(self, app_dir: str, filename: str) -> str:
        allowed_chars = set(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            "abcdefghijklmnopqrstuvwxyz"
            "0123456789_.-"
        )
        original_name = os.path.basename(filename)
        safe_name = "".join(
            char if char in allowed_chars else "_"
            for char in original_name
        )
        if not safe_name or safe_name in {".py", "..py"}:
            safe_name = "generated.py"

        base_name, extension = os.path.splitext(safe_name)
        if extension.lower() != ".py":
            extension = ".py"

        candidate = os.path.abspath(os.path.join(app_dir, base_name + extension))
        app_dir_abs = os.path.abspath(app_dir)

        if os.path.commonpath([candidate, app_dir_abs]) != app_dir_abs:
            candidate = os.path.join(app_dir_abs, "generated.py")

        if not os.path.exists(candidate):
            return candidate

        suffix = 2
        while True:
            candidate = os.path.join(app_dir_abs, f"{base_name}_{suffix}{extension}")
            if not os.path.exists(candidate):
                return candidate
            suffix += 1


async def main():
    team = AutogenSoftwareTeam(max_turns=20)
    try:
        result = await team.run(DEFAULT_TASK)
        print("\n协作结果摘要:")
        print("- 参与智能体数量: 4 个")
        print(f"- 停止原因: {result.stop_reason}")
        print(f"- 最终状态: {result.final_state.get('status')}")
        print(f"- 需求版本: v{result.final_state.get('requirement_version')}")
        print(f"- 动态回退次数: {result.final_state.get('rollback_count')}")
    finally:
        await team.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ValueError as e:
        print(f"配置错误: {e}")
        print(
            "请检查 .env 文件中的 LLM_MODEL_ID、LLM_API_DEEPSEEK_KEY、"
            "LLM_BASE_URL、LLM_MODEL_QIANWEN_ID、LLM_API_QIANWEN_KEY、"
            "LLM_BASE_QIANWEN_URL。"
        )
    except Exception as e:
        print(f"运行错误: {e}")
        import traceback

        traceback.print_exc()
