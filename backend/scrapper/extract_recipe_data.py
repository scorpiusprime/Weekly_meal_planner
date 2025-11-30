"""
Extract recipe names and ingredient text from recipe links.
Loops over links from recipe_links.json and extracts dish name and ingredients text.
"""
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
import json
import time
import os
import signal
import sys
from pathlib import Path

SCRAPPER_DIR = Path(__file__).parent

def setup_driver():
    """Setup Selenium WebDriver."""
    chrome_options = Options()
    chrome_options.add_argument('--headless')  # Run in background
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        return driver
    except Exception as e:
        print(f"Error setting up Chrome driver: {e}")
        print("\nTrying alternative method...")
        try:
            driver = webdriver.Chrome(options=chrome_options)
            return driver
        except Exception as e2:
            print(f"Fallback also failed: {e2}")
            return None

def load_recipe_links(json_filename=None):
    """Load recipe links from JSON file."""
    if json_filename is None:
        json_filename = SCRAPPER_DIR / 'recipe_links.json'
    json_path = Path(json_filename) if not isinstance(json_filename, Path) else json_filename
    if not json_path.exists():
        print(f"Error: {json_path} not found!")
        return []
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            links = data.get('links', [])
            print(f"Loaded {len(links)} recipe links from {json_filename}")
            return links
    except Exception as e:
        print(f"Error loading recipe links: {e}")
        return []

def load_existing_data(output_filename=None):
    """Load existing recipe data if resuming."""
    if output_filename is None:
        output_filename = SCRAPPER_DIR / 'recipe_data.json'
    output_path = Path(output_filename) if not isinstance(output_filename, Path) else output_filename
    if output_path.exists():
        try:
            with open(output_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Create a set of already processed URLs
                processed_urls = {item.get('url', '') for item in data if 'url' in item}
                print(f"Loaded {len(processed_urls)} existing recipes from {output_filename}")
                return data, processed_urls
        except Exception as e:
            print(f"Error loading existing data: {e}")
            return [], set()
    return [], set()

def extract_recipe_data(driver, recipe_url):
    """Extract dish name and ingredients text from a recipe page."""
    try:
        driver.get(recipe_url)
        
        # Wait for page to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Wait for JavaScript to render content
        time.sleep(3)
        
        # Scroll to ensure all content is loaded
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1)
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)
        
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Extract dish name
        dish_name = None
        h1_tag = soup.find('h1')
        if h1_tag:
            dish_name = h1_tag.get_text(strip=True)
        
        if not dish_name:
            title_tag = soup.find('title')
            if title_tag:
                dish_name = title_tag.get_text(strip=True)
                dish_name = dish_name.split('|')[0].split('-')[0].strip()
        
        if not dish_name:
            # Fallback: extract from URL
            dish_name = recipe_url.split('/recipe/')[-1].rstrip('/').replace('-', ' ').title()
        
        # Extract ingredients text
        ingredients_text = ""
        
        # Strategy 1: Look for elements with itemprop="recipeIngredient" (most reliable)
        ingredient_elements = soup.find_all(attrs={'itemprop': 'recipeIngredient'})
        if ingredient_elements:
            ingredient_lines = []
            for elem in ingredient_elements:
                text = elem.get_text(strip=True)
                if text:
                    ingredient_lines.append(text)
            if ingredient_lines:
                ingredients_text = "\n".join(ingredient_lines)
        
        # Strategy 2: If not found, look for "Ingredients" heading and extract following text
        if not ingredients_text:
            ingredient_headings = soup.find_all(['h2', 'h3', 'h4', 'h5', 'h6'], string=lambda text: text and 'ingredient' in text.lower())
            
            for heading in ingredient_headings:
                # Get parent container
                parent = heading.parent
                if parent:
                    # Get all text content from parent, split by lines
                    text_content = parent.get_text(separator='\n', strip=True)
                    lines = text_content.split('\n')
                    
                    # Find where "Ingredients" appears and collect lines after it
                    heading_found = False
                    ingredient_lines = []
                    
                    for line in lines:
                        # Check if we've found the ingredients heading
                        if 'ingredient' in line.lower():
                            heading_found = True
                            continue
                        
                        # Process lines after the heading
                        if heading_found:
                            line = line.strip()
                            if not line or len(line) < 2:
                                continue
                            
                            # Stop if we hit another section heading
                            if any(keyword in line.lower() for keyword in ['method', 'nutritional', 'calories', 'protein', 'carbs', 'fats', 'more recipes', 'step']):
                                break
                            
                            ingredient_lines.append(line)
                    
                    if ingredient_lines:
                        ingredients_text = "\n".join(ingredient_lines)
                        break
        
        return dish_name, ingredients_text
        
    except Exception as e:
        print(f"    Error extracting data from {recipe_url}: {e}")
        return None, ""

def save_recipe_data(recipe_data, output_filename=None):
    """Save recipe data to JSON file."""
    if output_filename is None:
        output_filename = SCRAPPER_DIR / 'recipe_data.json'
    output_path = Path(output_filename) if not isinstance(output_filename, Path) else output_filename
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(recipe_data, f, indent=2, ensure_ascii=False)
    print(f"  ✓ Saved {len(recipe_data)} recipes to {output_filename}")
    if len(recipe_data) > 0:
        print(f"    Latest: {recipe_data[-1].get('dish', 'Unknown')}")

def extract_all_recipes(recipe_links, output_filename=None, save_interval=5):
    if output_filename is None:
        output_filename = SCRAPPER_DIR / 'recipe_data.json'
    """Extract data from all recipe links."""
    # Load existing data if resuming
    existing_data, processed_urls = load_existing_data(output_filename)
    recipe_data = existing_data.copy()
    
    driver = setup_driver()
    if not driver:
        return
    
    # Setup signal handler for graceful shutdown
    def signal_handler(sig, frame):
        print("\n\n⚠ Keyboard interrupt detected. Saving progress...")
        save_recipe_data(recipe_data, output_filename)
        print(f"Progress saved. Total recipes: {len(recipe_data)}")
        print("You can resume by running the script again.")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        print("=" * 60)
        print("Extracting Recipe Data from FITTR")
        print("=" * 60)
        
        if processed_urls:
            print(f"Resuming: Found {len(processed_urls)} already processed recipes")
        
        total_links = len(recipe_links)
        processed_count = 0
        new_count = 0
        skipped_count = 0
        
        for i, recipe_url in enumerate(recipe_links, 1):
            # Skip if already processed
            if recipe_url in processed_urls:
                skipped_count += 1
                continue
            
            print(f"\nProcessing {i}/{total_links}: {recipe_url}")
            
            dish_name, ingredients_text = extract_recipe_data(driver, recipe_url)
            
            if dish_name and ingredients_text:
                recipe_data.append({
                    "url": recipe_url,
                    "dish": dish_name,
                    "ingredients": ingredients_text
                })
                new_count += 1
                processed_count += 1
                print(f"  ✓ Extracted: {dish_name}")
                print(f"    Ingredients: {len(ingredients_text)} characters")
            elif dish_name:
                # Dish found but no ingredients
                recipe_data.append({
                    "url": recipe_url,
                    "dish": dish_name,
                    "ingredients": ""
                })
                new_count += 1
                processed_count += 1
                print(f"  ⚠ Extracted dish but no ingredients: {dish_name}")
            else:
                print(f"  ✗ Failed to extract data")
            
            # Save incrementally
            if new_count > 0 and new_count % save_interval == 0:
                print(f"\n  Saving progress ({new_count} new recipes since last save)...")
                save_recipe_data(recipe_data, output_filename)
            
            # Be polite - add delay between requests
            time.sleep(1)
        
        # Final save
        print(f"\n{'=' * 60}")
        print(f"Extraction completed!")
        print(f"  Total recipes: {len(recipe_data)}")
        print(f"  New recipes: {new_count}")
        print(f"  Skipped (already processed): {skipped_count}")
        print(f"{'=' * 60}")
        
        save_recipe_data(recipe_data, output_filename)
        
    except KeyboardInterrupt:
        print("\n\n⚠ Keyboard interrupt detected. Saving progress...")
        save_recipe_data(recipe_data, output_filename)
        print(f"Progress saved. Total recipes: {len(recipe_data)}")
        print("You can resume by running the script again.")
    finally:
        driver.quit()

def main():
    # Load recipe links
    recipe_links = load_recipe_links()
    
    if not recipe_links:
        print("No recipe links found. Please run extract_recipe_links.py first.")
        return
    
    # Extract recipe data
    extract_all_recipes(recipe_links, save_interval=5)
    
    print("\n✓ Recipe data extraction completed!")

if __name__ == "__main__":
    main()

