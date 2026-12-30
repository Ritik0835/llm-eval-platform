"""Run inside the target image. Exercise retrieval without calling Groq."""
import sys
from pathlib import Path


sys.path.insert(0, str(Path.cwd()))
from src import api  # noqa: E402


def main():
    question = "How do I declare an optional query parameter in FastAPI?"
    ranked = api.rerank_scored(question, api.hybrid_search(question, 20))
    if len(ranked) < api.TOP_K or any(k not in api.CHUNKS for k, _ in ranked[:api.TOP_K]):
        raise SystemExit("Insufficient usable chunks")
    print(f"Retrieval passed: {len(ranked)} ranked, {api.TOP_K} available for generation")
    peak = Path("/sys/fs/cgroup/memory.peak")
    if peak.is_file() and peak.read_text().strip().isdigit():
        print(f"Container peak: {int(peak.read_text()) / 2**20:.1f} MiB")


if __name__ == "__main__":
    main()
