"""
智能搜索助手 - 基于 LangGraph + Tavily API 的真实搜索系统

流程：
1. 理解用户需求，生成搜索词
2. 使用 Tavily API 搜索真实信息
3. 基于搜索结果生成回答
"""

import asyncio
import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from tavily import TavilyClient


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

REQUIRED_ENV_KEYS = (
    "LLM_MODEL_ID",
    "LLM_API_DEEPSEEK_KEY",
    "LLM_BASE_URL",
    "TAVILY_API_KEY",
)


class SearchState(TypedDict, total=False):
    """LangGraph 状态。

    节点通常只返回局部状态更新，所以这里使用 total=False，避免类型检查器
    把每个节点都要求成“必须返回完整状态”。
    """

    messages: Annotated[list[BaseMessage], add_messages]
    user_query: str
    query_understanding: str
    search_query: str
    search_results: str
    search_error: str
    final_answer: str
    step: str


StateUpdate = dict[str, Any]


def configure_console_encoding() -> None:
    """让 Windows 控制台和管道输出更稳定地显示中文与符号。"""

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


configure_console_encoding()


def check_env() -> None:
    """启动前检查必需环境变量，缺失时给出清晰错误。"""

    missing = [key for key in REQUIRED_ENV_KEYS if not os.getenv(key)]
    if missing:
        missing_text = "、".join(missing)
        raise RuntimeError(f"缺少环境变量：{missing_text}。请检查 {ROOT_DIR / '.env'}")


def get_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"环境变量 {name} 未配置")
    return value


@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    """延迟创建 LLM，避免模块导入时就因为配置问题崩溃。"""

    return ChatOpenAI(
        model=get_env("LLM_MODEL_ID"),
        api_key=get_env("LLM_API_DEEPSEEK_KEY"),
        base_url=get_env("LLM_BASE_URL"),
        temperature=0.3,
        timeout=60,
        max_retries=2,
    )


@lru_cache(maxsize=1)
def get_tavily_client() -> TavilyClient:
    """延迟创建 Tavily 客户端。"""

    return TavilyClient(api_key=get_env("TAVILY_API_KEY"))


def content_to_text(content: Any) -> str:
    """把 LangChain message content 稳定转换成字符串。"""

    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
            else:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(content)


def get_latest_user_message(state: SearchState) -> str:
    messages = state.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            return content_to_text(msg.content).strip()
    return state.get("user_query", "").strip()


def parse_json_object(text: str) -> dict[str, Any]:
    """尽量从模型输出中解析 JSON 对象，解析失败返回空字典。"""

    text = text.strip()
    if not text:
        return {}

    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or start >= end:
        return {}

    try:
        data = json.loads(text[start : end + 1])
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def extract_search_query(response_text: str, fallback: str) -> tuple[str, str]:
    """优先解析 JSON，失败时再兼容普通文本输出。"""

    data = parse_json_object(response_text)
    understanding = str(data.get("understanding") or "").strip()
    search_query = str(data.get("search_query") or "").strip()

    if search_query:
        return understanding or response_text, search_query

    for marker in ("搜索词：", "搜索关键词：", "search_query:"):
        if marker in response_text:
            candidate = response_text.split(marker, 1)[1].strip()
            if candidate:
                return response_text, candidate.splitlines()[0].strip()

    return response_text, fallback


def format_tavily_results(response: dict[str, Any]) -> str:
    """把 Tavily 返回结果整理成适合给 LLM 的上下文。"""

    sections: list[str] = []

    answer = response.get("answer")
    if answer:
        sections.append(f"综合答案：\n{answer}")

    results = response.get("results") or []
    if results:
        rows: list[str] = ["相关信息："]
        for index, result in enumerate(results[:5], 1):
            title = result.get("title") or "无标题"
            content = result.get("content") or ""
            url = result.get("url") or ""
            rows.append(f"{index}. {title}\n{content}\n来源：{url}")
        sections.append("\n\n".join(rows))

    return "\n\n".join(sections).strip() or "没有找到可用的搜索结果。"


def understand_query_node(state: SearchState) -> StateUpdate:
    """步骤 1：理解用户查询并生成搜索关键词。"""

    user_message = get_latest_user_message(state)
    if not user_message:
        return {
            "step": "understand_failed",
            "search_error": "没有收到有效的用户问题。",
            "messages": [AIMessage(content="没有收到有效的用户问题，请重新输入。")],
        }

    prompt = f"""请分析用户查询，并只返回 JSON，不要添加额外解释。

用户查询：
{user_message}

JSON 格式：
{{
  "understanding": "一句话总结用户想了解什么",
  "search_query": "最适合用于搜索引擎的关键词"
}}"""

    try:
        response = get_llm().invoke([SystemMessage(content=prompt)])
        response_text = content_to_text(response.content)
        understanding, search_query = extract_search_query(response_text, user_message)
    except Exception as exc:
        understanding = f"模型理解步骤失败，改用原始问题搜索。错误：{exc}"
        search_query = user_message

    return {
        "user_query": user_message,
        "query_understanding": understanding,
        "search_query": search_query,
        "step": "understood",
        "messages": [AIMessage(content=f"我会搜索：{search_query}")],
    }


def tavily_search_node(state: SearchState) -> StateUpdate:
    """步骤 2：使用 Tavily API 进行真实搜索。"""

    search_query = state.get("search_query") or state.get("user_query", "")
    if not search_query:
        return {
            "search_results": "",
            "search_error": "搜索词为空。",
            "step": "search_failed",
            "messages": [AIMessage(content="搜索词为空，无法执行搜索。")],
        }

    try:
        print(f"🔍 正在搜索: {search_query}")
        response = get_tavily_client().search(
            query=search_query,
            search_depth="basic",
            include_answer=True,
            include_raw_content=False,
            max_results=5,
        )
        search_results = format_tavily_results(response)

        return {
            "search_results": search_results,
            "search_error": "",
            "step": "searched",
            "messages": [AIMessage(content="搜索完成，正在整理答案。")],
        }
    except Exception as exc:
        error_msg = f"Tavily 搜索失败：{exc}"
        print(f"❌ {error_msg}")
        return {
            "search_results": "",
            "search_error": error_msg,
            "step": "search_failed",
            "messages": [AIMessage(content="搜索失败，我会尝试基于已有知识回答。")],
        }


def generate_answer_node(state: SearchState) -> StateUpdate:
    """步骤 3：基于搜索结果生成最终答案。"""

    user_query = state.get("user_query", "")
    search_results = state.get("search_results", "")
    search_error = state.get("search_error", "")

    if search_error:
        prompt = f"""搜索服务暂时不可用，请基于已有知识回答用户问题。

用户问题：
{user_query}

搜索错误：
{search_error}

要求：
1. 先说明无法使用实时搜索
2. 给出尽量有帮助的回答
3. 如果问题依赖最新信息，请提醒用户需要稍后重新搜索"""
    else:
        prompt = f"""请基于搜索结果回答用户问题。

用户问题：
{user_query}

搜索结果：
{search_results}

要求：
1. 回答要准确、清晰、结构化
2. 如果是技术问题，给出可执行建议
3. 引用关键信息来源 URL
4. 不要编造搜索结果中没有的信息"""

    try:
        response = get_llm().invoke([SystemMessage(content=prompt)])
        final_answer = content_to_text(response.content)
    except Exception as exc:
        final_answer = (
            "生成回答时模型调用失败。\n"
            f"错误信息：{exc}\n\n"
            f"原始问题：{user_query}\n"
            f"搜索结果摘要：{search_results[:500] if search_results else '无'}"
        )

    return {
        "final_answer": final_answer,
        "step": "completed",
        "messages": [AIMessage(content=final_answer)],
    }


def create_search_assistant():
    workflow = StateGraph(SearchState)

    workflow.add_node("understand", understand_query_node)
    workflow.add_node("search", tavily_search_node)
    workflow.add_node("answer", generate_answer_node)

    workflow.add_edge(START, "understand")
    workflow.add_edge("understand", "search")
    workflow.add_edge("search", "answer")
    workflow.add_edge("answer", END)

    return workflow.compile(checkpointer=InMemorySaver())


async def main() -> None:
    """运行智能搜索助手。"""

    configure_console_encoding()

    try:
        check_env()
    except RuntimeError as exc:
        print(f"❌ {exc}")
        return

    app = create_search_assistant()

    print("🔍 智能搜索助手启动！")
    print("我会使用 Tavily API 搜索信息，并用大模型整理答案。")
    print("输入 quit、q、退出 或 exit 结束。\n")

    session_count = 0

    while True:
        user_input = input("🤔 您想了解什么: ").strip()

        if user_input.lower() in {"quit", "q", "退出", "exit"}:
            print("感谢使用，再见！")
            break
        if not user_input:
            continue

        session_count += 1
        config = {
            "configurable": {
                "thread_id": f"search-session-{session_count}",
            },
        }
        initial_state: SearchState = {
            "messages": [HumanMessage(content=user_input)],
            "user_query": user_input,
            "step": "start",
        }

        try:
            print("\n" + "=" * 60)
            async for output in app.astream(initial_state, config=config):
                for node_name, node_output in output.items():
                    messages = node_output.get("messages") or []
                    latest_message = messages[-1] if messages else None
                    if not isinstance(latest_message, AIMessage):
                        continue

                    content = content_to_text(latest_message.content)
                    if node_name == "understand":
                        print(f"🧠 理解阶段: {content}")
                    elif node_name == "search":
                        print(f"🔍 搜索阶段: {content}")
                    elif node_name == "answer":
                        print(f"\n💡 最终回答:\n{content}")

            print("\n" + "=" * 60 + "\n")
        except Exception as exc:
            print(f"❌ 工作流运行失败：{exc}")
            print("请重新输入您的问题。\n")


if __name__ == "__main__":
    asyncio.run(main())
