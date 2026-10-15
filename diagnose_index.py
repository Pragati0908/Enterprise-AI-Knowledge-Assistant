import json
from pathlib import Path
from collections import Counter

import faiss


# ==============================================================
# SECTION 01 - CONFIGURATION AND FILE PATHS
# ==============================================================

root = Path("backend/vector_db")

index_path = root / "faiss.index"
metadata_path = root / "metadata.json"


# ==============================================================
# SECTION 02 - VERIFY REQUIRED FILES
# ==============================================================

print("FAISS index exists:", index_path.exists())
print("Metadata file exists:", metadata_path.exists())

if not index_path.exists() or not metadata_path.exists():
    raise SystemExit(
        "STOP: One or both required files are missing."
    )


# ==============================================================
# SECTION 03 - LOAD FAISS INDEX AND METADATA
# ==============================================================

index = faiss.read_index(str(index_path))

data = json.loads(
    metadata_path.read_text(encoding="utf-8")
)


# ==============================================================
# SECTION 04 - VALIDATE METADATA FORMAT
# ==============================================================

if isinstance(data, list):
    records = data

elif isinstance(data, dict):
    records = data.get("metadata", [])

else:
    raise SystemExit(
        "STOP: Unexpected metadata format."
    )


# ==============================================================
# SECTION 05 - DISPLAY INDEX AND METADATA COUNTS
# ==============================================================

print("\nFAISS vectors:", index.ntotal)
print("Metadata records:", len(records))
print("Metadata container:", type(data).__name__)


# ==============================================================
# SECTION 06 - DISPLAY FIRST FIVE METADATA RECORDS
# ==============================================================

print("\nFirst five metadata records:")

for record in records[:5]:
    print(record)


# ==============================================================
# SECTION 07 - DISPLAY LAST FIVE METADATA RECORDS
# ==============================================================

print("\nLast five metadata records:")

for record in records[-5:]:
    print(record)


# ==============================================================
# SECTION 08 - COUNT RECORDS PER DOCUMENT
# ==============================================================

print("\nRecords per document:")

print(
    dict(
        Counter(
            str(r.get("document", ""))
            for r in records
            if isinstance(r, dict)
        )
    )
)


# ==============================================================
# SECTION 09 - VERIFY SEQUENTIAL VECTOR IDS
# ==============================================================

print(
    "\nSequential vector IDs:",
    all(
        isinstance(record, dict)
        and record.get("vector_id") == i
        for i, record in enumerate(records)
    ),
)


# ==============================================================
# SECTION 10 - CHECK CHUNK LENGTH AND INDEX MISMATCHES
# ==============================================================

print("\nChunk length mismatches:")

for i, record in enumerate(records):

    # ----------------------------------------------------------
    # Validate Metadata Record
    # ----------------------------------------------------------

    if not isinstance(record, dict):
        print(i, "Invalid record")
        continue

    # ----------------------------------------------------------
    # Extract Chunk Metadata
    # ----------------------------------------------------------

    text = record.get("text", "")
    start = record.get("start_index")
    end = record.get("end_index")
    length = record.get("chunk_length")

    # ----------------------------------------------------------
    # Identify Length or Index Mismatches
    # ----------------------------------------------------------

    if (
        length != len(text)
        or (
            isinstance(start, int)
            and isinstance(end, int)
            and end - start != length
        )
    ):

        print(
            i,
            record.get("document"),
            record.get("chunk_id"),
            "stored length:",
            length,
            "actual length:",
            len(text),
            "start/end:",
            start,
            end,
        )