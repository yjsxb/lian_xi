# 前端（浏览器插件）
#     │
#     ├─ POST /api/v1/chat/stream ────> 流式对话（打字机效果）
#     │   带 {message, image_url, thread_id}
#     │
#     ├─ GET /api/v1/chat/messages?thread_id=xxx ──> 查历史消息
#     │   返回 {messages: [...]}
#     │
#     └─ DELETE /api/v1/chat/messages?thread_id=xxx ──> 清空消息
#         返回 {success: true}


# 聊天模块我定义了三个 RESTful 接口：
# POST 流式对话，用 StreamingResponse 实现打字机效果，支持文本和图片两种输入
# GET 查历史消息，根据 thread_id 从 SQLite 拿数据
# DELETE 清空消息，删除指定会话的所有记录
# 核心业务逻辑封装在 search_recipes 函数里，这个函数是个生成器，调用 Agent 并逐个 yield token，保证前端能实时显示。



# RESTful 就是一种约定俗成的 API 设计风格：用 URL 定位资源，用 HTTP 方法表示动作。
# 好处是看接口路径就知道在操作什么、做什么操作，不需要看文档也能猜出来。
# 一种设计 API 的风格规范，用 URL 表示"操作什么资源"，用 HTTP 方法表示"做什么操作"。
# REST 全称是 Representational State Transfer，直译："表现层状态转移"
# 意思是通过 HTTP 在客户端和服务器之间传输资源的状态。实际开发中就是按 GET/POST/PUT/DELETE 语义设计接口。


# APIRouter	创建路由对象，用来定义一组接口
# ChatRequest	定义请求体格式的 Pydantic 模型
# StreamingResponse	流式返回，一个字一个字推给前端
# search_recipes	核心业务函数，查菜谱 + AI 回复
# get_messages	从数据库拿历史消息
# clear_messages	清空数据库里的历史消息
from fastapi import APIRouter
from app.models.schemas import ChatRequest
from fastapi.responses import StreamingResponse
from app.personal_chief import search_recipes, get_messages, clear_messages

# 这相当于一个"分路由器"，专门管聊天相关的接口。后面 main.py 里把它挂载到主应用上：
router = APIRouter()

# 前端发 POST 请求到 /api/v1/chat/stream
# 请求体：{
#     "message": "推荐川菜",
#     "image_url": null,
#     "thread_id": "abc123"
# }
#         ↓
# FastAPI 自动把 JSON 转成 ChatRequest 对象
#         ↓
# 调用 search_recipes(消息, 图片, 会话ID)
#         ↓
# search_recipes 是一个生成器，逐个 yield token
#         ↓
# StreamingResponse 把每个 token 实时推给前端
#         ↓
# 前端显示打字机效果："鱼→香→肉→丝→做→法..."
@router.post("/chat/stream")
async def chat_endpoint(request: ChatRequest):
    """流式对话"""
    return StreamingResponse(
        search_recipes(request.message, request.image_url, request.thread_id),
        media_type="text/event-stream"
    )

# 前端发 GET 请求：/api/v1/chat/messages?thread_id=abc123
#         ↓
# FastAPI 自动把 ?thread_id=abc123 转成函数参数 thread_id="abc123"
#         ↓
# 调用 get_messages("abc123")，从 SQLite 查出历史记录
#         ↓
# 返回 JSON：{"messages": [{"role": "user", "content": "你好"}, ...]}

# GET 方法：查询用 GET，浏览器地址栏可以直接访问
# 查询参数：thread_id 从 URL 的问号后面自动提取
# 返回 JSON：前端拿到后渲染出聊天记录列表
@router.get("/chat/messages")
async def get_chat_messages(thread_id: str):
    """获取历史消息"""
    messages = get_messages(thread_id)
    return {"messages": messages}

# 前端发 DELETE 请求：/api/v1/chat/messages?thread_id=abc123
#         ↓
# 调用 clear_messages("abc123")，从 SQLite 删除该会话的所有消息
#         ↓
# 返回 JSON：{"success": true}

# DELETE 方法：符合 RESTful 规范，删除操作用 DELETE
# 请求参数在 URL 里：?thread_id=abc123
# 返回确认：{"success": true} 告诉前端操作成功
@router.delete("/chat/messages")
async def clear_chat_messages(thread_id: str):
    """清空历史消息"""
    clear_messages(thread_id)
    return {"success": True}