"""Deterministic test environment configuration for inventory-service."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_ENABLED"] = "false"
