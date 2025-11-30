# Meal Planner - UV Setup

Everything runs through **uv** - fast, modern Python package management.

## Quick Start

### 1. Install Dependencies (One-Time)

```bash
./install_dependencies.sh
```

This installs all required packages using uv.

### 2. Launch the App

**Double-click `Meal Planner.command`**

That's it! The app will:
- Check if uv is installed
- Check if dependencies are installed
- Install dependencies if needed
- Launch the GUI

## What is uv?

**uv** is a fast Python package installer and resolver written in Rust.

- ⚡ **10-100x faster** than pip
- 🔒 **More reliable** dependency resolution
- 🎯 **Simple** - one command for everything

## Running Commands

All Python scripts should use `uv run`:

```bash
# Run GUI
uv run meal_planner_gui.py

# Run meal planner
uv run weekly_meal_planner.py

# Run embeddings
uv run generate_embeddings.py
```

## Dependencies

Managed by uv:
- `requests` - HTTP/API calls
- `numpy` - Numerical operations
- `faiss-cpu` - Vector similarity search
- `sentence-transformers` - Text embeddings
- `flask, flask-cors` - Web server
- `pandas, openpyxl` - Data processing
- `tqdm` - Progress indicators

## Troubleshooting

### "uv not found"

Install uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Restart terminal after installation.

### "Module not found"

Install dependencies:
```bash
./install_dependencies.sh
```

### Check uv installation

```bash
uv --version
```

## Benefits of uv

✅ **Faster** - Installs packages much faster than pip  
✅ **Reliable** - Better dependency conflict resolution  
✅ **Modern** - Built for Python 3.8+  
✅ **Simple** - One tool for install and run  

## That's It!

Everything is now managed by uv. Just double-click `Meal Planner.command` and go! 🚀

