# App Launcher Guide - Multiple Options

I've created **3 different ways** to launch the app. Try them in order:

## Option 1: .command File (Simplest - Recommended)

**File:** `Meal Planner.command`

**How to use:**
1. Double-click `Meal Planner.command` in Finder
2. It will open Terminal and launch the GUI
3. You can see any error messages if something goes wrong

**Advantages:**
- ✅ Simplest to create
- ✅ Shows errors clearly
- ✅ Works reliably
- ✅ Easy to debug

## Option 2: Fixed App Bundle

**File:** `Meal Planner.app`

**To recreate:**
```bash
./create_app_fixed.sh
```

**How to use:**
1. Double-click `Meal Planner.app`
2. Should launch directly

**If it doesn't work:**
- Check Console.app for errors
- Make sure Python 3 is installed
- Try Option 1 instead

## Option 3: Python Launcher Script

**File:** `frontend/launch_app.py`

**How to use:**
```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
uv run frontend/launch_app.py
```

**Advantages:**
- ✅ Shows what's happening
- ✅ Easy to debug
- ✅ More reliable

## Quick Test

Test if Python can run the GUI:

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
python3 meal_planner_gui.py
```

If this works, all launchers should work!

## Recommended Solution

**Use `Meal Planner.command`** - it's the simplest and most reliable:

1. Double-click `Meal Planner.command`
2. GUI launches
3. Done!

You can also:
- Drag it to Dock for quick access
- Create an alias on Desktop
- Add to Applications folder

## Troubleshooting

### "Python not found"
Install Python 3.8+ or use the full path:
```bash
/opt/homebrew/bin/python3 meal_planner_gui.py
```

### "Module not found"
Install dependencies:
```bash
pip install requests numpy faiss-cpu sentence-transformers flask flask-cors
```

### App won't launch
1. Right-click app → "Show Package Contents"
2. Check `Contents/MacOS/meal_planner` exists
3. Make sure it's executable: `chmod +x Contents/MacOS/meal_planner`

## Best Practice

**Use `Meal Planner.command`** - it's the most reliable option!

