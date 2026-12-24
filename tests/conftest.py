"""Test configuration"""
import os

# Set required env vars before any app module is imported at collection time.
# This prevents pydantic-settings from failing on missing required fields.
os.environ.setdefault("DB_PASSWORD", "test_password")
os.environ.setdefault("API_KEY", "test_api_key")
