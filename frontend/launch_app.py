#!/usr/bin/env python3
"""
Launcher script for Meal Planner GUI
Can be used to create a double-clickable app
"""
import sys
import os
from pathlib import Path

# Change to project root directory
script_dir = Path(__file__).parent
project_root = script_dir.parent
os.chdir(project_root)
sys.path.insert(0, str(script_dir))

# Import and run GUI
try:
    from meal_planner_gui import main
    main()
except Exception as e:
    import tkinter.messagebox as mb
    mb.showerror("Error", f"Failed to start Meal Planner:\n{str(e)}")
    sys.exit(1)

