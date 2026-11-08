#!/bin/bash
# Antigravity Bridge Toggle Script
# Toggles the local bridge daemon on port 8765 on/off

PID=$(pgrep -f "antigravity_bridge.py")

if [ -n "$PID" ]; then
    echo "Stopping Antigravity Bridge (PID: $PID)..."
    kill $PID
    echo "🔴 Antigravity Bridge Stopped!"
else
    echo "Starting Antigravity Bridge Daemon on port 8765..."
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    python3 "$SCRIPT_DIR/scripts/bridge/antigravity_bridge.py" > /dev/null 2>&1 &
    sleep 1
    NEW_PID=$(pgrep -f "antigravity_bridge.py")
    if [ -n "$NEW_PID" ]; then
        echo "🟢 Antigravity Bridge Started! (PID: $NEW_PID)"
    else
        echo "❌ Failed to start bridge daemon."
    fi
fi
