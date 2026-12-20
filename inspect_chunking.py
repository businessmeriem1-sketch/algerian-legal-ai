import json
from pathlib import Path

p = Path.home() / "Desktop/master2/nlpproject " / "Algerian_Legal_AI_MVP_Pipeline.ipynb"

if not p.exists():
    raise SystemExit(f"Notebook not found: {p}")

nb = json.loads(p.read_text(encoding="utf-8"))
out = []

for i, cell in enumerate(nb.get("cells", [])):
    if cell.get("cell_type") != "code":
        continue

    src = "".join(cell.get("source", []))
    low = src.lower()

    keys = [
        "chunking_v4_1", "legal_chunks_v4_1",
        "chunk_text", "source_pages", "part_index",
        "unit_type", "table", "article_number"
    ]

    if any(k in low for k in keys):
        out.append(
            f"\n{'='*80}\nCELL INDEX: {i}\n"
            f"{'='*80}\n{src}\n"
        )

report = Path("reports")
report.mkdir(exist_ok=True)

dest = report / "chunking_source_inspection.txt"
dest.write_text("\n".join(out), encoding="utf-8")

print("Notebook cells:", len(nb.get("cells", [])))
print("Relevant code cells:", len(out))
print("Report:", dest.resolve())
print("Report size:", dest.stat().st_size, "bytes")

