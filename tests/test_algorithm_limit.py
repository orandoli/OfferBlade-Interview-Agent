import unittest
from unittest.mock import patch, MagicMock
from langchain_core.documents import Document
from langchain_core.language_models import FakeListLLM
from src.chain import algorithm_ask_stream, ChatHistory

class CustomFakeLLM(FakeListLLM):
    should_fail: bool = False

    def invoke(self, *args, **kwargs):
        prompt_str = str(args[0]) if args else ""
        if "分类助手" in prompt_str or "判断" in prompt_str:
            if self.should_fail:
                raise Exception("API connection timed out")
        return super().invoke(*args, **kwargs)


class AlgorithmLimitTests(unittest.TestCase):
    def setUp(self):
        # Create a mock chat history
        self.chat_history = ChatHistory(max_rounds=5)
        
        # Create mock components
        self.mock_vectorstore = MagicMock()
        
        # Mock vectorstore similarity search
        self.mock_vectorstore.similarity_search.return_value = [
            Document(page_content="Mock sorting algorithm content", metadata={"source": "algo1.md", "category": "7. 算法题库"})
        ]

    @patch("src.chain.rerank_documents")
    def test_code_bypass_checks(self, mock_rerank):
        # Setup mock reranker and LLM stream response
        mock_rerank.return_value = [
            Document(page_content="Mock sorting algorithm content", metadata={"source": "algo1.md", "category": "7. 算法题库", "reranker_score": 0.95})
        ]
        
        # Setup mock LLM (only one response needed since check is bypassed)
        mock_llm = CustomFakeLLM(responses=["Optimized code response"])
        
        components = {
            "llm": mock_llm,
            "vectorstore": self.mock_vectorstore,
            "chat_history": self.chat_history,
        }
        
        # Act: Pass a query with code
        generator = algorithm_ask_stream(
            components=components,
            question="Optimize this code",
            chat_history=self.chat_history,
            code="def bubble_sort(arr): pass"
        )
        results = list(generator)
        
        # Verify: We got the normal streamed output and metadata
        self.assertIn("Optimized code response", results)
        metadata = results[-1]["__metadata__"]
        self.assertEqual(len(metadata["sources"]), 1)
        self.assertEqual(metadata["sources"][0]["source"], "algo1.md")

    @patch("src.chain.rerank_documents")
    def test_algorithm_related_question_passes(self, mock_rerank):
        # Setup mock reranker
        mock_rerank.return_value = [
            Document(page_content="Mock binary search tree content", metadata={"source": "bst.md", "category": "7. 算法题库", "reranker_score": 0.88})
        ]
        
        # Setup mock LLM that classifies as 'yes' and streams normal answer
        mock_llm = CustomFakeLLM(responses=["yes", "BST response chunk"])
        
        components = {
            "llm": mock_llm,
            "vectorstore": self.mock_vectorstore,
            "chat_history": self.chat_history,
        }
        
        # Act: Pass an algorithm-related question
        generator = algorithm_ask_stream(
            components=components,
            question="什么是红黑树",
            chat_history=self.chat_history
        )
        results = list(generator)
        
        # Verify: Normal RAG response is received
        self.assertIn("BST response chunk", results)
        metadata = results[-1]["__metadata__"]
        self.assertEqual(metadata["sources"][0]["source"], "bst.md")

    def test_non_algorithm_question_rejected(self):
        # Setup mock LLM that classifies as 'no'
        mock_llm = CustomFakeLLM(responses=["no"])
        
        components = {
            "llm": mock_llm,
            "vectorstore": self.mock_vectorstore,
            "chat_history": self.chat_history,
        }
        
        # Act: Pass an off-topic question
        generator = algorithm_ask_stream(
            components=components,
            question="计算机网络TCP和UDP有什么区别",
            chat_history=self.chat_history
        )
        results = list(generator)
        
        # Verify: Rejection text was yielded
        rejection_text = "我是您的算法面试教练，目前处于**算法刷题模式**。本模式仅支持解答算法、数据结构及代码 Debug 相关的问题。如果您有其他方向的面试疑问（如计算机网络、数据库或系统设计），请通过左侧边栏切换至**面试问答**模式提问。"
        self.assertIn(rejection_text, results)
        
        # Verify: No RAG retrieval occurred and metadata contains empty sources
        self.mock_vectorstore.similarity_search.assert_not_called()
        metadata = results[-1]["__metadata__"]
        self.assertEqual(metadata["sources"], [])
        self.assertEqual(metadata["context"], "")

    @patch("src.chain.rerank_documents")
    def test_classifier_exception_graceful_fallback(self, mock_rerank):
        # Setup classifier to raise exception on the check but succeed on answer
        mock_llm = CustomFakeLLM(
            responses=["BST response chunk"],
            should_fail=True
        )
        
        # Setup mock reranker
        mock_rerank.return_value = [
            Document(page_content="Mock binary search tree content", metadata={"source": "bst.md", "category": "7. 算法题库", "reranker_score": 0.88})
        ]
        
        components = {
            "llm": mock_llm,
            "vectorstore": self.mock_vectorstore,
            "chat_history": self.chat_history,
        }
        
        # Act: Pass question and assert it still executes normally via fallback
        generator = algorithm_ask_stream(
            components=components,
            question="什么是红黑树",
            chat_history=self.chat_history
        )
        results = list(generator)
        
        # Verify: Normal RAG response is received despite classification error
        self.assertIn("BST response chunk", results)
        metadata = results[-1]["__metadata__"]
        self.assertEqual(metadata["sources"][0]["source"], "bst.md")

    @patch("src.chain.rerank_documents")
    def test_substring_no_containing_words_are_not_rejected(self, mock_rerank):
        # Setup mock reranker
        mock_rerank.return_value = [
            Document(page_content="Mock binary search tree content", metadata={"source": "bst.md", "category": "7. 算法题库", "reranker_score": 0.88})
        ]
        
        # Setup mock LLM that classifies with sentences containing "node" and "not" but no separate "no"
        # Since it does NOT contain standalone "no", it should be allowed as algorithm related.
        mock_llm = CustomFakeLLM(responses=["this is a tree node query, not off-topic", "BST response chunk"])
        
        components = {
            "llm": mock_llm,
            "vectorstore": self.mock_vectorstore,
            "chat_history": self.chat_history,
        }
        
        # Act: Pass question
        generator = algorithm_ask_stream(
            components=components,
            question="什么是红黑树",
            chat_history=self.chat_history
        )
        results = list(generator)
        
        # Verify: Normal RAG response is received and NOT rejected
        self.assertIn("BST response chunk", results)
        metadata = results[-1]["__metadata__"]
        self.assertEqual(metadata["sources"][0]["source"], "bst.md")

if __name__ == "__main__":
    unittest.main()
