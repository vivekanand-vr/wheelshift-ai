# 017 — The Docker image runs in development mode

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Deployment | Open | `Dockerfile`; `requirements.txt` |

## Problem

- The start command uses `--reload`, which watches files and allows a single worker only.
- The process runs as root.
- `requirements.txt` has only minimum versions, so each build can install different releases.
- MariaDB client libraries are installed, but the driver (`pymysql`) is pure Python. `celery` and `pandas` are installed although no feature uses them.

## Evidence

By inspection.

## Suggested fix

Start with `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers N` and move `--reload` to the compose file. Add a non-root `USER`, install packages to a path that user can read, pin versions with a lock file, and remove unused packages.
