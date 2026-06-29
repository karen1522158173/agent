from LLM import HelloAgentsLLM
from ReActAgent import ReActAgent
from tool.ToolExecutor import ToolExecutor
from tool.base import ToolSpec
from tool.search import search
from tool.calculator import CalculatorTool

def build_tool_executor() -> ToolExecutor:
    executor = ToolExecutor()

    executor.register_tool(
        ToolSpec(
            name="Search",
            description="一个 Google 搜索工具。当你需要查询实时信息、事实性数据，或知识库中没有答案时使用。",
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词",
                    }
                },
                "required": ["query"],
            },
            func=search,
        )
    )

    calculator = CalculatorTool()

    executor.register_tool(
        ToolSpec(
            name="Calculator",
            description=calculator.description,
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "需要计算的数学表达式，例如: 15 * 2",
                    }
                },
                "required": ["query"],
            },
            func=lambda query: calculator.run(query),
        )
    )

    return executor


def main():
    llm = HelloAgentsLLM()
    executor = build_tool_executor()
    agent = ReActAgent(llm_client=llm, tool_executor=executor, max_steps=5)

    question = "英伟达最新发布的 GPU 型号是什么？我现在有10000美元，我想买一个最新款的，我还剩多少人民币？"
    answer = agent.run(question)

    print("\n最终结果:")
    print(answer)


if __name__ == "__main__":
    main()
