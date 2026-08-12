import os
import json
import logging
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

PROGRESS_FILE = "data/user_progress.json"
_progress_lock = threading.Lock()

# 常用技术考察考点关键字，用于从面试反馈中的 improvements 自动归类薄弱环节
TECH_KEYWORDS = [
    # 计算机基础
    "三次握手", "四次挥手", "TCP", "UDP", "HTTP", "HTTPS", "TLS", "epoll", "select", "poll", "多路复用", "非阻塞", 
    # 编程语言 (Java 等)
    "JVM", "GC", "垃圾回收", "类加载", "内存溢出", "OOM", "线程池", "并发", "锁", "Synchronized", "ReentrantLock", "CAS", "AQS", "死锁", "Spring", "IOC", "AOP",
    # 数据存储
    "B+树", "B+ Tree", "红黑树", "索引", "聚簇索引", "最左匹配", "事务", "MVCC", "幻读", "脏读", "隔离级别", "分库分表", "读写分离",
    "Redis", "缓存雪崩", "缓存击穿", "缓存穿透", "持久化", "RDB", "AOF", "主从复制", "哨兵", "集群", "分布式锁",
    # 架构与项目
    "消息队列", "Kafka", "RabbitMQ", "RocketMQ", "解耦", "削峰", "微服务", "熔断", "降级", "限流", "负载均衡", "分布式事务",
    # Agent与大模型
    "Agent", "智能体", "ReAct", "CoT", "多智能体", "Multi-Agent", "Function Calling", "工具调用", "智能体记忆", "MCP", "LLM-as-a-judge", "RAG"
]

def load_progress() -> dict:
    """从本地 JSON 加载用户学习进度。"""
    with _progress_lock:
        if not os.path.exists(PROGRESS_FILE):
            return get_default_progress()
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # 校验/修复基础字段结构
                default = get_default_progress()
                for key, val in default.items():
                    if key not in data:
                        data[key] = val
                return data
        except Exception as e:
            logger.warning(f"⚠️ 读取进度文件失败，将返回默认结构: {e}")
            return get_default_progress()

def save_progress(data: dict) -> bool:
    """保存用户进度数据到本地 JSON。"""
    with _progress_lock:
        try:
            os.makedirs(os.path.dirname(PROGRESS_FILE), exist_ok=True)
            with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"❌ 写入进度文件失败: {e}")
            return False

def get_default_progress() -> dict:
    """获取进度数据默认结构。"""
    return {
        "user_id": "default",
        "qa_count": 0,
        "category_counts": {},       # 各技术分类下的问答频次 {"3. 数据存储": 5, "2. 编程语言": 3}
        "interview_count": 0,
        "interview_scores": [],      # 历次面试分数记录 [80, 85, 78]
        "interview_dates": [],       # 历次面试日期记录 ["06-12", "06-13"]
        "weak_points": {},           # 薄弱知识点计数器 {"epoll": 3, "事务": 2}
        "last_updated": ""
    }

def track_qa(category: str | None) -> dict:
    """打点记录一次 Q&A 问题，更新分类统计并返回最新数据。"""
    progress = load_progress()
    progress["qa_count"] += 1
    
    if category:
        cat_counts = progress["category_counts"]
        cat_counts[category] = cat_counts.get(category, 0) + 1
        
    progress["last_updated"] = datetime.now().isoformat()
    save_progress(progress)
    return progress

def track_interview(score: int, improvements: list[str], category: str | None) -> dict:
    """打点记录一次模拟面试的评估得分，自动分析 improvements 中的薄弱考点。"""
    progress = load_progress()
    progress["interview_count"] += 1
    progress["interview_scores"].append(score)
    
    # 限制图表折线图最多展示最近 15 次成绩
    if len(progress["interview_scores"]) > 15:
        progress["interview_scores"] = progress["interview_scores"][-15:]
        progress["interview_dates"] = progress["interview_dates"][-15:]
        
    date_str = datetime.now().strftime("%m-%d %H:%M")
    progress["interview_dates"].append(date_str)
    
    # 分析 improvements 中提到的薄弱技术词频
    for imp in improvements:
        imp_lower = imp.lower()
        matched_any = False
        for kw in TECH_KEYWORDS:
            kw_lower = kw.lower()
            if kw_lower in imp_lower:
                # 找到了对应技术考点词，累加薄弱点次数
                progress["weak_points"][kw] = progress["weak_points"].get(kw, 0) + 1
                matched_any = True
        
        # 兜底：如果完全没有匹配到预设的技术词，把 improvements 前几个字略作整理作为临时短考点，但这里主要还是依赖预设考点库
        # 另外，我们也可以进行一些简单的正则或清洗，但通过预设库能让标签极其整洁漂亮
    
    if category:
        # 面试也计入该技术分类的活跃计数
        cat_counts = progress["category_counts"]
        cat_counts[category] = cat_counts.get(category, 0) + 2  # 面试权重大于普通问答，计 +2
        
    progress["last_updated"] = datetime.now().isoformat()
    save_progress(progress)
    return progress

def reset_progress() -> dict:
    """清空进度数据。"""
    default_data = get_default_progress()
    save_progress(default_data)
    return default_data
