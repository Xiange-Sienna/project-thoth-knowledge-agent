"""One-time script: generate and store embeddings for knowledge entries that have none.

Usage:
    python backfill_embeddings.py           # fix all statuses
    python backfill_embeddings.py approved  # fix only approved entries
"""

from __future__ import annotations

import sys

import ai
import db
from config import get_settings


def backfill(status_filter: str | None = None) -> None:
    settings = get_settings()
    rows = db.list_knowledge_entries(status_filter)

    targets = [r for r in rows if not r.get("embedding")]
    print(f"Found {len(rows)} entries total, {len(targets)} missing embeddings.")

    if not targets:
        print("Nothing to do.")
        return

    for r in targets:
        entry_id = r["entry_id"]
        topic = r.get("topic", "")
        content = r.get("content", "")
        text = f"{topic}\n{content}"

        print(f"  Embedding {entry_id} ({topic[:40]})...", end=" ", flush=True)
        embedding = ai.embed(text, settings=settings)

        db._sb().table("knowledge_entries").update(
            {"embedding": embedding}
        ).eq("entry_id", entry_id).execute()

        print("done")

    print(f"\nBackfill complete: {len(targets)} entries updated.")


if __name__ == "__main__":
    status_filter = sys.argv[1] if len(sys.argv) > 1 else None
    backfill(status_filter)
