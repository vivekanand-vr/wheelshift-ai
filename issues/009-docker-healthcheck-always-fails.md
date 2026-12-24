# 009 — The container health check can never succeed

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Deployment | Open | `Dockerfile:43-44`; `docker-compose.yml:29-34` |

## Problem

Both health checks run `import requests`, which is not in `requirements.txt`. The import fails, so the container is reported as `unhealthy` even when the service works. If `requests` were installed, the check would still pass on a 503, because `requests.get` does not raise on error statuses.

## Reproduced

In a clean environment installed from `requirements-dev.txt`: `No module named 'requests'`. The Docker image itself was not built, because Docker was not running during the review.

## Suggested fix

Use the standard library, which raises on 4xx/5xx:

```
python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=5)"
```
