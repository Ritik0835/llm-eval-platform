# Evaluator container

Run the README smoke test first. The default process uses UID 10001. The image includes the evaluator, frozen suite, rubrics and 20 public tuning recordings. It excludes run logs, keys, calibration labels and the RAG index.

Inspect the runner without calling a model.

```sh
docker run --rm --network none llm-eval:local python -m evalplatform.runner --help
```

## Optional Linux dry run

The runner reads the target Git checkout and index. Use a sanitized checkout without secrets. Even a read-only mount exposes its contents to the container. Run as the checkout owner so Git can read its metadata. The temporary runs directory disappears after the check.

```sh
docker run --rm --network none --user "$(id -u):$(id -g)" --tmpfs /app/runs:mode=1777 \
  -v "$HOME/fastapi-docs-rag:/rag:ro" llm-eval:local \
  python -m evalplatform.runner --run-id container_check --rag-dir /rag --dry-run
```

The dry run checks setup and scheduling only. Keep using the host recovery command for the ongoing E6 baseline. Avoid concurrent writers to the same run.

The GitHub Actions container job builds the image, runs the gate with networking disabled and a read-only filesystem, checks the runner help command, runs the temporary citation drill and verifies the non-root user.
