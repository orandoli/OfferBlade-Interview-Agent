import os
import unittest
from unittest.mock import patch
from src.progress_tracker import (
    PROGRESS_FILE,
    get_default_progress,
    load_progress,
    save_progress,
    track_qa,
    track_interview,
    reset_progress,
)

class ProgressTrackerTests(unittest.TestCase):
    
    def setUp(self):
        # 备份并清理临时测试环境的进度文件
        self.backup_exists = os.path.exists(PROGRESS_FILE)
        if self.backup_exists:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                self.backup_content = f.read()
            os.remove(PROGRESS_FILE)

    def tearDown(self):
        # 恢复进度文件备份
        if os.path.exists(PROGRESS_FILE):
            os.remove(PROGRESS_FILE)
        if self.backup_exists:
            with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
                f.write(self.backup_content)

    def test_default_progress_loaded_when_no_file(self):
        progress = load_progress()
        self.assertEqual(progress["qa_count"], 0)
        self.assertEqual(progress["interview_count"], 0)
        self.assertEqual(progress["weak_points"], {})

    def test_save_and_load_progress(self):
        data = get_default_progress()
        data["qa_count"] = 42
        data["interview_count"] = 10
        save_progress(data)

        progress = load_progress()
        self.assertEqual(progress["qa_count"], 42)
        self.assertEqual(progress["interview_count"], 10)

    def test_track_qa_increments_counts(self):
        track_qa("3. 数据存储")
        progress = load_progress()
        self.assertEqual(progress["qa_count"], 1)
        self.assertEqual(progress["category_counts"].get("3. 数据存储"), 1)

        track_qa("3. 数据存储")
        progress = load_progress()
        self.assertEqual(progress["qa_count"], 2)
        self.assertEqual(progress["category_counts"].get("3. 数据存储"), 2)

    def test_track_interview_calculates_weak_points(self):
        improvements = [
            "对 epoll 的非阻塞特点理解不够深刻",
            "JVM 垃圾回收器的原理讲解不完整",
            "没有提到 B+树 索引和聚簇索引"
        ]
        
        track_interview(85, improvements, "3. 数据存储")
        progress = load_progress()
        
        self.assertEqual(progress["interview_count"], 1)
        self.assertEqual(progress["interview_scores"], [85])
        
        # 校验弱点词是否精准提取
        self.assertGreaterEqual(progress["weak_points"].get("epoll", 0), 1)
        self.assertGreaterEqual(progress["weak_points"].get("JVM", 0), 1)
        self.assertGreaterEqual(progress["weak_points"].get("垃圾回收", 0), 1)
        self.assertGreaterEqual(progress["weak_points"].get("B+树", 0), 1)
        self.assertGreaterEqual(progress["weak_points"].get("索引", 0), 1)

    def test_reset_progress_clears_data(self):
        track_qa("2. 编程语言")
        track_interview(90, ["JVM 内存溢出"], "2. 编程语言")
        
        reset_progress()
        progress = load_progress()
        
        self.assertEqual(progress["qa_count"], 0)
        self.assertEqual(progress["interview_count"], 0)
        self.assertEqual(progress["weak_points"], {})


if __name__ == "__main__":
    unittest.main()
