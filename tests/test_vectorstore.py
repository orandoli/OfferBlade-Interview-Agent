import unittest
from unittest.mock import Mock, patch

from langchain_core.documents import Document


class VectorstoreHelperTests(unittest.TestCase):
    def test_payload_to_document_preserves_content_and_metadata(self):
        from src.vectorstore import payload_to_document

        payload = {
            "page_content": "B+ tree interview notes",
            "metadata": {"source": "mysql.md", "category": "database"},
        }

        doc = payload_to_document(payload)

        self.assertIsInstance(doc, Document)
        self.assertEqual(doc.page_content, "B+ tree interview notes")
        self.assertEqual(doc.metadata["source"], "mysql.md")
        self.assertEqual(doc.metadata["category"], "database")

    def test_list_categories_sorts_unique_non_empty_categories(self):
        from src.vectorstore import list_categories

        docs = [
            Document(page_content="a", metadata={"category": "Java"}),
            Document(page_content="b", metadata={"category": "数据库"}),
            Document(page_content="c", metadata={"category": "Java"}),
            Document(page_content="d", metadata={}),
        ]

        with patch("src.vectorstore.scroll_documents", return_value=docs):
            self.assertEqual(list_categories(), ["Java", "数据库"])

    def test_delete_collection_ignores_missing_collection(self):
        from src.vectorstore import delete_collection

        client = Mock()
        client.collection_exists.return_value = False

        delete_collection(client=client, collection_name="offerblade_knowledge")

        client.delete_collection.assert_not_called()

    def test_delete_collection_reports_qdrant_errors(self):
        from src.vectorstore import delete_collection

        client = Mock()
        client.collection_exists.side_effect = OSError("connection refused")

        with self.assertRaisesRegex(ValueError, "Qdrant 操作失败"):
            delete_collection(client=client, collection_name="offerblade_knowledge")


if __name__ == "__main__":
    unittest.main()
