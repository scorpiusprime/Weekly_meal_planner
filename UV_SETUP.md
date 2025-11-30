# UV Setup Guide

This project uses **uv** for all dependency management and execution.

## Quick Start

### Step 1: Install uv (if not already installed)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Or using Homebrew:
```bash
brew install uv
```

### Step 2: Install Dependencies

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
./install_dependencies.sh
```

Or manually:
```bash
uv pip install requests numpy faiss-cpu sentence-transformers flask flask-cors pandas openpyxl tqdm
```

### Step 3: Launch the App

**Option 1: Double-click `Meal Planner.command`** (Recommended)
- Automatically uses uv
- Checks and installs dependencies if needed

**Option 2: Double-click `Meal Planner.app`**
- Native macOS app
- Uses uv internally

**Option 3: Terminal**
```bash
uv run meal_planner_gui.py
```

## Why uv?

✅ **Faster** - Much faster than pip  
✅ **Reliable** - Better dependency resolution  
✅ **Modern** - Built for Python 3.8+  
✅ **Simple** - One tool for everything  

## Running Scripts with uv

All Python scripts should be run with `uv run`:

```bash
# Instead of: python3 script.py
uv run script.py

# Instead of: python3 -m module
uv run -m module
```

## Dependencies

All dependencies are managed by uv:
- `requests` - HTTP requests
- `numpy` - Numerical operations  
- `faiss-cpu` - Similarity search
- `sentence-transformers` - Embeddings
- `flask, flask-cors` - Web server
- `pandas, openpyxl` - Data processing
- `tqdm` - Progress bars

## Troubleshooting

### "uv not found"

Install uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then restart your terminal.

### "Module not found"

Install dependencies:
```bash
./install_dependencies.sh
```

### Check uv version

```bash
uv --version
```

Should be 0.1.0 or later.

## That's It!

Everything runs through uv now - faster and more reliable! 🚀

