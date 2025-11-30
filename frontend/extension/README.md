# Weekly Meal Planner Chrome Extension

A Chrome extension that provides a beautiful UI for the Weekly Meal Planner system.

## Installation

### 1. Install Backend Dependencies

```bash
cd backend
pip install -r requirements.txt
```

Or using uv:
```bash
cd backend
uv pip install -r requirements.txt
```

### 2. Start the Backend Server

Make sure you're in the project root directory:

```bash
cd ..
python backend/server.py
```

The server will start on `http://localhost:5000`

**Important**: Keep the Flask server running while using the extension.

### 3. Load the Chrome Extension

1. Open Chrome and navigate to `chrome://extensions/`
2. Enable "Developer mode" (toggle in top right)
3. Click "Load unpacked"
4. Select the `extension` folder from this project
5. The extension icon should appear in your toolbar

### 4. Use the Extension

1. Click the extension icon in Chrome toolbar
2. A new tab will open with the Meal Planner UI
3. Enter your username to check if you're a new or existing user
4. Follow the prompts to create your profile or view your meal plan

## Features

- **New User Flow**:
  - Enter personal information (weight, height, age, gender)
  - Select activity level and fitness goal
  - Generate personalized grocery list using AI (takes 2-5 minutes)
  - Automatically generate weekly meal plan

- **Existing User Flow**:
  - Enter username
  - View existing meal plan if available
  - Generate new meal plan if grocery list exists

- **Meal Plan Display**:
  - Weekly macro requirements
  - 7-day meal plan with 2 recipes per day
  - Recipe links to Fittr.com
  - Ingredient usage summary
  - Macro coverage statistics

## Troubleshooting

### Extension won't load
- Make sure you selected the `extension` folder (not the project root)
- Check that `manifest.json` exists in the extension folder

### Cannot connect to backend
- Ensure Flask server is running on `http://localhost:5000`
- Check that no firewall is blocking localhost connections
- Verify the server started successfully (check terminal output)

### Grocery list generation fails
- Ensure Ollama is running: `ollama serve`
- Verify gemma3:4b model is pulled: `ollama pull gemma3:4b`
- Check that `grocery_prompt.txt` exists in project root

### Meal plan generation fails
- Ensure FAISS embeddings exist: Run `uv run generate_embeddings.py`
- Check that `recipe_embeddings.faiss` and `recipe_metadata.pkl` exist
- Verify user profile has a grocery list

## Development

The extension consists of:
- `manifest.json` - Chrome extension configuration
- `background.js` - Background script to open UI
- `ui.html` - Main UI page
- `ui.js` - Frontend JavaScript logic
- `styles.css` - UI styling

The backend server (`backend/server.py`) handles all API requests and integrates with the existing Python meal planner modules.

