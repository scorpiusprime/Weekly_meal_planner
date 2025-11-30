# Creating a Clickable App Icon

## Simple macOS App Bundle (Recommended)

Run this command in terminal:

```bash
cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
chmod +x frontend/create_app_fixed.sh
./frontend/create_app_fixed.sh
```

This creates `frontend/Meal Planner.app` - just double-click it!

**To use:**
- Double-click `frontend/Meal Planner.app` to launch
- Or drag it to your Applications folder

## Alternative: Use .command File

Simply double-click `frontend/Meal Planner.command` - it will launch the GUI directly.

## Adding a Custom Icon

1. Create or download an icon (512x512 PNG)
2. Convert to `.icns` format (use online converter: https://cloudconvert.com/png-to-icns)
3. Save as `frontend/Meal Planner.app/Contents/Resources/app_icon.icns`
4. Update `Info.plist` to reference the icon

## Quick Start (Recommended)

Just run:
```bash
./frontend/create_app_fixed.sh
```

Then double-click `frontend/Meal Planner.app` - that's it! 🎉

