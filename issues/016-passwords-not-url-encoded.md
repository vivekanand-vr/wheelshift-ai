# 016 — Database and Redis passwords with special characters break the connection

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Configuration | Open | `app/config.py:108-121` |

## Problem

`database_url` and `redis_url` insert credentials into the URL without encoding. Characters such as `@`, `/`, `#` or `%` change how the URL is parsed.

## Reproduced

With `DB_PASSWORD=p@ss/w0rd`, SQLAlchemy parses host `ss`, password `p` and database `w0rd@localhost:3307/wheelshift_db`.

## Suggested fix

Build the database URL with `sqlalchemy.engine.URL.create(...)`, and use `urllib.parse.quote` for the Redis password. Until then, use alphanumeric passwords.
