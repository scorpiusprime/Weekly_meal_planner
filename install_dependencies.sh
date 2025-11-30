#!/bin/bash
# Install all required dependencies using uv

echo "Installing Meal Planner Dependencies with uv..."
echo ""

# Check if uv is available
if ! command -v uv &> /dev/null; then
    echo "❌ uv not found!"
    echo ""
    echo "Install uv with:"
    echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo ""
    exit 1
fi

echo "Using uv to install dependencies..."
uv pip install requests numpy faiss-cpu sentence-transformers flask flask-cors pandas openpyxl tqdm

echo ""
echo "✅ Dependencies installed with uv!"
echo ""
echo "You can now run:"
echo "  uv run frontend/meal_planner_gui.py"
echo "Or double-click: frontend/Meal Planner.command"

