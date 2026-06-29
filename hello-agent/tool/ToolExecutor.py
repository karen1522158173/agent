import json
from typing import Any, Dict

from tool.base import ToolResult, ToolSpec


class ToolExecutor:
    def __init__(self):
        self.tools: Dict[str, ToolSpec] = {}

    def register_tool(self, spec: ToolSpec):
        if spec.name in self.tools:
            print(f"警告:工具 '{spec.name}' 已存在，将被覆盖。")
        self.tools[spec.name] = spec
        print(f"工具 '{spec.name}' 已注册。")

    def execute(self, name: str, arguments: Dict[str, Any]) -> ToolResult:
        spec = self.tools.get(name)
        if not spec:
            return ToolResult(
                ok=False,
                content="",
                error=f"未找到名为 '{name}' 的工具。"
            )

        try:
            result = spec.func(**arguments)
            return ToolResult(ok=True, content=str(result))
        except TypeError as e:
            return ToolResult(
                ok=False,
                content="",
                error=f"工具参数错误: {e}"
            )
        except Exception as e:
            return ToolResult(
                ok=False,
                content="",
                error=f"工具执行失败: {e}"
            )

    def get_available_tools(self) -> str:
        tool_infos = []

        for spec in self.tools.values():
            tool_infos.append({
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.parameters,
            })

        return json.dumps(tool_infos, ensure_ascii=False, indent=2)