import os

from tool.ToolExecutor import ToolExecutor
from tool.base import ToolSpec

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv():
        return False

load_dotenv()

def search(query: str) ->str:
    "这是一个实战的网页搜索工具"
    print(f"🔍 正在执行 [SerpApi] 网页搜索: {query}")
    try:
        try:
            from serpapi import SerpApiClient
        except ImportError:
            return "错误:缺少 serpapi 依赖，请先运行: pip install google-search-results"

        api_key = os.getenv("SERP_API_KEY")
        if not api_key:
            return "错误:SERPAPI_API_KEY 未在 .env 文件中配置。"
        parms = {
            "engine": "google",
            "api_key": api_key,
            "q": query,
            "gl":"cn",
            "hl":"zh-cn",
        }
        client = SerpApiClient(parms)
        results = client.get_dict()
        # 智能解析:优先寻找最直接的答案
        if "answer_box_list" in results:
            return "\n".join(results["answer_box_list"])
        if "answer_box" in results and "answer" in results["answer_box"]:
            return results["answer_box"]["answer"]
        if "knowledge_graph" in results and "description" in results["knowledge_graph"]:
            return results["knowledge_graph"]["description"]
        if "organic_results" in results and results["organic_results"]:
            # 如果没有直接答案，则返回前三个有机结果的摘要
            snippets = [
                f"[{i + 1}] {res.get('title', '')}\n{res.get('snippet', '')}"
                for i, res in enumerate(results["organic_results"][:3])
            ]
            return "\n\n".join(snippets)

        return f"对不起，没有找到关于 '{query}' 的信息。"
    except Exception as e:
        return f"搜索时发生了错误{e}"

if __name__ == "__main__":
    toolExecutor = ToolExecutor()
    search_escription = "这是一个Goole的搜索引擎，我需要你在回答实时，事实，以及在你的数据库中找不到答案的时候，使用这个工具"
    toolExecutor.register_tool(
        ToolSpec(
            name="Search",
            description=search_escription,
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
    print("\n--- 可用的工具 ---")
    print(toolExecutor.get_available_tools())
    print("\n--- 执行 Action: Search['华为的手机哪个最好用，什么是最新版的'] ---")
    result = toolExecutor.execute("Search", {"query": "华为的手机哪个最好用，什么是最新版的"})
    print("--- 观察 (Observation) ---")
    print(result.content if result.ok else result.error)
