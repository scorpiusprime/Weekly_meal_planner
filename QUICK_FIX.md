# Quick Fix for App Launcher

If the app launcher isn't working, try these steps:

## Step 1: Recreate the App

Run this command:

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
./frontend/create_app_fixed.sh
```

## Step 2: Test the App

Try launching it:

```bash
open "frontend/Meal Planner.app"
```

Or double-click it in Finder.

## Step 3: Check Console Logs

If it still doesn't work, check the console:

1. Open **Console.app** (Applications > Utilities)
2. Look for errors related to "Meal Planner" or "meal_planner"

## Step 4: Test Python Directly

Make sure Python can run the GUI:

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
uv run frontend/meal_planner_gui.py
```

If this works, the app should work too.

## Step 5: Fix Permissions

If needed, fix permissions:

```bash
chmod +x "frontend/Meal Planner.app/Contents/MacOS/meal_planner"
```

## Alternative: Use Command File

Simply double-click `frontend/Meal Planner.command` - it's simpler and more reliable.

## Still Not Working?

Check:
1. Python 3.8+ is installed: `python3 --version`
2. uv is installed: `uv --version`
3. All dependencies installed: `./install_dependencies.sh`
4. File exists: `ls -la frontend/meal_planner_gui.py`

