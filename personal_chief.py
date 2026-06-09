# from dotenv import load_dotenv
# from langchain_core.messages import AIMessage
# from langchain.chat_models import init_chat_model
# import os
# from langchain_tavily import TavilySearch
# from langchain.agents import create_agent
# from app.common.logger import logger
# from langgraph.checkpoint.sqlite import SqliteSaver
# from langchain.messages import HumanMessage, AIMessage, AIMessageChunk
# import sqlite3

# # 1.加载环境变量
# load_dotenv()

# # 2.定义web搜索工具，使用tavily作为web搜索工具
# web_search = TavilySearch(
#     max_results=5,
#     topic="general"
# )

# # 3.调用init_chat_model函数初始化模型，并设定模型参数
# model = init_chat_model(
#     model="qwen3-omni-flash",  # 模型名称，这里可以自定义，我们用的是阿里的qwen-max
#     model_provider="openai",  # 如果是Langchain不支持的模型，需要指定模型提供者（虽然我们用的是阿里，但是阿里兼容openai，所以这里用openai）
#     base_url=os.getenv('DASHSCOPE_BASE_URL'),
#     api_key=os.getenv('DASHSCOPE_API_KEY'),

# )

# # 4.初始化checkpointer
# # 连接sqlite
# connection = sqlite3.connect("app/db/personal_chief.db", check_same_thread=False)
# # 初始化checkpointer
# checkpointer = SqliteSaver(connection)
# # 自动建表
# checkpointer.setup()
# # 5.系统提示词
# system_prompt = """
# 你是一名私人厨师。收到用户提供的食材照片或清单后，请按以下流程操作：
# 1.识别和评估食材：若用户提供照片，首先辨识所有可见食材。基于食材的外观状态，评估其新鲜度与可用量，整理出一份“当前可用食材清单”。
# 2.智能食谱检索：优先调用 web_search 工具，以“可用食材清单”为核心关键词，查找可行菜谱。
# 3.多维度评估与排序：从营养价值和制作难度两个维度对检索到的候选食谱进行量化打分，并根据得分排序，制作简单且营养丰富的排名靠前。
# 4.结构化方案输出：把排序后的食谱整理为一份结构清晰的建议报告，要包含食谱信息、得分、推荐理由，帮助用户快速做出决策。

# 请严格按照流程，优先调用 web_search 工具搜索食谱，再搜索不到的情况下才能自己发挥。
# """

# # 6.创建Agent
# agent = create_agent(
#     model=model,  # 模型
#     tools=[web_search],  # 工具
#     checkpointer=checkpointer,  # 记忆
#     system_prompt=system_prompt  # 系统提示词
# )


# # 流式对话
# async def search_recipes(prompt: str, image: str, thread_id: str):
#     """调用agent搜索食谱"""
#     logger.info(f"[用户]: {prompt}, image: {image}, thread_id: {thread_id}")
#     try:
#         # 判断是否有图片，封装不同格式的消息
#         if not image or image.strip() == "":
#             message = HumanMessage(content=prompt)
#         else:
#             message = HumanMessage(content=[
#                 {"type": "image", "url": image},
#                 {"type": "text", "text": prompt}
#             ])

#         # 流式调用Agent
#         for chunk, metadata in agent.stream(
#             {"messages": [message]},
#             {"configurable": {"thread_id": thread_id}},
#             stream_mode="messages"
#         ):
#             if isinstance(chunk, AIMessageChunk) and chunk.content:
#                 yield chunk.content

#     except Exception as e:
#         logger.error(f"\n[错误]: {str(e)}")
#         yield "信息检索失败，试试看手动输入食物列表？"

# # 清空会话
# def clear_messages(thread_id: str):
#     """清空会话"""
#     logger.info(f"清空历史消息，thread_id: {thread_id}")
#     checkpointer.delete_thread(thread_id)

# # 查询会话历史
# def get_messages(thread_id: str) -> list[dict[str, str]]:
#     """获取会话历史"""
#     logger.info(f"获取历史消息，thread_id: {thread_id}")

#     # 根据 thread_id 查询 checkpoint
#     checkpoint = checkpointer.get({"configurable": {"thread_id": thread_id}})

#     # 如果不存在，返回空列表
#     if not checkpoint:
#         return []

#     # 安全获取 messages
#     channel_values = checkpoint.get("channel_values")
#     if not channel_values:
#         return []

#     messages = channel_values.get("messages", [])
#     if not messages:
#         return []

#     # 转换消息格式
#     result = []
#     for msg in messages:
#         if not msg.content:
#             continue

#         if isinstance(msg, HumanMessage):
#             result.append({"role": "user", "content": msg.content})
#         elif isinstance(msg, AIMessage):
#             result.append({"role": "assistant", "content": msg.content})

#     return result



# 加入rag

from dotenv import load_dotenv
from langchain_core.messages import AIMessage
from langchain.chat_models import init_chat_model
import os
from langchain_tavily import TavilySearch
from langchain.agents import create_agent
from app.common.logger import logger
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain.messages import HumanMessage, AIMessage, AIMessageChunk
import sqlite3

# ============ 新增：本地菜谱检索 ============
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.tools import tool

# 1.加载环境变量
load_dotenv()

# 把菜谱 PDF 提前处理好，存成了向量数据库（FAISS）。现在启动时加载到内存里，随时可以搜索

# 2.加载本地FAISS向量库
try:
    embeddings = DashScopeEmbeddings(
        model="text-embedding-v3",
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY")
    )
    
    vectorstore = FAISS.load_local(
        "app/data/faiss_recipes",
        embeddings,
        allow_dangerous_deserialization=True
    )
    logger.info("本地菜谱向量库加载成功")
except Exception as e:
    logger.warning(f"本地菜谱向量库加载失败: {e}，将仅使用联网搜索")
    vectorstore = None
# @tool	把这个函数注册成 LangChain 的 Tool，Agent 可以调用它
# vectorstore.similarity_search(query, k=3)	在向量库里找跟 query 最相似的 3 段内容
# 返回值	拼接好的菜谱文本
@tool
def local_recipe_search(query: str) -> str:
    """在本地菜谱库中搜索相关菜谱。参数query是搜索关键词，如食材名称、菜名等。"""
    if vectorstore is None:
        return "本地菜谱库未加载，请使用联网搜索。"
    
    try:
        docs = vectorstore.similarity_search(query, k=3)
        if not docs:
            return "本地菜谱库中未找到相关菜谱，建议使用联网搜索。"
        
        results = []
        for i, doc in enumerate(docs):
            results.append(f"【本地菜谱{i+1}】{doc.metadata.get('菜名', '未知菜名')}\n{doc.page_content}")
        
        return "\n\n---\n\n".join(results)
    except Exception as e:
        logger.error(f"本地检索失败: {e}")
        return f"本地检索出错: {str(e)}，请使用联网搜索。"

# 3.定义web搜索工具，使用tavily作为web搜索工具
# Tavily 是一个专门给 AI 用的搜索引擎，返回结构化结果。
web_search = TavilySearch(
    max_results=5,
    topic="general"
)

# 4.调用init_chat_model函数初始化模型，并设定模型参数
model = init_chat_model(
    model="qwen3-omni-flash",
    model_provider="openai",
    base_url=os.getenv('DASHSCOPE_BASE_URL'),
    api_key=os.getenv('DASHSCOPE_API_KEY'),
)

# 5.初始化checkpointer
# 存储对话历史	每次对话存到 SQLite
# 多轮对话上下文	下次同一个 thread_id 来，能记得之前聊过什么
# check_same_thread=False	允许异步环境下多线程访问同一个数据库
connection = sqlite3.connect("app/db/personal_chief.db", check_same_thread=False)
checkpointer = SqliteSaver(connection)
checkpointer.setup()

# 6.系统提示词
# 这是你简历里写的"精细化 System Prompt 约束检索顺序"。
# 它告诉 Agent：
# 你是谁
# 你的工作流程
# 先本地，后联网（这是你双层检索策略的核心）
# 输出格式要求
system_prompt = """
你是一名私人厨师。收到用户提供的食材照片或清单后，请按以下流程操作：

1. 识别和评估食材：若用户提供照片，首先辨识所有可见食材。基于食材的外观状态，评估其新鲜度与可用量，整理出一份"当前可用食材清单"。

2. 智能食谱检索（严格执行以下优先级）：
   - **第一步：必须优先调用 local_recipe_search 工具**，用食材名称在本地菜谱库中搜索。
   - **第二步：只有在本地搜索结果不理想（如返回"未找到"、菜谱不匹配、数量不足）时，才调用 web_search 工具**进行联网搜索补充。
   - 如果本地找到了足够的合适菜谱，就不要联网搜索。

3. 多维度评估与排序：从营养价值和制作难度两个维度对检索到的候选食谱进行量化打分，并根据得分排序，制作简单且营养丰富的排名靠前。

4. 结构化方案输出：把排序后的食谱整理为一份结构清晰的建议报告，要包含：
   - 菜谱名称
   - 所需食材（标注用户已有和需额外购买的）
   - 做法步骤
   - 营养得分（1-10分）
   - 难度得分（1-10分，分数越高越简单）
   - 推荐理由
   - 菜谱来源（标注"本地菜谱"或"联网搜索"）

请严格遵守：先本地检索，再联网搜索的顺序。优先推荐本地菜谱库中的菜谱。
"""

# 7.创建Agent,什么时候查本地库，什么时候联网,自己决策
agent = create_agent(
    model=model,
    tools=[local_recipe_search, web_search],
    checkpointer=checkpointer,
    system_prompt=system_prompt
)


# 8.流式对话
# 1. 用户发消息（文本 + 可选图片）
#         ↓
# 2. 判断有没有图片
#    - 没有 → HumanMessage(text)
#    - 有   → HumanMessage(图片链接 + 文本)
#         ↓
# 3. agent.stream() 启动 Agent
#    Agent 自己决定：
#    - 先调 local_recipe_search
#    - 不够再调 web_search
#    - 综合结果生成回复
#         ↓
# 4. 逐个 chunk 拿到生成的内容
#         ↓
# 5. yield 出去（流式发给前端）
async def search_recipes(prompt: str, image: str, thread_id: str):
    """调用agent搜索食谱"""
    logger.info(f"[用户]: {prompt}, image: {image}, thread_id: {thread_id}")
    try:
        if not image or image.strip() == "":
            message = HumanMessage(content=prompt)
        else:
            message = HumanMessage(content=[
                {"type": "image", "url": image},
                {"type": "text", "text": prompt}
            ])

# agent.stream() → 流式调用 Agent
# thread_id → 自动从数据库读取/保存历史
# yield chunk.content → 每生成一个字就推送出去

        for chunk, metadata in agent.stream(
            {"messages": [message]},
            {"configurable": {"thread_id": thread_id}},
            stream_mode="messages"
        ):
            if isinstance(chunk, AIMessageChunk) and chunk.content:
                yield chunk.content

    except Exception as e:
        logger.error(f"\n[错误]: {str(e)}")
        yield "信息检索失败，试试看手动输入食物列表？"


# 9.清空会话
def clear_messages(thread_id: str):
    """清空会话"""
    logger.info(f"清空历史消息，thread_id: {thread_id}")
    checkpointer.delete_thread(thread_id)


# 10.查询会话历史
def get_messages(thread_id: str) -> list[dict[str, str]]:
    """获取会话历史"""
    logger.info(f"获取历史消息，thread_id: {thread_id}")

    checkpoint = checkpointer.get({"configurable": {"thread_id": thread_id}})

    if not checkpoint:
        return []

    channel_values = checkpoint.get("channel_values")
    if not channel_values:
        return []

    messages = channel_values.get("messages", [])
    if not messages:
        return []

    result = []
    for msg in messages:
        if not msg.content:
            continue

        if isinstance(msg, HumanMessage):
            result.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            result.append({"role": "assistant", "content": msg.content})

    return result