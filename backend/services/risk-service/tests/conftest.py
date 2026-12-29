"""Deterministic test environment configuration for risk-service."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_ENABLED"] = "false"
