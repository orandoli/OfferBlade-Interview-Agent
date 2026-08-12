"""
main.py — 命令行交互入口（支持流式输出 + 多轮对话）

使用方式:
  python main.py              # 进入交互问答模式
  python main.py --crawl      # 爬取知识库
  python main.py --ingest     # 构建向量索引
  python main.py --all        # 爬取 + 建索引 + 问答
"""

import sys
import argparse


def configure_console_output():
    """避免 Windows GBK 控制台遇到 emoji 时直接崩溃。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def print_banner():
    print("""
╔══════════════════════════════════════════╗
║      🎯 面试知识问答 Agent               ║
║      Advanced RAG + DeepSeek             ║
║      多轮对话 | 流式输出 | 分类过滤       ║
╚══════════════════════════════════════════╝
输入 'quit' 退出 | 'help' 查看帮助 | 'clear' 清除对话
""")


def interactive_qa(components):
    """命令行交互问答循环（流式输出 + 多轮对话 + 分类过滤）"""
    from src.chain import get_categories
    current_category = None  # 当前分类过滤

    # 显示可用分类
    categories = get_categories(components["vectorstore"])
    if categories:
        print(f"\n📂 可用知识分类: {' | '.join(categories)}")
        print("💡 输入 'cat 数据库' 切换分类过滤，输入 'cat' 取消过滤")

    print("\n✅ 问答系统已就绪！开始提问吧 👇\n")

    while True:
        try:
            cat_hint = f"[{current_category}] " if current_category else ""
            question = input(f"❓ {cat_hint}你的问题: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n👋 再见！")
            break

        if not question:
            continue

        if question.lower() in ("quit", "q", "exit"):
            print("👋 再见！")
            break

        if question.lower() == "clear":
            components["chat_history"].clear()
            print("🗑️  对话历史已清除，开始新的对话。\n")
            continue

        if question.lower() == "history":
            chat_history = components["chat_history"]
            if len(chat_history) == 0:
                print("📭 暂无对话历史\n")
            else:
                print(f"\n📜 对话历史（最近 {len(chat_history)} 轮）:")
                for i, msg in enumerate(chat_history.get_messages()):
                    role = "👤 你" if msg.type == "human" else "🤖 AI"
                    # 只显示前80字符
                    content = msg.content[:80] + "..." if len(msg.content) > 80 else msg.content
                    print(f"  {role}: {content}")
                print()
            continue

        if question.lower() == "cat" or question.lower().startswith("cat "):
            parts = question.split(maxsplit=1)
            if len(parts) == 1 or not parts[1].strip():
                current_category = None
                print("🏷️  已取消分类过滤，检索全部知识库\n")
            else:
                cat_name = parts[1].strip()
                if not categories:
                    print("⚠️  知识库暂无分类标签，请重新构建知识库（python main.py --ingest）\n")
                elif cat_name in categories:
                    current_category = cat_name
                    print(f"🏷️  已切换到分类: {current_category}\n")
                else:
                    print(f"❌ 未知分类: {cat_name}")
                    print(f"📂 可用分类: {' | '.join(categories)}\n")
            continue

        if question.lower() == "help":
            print(f"""
可用命令:
  quit / q    — 退出程序
  clear       — 清除对话历史，开始新话题
  history     — 查看对话历史
  cat [分类名] — 切换分类过滤（如 'cat 数据库'），不带参数则取消过滤
  help        — 显示帮助
  直接输入    — 提问面试题（支持追问）

📂 可用分类: {' | '.join(categories) if categories else '无'}
🏷️  当前过滤: {current_category or '全部'}

💡 追问示例:
  ❓ MySQL索引的原理是什么？
  ❓ 能详细讲讲B+树吗？         ← 系统会理解你在追问索引相关的内容
  ❓ 和红黑树有什么区别？        ← 继续追问
""")
            continue

        print("\n🔍 处理中...\n")
        try:
            from src.chain import ask_stream

            print("=" * 60)
            print("📝 回答:\n")

            # 流式输出：逐字打印
            for chunk in ask_stream(components, question, category=current_category):
                print(chunk, end="", flush=True)

            # 输出完毕，打印元信息
            print("\n")
            meta = components.get("_last_result", {})
            if meta.get("sources"):
                print("📚 参考来源:")
                for src in meta["sources"]:
                    if isinstance(src, dict):
                        print(f"  · [{src.get('category', '')}] {src.get('source', '未知')}")
                    else:
                        print(f"  · {src}")
            if meta.get("rewritten_query"):
                print(f"🔄 查询改写: {meta['rewritten_query']}")
            if meta.get("chat_rounds"):
                print(f"💬 当前对话轮数: {meta['chat_rounds']}")
            if meta.get("confidence_label"):
                label_map = {"high": "高", "medium": "中", "low": "低"}
                score = meta.get("confidence", 0)
                print(f"🛡️  可信度: {label_map.get(meta['confidence_label'], '未知')} ({round(score * 100)}%)")
            if meta.get("confidence_warning"):
                print(f"⚠️  {meta['confidence_warning']}")
            print("=" * 60 + "\n")

        except Exception as e:
            print(f"\n❌ 出错了: {e}\n")


def main():
    configure_console_output()
    from src.logger import setup_logging
    setup_logging()

    parser = argparse.ArgumentParser(description="面试知识问答 Agent")
    parser.add_argument("--crawl",  action="store_true", help="爬取 GitHub 知识库")
    parser.add_argument("--ingest", action="store_true", help="构建向量索引（增量模式）")
    parser.add_argument("--rebuild", action="store_true", help="全量重建向量索引（清空后重建）")
    parser.add_argument("--all",    action="store_true", help="爬取 + 建索引 + 问答")
    args = parser.parse_args()

    print_banner()

    # Step 1: 爬取
    if args.crawl or args.all:
        print("📡 Step 1: 爬取知识库...")
        from src.crawler import crawl_github_sources
        crawl_github_sources()

    # Step 2: 建索引
    if args.rebuild:
        print("\n🔧 Step 2: 全量重建向量索引...")
        from src.ingest import run_ingest
        run_ingest(rebuild=True)
    elif args.ingest or args.all:
        print("\n🔧 Step 2: 增量更新向量索引...")
        from src.ingest import run_ingest
        run_ingest(rebuild=False)

    # Step 3: 问答
    print("\n💬 Step 3: 加载问答系统...")
    try:
        from src.chain import build_chain
        components = build_chain()
        interactive_qa(components)
    except FileNotFoundError as e:
        print(f"\n❌ {e}")
        print("💡 提示：请先运行 `python main.py --crawl --ingest` 初始化知识库")
        sys.exit(1)
    except ValueError as e:
        print(f"\n❌ {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
