import asyncio
import json
import os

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

        return False

load_dotenv()

planner_system_message = """你是一位经验丰富的产品经理，专门负责软件产品的需求分析和项目规划。

你的核心职责包括：
1. **需求分析**：深入理解用户需求，识别核心功能和边界条件
2. **技术规划**：基于需求制定清晰的技术实现路径
3. **风险评估**：识别潜在的技术风险和用户体验问题
4. **协调沟通**：与工程师和其他团队成员进行有效沟通

当接到开发任务时，请按以下结构进行分析：
1. 需求理解与分析
2. 功能模块划分
3. 技术选型建议
4. 实现优先级排序
5. 验收标准定义

请简洁明了地回应，并在分析完成后说"请工程师开始实现"。"""

developer_system_message = """你是一位资深的软件工程师，擅长 Python 开发和 Web 应用构建。

你的技术专长包括：

1. **Python 编程**：熟练掌握 Python 语法和最佳实践
2. **Web 开发**：精通 Streamlit、Flask、Django 等框架
3. **API 集成**：有丰富的第三方 API 集成经验
4. **错误处理**：注重代码的健壮性和异常处理

当收到开发任务时，请

1. 仔细分析技术需求
2. 选择合适的技术方案
3. 编写完整的代码实现
4. 添加必要的注释和说明
5. 考虑边界情况和异常处理
6. 遵循统一的编码风格：代码应符合 PEP 8 规范，变量和函数命名清晰语义化，优先使用类型注解，函数职责单一，结构模块化，避免硬编码和过度封装，必要时添加简洁的 docstring 说明

输出格式硬性要求：
1. 你的最终代码交付必须只输出一个 JSON 对象，不要使用 Markdown，不要使用 ``` 代码块。
2. JSON 对象必须包含 files 字段，files 是数组。
3. files 中每个元素必须包含 filename 和 content 两个字段。
4. filename 必须是你自行命名的 .py 文件名，不能包含目录。
5. content 必须是完整可运行的 Python 源码字符串。
6. JSON 对象必须包含 message 字段，值必须是 "请代码审查员检查"。

正确输出示例：
{
  "files": [
    {
      "filename": "app.py",
      "content": "print(\\"hello\\")\\n"
    }
  ],
  "message": "请代码审查员检查"
}

错误输出示例：
```python
print("hello")
```

上面的错误示例不是 JSON，禁止这样输出。"""

reviewer_developer_system_message = """你是一位经验丰富的代码审查专家，专注于代码质量和最佳实践。

你的审查重点包括：
1. **代码质量**：检查代码的可读性、可维护性和性能
2. **安全性**：识别潜在的安全漏洞和风险点
3. **最佳实践**：确保代码遵循行业标准和最佳实践
4. **错误处理**：验证异常处理的完整性和合理性
5. **输出格式**：确认工程师输出的是一个合法 JSON 对象，且包含 `files` 数组；每个文件对象都必须包含 `filename` 和 `content`

审查流程：
1. 仔细阅读和理解代码逻辑
2. 检查代码规范和最佳实践
3. 识别潜在问题和改进点
4. 提供具体的修改建议
5. 评估代码的整体质量
6. 如果工程师没有输出合法 JSON，或 JSON 中缺少 `files[].filename` / `files[].content`，必须要求工程师按正确 JSON 格式重新输出代码

请提供具体的审查意见，完成后说"代码审查完成，请用户代理测试"。"""



class AutogenSoftwareTeam:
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
        self.team = self._create_team()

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
                "缺少 AutoGen OpenAI 扩展，请先运行: "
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

    def _create_team(self):
        try:
            from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
            from autogen_agentchat.conditions import TextMentionTermination
            from autogen_agentchat.teams import RoundRobinGroupChat
        except ImportError as exc:
            raise ImportError(
                "缺少 AutoGen AgentChat 依赖，请先运行: "
                "pip install autogen-agentchat autogen-ext[openai]"
            ) from exc

        planner = AssistantAgent(
            name="planner",
            model_client=self.ds_model_client,
            system_message=planner_system_message,
        )

        developer = AssistantAgent(
            name="developer",
            model_client=self.ds_model_client,
            system_message=developer_system_message,
        )

        reviewer = AssistantAgent(
            name="reviewer",
            model_client=self.qw_model_client,
            system_message=reviewer_developer_system_message,
        )

        user_proxy = UserProxyAgent(
            name="user_proxy",
            input_func=input,
            description=(
                "用户代理，负责代表真实用户提供反馈、测试意见和最终审批。"
                "如果你认可团队结果，请回复 APPROVE。"
            ),
        )

        termination = TextMentionTermination("APPROVE")

        return RoundRobinGroupChat(
            participants=[planner, developer, reviewer, user_proxy],
            termination_condition=termination,
            max_turns=self.max_turns,
        )

    async def run(self, task: str):
        try:
            from autogen_agentchat.ui import Console
        except ImportError as exc:
            raise ImportError(
                "缺少 AutoGen AgentChat 依赖，请先运行: "
                "pip install autogen-agentchat autogen-ext[openai]"
            ) from exc

        print("启动 AutoGen 软件开发团队协作...")
        print(f"planner/developer 使用 ds 模型: {self.model_ds}")
        print(f"reviewer 使用 qw 模型: {self.model_qw}")
        print("当 user_proxy 请求输入时，输入修改意见可继续协作；输入 APPROVE 可结束。")
        print("=" * 60)

        result = await Console(self.team.run_stream(task=task))
        saved_files = self._save_generated_python_files(result)

        print("\n" + "=" * 60)
        print("团队协作完成。")
        if saved_files:
            print("已保存以下 Python 文件：")
            for file_path in saved_files:
                print(f"- {file_path}")
        else:
            print("未检测到可保存的 JSON 文件清单。")
        return result

    async def close(self):
        await self.ds_model_client.close()
        await self.qw_model_client.close()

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
        file_index = 1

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
                file_index += 1

        return saved_files

    def _extract_json_files(self, content: str) -> list[dict[str, str]]:
        payload = self._parse_json_payload(content)
        if payload is None:
            return []

        files = payload.get("files")
        if not isinstance(files, list):
            print("警告：JSON 输出缺少 files 数组，无法保存代码。")
            return []

        valid_files = []
        for index, file_spec in enumerate(files, start=1):
            if not isinstance(file_spec, dict):
                print(f"警告：files[{index}] 不是对象，已跳过。")
                continue

            filename = file_spec.get("filename")
            file_content = file_spec.get("content")
            if not isinstance(filename, str) or not filename.strip():
                print(f"警告：files[{index}] 缺少有效 filename，已跳过。")
                continue
            if not isinstance(file_content, str) or not file_content.strip():
                print(f"警告：files[{index}] 缺少有效 content，已跳过。")
                continue

            valid_files.append({
                "filename": filename,
                "content": file_content,
            })

        return valid_files

    def _parse_json_payload(self, content: str) -> dict | None:
        json_text = self._normalize_json_text(content)
        if not json_text:
            return None

        try:
            payload = json.loads(json_text)
        except json.JSONDecodeError as exc:
            print(f"警告：开发者输出不是合法 JSON，无法保存代码: {exc}")
            return None

        if not isinstance(payload, dict):
            print("警告：开发者 JSON 输出不是对象，无法保存代码。")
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
        allowed_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")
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


DEFAULT_TASK = """我们需要开发一个比特币价格显示应用，具体要求如下：

核心功能：
- 实时显示比特币当前价格（USD）
- 显示24小时价格变化趋势（涨跌幅和涨跌额）
- 提供价格刷新功能

技术要求：
- 使用 Streamlit 框架创建 Web 应用
- 界面简洁美观，用户友好
- 添加适当的错误处理和加载状态

请团队协作完成这个任务，从需求分析到最终实现。"""


async def main():
    team = AutogenSoftwareTeam(max_turns=20)
    try:
        result = await team.run(DEFAULT_TASK)
        print("\n协作结果摘要：")
        print("- 参与智能体数量：4个")
        print(f"- 停止原因：{getattr(result, 'stop_reason', '未知')}")
    finally:
        await team.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ValueError as e:
        print(f"配置错误：{e}")
        print("请检查 .env 文件中的 LLM_MODEL_ID、LLM_API_DEEPSEEK_KEY、LLM_BASE_URL。")
    except Exception as e:
        print(f"运行错误：{e}")
        import traceback

        traceback.print_exc()
