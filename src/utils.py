"""
utils.py — 公共工具函数
"""

import re

# 支持的文件扩展名
SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".pptx", ".html"}


def strip_markdown_code_fences(text: str) -> str:
    """
    去除 LLM 输出中的 Markdown 代码围栏（```json ... ``` 或 ``` ... ```）
    返回清理后的文本内容
    """
    text = text.strip()
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()
    return text
