"""
向量数据库客户端
用于代码语义检索、知识图谱管理、上下文增强
"""

import logging
from dataclasses import dataclass
from typing import Optional

import pinecone
from openai import AsyncOpenAI

from nexusai.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """检索结果"""
    id: str
    content: str
    score: float
    metadata: dict


class VectorStore:
    """
    向量数据库客户端
    - 代码语义检索（RAG）
    - 知识图谱存储
    - 上下文增强
    """

    def __init__(self):
        self._embedding_client = AsyncOpenAI(
            api_key=settings.vector_store.embedding_api_key,
        )
        self._index = None
        self._dimension = settings.vector_store.dimension

    async def initialize(self):
        """初始化 Pinecone 索引"""
        pinecone.init(
            api_key=settings.vector_store.api_key,
            environment=settings.vector_store.environment,
        )

        # 如果索引不存在则创建
        existing = pinecone.list_indexes()
        if settings.vector_store.index_name not in existing:
            pinecone.create_index(
                name=settings.vector_store.index_name,
                dimension=self._dimension,
                metric=settings.vector_store.metric,
            )
            logger.info(f"Created index: {settings.vector_store.index_name}")

        self._index = pinecone.Index(settings.vector_store.index_name)
        logger.info("VectorStore initialized")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """生成文本嵌入向量"""
        response = await self._embedding_client.embeddings.create(
            model=settings.vector_store.embedding_model,
            input=texts,
        )
        return [item.embedding for item in response.data]

    async def upsert(
        self,
        ids: list[str],
        texts: list[str],
        metadatas: Optional[list[dict]] = None,
    ):
        """插入或更新向量"""
        embeddings = await self.embed(texts)

        vectors = []
        for i, (id_, emb) in enumerate(zip(ids, embeddings)):
            metadata = metadatas[i] if metadatas else {}
            metadata["text"] = texts[i][:1000]  # 存储原文摘要
            vectors.append((id_, emb, metadata))

        # 分批 upsert（Pinecone 限制每批 1000 条）
        batch_size = 500
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self._index.upsert(vectors=batch)

        logger.info(f"Upserted {len(vectors)} vectors")

    async def query(
        self,
        text: str,
        top_k: int = 10,
        filter_dict: Optional[dict] = None,
        namespace: str = "",
    ) -> list[SearchResult]:
        """语义检索"""
        query_embedding = await self.embed([text])

        kwargs = {
            "vector": query_embedding[0],
            "top_k": top_k,
            "include_metadata": True,
        }
        if filter_dict:
            kwargs["filter"] = filter_dict
        if namespace:
            kwargs["namespace"] = namespace

        results = self._index.query(**kwargs)

        search_results = []
        for match in results.matches:
            search_results.append(SearchResult(
                id=match.id,
                content=match.metadata.get("text", ""),
                score=match.score,
                metadata=match.metadata,
            ))

        return search_results

    async def delete(self, ids: list[str], namespace: str = ""):
        """删除向量"""
        kwargs = {"ids": ids}
        if namespace:
            kwargs["namespace"] = namespace
        self._index.delete(**kwargs)
        logger.info(f"Deleted {len(ids)} vectors")

    async def get_stats(self) -> dict:
        """获取索引统计"""
        stats = self._index.describe_index_stats()
        return {
            "total_vector_count": stats.total_vector_count,
            "dimension": stats.dimension,
            "namespaces": {
                ns: {"vector_count": info.vector_count}
                for ns, info in stats.namespaces.items()
            },
        }
