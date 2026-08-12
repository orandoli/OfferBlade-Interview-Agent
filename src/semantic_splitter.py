"""
semantic_splitter.py — 规则感知和句法语义边界分块器
在不依赖本地模型的前提下，自动识别并绝对保护 Markdown/HTML 代码块和表格结构，
并在遇到大纲标题（如 #, ##, ###）时进行语义隔离分块。
"""

import re
import logging
from typing import List, Dict, Any
from langchain_text_splitters import TextSplitter
from langchain_core.documents import Document

logger = logging.getLogger(__name__)


def is_table_line(line: str) -> bool:
    """
    判断一行文本是否属于表格结构的一部分
    支持 Markdown 表格、HTML 表格标签、制表符/多空格分隔的排版表格
    """
    stripped = line.strip()
    if not stripped:
        return False
        
    # 1. Markdown 表格特征
    if stripped.startswith("|") or stripped.endswith("|") or ("|" in stripped and ("---" in stripped or "-|-" in stripped)):
        return True
        
    # 2. HTML 表格特征
    lower_stripped = stripped.lower()
    html_tags = ["<table", "</table", "<tr", "</tr", "<td", "</td", "<th", "</th", "<thead>", "</thead>", "<tbody>", "</tbody>"]
    if any(tag in lower_stripped for tag in html_tags):
        return True
        
    # 3. 制表符/多空格分隔的表格（从 PDF/Word 提取时的常见形式）
    if "\t" in line:
        parts = [p.strip() for p in line.split("\t") if p.strip()]
        if len(parts) >= 2:
            return True
            
    if "   " in line:  # 3 个及以上连续空格
        parts = [p.strip() for p in re.split(r"\s{3,}", line) if p.strip()]
        if len(parts) >= 2:
            return True
            
    return False


def is_heading_line(line: str) -> bool:
    """
    判断是否是 Markdown 标题行 (如 # 标题, ## 标题)
    必须严格以 # 开头（无前导空格），且后面跟随空格
    """
    return bool(re.match(r"^#{1,6}\s+.*", line))


class StructureAwareSplitter(TextSplitter):
    """
    结构感知分块器：
    - 精准提取代码块 (```) 与表格，作为不可分割的“原子节点”处理，防止其被切片截断。
    - 将大纲标题作为强语义隔离点。
    - 在普通文本节点之间实现安全的平滑重叠 (Chunk Overlap)。
    """
    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50, **kwargs: Any):
        super().__init__(chunk_size=chunk_size, chunk_overlap=chunk_overlap, **kwargs)
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

    def parse_to_nodes(self, text: str) -> List[Dict[str, Any]]:
        """
        将文本按行扫描，并归纳解析为结构化 Node 列表
        支持的 Node 类型: 'heading', 'code', 'table', 'text'
        """
        lines = text.splitlines()
        nodes = []
        
        current_state = "normal"  # normal, code, table
        buffer = []
        
        for line in lines:
            stripped = line.strip()
            
            # --- 状态 1：当前在代码块中 ---
            if current_state == "code":
                buffer.append(line)
                if stripped.startswith("```"):
                    nodes.append({
                        "type": "code",
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                    current_state = "normal"
                continue
                
            # --- 状态 2：当前在表格块中 ---
            if current_state == "table":
                if is_table_line(line):
                    buffer.append(line)
                else:
                    # 表格结束：保存表格节点
                    nodes.append({
                        "type": "table",
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                    current_state = "normal"
                    
                    # 对当前非表格行重新处理
                    if stripped.startswith("```"):
                        buffer.append(line)
                        current_state = "code"
                    elif is_heading_line(line):
                        nodes.append({
                            "type": "heading",
                            "content": line
                        })
                    else:
                        buffer.append(line)
                continue
                
            # --- 状态 3：普通状态 (normal) ---
            if stripped.startswith("```"):
                if buffer:
                    nodes.append({
                        "type": "text",
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                buffer.append(line)
                current_state = "code"
                
            elif is_table_line(line):
                if buffer:
                    nodes.append({
                        "type": "text",
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                buffer.append(line)
                current_state = "table"
                
            elif is_heading_line(line):
                if buffer:
                    nodes.append({
                        "type": "text",
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                nodes.append({
                    "type": "heading",
                    "content": line
                })
                
            else:
                buffer.append(line)
                
        # 扫描结束后的收尾处理
        if buffer:
            nodes.append({
                "type": current_state if current_state != "normal" else "text",
                "content": "\n".join(buffer)
            })
            
        return nodes

    def split_text(self, text: str) -> List[str]:
        """
        实现 TextSplitter 规定的 split_text 方法。
        将结构化节点在满足大小限制的条件下进行合并与切分。
        """
        if not text:
            return []
            
        nodes = self.parse_to_nodes(text)
        chunks = []
        
        current_chunk_nodes = []
        current_chunk_len = 0
        
        for node in nodes:
            node_text = node["content"]
            node_len = len(node_text)
            
            # 1. 遇到标题节点：代表强语义主题变更，直接切分当前块
            if node["type"] == "heading":
                if current_chunk_nodes:
                    chunks.append(self._assemble_chunk(current_chunk_nodes))
                    current_chunk_nodes = []
                    current_chunk_len = 0
                
                # 标题作为新分块的起点
                current_chunk_nodes.append(node)
                current_chunk_len = node_len
                continue
                
            # 2. 如果加上当前节点后，总字符数超标，先结算当前块
            if current_chunk_len > 0 and current_chunk_len + node_len + 1 > self._chunk_size:
                chunks.append(self._assemble_chunk(current_chunk_nodes))
                
                # 计算重叠区：只提取普通 text 节点的末尾文字，避免截断代码或表格
                overlap_text = self._get_overlap_text(current_chunk_nodes)
                
                current_chunk_nodes = []
                current_chunk_len = 0
                
                if overlap_text:
                    current_chunk_nodes.append({
                        "type": "text",
                        "content": overlap_text
                    })
                    current_chunk_len = len(overlap_text)
            
            # 3. 处理当单个节点长度就已经超过 chunk_size 的极限情况
            if node_len > self._chunk_size:
                # 如果是代码块或表格，为了保证其结构绝对完整，强行作为一个独立 Chunk 输出
                if node["type"] in ("code", "table"):
                    # 如果当前积攒的有内容，先结算
                    if current_chunk_nodes and current_chunk_nodes != [{"type": "text", "content": self._get_overlap_text(current_chunk_nodes[:-1]) if len(current_chunk_nodes) > 1 else ""}] :
                        # 排除仅有重叠节点的情况
                        chunks.append(self._assemble_chunk(current_chunk_nodes))
                    chunks.append(node_text)
                    
                    # 设立重叠（由于代码或表格作为独立块，重叠退化为仅记录其末尾，或留空。这里为了安全设为空）
                    current_chunk_nodes = []
                    current_chunk_len = 0
                else:
                    # 如果是普通超长文本，则使用简易字符级或句号级切分，避免单个 chunk 过大
                    sub_chunks = self._split_large_text(node_text)
                    for sc in sub_chunks[:-1]:
                        chunks.append(sc)
                    # 最后一个 sub-chunk 作为新分块的起点
                    current_chunk_nodes.append({
                        "type": "text",
                        "content": sub_chunks[-1]
                    })
                    current_chunk_len = len(sub_chunks[-1])
            else:
                current_chunk_nodes.append(node)
                current_chunk_len += (node_len + 1 if current_chunk_len > 0 else node_len)
                
        # 循环结束结算最后一个分块
        if current_chunk_nodes:
            # 排除只剩重叠节点的情况
            chunk_content = self._assemble_chunk(current_chunk_nodes)
            if chunk_content.strip():
                chunks.append(chunk_content)
                
        return chunks

    def _assemble_chunk(self, nodes: List[Dict[str, Any]]) -> str:
        """
        组合节点内容为最终的块文本
        """
        return "\n".join(node["content"] for node in nodes)

    def _get_overlap_text(self, nodes: List[Dict[str, Any]]) -> str:
        """
        从现有的节点列表中，安全提取尾部的 overlap 文字。
        只从普通 text 节点中提取，防止截断或残缺代码块/表格。
        """
        if not nodes or self._chunk_overlap <= 0:
            return ""
            
        # 倒序寻找最后一个 text 节点
        target_content = ""
        for node in reversed(nodes):
            if node["type"] == "text":
                target_content = node["content"]
                break
                
        if not target_content:
            return ""
            
        # 如果 text 长度小于 overlap 长度，全量返回
        if len(target_content) <= self._chunk_overlap:
            return target_content
            
        # 否则截取末尾的 overlap 个字符。为了句意完整，尝试向上回溯到最近的句号/换行
        slice_start = len(target_content) - self._chunk_overlap
        text_segment = target_content[slice_start:]
        
        # 寻找最近的句子边界（。或换行）作为平滑过渡起点
        pos = re.search(r"[。\n]", text_segment)
        if pos:
            # 返回标点符号/换行后面的文本
            return text_segment[pos.end():]
        return text_segment

    def _split_large_text(self, text: str) -> List[str]:
        """
        使用简单句号或换行符对超长文本块进行子切分，使其符合 chunk_size
        """
        sub_chunks = []
        current = []
        current_len = 0
        
        # 句号、问号、叹号或换行符作为分割符
        sentences = re.split(r"([。\n！？\?])", text)
        
        # 重新组合句子与其对应的标点符号
        i = 0
        combined_sentences = []
        while i < len(sentences):
            s = sentences[i]
            if i + 1 < len(sentences) and sentences[i+1] in ("。", "\n", "！", "？", "?"):
                combined_sentences.append(s + sentences[i+1])
                i += 2
            else:
                if s:
                    combined_sentences.append(s)
                i += 1
                
        for s in combined_sentences:
            s_len = len(s)
            if current_len + s_len > self._chunk_size:
                if current:
                    sub_chunks.append("".join(current))
                    current = []
                    current_len = 0
                # 如果单句依然超长，强行字符级截断
                if s_len > self._chunk_size:
                    for idx in range(0, s_len, self._chunk_size):
                        sub_chunks.append(s[idx : idx + self._chunk_size])
                    continue
            current.append(s)
            current_len += s_len
            
        if current:
            sub_chunks.append("".join(current))
            
        return sub_chunks
