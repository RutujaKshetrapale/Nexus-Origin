"""Deterministic test environment configuration for procurement-service."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_ENABLED"] = "false"
