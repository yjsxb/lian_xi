import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import chat
from app.api.v1 import oss
from app.common.logger import setup_logging

# 初始化日志配置
setup_logging()
# FastAPI = 后端收发的管道，前端扔什么过来它都能接住，你把数据处理完扔给它，它自动打包发给前端。
# Web 应用 = 用浏览器就能用的软件，软件本身在远程服务器上跑，你的浏览器只是个遥控器。
# 这行代码是创建一个 FastAPI 应用对象，title、description、version 是给自动生成的 API 文档看的，
# 相当于给这个 Web 应用起名字、写简介、标版本号。后续所有路由、中间件都挂在这个 app 上
app = FastAPI(
    title="Personal Chief API", ## 应用名字
    description="私厨", ## 简单描述
    version="0.1.0" # 版本号
)

# 1. 配置跨域资源共享 (CORS)
# 插件开发中，由于请求来自浏览器扩展环境，必须正确配置 CORS
# 你的插件在：chrome-extension://abc123
# 你的服务器在：http://127.0.0.1:8001

# 这是两个不同的"域"（地址不一样）
# 浏览器有个安全规则：不同域之间发请求，默认禁止。

# 你的插件 ──发请求──> 你的服务器
#          ✅ 服务器响应里加了"允许跨域"的头信息
#          ✅ 浏览器看到这个头，放行！
# Cross-Origin Resource Sharing（跨域资源共享）
app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"],  # 生产环境建议指定插件的 ID 或具体域名     # 谁都可以来请求
    allow_credentials=True, # 允许携带身份信息(cookie/token）
    allow_methods=["*"],  # 允许所有请求方式（GET、POST...）GET、POST、PUT、DELETE
    allow_headers=["*"],  # 允许所有请求头,"请求里带什么参数都行"
)
# 挂载 = 把路由装到 app 上，让它生效。就是 include_router
# 路由 = 网址和函数的对应关系。
# 在浏览器里访问不同网址，服务器要执行不同的代码：
# 2.挂载路由
# prefix 给所有路径加个前缀，统一变成 /api/v1/xxx
# tags=["对话"]	在 API 文档里归到"对话"这个分组
# 原本路径是 /chat,但你在 main.py 里写了 prefix="/api/v1"，实际路径变成：POST /api/v1/chat
app.include_router(chat.router, prefix="/api/v1", tags=["对话"])
app.include_router(oss.router, prefix="/api/v1", tags=["申请上传签名url"])

# 把前端写好的网页文件放在 static 文件夹里，这段代码让访问你服务器的人能直接看到页面。
# html=True 让访问根路径时自动返回 index.html。

# 3.挂载前端资源
# 把前端打包好的网页文件（HTML、JS、CSS）挂到服务器上，让别人访问你的网址时能看到页面。
# 找到 static 文件夹.static_dir = 你项目里 app/static/ 这个文件夹的完整路径。
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    # "有人访问网站根路径 / 的时候，去 static 文件夹里找对应的文件给他。"
    # StaticFiles(directory=static_dir)	把 static 文件夹变成静态文件服务
    # html=True	如果只写文件夹路径（比如 /），自动找 index.html 返回
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

# 前端 fallback 路由 - 只处理非 API 请求
# 这是一个"兜底"路由，处理所有前面没匹配到的请求，保证用户刷新页面时不会出现 404。
#  不管用户访问什么路径（只要不是 API），都返回 index.html，让前端 JS 去处理。
# @app.get	处理 GET 请求
# /{path:path}	匹配任意路径，比如 /recipe/42、/login、/abc/def
# include_in_schema=False	不在 API 文档里显示这个路由（它不是接口，是兜底的）
@app.get("/{path:path}", include_in_schema=False)
async def serve_frontend(path: str):
    # 排除 API 路径
    # 如果有人访问 /api/xxxxx（不存在的老 API），直接返回 404 JSON，不要返回 index.html。因为 API 请求要的是数据，不是网页。
    if path.startswith("api/"):
        from fastapi.responses import JSONResponse
        return JSONResponse({"error": "Not Found"}, status_code=404)
    # 如果请求的是静态文件，直接返回
#     如果访问 /logo.png，而 static/ 里真有 logo.png，直接返回这个文件。
    # 先看看是不是真有这个文件，有就给，不浪费。
    file_path = os.path.join(static_dir, path)
    if os.path.isfile(file_path):
        return FileResponse(file_path)
    # 前面都没匹配到，就返回 index.html。
    # 否则返回 index.html（SPA fallback）
#     用户访问 /recipe/42：
    # text`
    # 服务器没有 recipe/42 这个文件
    #   ↓
    # 返回 index.html
    #   ↓
    # 浏览器加载 index.html
    #   ↓
    # 里面的 JS 代码执行，看到路径是 /recipe/42
    #   ↓
    # JS 渲染出菜谱`详情页
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    # 如果连 index.html 都不存在（极端情况），返回一个问候 JSON，表示服务还活着。
    return {"message": "你的独家私厨上线了~", "status": "ok"}
# 用户访问 /recipe/42
#         │
#         ▼
#    是 api/ 开头？ ──是──> 返回 404
#         │否
#         ▼
#    有对应文件？ ──是──> 返回文件
#         │否
#         ▼
#    index.html 存在？ ──是──> 返回 index.html（前端JS接管）
#         │否
#         ▼
#    返回问候 JSON
# 这个路由是 SPA 的"保底机制"。不管用户访问什么路径，只要不是 API、不是实际文件，都返回 index.html，让前端 JS 去处理页面路由，保证刷新页面不会 404。

# 启动服务器的开关。你运行 python -m app.main，这段代码就执行，把服务器跑起来。

# uvicorn 是一个能跑 FastAPI 的服务器程序。
if __name__ == "__main__":
    import uvicorn
    # 启动命令：python -m app.main
#     参数	含义	你的配置
    # "app.main:app"	模块路径:变量名	app/main.py 文件里的 app 变量
    # host	监听的 IP 地址	127.0.0.1 只能本机访问
    # port	端口号	8001
    # reload	代码改了自动重启	True 开发时很方便
#     为什么用 uvicorn 而不是直接跑？
# FastAPI 本身只是个框架，不负责接收网络请求。uvicorn 才是真正监听端口、收发 HTTP 请求的程序，FastAPI 负责处理请求内容。
    # uvicorn.run() 启动一个服务器，监听 127.0.0.1:8001，把你写的 app 挂上去，reload=True 让你改代码时自动重启。
    uvicorn.run("app.main:app", host="127.0.0.1", port=8001, reload=True)
