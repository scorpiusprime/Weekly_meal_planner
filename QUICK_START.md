# Quick Start Guide

## Super Simple Setup - Standalone GUI

### Option 1: Double-Click App (Easiest)

1. Double-click `frontend/Meal Planner.app`
2. Enter your details in the GUI
3. Click "Generate Meal Plan"
4. Wait 2-5 minutes for AI to generate your grocery list and meal plan
5. View your results!

That's it! 🎉

### Option 2: Command File

1. Double-click `frontend/Meal Planner.command`
2. GUI will launch automatically

### Option 3: Run Directly

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
uv run frontend/meal_planner_gui.py
```

---

## What You Need

- **Python 3.8+** ✅
- **uv** package manager (install with: `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Dependencies** (install with: `./install_dependencies.sh`)
- **Ollama running** (for grocery list generation - optional)
- **gemma3:4b model** (pull with: `ollama pull gemma3:4b`)

---

## Troubleshooting

### "Grocery list generation failed"
- Start Ollama: `ollama serve`
- Pull model: `ollama pull gemma3:4b`
- Check model exists: `ollama list`

### "Meal plan generation failed"
- Run: `uv run backend/generate_embeddings.py`
- Check `backend/recipe_embeddings.faiss` exists

### "App won't launch"
- Try double-clicking `frontend/Meal Planner.command` instead
- Or run directly: `uv run frontend/meal_planner_gui.py`

