# 文件生成一个"临时上传许可证"，前端拿着它直接把图片传到阿里云 OSS，不需要经过你的服务器。
# 前端用户选了一张图 "abc.jpg"
#         │
#         ▼
# 前端调 GET /api/v1/oss/presign?filename=abc.jpg
#         │
#         ▼
# 后端生成临时上传 URL（1小时有效）
# 返回 {uploadUrl, contentType, accessUrl}
#         │
#         ▼
# 前端拿着 uploadUrl，直接 PUT 图片到 OSS
# （不经过你的服务器！）
#         │
#         ▼
# 上传成功，前端拿到 accessUrl
#         │
#         ▼
# 前端调 /chat/stream，把 accessUrl 传给后端
#         │
#         ▼
# 后端把图片链接给通义千问多模态模型识别食材


# OSS 模块我用预签名 URL 实现文件直传。前端发文件名给我，我用阿里云 OSS SDK 生成一个有时效性的 PUT 签名 URL。
# 前端拿着这个 URL 直接把图片传到 OSS，不经过服务器，省带宽也快。上传完后拿 accessUrl 发给对话接口，
# 我再把链接给多模态模型识别食材。密钥存在环境变量里，不会暴露给前端。


# OSS = Object Storage Service（对象存储服务）
# 就是阿里云提供的网络硬盘，专门用来存文件（图片、视频、文档等）。
# 存自己服务器硬盘	图片多了塞不下，占带宽，费钱
# 存 OSS	便宜、无限扩容、不占服务器资源、访问快




# 预（Pre）	提前生成，在上传之前就准备好
# 签名（Sign）	URL 里包含加密签名，证明"服务器允许你上传"
# URL	就是一个链接地址
# 合起来：一个提前生成好的、带身份验证的临时上传链接。

# 为什么不能直接给用户一个普通链接？
# 没有签名的链接，谁都能上传，你的 OSS 会被传满垃圾文件。
# 有签名的链接：
# ✅ 只有有签名的人才能上传
# ✅ 过期就失效（你设了 1 小时）
# ✅ 只能做你允许的操作（你设的是 PUT，只能上传不能删除）



# OSS 模块 = 你项目里负责跟阿里云存储打交道的代码。
# 预签名 URL = 一个临时的、带权限的上传链接，让用户能直接把文件传到 OSS，不经过你的服务器，既快又安全。


import alibabacloud_oss_v2 as oss
from fastapi import APIRouter
from datetime import timedelta
import os
# 加载环境变量
from dotenv import load_dotenv

load_dotenv()
router = APIRouter()

# 从环境变量中加载凭证信息，用于身份验证
credentials_provider = oss.credentials.EnvironmentVariableCredentialsProvider()

# 加载SDK的默认配置，并设置凭证提供者
cfg = oss.config.load_default()
# 从环境变量拿 AccessKey，用来证明"我有权限操作 OSS"
cfg.credentials_provider = credentials_provider

# 方式一：只填写Region（推荐）
# 必须指定Region ID，SDK会根据Region自动构造HTTPS访问域名,指定 OSS 在北京的机房
cfg.region = 'cn-beijing'

# 使用配置好的信息创建OSS客户端,创建一个 OSS 客户端，后续所有操作都通过它
client = oss.Client(cfg)

# OSS 域名配置
# Bucket	OSS 上的一个存储空间	你硬盘上的一个文件夹
# Endpoint	OSS 的访问地址	文件夹所在的服务器地址
# accessUrl	上传后文件的公开访问链接	https://文件夹.地址/文件名
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-cn-beijing.aliyuncs.com")
OSS_BUCKET = os.getenv("OSS_BUCKET")


#  核心接口：生成预签名 URL
# 这个接口做的事：前端告诉我文件名，我给它一个临时上传链接。
@router.get("/oss/presign")
def chat_endpoint(filename: str):
    # 根据文件扩展名判断 Content-Type
    # 根据文件名后缀判断图片类型。
    # 这样 OSS 就知道存的是什么格式，浏览器访问时能正确显示。
    content_type_map = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "gif": "image/gif",
        "webp": "image/webp",
    }
    ext = filename.split(".")[-1].lower() if "." in filename else "jpg"
    #"photo.jpg" → image/jpeg
    # "photo.png" → image/png
    # "photo.xyz" → application/octet-stream（兜底，表示通用文件）
    content_type = content_type_map.get(ext, "application/octet-stream")

# 这个 URL 的核心特点：
# 特点	含义
# 有效期 3600 秒（1小时）	过期后 URL 失效，不能再上传
# 只能 PUT	只能用来上传，不能做其他操作
# 内置签名	URL 里包含了加密签名，OSS 验证通过才放行
# 不暴露密钥	前端不知道你的 AccessKey，只知道这个临时 URL

    pre_result = client.presign(oss.PutObjectRequest(
        bucket=OSS_BUCKET,
        key=filename,
        content_type=content_type,
    ), expires=timedelta(seconds=3600))

    # 返回上传 URL 和可访问的图片路径
#     uploadUrl	:前端拿着这个 URL，用 PUT 方法把图片文件传上去
# contentType	:上传时设置请求头，告诉 OSS 文件类型
# accessUrl	    :上传成功后，用这个链接访问/展示图片
    return {
        "uploadUrl": pre_result.url.strip('"'),
        "contentType": content_type,
        "accessUrl": f"https://{OSS_BUCKET}.{OSS_ENDPOINT}/{filename}"
    }
