"""Entry point for later verified document-to-PostgreSQL imports.

Do not blindly ingest every PDF/text chunk as a database row. Extract facts,
validate them against an authoritative source, then call the relevant service
or insert through a reviewed import script.
"""

from sqlalchemy.orm import Session


def import_verified_public_facts(db: Session, facts: list[dict]) -> int:
    """Placeholder contract for a reviewed importer.

    Each fact must include an allowlisted entity type, validated fields and
    source_id. This deliberately refuses unknown entity types.
    """
    allowed = {"department", "programme", "faculty", "facility", "faq", "cutoff"}
    count = 0
    for fact in facts:
        if fact.get("entity_type") not in allowed:
            raise ValueError(f"Unsupported public entity type: {fact.get('entity_type')!r}")
        if not fact.get("source_id"):
            raise ValueError("Every imported public fact must include source_id.")
        # Entity-specific insert logic is intentionally not guessed here.
        # Implement after the fact-extraction format has been reviewed.
        count += 1
    return count
