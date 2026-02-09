from __future__ import annotations

from typing import Any, List

from ..models import KnowledgeBase
from .embeddings import generate_embedding

from pgvector.django import CosineDistance


def search_knowledge_base(query: str, *, top_k: int = 3) -> List[dict[str, Any]]:
    embedding = generate_embedding(query)
    if embedding is None:
        return []

    docs = (
        KnowledgeBase.objects.annotate(distance=CosineDistance("embedding", embedding))
        .order_by("distance")[:top_k]
    )
    results = []
    for doc in docs:
        results.append(
            {
                "id": doc.id,
                "title": doc.title,
                "content": doc.content,
                "source": doc.source,
            }
        )
    return results
