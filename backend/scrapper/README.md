# FITTR Recipe Scraper

This project scrapes recipe information from FITTR's recipe explore page and saves it to an Excel file.

## Features

- Scrapes dish names and ingredients with quantities from FITTR recipes
- Saves data to Excel with dishes as rows and ingredients as columns
- Two versions available: basic (requests/BeautifulSoup) and Selenium (for JavaScript-rendered content)

## Installation

1. Install `uv` if you haven't already:
```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Or using pip
pip install uv
```

2. Install required Python packages:
```bash
uv pip install -r requirements.txt
```

This will create a virtual environment automatically and install all dependencies.

3. If using the Selenium version:

**Install Selenium:**
```bash
uv pip install selenium
```

**Install ChromeDriver:**
```bash
# macOS
brew install chromedriver

# Or download from https://chromedriver.chromium.org/
```

## Usage

All project files are in this folder. Navigate to this directory first:

```bash
cd scrapper
```

### Basic Version (Recommended to try first)
```bash
# Using uv
uv run scrape_recipes.py

# Or directly with python (after installing dependencies)
python scrape_recipes.py
```

This will:
- Fetch all recipe links from the explore page
- Extract dish names and ingredients from each recipe
- Save the data to `fittr_recipes.xlsx` in the current directory

### Selenium Version (If basic version doesn't work)
```bash
# Using uv
uv run scrape_recipes_selenium.py

# Or directly with python (after installing dependencies)
python scrape_recipes_selenium.py
```

**Note:** The Selenium version is recommended as the website uses JavaScript to load content dynamically.

Use this if the website loads content dynamically with JavaScript.

## Output

The script generates an Excel file (`fittr_recipes.xlsx`) where:
- **Rows**: Dish names (as index)
- **Columns**: Ingredient names
- **Values**: Quantities for each ingredient in each dish

## Project Structure

```
scrapper/
├── scrape_recipes.py           # Basic scraper (requests/BeautifulSoup)
├── scrape_recipes_selenium.py  # Selenium scraper (recommended)
├── inspect_structure.py        # Debug tool for inspecting HTML structure
├── debug_recipe.py             # Debug tool for recipe pages
├── requirements.txt            # Python dependencies
├── pyproject.toml              # Project configuration
├── README.md                   # This file
├── uv.lock                     # Dependency lock file
└── fittr_recipes.xlsx          # Output Excel file (generated after running)

```

## Notes

- The script includes delays between requests to be respectful to the server
- If scraping fails, the website structure may have changed - you may need to inspect the HTML and update the selectors
- Always respect the website's terms of service and robots.txt
- Debug tools (`inspect_structure.py` and `debug_recipe.py`) are available for troubleshooting

## Troubleshooting

1. **No recipes found**: The website might use JavaScript. Try the Selenium version.
2. **Missing ingredients**: The HTML structure might be different. Inspect the page source and update the selectors.
3. **ChromeDriver errors**: Make sure ChromeDriver is installed and matches your Chrome version.

