
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import text

# --------------------------------------------------
# Project paths and imports
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.connection import engine
import chromadb


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BATCH_SIZE = 200
EMBEDDING_DIMENSION = 384


# --------------------------------------------------
# Validation helpers
# --------------------------------------------------

def validate_optional_string(
    metadata: dict[str, Any],
    field: str,
    document_id: str,
    max_length: int,
) -> str | None:

    value = metadata.get(field)

    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(
            f"Invalid {field} value in document: {document_id}"
        )

    if len(value) > max_length:
        raise ValueError(
            f"{field} exceeds {max_length} characters: {document_id}"
        )

    return value


def validate_optional_integer(
    metadata: dict[str, Any],
    field: str,
    document_id: str,
) -> int | None:

    value = metadata.get(field)

    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            f"Invalid {field} value in document: {document_id}"
        )

    return value


def prepare_embedding(
    embedding: Any,
    document_id: str,
) -> str:

    if embedding is None:
        raise ValueError(
            f"Missing embedding: {document_id}"
        )

    # Supports both NumPy arrays and ordinary sequences.
    values = [float(value) for value in embedding]

    if len(values) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"received {len(values)}: {document_id}"
        )

    if not all(math.isfinite(value) for value in values):
        raise ValueError(
            f"Non-finite embedding value: {document_id}"
        )

    return "[" + ",".join(str(value) for value in values) + "]"


# --------------------------------------------------
# Main migration
# --------------------------------------------------

def main() -> None:

    print("\n[MIGRATION] Starting ChromaDB to PostgreSQL migration.")

    # Step 1: Read ChromaDB
    print("[MIGRATION] Connecting to ChromaDB...")

    project_root = Path(__file__).resolve().parents[1]
    chroma_path = project_root / "vectorstore"

    client = chromadb.PersistentClient(
        path=str(chroma_path)
    )

    collection = client.get_collection(
        name="rec_knowledge"
    )

    result = collection.get(
        include=["documents", "metadatas", "embeddings"]
    )

    ids = result["ids"]
    documents = result["documents"]
    metadatas = result["metadatas"]
    embeddings = result["embeddings"]

    # Step 2: Validate returned arrays
    if documents is None:
        raise RuntimeError("ChromaDB returned no documents.")

    if metadatas is None:
        raise RuntimeError("ChromaDB returned no metadata.")

    if embeddings is None:
        raise RuntimeError("ChromaDB returned no embeddings.")

    total = len(ids)

    if total == 0:
        raise RuntimeError("ChromaDB collection is empty.")

    if not (
        len(documents)
        == len(metadatas)
        == len(embeddings)
        == total
    ):
        raise RuntimeError(
            "ChromaDB result arrays have different lengths."
        )

    if len(set(ids)) != total:
        raise RuntimeError(
            "Duplicate document IDs found in ChromaDB."
        )

    print(f"[MIGRATION] Source records: {total}")

    # Step 3: Prepare and validate records
    records: list[dict[str, Any]] = []

    for index in range(total):

        document_id = ids[index]
        content = documents[index]
        metadata = metadatas[index]
        embedding = embeddings[index]

        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                f"Invalid document content: {document_id}"
            )

        if not isinstance(metadata, dict):
            raise ValueError(
                f"Invalid metadata: {document_id}"
            )

        if not isinstance(document_id, str) or len(document_id) > 64:
            raise ValueError(
                f"Invalid document ID: {document_id}"
            )

        source_value = validate_optional_string(
            metadata, "source", document_id, 500
        )

        file_value = validate_optional_string(
            metadata, "file", document_id, 500
        )

        source_type_value = validate_optional_string(
            metadata, "source_type", document_id, 50
        )

        page_value = validate_optional_integer(
            metadata, "page", document_id
        )

        chunk_value = validate_optional_integer(
            metadata, "chunk", document_id
        )

        embedding_value = prepare_embedding(
            embedding, document_id
        )

        try:
            metadata_json = json.dumps(
                metadata,
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid JSON metadata: {document_id}"
            ) from exc

        records.append({
            "id": document_id,
            "content": content,
            "embedding": embedding_value,
            "metadata": metadata_json,
            "source": source_value,
            "file": file_value,
            "source_type": source_type_value,
            "page": page_value,
            "chunk": chunk_value,
        })

    print(
        f"[MIGRATION] Successfully validated "
        f"{len(records)} records."
    )

    # Step 4: Prepare PostgreSQL insert
    insert_sql = text("""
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
        ON CONFLICT (id) DO UPDATE SET
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding,
            metadata = EXCLUDED.metadata,
            source = EXCLUDED.source,
            file = EXCLUDED.file,
            source_type = EXCLUDED.source_type,
            page = EXCLUDED.page,
            chunk = EXCLUDED.chunk
    """)

    expected_ids = set(ids)

    # Step 5: Insert all records in one transaction
    print("[MIGRATION] Connecting to PostgreSQL...")

    with engine.begin() as connection:

        existing_ids = set(
            connection.execute(
                text("""
                    SELECT id
                    FROM public.document_chunks
                """)
            ).scalars().all()
        )

        unexpected_ids = existing_ids - expected_ids

        if unexpected_ids:
            raise RuntimeError(
                f"Found {len(unexpected_ids)} unexpected "
                "PostgreSQL IDs. Migration stopped."
            )

        print(
            "[MIGRATION] Existing matching records: "
            f"{len(existing_ids)}"
        )

        # Batch insertion
        for start in range(0, total, BATCH_SIZE):

            batch = records[start:start + BATCH_SIZE]

            connection.execute(insert_sql, batch)

            completed = min(start + len(batch), total)

            print(
                f"[MIGRATION] Processed "
                f"{completed}/{total}"
            )

        # Step 6: Verify destination IDs
        destination_ids = set(
            connection.execute(
                text("""
                    SELECT id
                    FROM public.document_chunks
                """)
            ).scalars().all()
        )

        if destination_ids != expected_ids:
            raise RuntimeError(
                "PostgreSQL ID verification failed. "
                "Transaction will be rolled back."
            )

        destination_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM public.document_chunks
            """)
        ).scalar_one()

        if destination_count != total:
            raise RuntimeError(
                f"Record count mismatch: expected {total}, "
                f"received {destination_count}."
            )

        print("[MIGRATION] All IDs and record counts verified.")

    # Step 7: Transaction committed
    print("\n[MIGRATION] Migration completed successfully.")
    print(f"[MIGRATION] Source records: {total}")
    print(f"[MIGRATION] Destination records: {destination_count}")
    print("[MIGRATION] Original ChromaDB data remains unchanged.")


# --------------------------------------------------
# Entry point
# --------------------------------------------------

if __name__ == "__main__":

    try:
        main()

    except Exception as exc:
        print(f"\n[MIGRATION ERROR] {exc}")
        raise

    finally:
        engine.dispose()
