import os
import sys
import json
import time
from datetime import datetime
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    EMBEDDING_PROVIDER,
    EMBEDDING_MODEL_API,
    EMBEDDING_MODEL_LOCAL,
)
from src.chain import build_chain, ask

def configure_console_output():
    """避免 Windows GBK 控制台遇到 emoji 时直接崩溃。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

# ===== 大模型裁判评分 Prompt =====
JUDGE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位极其严谨的 RAG (检索增强生成) 系统评测裁判。请根据提供的信息，客观、公正地评估系统的检索质量和生成回答质量。

请严格根据以下评分维度进行评分（分数为 0 到 100 之间的整数）：

1. context_precision (检索精确率)
- 衡量指标：检索出的【参考资料】中，真正与【问题】相关的有用信息比例。
- 评分标准：如果参考资料里全是解答该问题所需的关键线索，给 100 分；如果有部分无关信息干扰，酌情扣分；如果完全不相关，给 0 分。

2. context_recall (检索召回率)
- 衡量指标：【标准回答】中所包含的核心关键考点和信息，是否都在【参考资料】中被成功检索到了。
- 评分标准：如果标准回答中提到的所有要点，在参考资料中都能找到对应表述，给 100 分；漏掉关键点则按比例扣分。

3. faithfulness (生成忠实度)
- 衡量指标：系统生成的【AI回答】是否完全基于【参考资料】。是否存在任何大模型自己脑补、捏造的、但在参考资料里找不到支撑的事实（即幻觉）。
- 评分标准：回答中的每一个事实论述都在参考资料里有依据，给 100 分；若有一处捏造或无法根据参考资料推导的事实，扣减 20-30 分；完全瞎编给 0 分。
- 注意：如果 AI 回答里包含了参考资料没有的内容，但标注了 "**[补充知识]**"，这属于系统允许的补充行为，不应扣除忠实度分数。

4. answer_relevance (回答相关性)
- 衡量指标：【AI回答】是否切中【问题】的要害，是否直接、完整地回答了用户的问题，有没有答非所问、东拉西扯。
- 评分标准：完美对齐问题给 100 分；偏题或漏答子问题酌情扣分；完全不相关给 0 分。

请严格按照以下 JSON 格式返回，不要包含任何 markdown 标记（如 ```json）或额外的解释文字，确保能被 json.loads 直接解析：
{{
  "context_precision": 100,
  "context_recall": 100,
  "faithfulness": 100,
  "answer_relevance": 100,
  "reasoning": "具体分数的打分依据和简要评语。"
}}
"""),
    ("human", """【问题】
{question}

【标准回答】
{ground_truth_answer}

【参考资料】
{context}

【AI回答】
{generated_answer}""")
])


def init_judge_llm():
    """初始化用于打分评估的裁判大模型"""
    if not DEEPSEEK_API_KEY:
        raise ValueError("❌ 未找到 DEEPSEEK_API_KEY，无法启动评估裁判。")
    
    # 评测裁判使用 temperature=0.0，保证评分客观稳定，并预留足够空间给推理内容
    return ChatOpenAI(
        base_url=DEEPSEEK_BASE_URL,
        api_key=DEEPSEEK_API_KEY,
        model=DEEPSEEK_MODEL,
        temperature=0.0,
        max_tokens=4096,
        streaming=False,
    )


def compute_keyword_match(text: str, keywords: list[str]) -> float:
    """计算关键词在文本中的命中率（返回 0.0 - 1.0）"""
    if not keywords:
        return 1.0
    text_lower = text.lower()
    hits = sum(1 for kw in keywords if kw.lower() in text_lower)
    return hits / len(keywords)


def run_evaluation():
    print("=" * 60)
    print("🚀 启动 RAG 评测系统 (LLM-as-a-Judge)")
    print(f"📅 执行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # 1. 加载数据集
    dataset_path = "tests/eval_dataset.json"
    if not os.path.exists(dataset_path):
        print(f"❌ 未找到评测数据集: {dataset_path}")
        return

    with open(dataset_path, "r", encoding="utf-8") as f:
        test_cases = json.load(f)
    print(f"📋 成功加载 {len(test_cases)} 个评测样例。")

    # 2. 检测本地运行中的 API 服务，以规避 Qdrant 本地目录锁冲突
    api_urls = ["http://localhost:8001", "http://localhost:8000"]
    api_url = None
    use_api = False
    import requests
    
    print("🔍 正在检测本地运行中的 API 服务...")
    for url in api_urls:
        try:
            resp = requests.get(f"{url}/api/health", timeout=1.5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("knowledge_base_ready"):
                    api_url = url
                    use_api = True
                    print(f"🟢 发现就绪的 API 服务 ({url})，将通过 API 接口进行问答评测！")
                    break
        except Exception:
            continue
            
    if not use_api:
        # 兜底：如果没有就绪的，看看是否有任意一个可以连接的
        for url in api_urls:
            try:
                resp = requests.get(f"{url}/api/health", timeout=1.5)
                if resp.status_code == 200:
                    api_url = url
                    use_api = True
                    print(f"🟡 发现未就绪的 API 服务 ({url})，将通过该接口进行评测...")
                    break
            except Exception:
                continue

    if not use_api:
        print("🟡 未检测到运行中的 API 服务，将尝试以本地库加载模式运行评测。")

    rag_chain = None
    if not use_api:
        # 初始化本地 RAG 问答链路
        print("🔗 正在初始化项目本地 RAG 问答链...")
        try:
            rag_chain = build_chain()
            print("✅ 本地 RAG 链路初始化成功！")
        except Exception as e:
            print(f"❌ 本地 RAG 链路初始化失败: {e}\n💡 提示：如果 API 服务正在运行，请确保它已被检测到，或者先关闭运行中的 FastAPI 服务再执行评测。")
            return

    # 3. 初始化裁判 LLM
    print("⚖️  正在初始化裁判 LLM...")
    try:
        judge_llm = init_judge_llm()
        judge_chain = JUDGE_PROMPT | judge_llm | StrOutputParser()
        print("✅ 裁判 LLM 初始化成功！")
    except Exception as e:
        print(f"❌ 裁判 LLM 初始化失败: {e}")
        return

    results = []
    print("\n" + "-" * 60)
    print("🤖 开始跑测问答并调用裁判评分...")
    print("-" * 60)

    for idx, case in enumerate(test_cases, 1):
        question = case["question"]
        expected_cat = case.get("expected_category", "")
        gt_keywords = case.get("ground_truth_keywords", [])
        gt_answer = case.get("ground_truth_answer", "")

        print(f"\n📝 [{idx}/{len(test_cases)}] 提问: {question}")
        
        # 调用被测 RAG pipeline
        start_time = time.time()
        
        if use_api:
            try:
                payload = {
                    "question": question,
                    "session_id": f"eval_session_{idx}",
                    "category": expected_cat,
                    "answer_style": "detailed",
                    "stream": False
                }
                headers = {"Content-Type": "application/json"}
                from config import API_KEYS
                if API_KEYS:
                    headers["X-API-Key"] = API_KEYS[0]
                
                api_resp = requests.post(f"{api_url}/api/ask", json=payload, headers=headers, timeout=180)
                api_resp.raise_for_status()
                res_data = api_resp.json()
                
                generated_answer = res_data["answer"]
                retrieved_context = res_data.get("context", "") or ""
                rewritten_query = res_data.get("rewritten_query", "无") or "无"
                sources = res_data.get("sources", [])
            except Exception as e:
                print(f"  ❌ API 请求失败: {e}，跳过此案例。")
                continue
        else:
            # 每次评估前清空本地会话历史，保证评估独立性
            if rag_chain and "chat_history" in rag_chain:
                rag_chain["chat_history"].clear()
                
            rag_output = ask(rag_chain, question, category=expected_cat)
            generated_answer = rag_output["answer"]
            retrieved_context = rag_output["context"]
            rewritten_query = rag_output.get("rewritten_query", "无") or "无"
            sources = rag_output.get("sources", [])

        duration = time.time() - start_time

        # 计算程序化关键词命中率
        context_kw_hit = compute_keyword_match(retrieved_context, gt_keywords)
        answer_kw_hit = compute_keyword_match(generated_answer, gt_keywords)

        print(f"  ⚡ RAG 耗时: {duration:.2f}s")
        print(f"  🔍 检索到 {len(sources)} 个文档来源。关键词匹配率 - 检索: {context_kw_hit*100:.1f}%, 生成: {answer_kw_hit*100:.1f}%")

        # 调用裁判进行打分
        print("  ⚖️  裁判评分中...")
        try:
            judge_raw = judge_chain.invoke({
                "question": question,
                "ground_truth_answer": gt_answer,
                "context": retrieved_context,
                "generated_answer": generated_answer,
            }).strip()

            # 解析 JSON 结果
            if "```json" in judge_raw:
                judge_raw = judge_raw.split("```json")[1].split("```")[0].strip()
            elif "```" in judge_raw:
                judge_raw = judge_raw.split("```")[1].split("```")[0].strip()
            
            scores = json.loads(judge_raw)
        except Exception as e:
            print(f"  ⚠️  解析裁判打分失败: {e}. 裁判输出: {judge_raw}")
            # 失败兜底
            scores = {
                "context_precision": 0,
                "context_recall": 0,
                "faithfulness": 0,
                "answer_relevance": 0,
                "reasoning": f"解析打分失败: {str(e)}"
            }

        case_result = {
            "id": idx,
            "question": question,
            "expected_category": expected_cat,
            "rewritten_query": rewritten_query,
            "ground_truth_keywords": gt_keywords,
            "ground_truth_answer": gt_answer,
            "generated_answer": generated_answer,
            "retrieved_context": retrieved_context,
            "sources": [s["source"] for s in sources],
            "duration": duration,
            "keyword_metrics": {
                "context_hit_rate": context_kw_hit * 100,
                "answer_hit_rate": answer_kw_hit * 100,
            },
            "llm_metrics": {
                "context_precision": scores.get("context_precision", 0),
                "context_recall": scores.get("context_recall", 0),
                "faithfulness": scores.get("faithfulness", 0),
                "answer_relevance": scores.get("answer_relevance", 0),
            },
            "reasoning": scores.get("reasoning", "")
        }
        results.append(case_result)
        
        print(f"  ⭐ 评分 - Precision: {scores.get('context_precision')}% | Recall: {scores.get('context_recall')}% | Faithfulness: {scores.get('faithfulness')}% | Relevance: {scores.get('answer_relevance')}%")

    # 4. 统计平均分数
    num_cases = len(results)
    avg_precision = sum(r["llm_metrics"]["context_precision"] for r in results) / num_cases
    avg_recall = sum(r["llm_metrics"]["context_recall"] for r in results) / num_cases
    avg_faithfulness = sum(r["llm_metrics"]["faithfulness"] for r in results) / num_cases
    avg_relevance = sum(r["llm_metrics"]["answer_relevance"] for r in results) / num_cases
    
    avg_ctx_kw = sum(r["keyword_metrics"]["context_hit_rate"] for r in results) / num_cases
    avg_ans_kw = sum(r["keyword_metrics"]["answer_hit_rate"] for r in results) / num_cases
    avg_duration = sum(r["duration"] for r in results) / num_cases

    # 5. 控制台输出汇总
    print("\n" + "=" * 60)
    print("📊 评测汇总报告 (Evaluation Summary)")
    print("=" * 60)
    print(f"总测试用例数: {num_cases}")
    print(f"平均响应时间: {avg_duration:.2f}s")
    print("-" * 60)
    print(f"1. 检索精确率 (Context Precision) : {avg_precision:.1f}%")
    print(f"2. 检索召回率 (Context Recall)    : {avg_recall:.1f}%")
    print(f"3. 生成忠实度 (Faithfulness)      : {avg_faithfulness:.1f}%")
    print(f"4. 回答相关性 (Answer Relevance)  : {avg_relevance:.1f}%")
    print("-" * 60)
    print(f"5. 检索关键词命中率 (Context KW)  : {avg_ctx_kw:.1f}%")
    print(f"6. 回答关键词命中率 (Answer  KW)  : {avg_ans_kw:.1f}%")
    print("=" * 60)

    # 6. 生成 markdown 报告
    report_dir = "docs"
    os.makedirs(report_dir, exist_ok=True)
    report_path = os.path.join(report_dir, "eval_report.md")

    md_content = f"""# RAG 评测运行报告

- **运行时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **被测 LLM 模型**: `{DEEPSEEK_MODEL}`
- **Embedding 模式**: `{EMBEDDING_PROVIDER}` (模型: `{EMBEDDING_MODEL_API if EMBEDDING_PROVIDER == 'api' else EMBEDDING_MODEL_LOCAL}`)
- **评测问题数**: {num_cases} 个

## 1. 核心指标汇总

| 指标 | 类型 | 平均得分 | 说明 |
| :--- | :--- | :--- | :--- |
| 🔍 **Context Precision (检索精确率)** | LLM 裁判 | **{avg_precision:.1f}%** | 检索到的分块与问题的相关程度 |
| 🎯 **Context Recall (检索召回率)** | LLM 裁判 | **{avg_recall:.1f}%** | 标准答案关键信息在检索资料中的覆盖度 |
| 🛡️ **Faithfulness (生成忠实度)** | LLM 裁判 | **{avg_faithfulness:.1f}%** | 最终回答是否基于检索内容（无幻觉） |
| 💬 **Answer Relevance (回答相关性)** | LLM 裁判 | **{avg_relevance:.1f}%** | 最终回答与用户问题的切合度 |
| 🔑 **Context Keyword Hit (检索关键词命中)** | 程序统计 | **{avg_ctx_kw:.1f}%** | 标准答案技术关键词在检索文本中的覆盖率 |
| 📝 **Answer Keyword Hit (回答关键词命中)** | 程序统计 | **{avg_ans_kw:.1f}%** | 标准答案技术关键词在AI回答中的覆盖率 |
| ⚡ **Average Response Time (平均耗时)** | 计时统计 | **{avg_duration:.2f}s** | RAG 检索加生成接口的平均响应时间 |

---

## 2. 评测明细表

| 编号 | 测试提问 | 分类 | Precision | Recall | Faithfulness | Relevance | 耗时 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
"""

    for r in results:
        md_content += f"| {r['id']} | {r['question']} | {r['expected_category']} | {r['llm_metrics']['context_precision']}% | {r['llm_metrics']['context_recall']}% | {r['llm_metrics']['faithfulness']}% | {r['llm_metrics']['answer_relevance']}% | {r['duration']:.2f}s |\n"

    md_content += "\n---\n\n## 3. 详细评测数据记录\n\n"

    for r in results:
        md_content += f"""### 测试用例 {r['id']}: {r['question']}

- **测试分类**: `{r['expected_category']}`
- **改写后查询**: `{r['rewritten_query']}`
- **匹配文档来源**: {", ".join([f"`{s}`" for s in r['sources']]) if r['sources'] else "`无`"}
- **关键词匹配率**: 检索: `{r['keyword_metrics']['context_hit_rate']:.1f}%` | 生成: `{r['keyword_metrics']['answer_hit_rate']:.1f}%`

#### 裁判评分与依据
- **检索精确率**: `{r['llm_metrics']['context_precision']}%`
- **检索召回率**: `{r['llm_metrics']['context_recall']}%`
- **生成忠实度**: `{r['llm_metrics']['faithfulness']}%`
- **回答相关性**: `{r['llm_metrics']['answer_relevance']}%`
- **打分理由**:
> {r['reasoning']}

#### 文本内容对比
<details>
<summary>点击展开：系统检索到的参考资料 (Retrieved Context)</summary>

```text
{r['retrieved_context']}
```
</details>

<details>
<summary>点击展开：大模型生成的回答 (AI Answer)</summary>

```markdown
{r['generated_answer']}
```
</details>

---
"""

    # 保存本次评测到历史 JSON 记录
    eval_history_path = "data/eval_history.json"
    history_records = []
    if os.path.exists(eval_history_path):
        try:
            with open(eval_history_path, "r", encoding="utf-8") as f:
                history_records = json.load(f)
        except Exception:
            history_records = []

    history_records.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "metrics": {
            "context_precision": round(avg_precision, 1),
            "context_recall": round(avg_recall, 1),
            "faithfulness": round(avg_faithfulness, 1),
            "answer_relevance": round(avg_relevance, 1),
            "keyword_match_context": round(avg_ctx_kw, 1),
            "keyword_match_answer": round(avg_ans_kw, 1),
            "avg_duration": round(avg_duration, 2)
        },
        "cases_count": num_cases
    })

    # 限制保存最近 20 次记录
    if len(history_records) > 20:
        history_records = history_records[-20:]

    try:
        with open(eval_history_path, "w", encoding="utf-8") as f:
            json.dump(history_records, f, ensure_ascii=False, indent=2)
        print(f"📊 评测统计历史已追加更新至: {eval_history_path}")
    except Exception as e:
        print(f"⚠️ 保存评测统计历史失败: {e}")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    
    print(f"\n💾 详细评测报告已保存至: {report_path}")
    print("🎉 RAG 评测执行完成！")
    print("=" * 60)


if __name__ == "__main__":
    configure_console_output()
    run_evaluation()
