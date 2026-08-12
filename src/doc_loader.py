"""
doc_loader.py — 通用多格式文档加载器
支持类型: .md, .txt, .pdf, .docx, .pptx, .html
"""

import os
import logging
from langchain_core.documents import Document

logger = logging.getLogger(__name__)
from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    Docx2txtLoader,
    BSHTMLLoader,
)


class PPTXLoader:
    """自定义 PPTX 加载器，规避对 unstructured 的庞大二进制依赖"""
    def __init__(self, file_path: str):
        self.file_path = file_path

    def load(self) -> list[Document]:
        from pptx import Presentation
        
        try:
            prs = Presentation(self.file_path)
        except Exception as e:
            raise ValueError(f"无法打开 PPTX 文件 {self.file_path}: {e}")

        slide_docs = []
        for i, slide in enumerate(prs.slides):
            slide_text = []
            
            # 1. 提取普通文本框内容
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_text.append(shape.text.strip())
                
                # 2. 提取表格中的文本
                if shape.has_table:
                    table_data = []
                    for row in shape.table.rows:
                        row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_data:
                            table_data.append(" | ".join(row_data))
                    if table_data:
                        slide_text.append("\n".join(table_data))

            if slide_text:
                combined_text = f"--- Slide {i+1} ---\n" + "\n".join(slide_text)
                slide_docs.append(
                    Document(
                        page_content=combined_text,
                        metadata={"source": self.file_path, "slide_index": i + 1}
                    )
                )

        if not slide_docs:
            # 返回空文档，防止后续处理出错
            return [Document(page_content="", metadata={"source": self.file_path})]
            
        # 聚合为单个文档以便后续进行统一 CharacterTextSplitter 划分，或者作为多个幻灯片页文档
        # 这里直接作为文档列表返回，langchain text splitter 会对其依次切分
        return slide_docs


# 映射扩展名到加载器类
LOADER_MAP = {
    ".md": lambda fp: TextLoader(fp, encoding="utf-8"),
    ".txt": lambda fp: TextLoader(fp, encoding="utf-8"),
    ".pdf": lambda fp: PyPDFLoader(fp),
    ".docx": lambda fp: Docx2txtLoader(fp),
    ".pptx": lambda fp: PPTXLoader(fp),
    ".html": lambda fp: BSHTMLLoader(fp),
}


def load_file(filepath: str, category: str = "其他") -> list[Document]:
    """
    加载单个文件，并统一 metadata 中的 source、category 和 source_type
    
    Args:
        filepath: 文件的绝对或相对路径
        category: 分类目录名称
    """
    ext = os.path.splitext(filepath)[1].lower()
    if ext not in LOADER_MAP:
        logger.warning(f"⚠️  不支持的文件格式，跳过: {filepath}")
        return []
        
    loader_factory = LOADER_MAP[ext]
    try:
        loader = loader_factory(filepath)
        docs = loader.load()
        
        # 标准化 source：使用 "分类/文件名" 作为唯一标识，统一正斜杠
        filename = os.path.basename(filepath)
        normalized_source = f"{category}/{filename}".replace("\\", "/")
        
        for doc in docs:
            doc.metadata["source"] = normalized_source
            doc.metadata["category"] = category
            doc.metadata["source_type"] = ext
            
        return docs
    except Exception as e:
        logger.error(f"⚠️  解析文档失败 {filepath}: {e}")
        return []


def load_directory(data_dir: str) -> list[Document]:
    """
    递归加载目录下所有支持扩展名的文件，并自动设定分类
    
    Args:
        data_dir: 数据源根目录（例如 data/raw）
    """
    all_docs = []
    if not os.path.exists(data_dir):
        return []

    # 1. 遍历一级子目录作为分类目录
    for entry in sorted(os.listdir(data_dir)):
        sub_dir = os.path.join(data_dir, entry)
        if os.path.isdir(sub_dir):
            category = entry
            # 递归遍历子目录下所有文件
            for root, _, files in os.walk(sub_dir):
                for fname in files:
                    ext = os.path.splitext(fname)[1].lower()
                    if ext in LOADER_MAP:
                        filepath = os.path.join(root, fname)
                        docs = load_file(filepath, category)
                        all_docs.extend(docs)

    # 2. 直接放置在根目录下的文件，归为 "其他" 分类
    for fname in os.listdir(data_dir):
        filepath = os.path.join(data_dir, fname)
        if os.path.isfile(filepath):
            ext = os.path.splitext(fname)[1].lower()
            if ext in LOADER_MAP:
                docs = load_file(filepath, "其他")
                all_docs.extend(docs)

    return all_docs
