"""RAG 向量存储服务"""

import os
import socket
from urllib.parse import urlparse
from typing import List, Optional

_local_files_only_bootstrap = os.getenv("RAG_LOCAL_FILES_ONLY", "0").lower() in (
    "1",
    "true",
    "yes",
)
if _local_files_only_bootstrap:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 数据存储路径
DATA_DIR = os.getenv("RAG_DATA_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data"
)
CHROMA_DIR = os.getenv("RAG_CHROMA_DIR") or os.path.join(DATA_DIR, "chroma_db")

# 确保目录存在
os.makedirs(CHROMA_DIR, exist_ok=True)


class KnowledgeBaseUnavailableError(RuntimeError):
    pass


class VectorStoreService:
    """向量存储服务 - 管理文档的向量化存储和检索"""

    _instance = None
    _embeddings = None
    _vectorstore = None
    _init_error: Optional[str] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        pass

    def _ensure_initialized(self) -> None:
        if self._init_error:
            raise KnowledgeBaseUnavailableError(self._init_error)

        hf_endpoint = (
            os.getenv("HF_ENDPOINT")
            or os.getenv("HUGGINGFACE_HUB_BASE_URL")
            or "https://huggingface.co"
        )
        parsed_endpoint = urlparse(hf_endpoint)
        hf_host = parsed_endpoint.hostname or "huggingface.co"
        hf_port = parsed_endpoint.port or (80 if parsed_endpoint.scheme == "http" else 443)

        model_name = os.getenv(
            "RAG_EMBEDDING_MODEL",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        )
        device = os.getenv("RAG_EMBEDDING_DEVICE", "cpu")
        local_files_only = os.getenv("RAG_LOCAL_FILES_ONLY", "0").lower() in (
            "1",
            "true",
            "yes",
        )

        if not local_files_only:
            try:
                with socket.create_connection((hf_host, hf_port), timeout=3):
                    pass
            except Exception:
                self._init_error = (
                    f"无法连接 {hf_host}，知识库嵌入模型可能无法在线下载。"
                    "可临时关闭前端“使用知识库”，或配置 RAG_LOCAL_FILES_ONLY=1 并提前缓存模型后重启后端，"
                    "或配置 HF_ENDPOINT 使用镜像站。"
                )
                raise KnowledgeBaseUnavailableError(self._init_error)

        if self._embeddings is None:
            try:
                model_kwargs = {"device": device}
                if local_files_only:
                    model_kwargs["local_files_only"] = True

                self._embeddings = HuggingFaceEmbeddings(
                    model_name=model_name,
                    model_kwargs=model_kwargs,
                    encode_kwargs={"normalize_embeddings": True},
                )
            except Exception as e:
                self._init_error = (
                    f"知识库嵌入模型初始化失败（可能无法连接 {hf_host} 或本地缓存不存在）。"
                    "可临时关闭前端“使用知识库”，或配置 RAG_LOCAL_FILES_ONLY=1 并提前缓存模型，"
                    "或配置 HF_ENDPOINT 使用镜像站。"
                    f" 原始错误: {e}"
                )
                raise KnowledgeBaseUnavailableError(self._init_error)

        if self._vectorstore is None:
            try:
                self._vectorstore = Chroma(
                    collection_name="knowledge_base",
                    embedding_function=self._embeddings,
                    persist_directory=CHROMA_DIR,
                )
            except Exception as e:
                self._init_error = f"知识库向量库初始化失败: {e}"
                raise KnowledgeBaseUnavailableError(self._init_error)

    @property
    def vectorstore(self) -> Chroma:
        self._ensure_initialized()
        return self._vectorstore

    def add_documents(self, documents: List[Document]) -> List[str]:
        """添加文档到向量存储

        Args:
            documents: 文档列表

        Returns:
            添加的文档ID列表
        """
        self._ensure_initialized()
        # 文本分割
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""],
        )

        split_docs = text_splitter.split_documents(documents)

        # 添加到向量存储
        ids = self._vectorstore.add_documents(split_docs)

        return ids

    def similarity_search(self, query: str, k: int = 4) -> List[Document]:
        """相似度搜索

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            相关文档列表
        """
        self._ensure_initialized()
        return self._vectorstore.similarity_search(query, k=k)

    def similarity_search_with_score(self, query: str, k: int = 4) -> List[tuple]:
        """带分数的相似度搜索

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            (文档, 分数) 元组列表
        """
        self._ensure_initialized()
        return self._vectorstore.similarity_search_with_score(query, k=k)

    def get_retriever(self, k: int = 4):
        """获取检索器"""
        self._ensure_initialized()
        return self._vectorstore.as_retriever(search_kwargs={"k": k})

    def get_collection_stats(self) -> dict:
        """获取集合统计信息"""
        self._ensure_initialized()
        collection = self._vectorstore._collection
        return {"count": collection.count(), "name": collection.name}

    def clear_collection(self):
        """清空集合"""
        self._ensure_initialized()
        self._vectorstore._collection.delete(where={})


# 单例实例
vector_store_service = VectorStoreService()
