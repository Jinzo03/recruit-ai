"""Usage: python scripts/extract.py cv data/cvs/me.pdf | python scripts/extract.py job data/offers/offer.pdf"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recruit.extraction import analyze_cv, analyze_job  # noqa: E402
from recruit.parsing import read_document  # noqa: E402

if __name__ == "__main__":
    kind, path = sys.argv[1], sys.argv[2]
    text = read_document(path)
    profile = analyze_cv(text) if kind == "cv" else analyze_job(text)
    print(profile.model_dump_json(indent=2))
