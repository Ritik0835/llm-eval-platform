"""Private JSON-lines worker. Launched in the pinned RAG environment."""
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path


def retrieve(question, retrieval, index, lookup):
    ids = retrieval.bm25_search(question, index, 8)
    if len(set(ids)) != 8:
        raise ValueError("Expected eight distinct BM25 hits")
    return [lookup[key] for key in ids]


def predict(question, chunks, generate):
    try:
        return dict(ok=True, **generate.answer_question(question, chunks))
    except generate.requests.RequestException as exc:
        response = exc.response
        status = response.status_code if response is not None else None
        delay = response.headers.get("Retry-After", "") if response is not None else ""
        return dict(ok=False, http_status=status, error=type(exc).__name__,
                    retry_after=int(delay) if delay.isdecimal() else None)


def main():
    sys.path.insert(0, str(Path.cwd()))
    from src import generate, retrieval
    if Path(retrieval.CHUNKS_PATH).resolve() != (Path.cwd() / "data/chunks.jsonl").resolve():
        raise SystemExit("Unexpected chunk source")
    chunks = retrieval.load_chunks(retrieval.CHUNKS_PATH)
    index = retrieval.bm25_index(chunks)
    lookup = {chunk["chunk_id"]: chunk for chunk in chunks}
    if len(lookup) != len(chunks):
        raise SystemExit("Duplicate chunk IDs")
    def send(data):
        print(json.dumps(data), file=sys.__stdout__, flush=True)
    send(dict(model=generate.MODEL, key=bool(os.getenv("GROQ_API_KEY"))))
    for line in sys.stdin:
        query = json.loads(line)
        hits = retrieve(query["question"], retrieval, index, lookup)
        result = predict(query["question"], hits, generate) if query["live"] else {}
        send(dict(ids=[c["chunk_id"] for c in hits], result=result))


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        main()
