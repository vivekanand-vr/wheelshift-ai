"""Unit tests for settings and logging"""
import json
import logging

import pytest
from pydantic import ValidationError
from redis.connection import ConnectionPool
from sqlalchemy.engine import make_url

from app.config import Settings
from app.utils.logger import CustomJsonFormatter

SPECIAL = "p@ss/w:rd#1%?&"


def settings(**values):
    return Settings(_env_file=None, **{"db_password": "x", "api_key": "x", **values})


def test_database_password_with_special_characters():
    url = make_url(settings(db_password=SPECIAL).database_url.render_as_string(hide_password=False))
    assert (url.password, url.host, url.port, url.database) == (SPECIAL, "localhost", 3307, "wheelshift_db")
    assert url.query == {"charset": "utf8mb4"}


@pytest.mark.parametrize("password", [SPECIAL, "", None])
def test_redis_password(password):
    pool = ConnectionPool.from_url(settings(redis_password=password).redis_url)
    assert pool.connection_kwargs.get("password") == (password or None)
    assert (pool.connection_kwargs["host"], pool.connection_kwargs["db"]) == ("localhost", 1)


def test_lead_score_weights_must_add_up_to_100():
    settings(ls_weight_purchase_history=40, ls_weight_inquiry_type=10)
    with pytest.raises(ValidationError, match="must add up to 100, not 110"):
        settings(ls_weight_purchase_history=40)


def test_json_logs_contain_the_level():
    formatter = CustomJsonFormatter("%(timestamp)s %(level)s %(name)s %(message)s")
    record = logging.LogRecord("x", logging.WARNING, "", 0, "boom", None, None)
    entry = json.loads(formatter.format(record))
    assert (entry["level"], entry["message"], entry["service"]) == ("WARNING", "boom", "wheelshift-ai")
    assert entry["timestamp"]


def test_api_description_is_public_in_development_only():
    """The app reads ENV when it is imported, so production needs its own process"""
    import os
    import subprocess
    import sys
    code = "from app.main import app; print(app.openapi_url, app.docs_url, app.redoc_url)"
    for env, expected in (("production", "None None None"), ("development", "/openapi.json /docs /redoc")):
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                env={**os.environ, "ENV": env, "LOG_LEVEL": "ERROR"})
        assert result.stdout.strip() == expected
