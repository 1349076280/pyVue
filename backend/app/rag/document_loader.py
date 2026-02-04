"""文档加载和处理服务"""

import os
import tempfile
from datetime import datetime, timezone
from typing import Dict, List, Optional

import anyio
from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.documents import Document

from app.rag.langextract_service import langextract_service


class DocumentProcessor:
    """文档处理器 - 支持多种格式的文档加载"""

    SUPPORTED_EXTENSIONS = {
        ".txt": "text",
        ".md": "text",
        ".pdf": "pdf",
        ".docx": "docx",
        ".doc": "docx",
    }

    @classmethod
    def get_supported_types(cls) -> List[str]:
        """获取支持的文件类型"""
        return list(cls.SUPPORTED_EXTENSIONS.keys())

    @classmethod
    async def load_from_bytes(
        cls, content: bytes, filename: str, extra_metadata: Optional[Dict] = None
    ) -> List[Document]:
        """从字节内容加载文档

        Args:
            content: 文件字节内容
            filename: 文件名

        Returns:
            文档列表
        """
        ext = os.path.splitext(filename)[1].lower()

        if ext not in cls.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"不支持的文件类型: {ext}，支持的类型: {list(cls.SUPPORTED_EXTENSIONS.keys())}"
            )

        # 创建临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:
            tmp_file.write(content)
            tmp_path = tmp_file.name

        try:
            documents = cls._load_file(tmp_path, ext)

            # 添加元数据
            for doc in documents:
                doc.metadata["source"] = filename
                doc.metadata["file_type"] = ext
                doc.metadata.setdefault(
                    "ingested_at", datetime.now(timezone.utc).isoformat()
                )
                if isinstance(extra_metadata, dict):
                    for k, v in extra_metadata.items():
                        if v is None:
                            continue
                        doc.metadata.setdefault(k, v)
                tags = await anyio.to_thread.run_sync(
                    langextract_service.extract_document_tags, doc.page_content
                )
                if isinstance(tags, dict):
                    if tags.get("keywords"):
                        doc.metadata["keywords"] = tags.get("keywords")
                    if tags.get("entities"):
                        doc.metadata["entities"] = tags.get("entities")

            return documents
        finally:
            # 清理临时文件
            os.unlink(tmp_path)

    @classmethod
    def _load_file(cls, file_path: str, ext: str) -> List[Document]:
        """加载文件

        Args:
            file_path: 文件路径
            ext: 文件扩展名

        Returns:
            文档列表
        """
        file_type = cls.SUPPORTED_EXTENSIONS.get(ext)

        if file_type == "text":
            loader = TextLoader(file_path, encoding="utf-8")
        elif file_type == "pdf":
            loader = PyPDFLoader(file_path)
        elif file_type == "docx":
            loader = Docx2txtLoader(file_path)
        else:
            raise ValueError(f"未知的文件类型: {ext}")

        return loader.load()

    @classmethod
    def create_document_from_text(cls, text: str, metadata: dict = None) -> Document:
        """从文本创建文档

        Args:
            text: 文本内容
            metadata: 元数据

        Returns:
            Document对象
        """
        md = dict(metadata or {})
        md.setdefault("ingested_at", datetime.now(timezone.utc).isoformat())
        md.setdefault("source", md.get("source") or "手动添加")
        return Document(page_content=text, metadata=md)


# 实例
document_processor = DocumentProcessor()
