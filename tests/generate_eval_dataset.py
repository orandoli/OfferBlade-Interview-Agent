import os
import sys
import json
import time
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

def configure_console_output():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

configure_console_output()

# 加载 .env
load_dotenv(override=True)
llm_key = os.getenv("LLM_API_KEY")
llm_base = os.getenv("LLM_BASE_URL")
llm_model = os.getenv("LLM_MODEL")

if not llm_key:
    print("❌ 未找到 LLM_API_KEY，请在 .env 中进行配置")
    sys.exit(1)

llm = ChatOpenAI(
    base_url=llm_base,
    api_key=llm_key,
    model=llm_model,
    temperature=0.3,
    max_tokens=2048,
    model_kwargs={"response_format": {"type": "json_object"}},
    streaming=False,
)

# 经典大厂技术面试题生成提示词
GENERATION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位极其严谨的互联网大厂高级技术面试官。请根据提供的技术文档片段，生成一道**经典的、常考的开发面试题**。
    
请严格按照以下 JSON 格式返回，不要包含 markdown 标记或任何额外的解释，确保它能被 json.loads 直接解析：
{{
  "question": "经典的面试问题，针对性强，符合大厂面试风格，不用包含选项，必须是问答题",
  "expected_category": "{category}",
  "ground_truth_keywords": ["核心技术词1", "核心技术词2", "核心技术词3", "核心技术词4", "核心技术词5"],
  "ground_truth_answer": "极其准确、全面的标准满分回答（200-300字左右），回答要结构清晰，逻辑严密"
}}"""),
    ("human", "【分类名称】: {category}\n【参考文档】:\n{content}")
])

chain = GENERATION_PROMPT | llm | StrOutputParser()

RAW_DATA_DIR = "data/raw"
EVAL_DATASET_PATH = "tests/eval_dataset.json"

CATEGORIES = [
    "1. 计算机基础",
    "2. 编程语言",
    "3. 数据存储",
    "4. 架构与项目"
]

def load_existing_dataset() -> list:
    if os.path.exists(EVAL_DATASET_PATH):
        try:
            with open(EVAL_DATASET_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_dataset(data: list):
    with open(EVAL_DATASET_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def run_generator():
    existing_data = load_existing_dataset()
    existing_questions = {item["question"] for item in existing_data}
    print(f"📋 当前评估集已有 {len(existing_data)} 个问题。")
    
    new_items = []
    
    for category in CATEGORIES:
        cat_dir = os.path.join(RAW_DATA_DIR, category)
        if not os.path.exists(cat_dir):
            print(f"⚠️ 目录不存在: {cat_dir}")
            continue
            
        md_files = [f for f in os.listdir(cat_dir) if f.endswith(".md") and f.lower() != "readme.md"]
        if not md_files:
            continue
            
        md_files.sort()
        # 选取 3 个文件（首、中、尾）进行题库提取，保证考点覆盖面
        selected_files = []
        if len(md_files) <= 3:
            selected_files = md_files
        else:
            step = len(md_files) // 3
            selected_files = [md_files[0], md_files[step], md_files[step * 2]]
            
        print(f"\n📂 分类 [{category}]，选取文件进行生成: {selected_files}")
        
        for fname in selected_files:
            fpath = os.path.join(cat_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # 截取前 2500 字符，以防内容超出上下文或耗费过多 Token
                sample_content = content[:2500]
                
                print(f"  📝 正在根据 [{fname}] 生成面试题...")
                raw_resp = chain.invoke({
                    "category": category,
                    "content": sample_content
                }).strip()
                
                # 寻找并清洗 JSON 内容，确保只解析 { ... } 之间的对象
                start_idx = raw_resp.find("{")
                end_idx = raw_resp.rfind("}")
                if start_idx != -1 and end_idx != -1:
                    raw_resp = raw_resp[start_idx : end_idx + 1]
                else:
                    if "```json" in raw_resp:
                        raw_resp = raw_resp.split("```json")[1].split("```")[0].strip()
                    elif "```" in raw_resp:
                        raw_resp = raw_resp.split("```")[1].split("```")[0].strip()
                    
                item = json.loads(raw_resp)
                
                # 排重并保存
                if item.get("question") and item["question"] not in existing_questions:
                    new_items.append(item)
                    existing_questions.add(item["question"])
                    print(f"    ✅ 生成成功: {item['question']}")
                else:
                    print(f"    ⏭️  问题重复或无效，跳过")
                    
                time.sleep(0.5)
                
            except Exception as e:
                print(f"  ❌ 从 [{fname}] 生成失败: {e}")
                
    if new_items:
        all_data = existing_data + new_items
        save_dataset(all_data)
        print(f"\n🎉 评估集扩充完成！成功生成 {len(new_items)} 道新题目。")
        print(f"📊 当前评估集包含总数: {len(all_data)} 道面试题。")
    else:
        print("\n🟡 本次生成未产生任何新题目。")

if __name__ == "__main__":
    run_generator()
