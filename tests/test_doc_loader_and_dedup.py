import unittest
from unittest.mock import patch, MagicMock
from langchain_core.documents import Document
from src.dedup import compute_chunk_hash, deduplicate_chunks
from src.doc_loader import load_file


class DocLoaderAndDedupTests(unittest.TestCase):
    def test_compute_chunk_hash_normalization(self):
        # 归一化空白和大小写
        self.assertEqual(compute_chunk_hash(" Hello   World! "), compute_chunk_hash("hello world!"))
        self.assertNotEqual(compute_chunk_hash("hello"), compute_chunk_hash("world"))
        
    def test_deduplicate_chunks(self):
        chunks = [
            Document(page_content="Same content", metadata={"a": 1}),
            Document(page_content="Same content ", metadata={"b": 2}),  # 归一化后内容一致
            Document(page_content="Different content", metadata={"c": 3}),
        ]
        unique = deduplicate_chunks(chunks)
        self.assertEqual(len(unique), 2)
        self.assertEqual(unique[0].page_content, "Same content")
        self.assertEqual(unique[1].page_content, "Different content")
        self.assertTrue("chunk_hash" in unique[0].metadata)
        self.assertTrue("chunk_hash" in unique[1].metadata)
        
    @patch("src.doc_loader.TextLoader")
    def test_load_file_md_normalizes_metadata(self, mock_text_loader):
        mock_loader_instance = MagicMock()
        mock_loader_instance.load.return_value = [
            Document(page_content="notes", metadata={"source": "C:\\absolute\\path\\to\\db\\1. 计算机基础\\notes.md"})
        ]
        mock_text_loader.return_value = mock_loader_instance
        
        docs = load_file("C:\\absolute\\path\\to\\db\\1. 计算机基础\\notes.md", category="1. 计算机基础")
        
        self.assertEqual(len(docs), 1)
        # 期望转为相对正斜杠路径
        self.assertEqual(docs[0].metadata["source"], "1. 计算机基础/notes.md")
        self.assertEqual(docs[0].metadata["category"], "1. 计算机基础")
        self.assertEqual(docs[0].metadata["source_type"], ".md")


if __name__ == "__main__":
    unittest.main()
