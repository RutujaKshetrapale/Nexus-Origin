"""Deterministic test environment configuration for ai-orchestration-service."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_ENABLED"] = "false"
