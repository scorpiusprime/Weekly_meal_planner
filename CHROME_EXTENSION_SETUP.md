# Chrome Extension Setup Guide

This guide will help you set up and use the Weekly Meal Planner Chrome Extension.

## Prerequisites

1. **Python 3.8+** installed
2. **Chrome/Chromium** browser
3. **Ollama** installed and running (for LLM functionality)
4. **gemma3:4b** model pulled in Ollama

## Step-by-Step Setup

### 1. Install Backend Dependencies

```bash
# Navigate to backend directory
cd backend

# Install Flask and Flask-CORS
pip install -r requirements.txt

# Or using uv:
uv pip install -r requirements.txt
```

### 2. Verify Ollama is Running

```bash
# Check if Ollama is running
ollama list

# If not running, start Ollama
ollama serve

# In another terminal, verify gemma3:4b model is available
ollama pull gemma3:4b
```

### 3. Start the Backend Server

**Important**: You must run the server from the project root directory (not from the backend folder).

```bash
# Make sure you're in the project root directory
cd /Users/harish/Documents/EAG\ V2/weekly_diet_planner

# Start the Flask server
python backend/server.py
```

You should see:
```
Starting Weekly Meal Planner API server on http://localhost:5000
Make sure Ollama is running: ollama serve
 * Running on http://127.0.0.1:5000
```

**Keep this terminal window open** - the server must be running for the extension to work.

### 4. Load the Chrome Extension

1. Open Chrome browser
2. Navigate to `chrome://extensions/`
3. Enable **Developer mode** (toggle in top-right corner)
4. Click **"Load unpacked"** button
5. Navigate to and select the `extension` folder:
   ```
   /Users/harish/Documents/EAG V2/weekly_diet_planner/extension
   ```
6. The extension should now appear in your extensions list
7. Pin it to your toolbar for easy access (click the puzzle icon, then pin)

### 5. Use the Extension

1. Click the **Weekly Meal Planner** extension icon in your Chrome toolbar
2. A new tab will open with the Meal Planner UI (not a popup)
3. Enter your username
4. Follow the prompts:
   - **New user**: Fill in your details, create profile, generate grocery list
   - **Existing user**: View your meal plan or generate a new one

## Features

### New User Flow

1. Enter username → System checks if user exists
2. Fill in personal information:
   - Name
   - Weight (kg)
   - Height (cm)
   - Age
   - Gender
   - Activity Level
   - Fitness Goal
3. Create profile → Macro calculations are performed
4. Generate grocery list → AI generates personalized grocery list (takes 2-5 minutes)
5. Generate meal plan → System creates 7-day meal plan automatically
6. View results → See weekly macros, meal plan, and recipe links

### Existing User Flow

1. Enter username → System loads your profile
2. If meal plan exists → View it immediately
3. If grocery list exists but no meal plan → Generate meal plan
4. If no grocery list → Generate grocery list first, then meal plan

## UI Features

- **Weekly Macro Requirements**: See your protein, carbs, fat, and energy needs
- **7-Day Meal Plan**: View recipes for each day with meal types
- **Recipe Links**: Click to view full recipe on Fittr.com
- **Ingredient Usage Summary**: Track what ingredients are used
- **Macro Coverage**: See how well your meal plan meets your macro requirements

## Troubleshooting

### Extension won't load
- Make sure you selected the `extension` folder (not the project root)
- Check that all files exist: `manifest.json`, `background.js`, `ui.html`, `ui.js`, `styles.css`
- Check Chrome console for errors: Right-click extension → Inspect popup

### "Cannot connect to backend" error
- Ensure Flask server is running (`python backend/server.py`)
- Check server is on `http://localhost:5000`
- Verify no firewall is blocking localhost
- Check browser console for CORS errors

### Grocery list generation fails
- Ensure Ollama is running: `ollama serve`
- Verify model is available: `ollama list` (should show gemma3:4b)
- Check `grocery_prompt.txt` exists in project root
- Check server terminal for error messages

### Meal plan generation fails
- Ensure FAISS embeddings exist:
  ```bash
  cd /Users/harish/Documents/EAG\ V2/weekly_diet_planner
  uv run generate_embeddings.py
  ```
- Check that these files exist:
  - `recipe_embeddings.faiss`
  - `recipe_metadata.pkl`
- Verify user profile has a grocery list in `user_profiles.json`

### Server errors
- Check Python version: `python --version` (should be 3.8+)
- Verify all dependencies installed: `pip list | grep flask`
- Check file paths are correct (server runs from project root)
- Check `user_profiles.json` exists and is valid JSON

## File Structure

```
weekly_diet_planner/
├── extension/              # Chrome extension files
│   ├── manifest.json       # Extension configuration
│   ├── background.js       # Background script
│   ├── ui.html            # Main UI page
│   ├── ui.js              # Frontend JavaScript
│   ├── styles.css         # UI styling
│   └── README.md          # Extension-specific docs
│
├── backend/               # Flask backend server
│   ├── server.py          # Main server file
│   └── requirements.txt   # Python dependencies
│
├── [other project files]  # Existing meal planner files
│
└── CHROME_EXTENSION_SETUP.md  # This file
```

## Development Notes

- The extension opens `ui.html` in a new tab (not a popup)
- All API calls go to `http://localhost:5000/api/*`
- The backend server must run from the project root directory
- User profiles are stored in `user_profiles.json` in the project root
- The extension uses CORS to communicate with the Flask server

## Security Notes

- The extension only communicates with `localhost:5000`
- No data is sent to external servers (except Ollama LLM, which runs locally)
- All user data is stored locally in JSON files
- The Flask server should only be run locally, not exposed to the internet

## Next Steps

After setup:
1. Test with a new user account
2. Test with an existing user account
3. Verify meal plans display correctly
4. Check recipe links work
5. Test grocery list generation (may take 2-5 minutes)

Enjoy your personalized meal planning! 🍽️

