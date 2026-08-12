import unittest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from src.chain import generate_knowledge_summary
from src.api import app


class KnowledgeSummaryTests(unittest.TestCase):
    @patch("src.chain._rewrite_query")
    @patch("src.chain.rerank_documents")
    def test_generate_knowledge_summary_parses_json_output(
        self, mock_rerank, mock_rewrite
    ):
        mock_rewrite.return_value = "Redis high performance reasons"
        
        # Mocking top_docs
        mock_doc = Mock()
        mock_doc.page_content = "Redis is an in-memory database using single-threaded epoll."
        mock_doc.metadata = {"source": "redis.md", "category": "数据库"}
        mock_rerank.return_value = [mock_doc]
        
        # Mocking LLM to return AIMessage when invoked or called
        mock_llm = Mock()
        message = AIMessage(content="""
        {
          "core_points": ["In-memory operation", "Single-threaded model", "I/O multiplexing"],
          "related_topics": ["epoll", "Event Loop"],
          "difficulty_analysis": "High frequency, medium difficulty.",
          "study_suggestion": "Understand select/poll/epoll comparison."
        }
        """)
        mock_llm.return_value = message
        mock_llm.invoke.return_value = message
        
        components = {
            "llm": mock_llm,
            "retriever": Mock(),
            "vectorstore": Mock(),
            "bm25_retriever": None,
        }
        
        result = generate_knowledge_summary(components, "Redis why fast", category="数据库")
        
        self.assertEqual(len(result["core_points"]), 3)
        self.assertEqual(result["core_points"][0], "In-memory operation")
        self.assertEqual(result["related_topics"][0], "epoll")
        self.assertEqual(result["difficulty_analysis"], "High frequency, medium difficulty.")
        self.assertEqual(result["study_suggestion"], "Understand select/poll/epoll comparison.")

    @patch("src.chain._rewrite_query")
    @patch("src.chain.rerank_documents")
    def test_generate_knowledge_summary_fallback_on_parse_error(
        self, mock_rerank, mock_rewrite
    ):
        mock_rewrite.return_value = "invalid query"
        mock_rerank.return_value = []
        
        mock_llm = Mock()
        message = AIMessage(content="non-json string output")
        mock_llm.return_value = message
        mock_llm.invoke.return_value = message
        
        components = {
            "llm": mock_llm,
            "retriever": Mock(),
            "vectorstore": Mock(),
            "bm25_retriever": None,
        }
        
        result = generate_knowledge_summary(components, "some question", category="数据库")
        
        self.assertTrue("core_points" in result)
        self.assertTrue("related_topics" in result)
        self.assertEqual(result["related_topics"], ["数据库"])

    @patch("src.api.components")
    def test_api_knowledge_summary_endpoint(self, mock_components):
        # Setup mock components in API
        mock_vectorstore = Mock()
        mock_retriever = Mock()
        mock_llm = Mock()
        
        mock_components.__getitem__.side_effect = lambda k: {
            "llm": mock_llm,
            "retriever": mock_retriever,
            "vectorstore": mock_vectorstore,
        }.get(k)
        mock_components.__bool__.return_value = True
        mock_components.__contains__.side_effect = lambda k: k in ["llm", "retriever", "vectorstore"]
        
        client = TestClient(app)
        
        # Mock the generate_knowledge_summary function called inside api.py
        with patch("src.api.generate_knowledge_summary") as mock_generate:
            mock_generate.return_value = {
                "core_points": ["Point A"],
                "related_topics": ["Topic B"],
                "difficulty_analysis": "Easy",
                "study_suggestion": "Read docs"
            }
            
            response = client.post(
                "/api/knowledge/summary",
                json={"question": "What is TCP?", "category": "计算机基础"}
            )
            
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["core_points"], ["Point A"])
            self.assertEqual(data["related_topics"], ["Topic B"])
            self.assertEqual(data["difficulty_analysis"], "Easy")


if __name__ == "__main__":
    unittest.main()
