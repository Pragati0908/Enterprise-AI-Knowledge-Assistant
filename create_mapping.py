
import csv
from pathlib import Path

output_dir = Path("project_docs")
output_dir.mkdir(exist_ok=True)

mapping = [
    ["Module", "Project 1 Status", "Project 2 Requirement", "Action"],
    ["Document Upload", "Existing", "Reuse", "Reuse existing API"],
    ["PDF/DOCX/PPTX/XLSX Parsing", "Existing", "Enhance", "Extend metadata extraction"],
    ["OCR", "Existing", "Reuse and enhance", "Reuse existing OCR"],
    ["Chunking", "Existing", "Enhance", "Preserve source traceability"],
    ["Embeddings", "Existing", "Enhance", "Reuse embedding pipeline"],
    ["FAISS Vector Search", "Existing", "Enhance", "Add hybrid retrieval"],
    ["RAG Pipeline", "Existing", "Enhance", "Add reranking and query rewriting"],
    ["Authentication", "Existing", "Enhance", "Extend role-based access"],
    ["Document Comparison", "New", "Develop", "Create comparison engine"],
    ["Schema-Based Extraction", "Partially existing", "Enhance", "Add reusable JSON schemas"],
    ["Risk Detection", "New", "Develop", "Create risk engine"],
    ["AI Verification", "New", "Develop", "Create evidence verification"],
    ["Document Agent", "New", "Develop", "Create specialised agent"],
    ["Retrieval Agent", "New", "Develop", "Create specialised agent"],
    ["Analysis Agent", "New", "Develop", "Create specialised agent"],
    ["Risk Agent", "New", "Develop", "Create specialised agent"],
    ["Verification Agent", "New", "Develop", "Create specialised agent"],
    ["Report Agent", "New", "Develop", "Create specialised agent"],
    ["Human Review", "New", "Develop", "Add approval workflow"],
    ["Audit Trail", "Partially existing", "Enhance", "Track decisions and actions"],
    ["Power BI", "Existing", "Enhance", "Create decision dashboard"],
    ["AI Evaluation", "Partially existing tests", "Develop", "Create AI quality benchmarks"],
]

file_path = output_dir / "existing_vs_new_mapping.csv"

with file_path.open("w", newline="", encoding="utf-8-sig") as file:
    writer = csv.writer(file)
    writer.writerows(mapping)

print("Mapping created:", file_path.resolve())
print("Total mapped modules:", len(mapping) - 1)
