
from __future__ import annotations

import json
import math
from typing import Any

from sqlalchemy import text

from app.database.connection import engine


class VectorStore:
    """
    PostgreSQL + pgvector vector store for the REC
    institutional knowledge base.
    """

    EMBEDDING_DIMENSION = 384

    def __init__(
        self,
        persist_directory: str | None = None,
        collection_name: str = "rec_knowledge",
    ):
        # Retain constructor arguments for compatibility.
        # PostgreSQL uses the configured database connection.
        self.collection_name = collection_name

        print(
            "[VECTORSTORE] Using PostgreSQL + pgvector."
        )

    @staticmethod
    def _prepare_embedding(
        embedding: list[float],
    ) -> str:
        if len(embedding) != VectorStore.EMBEDDING_DIMENSION:
            raise ValueError(
                "Expected 384-dimensional embedding."
            )

        values = [float(value) for value in embedding]

        if not all(math.isfinite(value) for value in values):
            raise ValueError(
                "Embedding contains non-finite values."
            )

        return "[" + ",".join(
            str(value) for value in values
        ) + "]"

    def add_documents(
        self,
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
        ids: list[str],
    ) -> None:
        """
        Insert or update document chunks in PostgreSQL.
        """

        total = len(documents)

        if not (
            len(embeddings)
            == len(metadatas)
            == len(ids)
            == total
        ):
            raise ValueError(
                "Documents, embeddings, metadata and IDs "
                "must have equal lengths."
            )

        records = []

        for document, embedding, metadata, document_id in zip(
            documents,
            embeddings,
            metadatas,
            ids,
        ):
            if not isinstance(document, str) or not document.strip():
                raise ValueError(
                    f"Invalid document content: {document_id}"
                )

            if not isinstance(document_id, str) or not document_id:
                raise ValueError("Document ID must be a non-empty string.")

            if len(document_id) > 64:
                raise ValueError(
                    f"Document ID exceeds 64 characters: {document_id}"
                )

            if not isinstance(metadata, dict):
                raise ValueError(
                    f"Invalid metadata: {document_id}"
                )

            records.append(
                {
                    "id": document_id,
                    "content": document,
                    "embedding": self._prepare_embedding(embedding),
                    "metadata": json.dumps(
                        metadata,
                        ensure_ascii=False,
                        allow_nan=False,
                    ),
                    "source": metadata.get("source"),
                    "file": metadata.get("file"),
                    "source_type": metadata.get("source_type"),
                    "page": metadata.get("page"),
                    "chunk": metadata.get("chunk"),
                }
            )

        if not records:
            return

        insert_sql = text(
            """
            INSERT INTO public.document_chunks (
                id,
                content,
                embedding,
                metadata,
                source,
                file,
                source_type,
                page,
                chunk
            )
            VALUES (
                :id,
                :content,
                CAST(:embedding AS vector(384)),
                CAST(:metadata AS jsonb),
                :source,
                :file,
                :source_type,
                :page,
                :chunk
            )
            ON CONFLICT (id)
            DO UPDATE SET
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                metadata = EXCLUDED.metadata,
                source = EXCLUDED.source,
                file = EXCLUDED.file,
                source_type = EXCLUDED.source_type,
                page = EXCLUDED.page,
                chunk = EXCLUDED.chunk
            """
        )

        with engine.begin() as connection:
            connection.execute(
                insert_sql,
                records,
            )

        print(
            f"[VECTORSTORE] Stored {total} document chunks."
        )

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
    ) -> dict[str, Any]:
        """
        Retrieve documents using cosine distance.
        Returns a ChromaDB-compatible result structure.
        """

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        embedding_value = self._prepare_embedding(
            query_embedding
        )

        search_sql = text(
            """
            SELECT
                id,
                content,
                metadata,
                embedding <=> CAST(:embedding AS vector(384))
                    AS distance
            FROM public.document_chunks
            ORDER BY distance ASC, id ASC
            LIMIT :top_k
            """
        )

        with engine.connect() as connection:
            rows = connection.execute(
                search_sql,
                {
                    "embedding": embedding_value,
                    "top_k": top_k,
                },
            ).mappings().all()

        return {
            "ids": [
                [row["id"] for row in rows]
            ],
            "documents": [
                [row["content"] for row in rows]
            ],
            "metadatas": [
                [row["metadata"] for row in rows]
            ],
            "distances": [
                [float(row["distance"]) for row in rows]
            ],
        }

    def count(self) -> int:
        """
        Return the number of indexed document chunks.
        """

        with engine.connect() as connection:
            return connection.execute(
                text(
                    "SELECT COUNT(*) FROM public.document_chunks"
                )
            ).scalar_one()

    def reset(self) -> None:
        """
        Delete only knowledge-base document chunks.
        Other application tables remain untouched.
        """

        print(
            "[VECTORSTORE] Resetting PostgreSQL document chunks."
        )

        with engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM public.document_chunks"
                )
            )

        print(
            "[VECTORSTORE] Reset complete."
        )
