#!/bin/bash
# Simple command file - double-click to run (uses uv)

cd "$(dirname "$0")/.."

# Add common uv installation paths to PATH
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/usr/local/bin:$PATH"

# Check if uv is available
if ! command -v uv &> /dev/null; then
    echo "⚠️  uv not found in PATH, checking common locations..."
    if [ -f "$HOME/.local/bin/uv" ]; then
        export PATH="$HOME/.local/bin:$PATH"
        echo "✅ Found uv at $HOME/.local/bin/uv"
    else
        echo "❌ uv not found!"
        echo ""
        echo "Installing uv now..."
        curl -LsSf https://astral.sh/uv/install.sh | sh
        export PATH="$HOME/.local/bin:$PATH"
    fi
fi

# Check if dependencies are installed
if ! uv pip list | grep -q requests; then
    echo "⚠ Dependencies not found. Installing..."
    ./install_dependencies.sh
fi

# Run using uv
uv run frontend/meal_planner_gui.py

