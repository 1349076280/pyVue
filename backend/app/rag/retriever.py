"""RAG 检索服务"""

from typing import Any, Dict, List

from app.rag.vector_store import KnowledgeBaseUnavailableError, vector_store_service


class RAGService:
    """RAG 检索增强服务"""

    def __init__(self):
        self.vector_store = vector_store_service

    def retrieve(self, query: str, k: int = 4) -> List[Dict[str, Any]]:
        """检索相关文档

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            检索结果列表
        """
        try:
            docs_with_scores = self.vector_store.similarity_search_with_score(
                query, k=k
            )
        except KnowledgeBaseUnavailableError:
            return []

        results = []
        for doc, score in docs_with_scores:
            results.append(
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": float(score),
                }
            )

        return results

    def format_context(self, query: str, k: int = 4) -> str:
        """格式化检索上下文

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            格式化的上下文字符串
        """
        results = self.retrieve(query, k)

        if not results:
            return ""

        context_parts = ["【知识库检索结果】\n"]

        for i, result in enumerate(results, 1):
            source = result["metadata"].get("source", "未知来源")
            content = result["content"]
            score = result["score"]

            context_parts.append(f"[{i}] 来源: {source} (相关度: {1-score:.2f})")
            context_parts.append(f"{content}\n")

        return "\n".join(context_parts)

    def has_relevant_documents(self, query: str, threshold: float = 0.5) -> bool:
        """检查是否有相关文档

        Args:
            query: 查询文本
            threshold: 相关度阈值

        Returns:
            是否存在相关文档
        """
        results = self.retrieve(query, k=1)

        if not results:
            return False

        # ChromaDB 返回的是距离，越小越相关
        return results[0]["score"] < threshold


# 单例实例
rag_service = RAGService()
