import os
import asyncio
from dotenv import load_dotenv
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tavily import TavilyClient
from langchain_openai import ChatOpenAI
from langchain_community.chat_models.minimax import MiniMaxChat
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage


load_dotenv()

class SearchState(TypedDict):
    messages: Annotated[list[dict], add_messages]
    user_query: str      # 经LLM理解后的用户需求总结
    search_query: str    # 经过LLM优化用于Tavity API的搜索查询
    search_results: str  # Tavity API返回的搜索结果
    final_answer: str    # LLM基于搜索结果生成的最终回答
    step: str            # 当前步骤，可能的值包括：理解用户需求、优化搜索查询、执行搜索、生成回答等


# 初始化模型
llm = MiniMaxChat(
    model=os.getenv("MINIMAX_MODEL_ID", "MiniMax-M2.7"),
    api_key=os.getenv("MINIMAX_API_KEY"),
    temperature=0.7,
)

# 初始化Tavily客户端
tavily_client = TavilyClient(
    api_key=os.getenv("TAVILY_API_KEY"),
)

def understand_query_node(state: SearchState) -> SearchState:
    """
    理解用户查询节点
    :param state: 当前搜索状态
    :return: 更新后的搜索状态
    """
    # 获取消息列表
    messages = state.get("messages", [])
    if not messages:
        return {
            "user_query": "",
            "search_query": "",
            "step": "completed",
            "message": [AIMessage(content="抱歉，没有收到您的消息。")]
        }

    # 获取最后一条消息内容
    last_message = messages[-1]
    # 处理 dict 或消息对象
    user_message = last_message.content if hasattr(last_message, 'content') else last_message.get('content', '')

    if not user_message:
        return {
            "user_query": "",
            "search_query": "",
            "step": "completed",
            "message": [AIMessage(content="抱歉，没有收到有效的消息内容。")]
        }

    understand_propmt = f"""分析用户的查询: "{user_message}"
    请完成两个任务：
    1. 简洁总结用户想要了解什么
    2. 生成最适合搜索引擎的关键词（中英文均可，要准确）

    格式：
    理解：[用户需求总结]
    搜索词：[最佳搜索关键词]
"""

    response = llm.invoke([SystemMessage(content=understand_propmt)])
    response_text = response.content

    # 解析LLM的输出，提取搜索关键词
    search_query = user_message  # 默认使用用户原始查询作为搜索词
    if "搜索词：" in response_text:
        search_query = response_text.split("搜索词：")[1].strip()  # 提取搜索词

    return {
        "user_query": user_message,
        "search_query": search_query,
        "step": "understood",
        "message": [AIMessage(content=f"我将为您搜索: {search_query}")]
    }


def tavity_search_node(state: SearchState) -> SearchState:
    """
    执行Tavity搜索节点
    :param state: 当前搜索状态
    :return: 更新后的搜索状态
    """
    search_query = state["search_query"]

    try:
        print(f"🔍 正在使用Tavily搜索: {search_query}")
        response = tavily_client.search(
            query=search_query, 
            search_depth="basic",
            max_results=5,
            include_answers=True,
            include_raw_content=True
        )

        # 处理搜索结果
        search_results = ""

        if response.get("answer"):
            search_results += f"📌 Tavity Answer:\n{response['answer']}\n\n"

        # 添加具体的搜索结果
        if response.get("results"):
            search_results += "🔎 Tavity Search Results:\n"
            for idx, result in enumerate(response["results"], 1):
                title = result.get("title", "无标题")
                url = result.get("url", "无链接")
                content = result.get("content", "无内容")
                snippet = result.get("snippet", "无摘要")
                search_results += f"{idx}. {title}\n{content}\n   URL: {url}\n   摘要: {snippet}\n\n"
        
        if not search_results:
            search_results = "没有找到相关信息。"
        
        return {
            "search_results": search_results,
            "step": "searched",
            "message": [AIMessage(content=f"我找到了以下信息: {search_results}")]
        }

    except Exception as e:
        print(f"❌ Tavity搜索出错: {e}")
        search_results = "抱歉，搜索过程中出现了问题。"

        return {
            "search_results": search_results,
            "step": "searche_failed",
            "message": [AIMessage(content=search_results)]
        }


def generate_answer_node(state: SearchState) -> SearchState:
    """
    基于搜索结果生成最终回答节点
    :param state: 当前搜索状态
    :return: 更新后的搜索状态
    """

    if state["step"] == "searche_failed":
        # 搜索失败则基于现有知识回答
        fallback_prompt = f"""根据我现有的知识和理解，回答用户的查询: "{state['user_query']}"
        请提供一个简洁、准确的回答，直接回应用户的需求。
        如果无法回答，请诚实地说你无法获取相关信息。
"""
        response = llm.invoke([SystemMessage(content=fallback_prompt)])
        final_answer = response.content
        return {
            "final_answer": final_answer,
            "step": "completed",
            "message": [AIMessage(content=final_answer)]
        }

    user_query = state["user_query"]
    search_results = state["search_results"]

    answer_prompt = f"""根据以下搜索结果，回答用户的查询: "{user_query}"
    
    搜索结果:
    {search_results}

    请提供一个简洁、准确的回答，直接回应用户的需求。
    要求：
    1. 综合搜索结果，提供准确、有用的回答
    2. 如果是技术问题，提供具体的解决方案或代码
    3. 引用重要信息的来源
    4. 回答要结构清晰、易于理解
    5. 如果搜索结果不够完善，提出解决建议
"""

    response = llm.invoke([SystemMessage(content=answer_prompt)])
    final_answer = response.content

    return {
        "final_answer": final_answer,
        "step": "completed",
        "message": [AIMessage(content=final_answer)]
    }


def create_search_graph():
    workflow = StateGraph(SearchState)

    # 添加三个节点
    workflow.add_node("understand", understand_query_node)
    workflow.add_node("search", tavity_search_node)
    workflow.add_node("answer", generate_answer_node)

    # 设置线性流程
    workflow.add_edge(START, "understand")
    workflow.add_edge("understand", "search")
    workflow.add_edge("search", "answer")
    workflow.add_edge("answer", END)

    # 编译图
    memory = InMemorySaver()
    app = workflow.compile(checkpointer=memory)
    return app


async def main():
    """主函数：运行智能搜索助手"""

    # 检查API
    if not os.getenv("LLM_API_KEY") or not os.getenv("TAVILY_API_KEY"):
        print("请确保在.env文件中正确设置了LLM_API_KEY和TAVILY_API_KEY")
        return

    print("=" * 60)
    print("🔍 智能搜索助手 (输入 exit 退出)")
    print("=" * 60)
    print()

    # 创建搜索图
    app = create_search_graph()

    session_count = 0

    while True:
        # 获取用户输入
        user_input = input("\n👤 你: ").strip()

        if not user_input:
            continue

        # 检查退出命令
        if user_input.lower() in ["exit", "quit", "q", "退出"]:
            print("\n👋 再见！感谢使用智能搜索助手。")
            break

        session_count += 1

        config = {"configurable": {"thread_id": f"search_session_{session_count}"}}

        init_state = {
            "messages": [HumanMessage(content=user_input)],
            "user_query": "",
            "search_query": "",
            "search_results": "",
            "final_answer": "",
            "step": "start"
        }

        try:
            print(f"🔄 正在处理你的查询...")

            async for output in app.astream(init_state, config):
                for node_name, node_output in output.items():
                    if "message" in node_output and node_output["message"]:
                        latest_message = node_output["message"][-1]
                        if isinstance(latest_message, AIMessage):
                            if node_name == "understand":
                                print(f"🧠 理解用户查询...{latest_message.content}")
                            elif node_name == "search":
                                print(f"🔍 执行搜索...{latest_message.content}")
                            elif node_name == "answer":
                                print(f"🤖 生成回答...{latest_message.content}")
            print()
        except KeyboardInterrupt:
            print("\n\n👋 再见！感谢使用智能搜索助手。")
            break
        except Exception as e:
            print(f"\n❌ 发生错误: {e}")
            print("请重试或输入 exit 退出。")


if __name__ == "__main__":
    asyncio.run(main())
