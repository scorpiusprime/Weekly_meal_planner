# Meal Planning System with Macro Calculator

A comprehensive meal planning system that calculates personalized macro requirements, generates weekly grocery lists, and creates meal plans using FAISS-based recipe matching. The system scrapes recipes from Fittr.com, processes ingredients using LLM, and matches recipes to user groceries using semantic similarity.

## 🎯 Project Overview

This project provides an end-to-end solution for personalized meal planning:

1. **Recipe Scraping**: Extracts recipes from Fittr.com with ingredients and quantities
2. **Ingredient Processing**: Uses LLM to structure ingredient data from raw text
3. **Macro Calculator**: Calculates personalized daily/weekly macro requirements based on user profile
4. **Grocery List Generation**: Uses LLM to generate weekly grocery lists matching macro requirements
5. **FAISS Recipe Matching**: Uses semantic embeddings to match recipes to available groceries
6. **Meal Plan Generation**: Creates 7-day meal plans (2 recipes per day) directly from matched recipes

## 📁 Project Structure

```
weekly_diet_planner/
├── weekly_meal_planner.py          # Main meal planner (orchestrates entire workflow)
├── macro_grocery_calculator.py     # Macro calculator + grocery list generator
├── direct_meal_planner.py          # Direct meal plan generator (no LLM)
├── recipe_matcher.py               # FAISS-based recipe matching
├── generate_embeddings.py          # Generate FAISS embeddings for recipes/groceries
├── fix_grocery_macros.py           # Utility to fix incorrect macro calculations
│
├── scrapper/                       # Recipe scraping scripts
│   ├── extract_recipe_links.py     # Extract all recipe URLs from Fittr
│   ├── extract_recipe_data.py      # Extract dish names and ingredient text
│   ├── process_with_llm.py         # Process ingredients using LLM
│   ├── recipe_links.json           # All recipe URLs
│   ├── recipe_data.json            # Raw recipe data (dish + ingredient text)
│   └── recipe_ingredients_structured.json  # Structured ingredient data
│
├── Data Files/
│   ├── user_profiles.json          # User profiles with macros and grocery lists
│   ├── ifct2017_compositions.csv   # Food composition database
│   ├── ifct2017_columns.csv        # Column name mappings
│   ├── recipe_embeddings.faiss     # FAISS index for recipe embeddings
│   ├── recipe_metadata.pkl         # Recipe metadata for FAISS
│   ├── grocery_embeddings.faiss    # FAISS index for grocery embeddings
│   └── grocery_metadata.pkl        # Grocery metadata for FAISS
│
└── Prompts/
    ├── grocery_prompt.txt          # LLM prompt for grocery list generation
    ├── correction_prompt.txt       # LLM prompt for grocery list correction
    └── scrapper/scrapper_prompt.txt # LLM prompt for ingredient extraction
```

## 🚀 Features

### 1. Recipe Scraping
- Extracts recipe links from Fittr.com (explore page + categories)
- Handles pagination automatically
- Saves progress incrementally (resume after interruption)
- Extracts dish names and raw ingredient text

### 2. Ingredient Processing
- Uses Gemma 3 4B LLM (via Ollama) to structure ingredient data
- Extracts quantities from various formats (g, kg, ml, cups, tbsp, etc.)
- Handles unclear quantities gracefully
- Processes 300+ recipes with progress tracking

### 3. Macro Calculator
- Calculates BMR using Mifflin-St Jeor Formula
- Calculates TDEE based on activity level
- Supports three fitness goals:
  - **Muscle Gain (Bulk)**: +400 kcal/day, 30/50/20 macro split
  - **Fat Loss (Cut)**: -500 kcal/day, 40/35/25 macro split
  - **Maintenance**: 0 kcal adjustment, 30/40/30 macro split
- Calculates daily and weekly macro requirements

### 4. Grocery List Generation
- Uses LLM to generate personalized weekly grocery lists
- Selects 5-7 items from IFCT2017 food database
- Calculates quantities to match macro requirements (±10% tolerance)
- Automatically recalculates macros from CSV (ensures accuracy)
- Includes correction mechanism for poor coverage

### 5. FAISS Recipe Matching
- Creates semantic embeddings for recipes (based on ingredients + quantities)
- Creates semantic embeddings for user grocery lists
- Uses cosine similarity to find matching recipes
- Filters recipes by ingredient availability
- Returns top 14 recipes for weekly meal plan

### 6. Direct Meal Plan Generation
- Arranges 14 recipes into 7-day meal plan (2 recipes per day)
- Calculates ingredient usage across the week
- Tracks grocery consumption (used vs available)
- Identifies extra ingredients needed
- No LLM required (instant generation)

## 📋 Prerequisites

### Required Software
- **Python 3.8+**
- **uv** (Python package manager) - [Installation Guide](https://github.com/astral-sh/uv)
- **Ollama** (for LLM) - [Installation Guide](https://ollama.com)
- **Chrome/Chromium** (for web scraping)

### Required Python Packages
```bash
# Core dependencies
requests>=2.31.0
beautifulsoup4>=4.12.0
selenium>=4.0.0
webdriver-manager>=4.0.0
pandas>=2.0.0
openpyxl>=3.1.0
lxml>=4.9.0

# LLM and embeddings
ollama>=0.1.0  # Optional: better Ollama integration
faiss-cpu>=1.7.4  # For FAISS embeddings (or faiss-gpu for GPU)
sentence-transformers>=2.2.0  # For embeddings
numpy>=1.24.0
tqdm>=4.65.0  # Progress bars
```

### Required Ollama Models
```bash
# Pull the required model
ollama pull gemma3:4b
```

## 🛠️ Installation

1. **Clone or navigate to the project directory**
   ```bash
   cd weekly_diet_planner
   ```

2. **Install dependencies using uv**
   ```bash
   # Install core dependencies
   uv pip install requests beautifulsoup4 selenium webdriver-manager pandas openpyxl lxml
   
   # Install LLM and embedding dependencies
   uv pip install ollama faiss-cpu sentence-transformers numpy tqdm
   ```

3. **Install Ollama and pull the model**
   ```bash
   # Install Ollama (if not already installed)
   # macOS: brew install ollama
   # Linux: curl -fsSL https://ollama.com/install.sh | sh
   
   # Pull the required model
   ollama pull gemma3:4b
   ```

4. **Download food composition database** (if not already present)
   - The `ifct2017_compositions.csv` and `ifct2017_columns.csv` files should be in the project root
   - If missing, download from: https://unpkg.com/@ifct2017/columns@2.0.13/index.csv

## 📖 Usage Guide

### Step 1: Scrape Recipes (One-time setup)

#### Extract Recipe Links
```bash
uv run scrapper/extract_recipe_links.py
```
- Extracts all recipe URLs from Fittr.com
- Saves to `scrapper/recipe_links.json`
- Handles pagination and resume functionality
- Progress saved every 100 links

#### Extract Recipe Data
```bash
uv run scrapper/extract_recipe_data.py
```
- Visits each recipe URL
- Extracts dish name and raw ingredient text
- Saves to `scrapper/recipe_data.json`
- Progress saved every 5 recipes

#### Process Ingredients with LLM
```bash
uv run scrapper/process_with_llm.py
```
- Processes ingredient text using Gemma 3 4B LLM
- Structures ingredients into JSON format
- Saves to `scrapper/recipe_ingredients_structured.json`
- Progress saved every 5 recipes

### Step 2: Generate FAISS Embeddings (One-time setup)

```bash
uv run generate_embeddings.py
```
- Generates embeddings for all recipes (based on ingredients + quantities)
- Generates embeddings for all user grocery lists
- Creates FAISS indexes for fast similarity search
- Saves:
  - `recipe_embeddings.faiss`
  - `recipe_metadata.pkl`
  - `grocery_embeddings.faiss` (if user profiles exist)
  - `grocery_metadata.pkl` (if user profiles exist)

**Note**: Re-run this script after:
- Adding new recipes
- Updating recipe data
- Adding new user profiles with grocery lists

### Step 3: Create User Profile and Generate Meal Plan

#### Option A: Use Weekly Meal Planner (Recommended)
```bash
uv run weekly_meal_planner.py
```

This script:
1. Checks if user exists
2. If new user: Runs macro calculator and grocery generator
3. If existing user: Loads existing profile
4. Finds matching recipes using FAISS
5. Generates 7-day meal plan directly

#### Option B: Run Components Separately

**Calculate Macros and Generate Grocery List**
```bash
uv run macro_grocery_calculator.py
```
- Prompts for user information (name, username, weight, height, age, gender)
- Calculates macro requirements
- Generates weekly grocery list using LLM
- Saves to `user_profiles.json`

**Generate Meal Plan Only** (if grocery list already exists)
```bash
uv run weekly_meal_planner.py
# Enter existing username when prompted
```

### Step 4: Fix Incorrect Macros (Optional)

If you notice incorrect macro calculations in existing profiles:
```bash
uv run fix_grocery_macros.py
```
- Recalculates all grocery macros from CSV
- Updates coverage percentages
- Fixes incorrect values

## 🔧 Configuration

### LLM Model
The project uses **Gemma 3 4B** model via Ollama. To change the model, edit:

- `macro_grocery_calculator.py`: Line 25
- `scrapper/process_with_llm.py`: Line 63

```python
MODEL_NAME = "gemma3:4b"  # Change to your preferred model
```

### Timeout Settings
- Grocery generation: 5 minutes (300 seconds)
- Ingredient processing: 2 minutes (120 seconds)

Adjust in respective files if needed.

### FAISS Matching Parameters
In `weekly_meal_planner.py`:
- `top_k=150`: Number of candidates to retrieve
- `min_similarity=0.2`: Minimum similarity score threshold

## 📊 Data Flow

```
1. Recipe Scraping
   Fittr.com → recipe_links.json → recipe_data.json → recipe_ingredients_structured.json

2. User Profile Creation
   User Input → macro_grocery_calculator.py → user_profiles.json (with macros + grocery list)

3. Embedding Generation
   recipe_ingredients_structured.json → generate_embeddings.py → recipe_embeddings.faiss
   user_profiles.json → generate_embeddings.py → grocery_embeddings.faiss

4. Meal Plan Generation
   user_profiles.json + recipe_embeddings.faiss → weekly_meal_planner.py → Meal Plan
```

## 📝 File Descriptions

### Core Scripts

- **`weekly_meal_planner.py`**: Main entry point. Orchestrates user check, grocery generation, FAISS matching, and meal plan creation.

- **`macro_grocery_calculator.py`**: 
  - Calculates BMR, TDEE, and macro requirements
  - Generates grocery lists using LLM
  - Handles grocery list correction
  - Manages user profiles

- **`direct_meal_planner.py`**: 
  - Generates meal plans without LLM
  - Arranges recipes into 7-day plan
  - Calculates ingredient usage
  - Tracks grocery consumption

- **`recipe_matcher.py`**: 
  - FAISS-based recipe matching
  - Ingredient filtering
  - Similarity search

- **`generate_embeddings.py`**: 
  - Creates FAISS embeddings
  - Processes recipes and grocery lists
  - Builds similarity indexes

### Scrapper Scripts

- **`scrapper/extract_recipe_links.py`**: Extracts all recipe URLs from Fittr.com
- **`scrapper/extract_recipe_data.py`**: Extracts dish names and ingredient text
- **`scrapper/process_with_llm.py`**: Structures ingredients using LLM

### Utility Scripts

- **`fix_grocery_macros.py`**: Recalculates macros from CSV for existing profiles

## 🎨 Example Workflow

### First-Time User

```bash
# 1. Scrape recipes (if not already done)
uv run scrapper/extract_recipe_links.py
uv run scrapper/extract_recipe_data.py
uv run scrapper/process_with_llm.py

# 2. Generate embeddings
uv run generate_embeddings.py

# 3. Create profile and generate meal plan
uv run weekly_meal_planner.py
# Enter: username (e.g., "john")
# Follow prompts for personal info, activity level, fitness goal
# Wait for grocery list generation (2-5 minutes)
# Meal plan will be generated automatically
```

### Returning User

```bash
uv run weekly_meal_planner.py
# Enter: existing username
# Meal plan generated immediately (no LLM needed)
```

## 📈 Output Format

### User Profile (`user_profiles.json`)
```json
{
  "username": {
    "name": "User Name",
    "username": "username",
    "personal_info": { "weight_kg": 70, "height_cm": 175, "age": 30, "gender": "M" },
    "activity_level": { "name": "Moderately Active", "multiplier": 1.55 },
    "fitness_goal": { "name": "Muscle Gain (Bulk)", ... },
    "calculations": {
      "weekly_macros_grams": { "protein": 1554.72, "carbs": 2591.2, "fat": 460.66 }
    },
    "weekly_grocery_list": {
      "grocery_list": [...],
      "total_macros_purchased": {...},
      "macro_coverage": {...}
    },
    "weekly_meal_plan": {
      "day_1": { "recipes": [...], "daily_totals": {...} },
      ...
    }
  }
}
```

### Meal Plan Structure
- **7 days**, each with **2 recipes**
- **Ingredient usage summary**: Available, used, remaining quantities
- **Extra items needed**: Ingredients not in grocery list
- **Macro summary**: Required vs planned coverage

## ⚠️ Troubleshooting

### LLM Timeout Issues
- **Problem**: Grocery generation times out
- **Solution**: 
  - Ensure Ollama is running: `ollama serve`
  - Check model is pulled: `ollama list`
  - Try a faster model (already using gemma3:4b)

### FAISS Embeddings Not Found
- **Problem**: "FAISS embeddings not found"
- **Solution**: Run `uv run generate_embeddings.py`

### Incorrect Macro Coverage
- **Problem**: Coverage shows 100% but macros don't match
- **Solution**: Run `uv run fix_grocery_macros.py` to recalculate from CSV

### No Matching Recipes Found
- **Problem**: FAISS finds no matching recipes
- **Solution**:
  - Ensure embeddings are generated
  - Check grocery list exists in user profile
  - Try lowering similarity threshold in code

### Recipe Scraping Issues
- **Problem**: Scraper finds 0 recipes
- **Solution**:
  - Check internet connection
  - Verify Fittr.com is accessible
  - Try using Selenium version (already implemented)

## 🔍 Key Technologies

- **Web Scraping**: Selenium, BeautifulSoup
- **LLM**: Ollama (Gemma 3 4B)
- **Embeddings**: Sentence Transformers (all-MiniLM-L6-v2)
- **Similarity Search**: FAISS (Facebook AI Similarity Search)
- **Data Processing**: Pandas, JSON
- **Package Management**: uv

## 📚 Algorithm Details

### Macro Calculation
- **BMR**: Mifflin-St Jeor Formula
  - Men: `(10 × weight_kg) + (6.25 × height_cm) - (5 × age) + 5`
  - Women: `(10 × weight_kg) + (6.25 × height_cm) - (5 × age) - 161`
- **TDEE**: `BMR × Activity Multiplier`
- **Daily Calories**: `TDEE + Calorie Adjustment`
- **Macros**: Based on percentage splits (Protein: 4 kcal/g, Carbs: 4 kcal/g, Fat: 9 kcal/g)

### FAISS Matching
- **Embedding Model**: all-MiniLM-L6-v2 (384 dimensions)
- **Similarity Metric**: Cosine similarity (normalized inner product)
- **Matching**: Based on ingredient names and quantities only (no dish names)

### Meal Plan Generation
- **Direct Algorithm**: No LLM required
- **Recipe Arrangement**: Round-robin assignment (2 recipes per day)
- **Ingredient Matching**: Fuzzy matching with normalization
- **Quantity Parsing**: Handles various units (g, kg, ml, cups, tbsp, etc.)

## 🎯 Use Cases

1. **Personal Meal Planning**: Calculate macros, get grocery list, plan meals
2. **Fitness Tracking**: Track macro intake vs requirements
3. **Recipe Discovery**: Find recipes matching available ingredients
4. **Grocery Optimization**: Ensure groceries match meal plan needs

## 🔐 Data Privacy

- All data stored locally
- No external API calls (except Ollama LLM, which runs locally)
- User profiles stored in JSON format
- No data sharing or cloud storage

## 🤝 Contributing

This is a personal project, but suggestions and improvements are welcome!

## 📄 License

This project is for personal use. Recipe data is scraped from Fittr.com for educational purposes.

## 🙏 Acknowledgments

- **Fittr.com** for recipe data
- **IFCT2017** for food composition database
- **Ollama** for local LLM inference
- **FAISS** for efficient similarity search
- **Sentence Transformers** for embeddings

## 📞 Support

For issues or questions:
1. Check the Troubleshooting section above
2. Verify all dependencies are installed
3. Ensure Ollama is running and model is pulled
4. Check that required data files exist

---

**Last Updated**: November 2024
**Version**: 2.0
**Status**: Active Development

