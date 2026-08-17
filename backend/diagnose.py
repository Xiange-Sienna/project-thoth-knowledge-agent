import db, ai
from config import get_settings

settings = get_settings()

# Check count function
count = db.count_approved_knowledge_entries()
print(f"count_approved_knowledge_entries() = {count}")

# Check settings
print(f"query_max_distance = {settings.query_max_distance}")
print(f"query_top_k = {settings.query_top_k}")

rows = db.list_knowledge_entries("approved")
print(f"\nApproved entries: {len(rows)}")
for r in rows:
    emb = r.get("embedding")
    emb_info = f"YES len={len(emb)}" if emb else "NULL"
    print(f"  ID={r['entry_id']} topic={r['topic']!r} embedding={emb_info}")

question = "what is merger?"
print(f"\nTesting query: {question!r}")
embedding = ai.embed(question, settings=settings)
print(f"Query embedding length: {len(embedding)}")

for dist in [0.4, 0.6, 1.0, 1.5, 2.0]:
    try:
        hits = db.search_approved_knowledge(embedding, match_count=5, max_distance=dist)
        print(f"max_distance={dist}: {len(hits)} hits")
        for h in hits:
            print(f"  topic={h.get('topic')!r} distance={h.get('distance')}")
    except Exception as e:
        print(f"max_distance={dist}: ERROR - {e}")
