# import pdfplumber
# import json
# import re
# import os

# def parse_recipe_pdf(pdf_path):
#     """解析菜谱PDF，返回结构化数据"""
#     recipes = []
    
#     with pdfplumber.open(pdf_path) as pdf:
#         for page_num, page in enumerate(pdf.pages):
#             # 提取页面文本
#             text = page.extract_text()
#             if not text:
#                 continue
            
#             # 分行处理
#             lines = text.split('\n')
            
#             # 初始化当前菜谱
#             recipe = {
#                 "菜名": "",
#                 "主料": [],
#                 "配料": [],
#                 "调料": [],
#                 "碗汁": [],
#                 "做法": ""
#             }
            
#             current_section = None
#             recipe_name = ""
            
#             for i, line in enumerate(lines):
#                 line = line.strip()
#                 if not line:
#                     continue
                
#                 # 判断是否是菜名（第一行通常是菜名）
#                 if i == 0:
#                     recipe_name = line
#                     recipe["菜名"] = recipe_name
#                     continue
                
#                 # 判断章节标题
#                 if "主料" in line:
#                     current_section = "主料"
#                     continue
#                 elif "配料" in line:
#                     current_section = "配料"
#                     continue
#                 elif "调料" in line and "碗汁" not in line:
#                     current_section = "调料"
#                     continue
#                 elif "碗汁" in line:
#                     current_section = "碗汁"
#                     continue
#                 elif "做法" in line:
#                     current_section = "做法"
#                     continue
                
#                 # 根据当前章节添加内容
#                 if current_section == "主料":
#                     recipe["主料"].append(line)
#                 elif current_section == "配料":
#                     recipe["配料"].append(line)
#                 elif current_section == "调料":
#                     recipe["调料"].append(line)
#                 elif current_section == "碗汁":
#                     recipe["碗汁"].append(line)
#                 elif current_section == "做法":
#                     recipe["做法"] += line
            
#             recipes.append(recipe)
#             print(f"已解析第 {page_num + 1} 页：{recipe_name}")
    
#     return recipes

# def save_recipes(recipes, output_path):
#     """保存为JSON文件"""
#     with open(output_path, 'w', encoding='utf-8') as f:
#         json.dump(recipes, f, ensure_ascii=False, indent=2)
#     print(f"\n共解析 {len(recipes)} 个菜谱，已保存到 {output_path}")

# # 使用
# pdf_path = "/home/wjw/ZUI_HOU/app/caipin.pdf"
# output_path = "/home/wjw/ZUI_HOU/app/data/recipes.json"

# # 确保输出目录存在
# os.makedirs(os.path.dirname(output_path), exist_ok=True)

# # 解析并保存
# recipes = parse_recipe_pdf(pdf_path)
# save_recipes(recipes, output_path)

# # 打印前2个菜谱看看效果
# print("\n=== 预览前2个菜谱 ===")
# for recipe in recipes[:2]:
#     print(json.dumps(recipe, ensure_ascii=False, indent=2))
#     print("-" * 50)




import pdfplumber
import os
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from dotenv import load_dotenv

load_dotenv()

# ============ 第1步：解析PDF ============
def parse_recipe_pdf(pdf_path):
    """解析菜谱PDF，返回清洗后的Document列表"""
    documents = []
    
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            text = page.extract_text()
            if not text:
                continue
            
            lines = text.split('\n')
            
            recipe = {
                "菜名": "",
                "主料": [],
                "配料": [],
                "调料": [],
                "碗汁": [],
                "做法": ""
            }
            
            current_section = None
            recipe_name = lines[0].strip() if lines else ""
            
            # 清洗菜名：去掉"难易度"等无关词
            recipe_name = recipe_name.replace("难易度", "").strip()
            recipe["菜名"] = recipe_name
            
            for line in lines[1:]:
                line = line.strip()
                if not line:
                    continue
                
                # 跳过噪音行
                if any(skip in line for skip in ["www.dayanzai.me", "扫码", "看视频", "扫", "码", "视", "频"]):
                    continue
                
                # 判断章节
                if "主料" in line:
                    current_section = "主料"
                    continue
                elif "配料" in line:
                    current_section = "配料"
                    continue
                elif "调料" in line and "碗汁" not in line:
                    current_section = "调料"
                    continue
                elif "碗汁" in line:
                    current_section = "碗汁"
                    continue
                elif "做法" in line:
                    current_section = "做法"
                    continue
                
                # 跳过无关行
                if line in ["准备", "制 关", "作 键", "保 功", "健 效", "推荐理由", "美味 加 分"]:
                    continue
                
                # 收集内容
                if current_section == "主料":
                    recipe["主料"].append(line)
                elif current_section == "配料":
                    recipe["配料"].append(line)
                elif current_section == "调料":
                    # 过滤掉残留的噪音
                    if line not in ["扫", "码", "视", "频", "看"]:
                        recipe["调料"].append(line)
                elif current_section == "碗汁":
                    recipe["碗汁"].append(line)
                elif current_section == "做法":
                    recipe["做法"] += line
            
            # 拼接成检索用的文本
            content_parts = [f"菜名：{recipe['菜名']}"]
            
            if recipe["主料"]:
                content_parts.append(f"主料：{'、'.join(recipe['主料'])}")
            if recipe["配料"]:
                content_parts.append(f"配料：{'、'.join(recipe['配料'])}")
            if recipe["调料"]:
                content_parts.append(f"调料：{'、'.join(recipe['调料'])}")
            if recipe["碗汁"]:
                content_parts.append(f"碗汁：{'、'.join(recipe['碗汁'])}")
            if recipe["做法"]:
                # 清洗做法中的数字编号
                zuofa = recipe["做法"]
                content_parts.append(f"做法：{zuofa}")
            
            clean_text = "\n".join(content_parts)
            
            # 创建Document
            doc = Document(
                page_content=clean_text,
                metadata={
                    "菜名": recipe["菜名"],
                    "page": page_num + 1
                }
            )
            documents.append(doc)
            print(f"已解析第 {page_num + 1} 页：{recipe['菜名']}")
    
    return documents


# ============ 第2步：向量化并存入FAISS ============
def create_faiss_db(documents, save_path):
    """将文档向量化并保存到FAISS"""
    
    # 初始化阿里云Embedding
    embeddings = DashScopeEmbeddings(
        model="text-embedding-v3",
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY")
    )
    
    # 创建向量库
    vectorstore = FAISS.from_documents(documents, embeddings)
    
    # 保存
    vectorstore.save_local(save_path)
    print(f"\n向量库已保存到 {save_path}，共 {len(documents)} 个菜谱")


# ============ 第3步：测试检索 ============
def test_search(query, vectorstore_path):
    """测试检索效果"""
    embeddings = DashScopeEmbeddings(
        model="text-embedding-v3",
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY")
    )
    
    vectorstore = FAISS.load_local(
        vectorstore_path, 
        embeddings,
        allow_dangerous_deserialization=True
    )
    
    results = vectorstore.similarity_search(query, k=3)
    
    print(f"\n搜索：{query}")
    print("=" * 60)
    for i, doc in enumerate(results):
        print(f"\n结果 {i+1}：{doc.metadata['菜名']}")
        print(doc.page_content[:200])
        print("-" * 40)


# ============ 主流程 ============
if __name__ == "__main__":
    pdf_path = "/home/wjw/ZUI_HOU/app/caipin.pdf"
    faiss_path = "/home/wjw/ZUI_HOU/app/data/faiss_recipes"
    
    # 确保目录存在
    os.makedirs(os.path.dirname(faiss_path), exist_ok=True)
    
    # 步骤1：解析PDF
    print("开始解析PDF...")
    docs = parse_recipe_pdf(pdf_path)
    
    # 步骤2：向量化并保存
    print("\n开始向量化...")
    create_faiss_db(docs, faiss_path)
    
    # 步骤3：测试
    print("\n开始测试检索...")
    test_search("韭菜怎么做", faiss_path)
    test_search("凉拌菜", faiss_path)