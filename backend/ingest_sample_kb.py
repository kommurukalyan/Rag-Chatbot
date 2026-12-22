from pathlib import Path

from backend.ingestion import ALLOWED, load_and_chunk
from backend.vectorstore import kb

folder = Path(__file__).parent / "data" / "sample_kb"
for f in sorted(folder.iterdir()):
    if f.suffix.lower() in ALLOWED:
        n = kb.add(load_and_chunk(f), source=f.name)
        print(f"Indexed {f.name}: {n} chunks")
print("Total chunks in KB:", kb.count())