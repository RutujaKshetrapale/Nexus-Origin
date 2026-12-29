"""Deterministic test environment configuration for supplier-service."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_ENABLED"] = "false"
