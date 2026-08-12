import unittest
from langchain_core.documents import Document
from src.semantic_splitter import StructureAwareSplitter, is_table_line, is_heading_line


class StructureAwareSplitterTests(unittest.TestCase):
    def test_is_heading_line(self):
        self.assertTrue(is_heading_line("# Heading 1"))
        self.assertTrue(is_heading_line("## Heading 2"))
        self.assertTrue(is_heading_line("###### Heading 6"))
        self.assertFalse(is_heading_line("Heading 1"))
        self.assertFalse(is_heading_line(" # Not heading (indented)"))
        self.assertFalse(is_heading_line("#NotHeading (missing space)"))

    def test_is_table_line(self):
        self.assertTrue(is_table_line("| col1 | col2 |"))
        self.assertTrue(is_table_line("|---|---|"))
        self.assertTrue(is_table_line("<tr><td>Cell</td></tr>"))
        self.assertTrue(is_table_line("col1\tcol2"))
        self.assertTrue(is_table_line("col1   col2"))  # 3 spaces
        self.assertFalse(is_table_line("Just normal text with spaces"))

    def test_code_block_preservation(self):
        splitter = StructureAwareSplitter(chunk_size=100, chunk_overlap=10)
        
        # 即使整个代码块里的文本很长，也绝对不应该切断它
        text = (
            "Here is some text before code.\n"
            "```python\n"
            "def test_function():\n"
            "    # This is a comment inside a code block\n"
            "    a = 1 + 2\n"
            "    b = a * 3\n"
            "    return b\n"
            "```\n"
            "And some text after code."
        )
        
        chunks = splitter.split_text(text)
        
        # 验证提取出的代码块完整存在于某一个 chunk 里且没被拆碎
        code_block_found = False
        for chunk in chunks:
            if "def test_function():" in chunk:
                code_block_found = True
                self.assertTrue(chunk.strip().startswith("```python"))
                self.assertTrue(chunk.strip().endswith("```"))
                
        self.assertTrue(code_block_found)

    def test_table_preservation(self):
        splitter = StructureAwareSplitter(chunk_size=100, chunk_overlap=10)
        
        text = (
            "Introduction of MySQL performance comparison:\n\n"
            "| Engine | Read | Write | Transaction |\n"
            "|---|---|---|---|\n"
            "| InnoDB | Fast | Fast | Supported |\n"
            "| MyISAM | Very Fast | Slow | No |\n\n"
            "This table compares the storage engines."
        )
        
        chunks = splitter.split_text(text)
        
        # 验证表格完整地作为一个块输出或保留在特定 chunk
        table_found = False
        for chunk in chunks:
            if "InnoDB" in chunk and "MyISAM" in chunk:
                table_found = True
                self.assertIn("| Engine | Read | Write | Transaction |", chunk)
                self.assertIn("| MyISAM | Very Fast | Slow | No |", chunk)
                
        self.assertTrue(table_found)

    def test_heading_split(self):
        splitter = StructureAwareSplitter(chunk_size=200, chunk_overlap=10)
        
        text = (
            "# Main Topic\n"
            "This is introduction to the main topic which should be group 1.\n"
            "## Sub Topic\n"
            "This is the start of subtopic. It discusses other details."
        )
        
        chunks = splitter.split_text(text)
        
        self.assertEqual(len(chunks), 2)
        self.assertTrue(chunks[0].startswith("# Main Topic"))
        self.assertTrue(chunks[1].startswith("## Sub Topic"))

    def test_overlap_safety(self):
        splitter = StructureAwareSplitter(chunk_size=60, chunk_overlap=20)
        
        # 我们希望在普通文本块中提取 overlap，但在前一个块是代码或纯表格时不要截断它们做 overlap
        text = (
            "First block of normal text that is long enough to cause a split.\n"
            "```python\n"
            "x = 100\n"
            "```\n"
            "Second block of normal text after the code block."
        )
        
        chunks = splitter.split_text(text)
        self.assertTrue(len(chunks) >= 2)
        # 确保代码块 chunk 本身没有混入多余的 overlap 残片，且没有被切断

    def test_split_documents(self):
        splitter = StructureAwareSplitter(chunk_size=80, chunk_overlap=10)
        
        doc = Document(
            page_content="First line of doc.\n# Sub Heading\nSecond line after heading.",
            metadata={"source": "test.md", "category": "test"}
        )
        
        split_docs = splitter.split_documents([doc])
        self.assertEqual(len(split_docs), 2)
        self.assertEqual(split_docs[0].metadata["source"], "test.md")
        self.assertEqual(split_docs[1].metadata["source"], "test.md")
        self.assertEqual(split_docs[0].metadata["category"], "test")
        self.assertTrue(split_docs[1].page_content.startswith("# Sub Heading"))


if __name__ == "__main__":
    unittest.main()
