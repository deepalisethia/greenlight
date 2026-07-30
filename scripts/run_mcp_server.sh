#!/bin/bash
cd "$(dirname "$0")/.."
export PYTHONPATH=.
exec venv/bin/python -m app.mcp_server
