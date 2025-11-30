# Weekly Meal Planner - Standalone GUI Application

A beautiful, standalone GUI application that runs everything locally - no server needed!

## Features

✅ **No Server Required** - Everything runs locally  
✅ **Beautiful UI** - Modern design matching the HTML version  
✅ **Real-time Progress** - See terminal output as it happens  
✅ **Complete Workflow** - Profile creation, grocery list, meal plan generation  
✅ **Recipe Links** - Clickable links to view recipes  

## Quick Start

### Run the GUI Application

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
python meal_planner_gui.py
```

That's it! No server setup, no HTML files, just run and use.

## How to Use

1. **Fill in your details:**
   - Username
   - Name
   - Weight (kg)
   - Height (cm)
   - Age
   - Gender
   - Activity Level
   - Fitness Goal

2. **Click "Generate Meal Plan"**

3. **Watch the progress** in the terminal output area

4. **View your results:**
   - Weekly macro requirements
   - 7-day meal plan with recipe links
   - Macro coverage statistics

## Requirements

- **Python 3.8+**
- **Tkinter** (usually included with Python)
- **Ollama** (for grocery list generation - optional)
- **All existing meal planner dependencies**

## What It Does

1. **Checks if user exists** - Loads existing profile or creates new one
2. **Calculates macros** - BMR, TDEE, daily/weekly requirements
3. **Generates grocery list** - Uses AI (if Ollama is running)
4. **Finds matching recipes** - Uses FAISS similarity search
5. **Creates meal plan** - 7-day plan with 2 recipes per day
6. **Displays results** - Beautiful formatted output

## Troubleshooting

### "Tkinter not found"
- **macOS**: Usually included, if not: `brew install python-tk`
- **Linux**: `sudo apt-get install python3-tk` (Ubuntu/Debian)
- **Windows**: Usually included with Python

### "Ollama not available"
- Grocery list generation will be skipped
- Meal plan can still be generated if grocery list exists
- To enable: Start Ollama (`ollama serve`) and pull model (`ollama pull gemma3:4b`)

### "FAISS embeddings not found"
- Run: `uv run generate_embeddings.py`
- Ensures recipe matching works

## Advantages Over HTML Version

✅ **No server setup** - Just run the Python file  
✅ **Faster** - Direct Python execution, no HTTP overhead  
✅ **More reliable** - No network issues, no CORS problems  
✅ **Better integration** - Direct access to all Python modules  
✅ **Native feel** - Real desktop application  

## File Structure

```
meal_planner_gui.py    # Main GUI application
GUI_README.md          # This file
```

All other files remain the same - the GUI uses your existing meal planner modules!

## Enjoy!

Just run `python meal_planner_gui.py` and start planning your meals! 🍽️

