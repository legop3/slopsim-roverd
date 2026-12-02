#!/bin/sh
# Start the API independently of the renderer. Renderer owns its X server.
set -eu
echo "SlopSim: starting Python API and physics"
exec python -u /app/server.py
