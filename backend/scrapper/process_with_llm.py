"""
Process recipe ingredients using Gemma 3 4B offline LLM model via Ollama.
Loops over recipe_data.json, uses scrapper_prompt.txt, and saves structured ingredient data.
"""
import json
import time
import os
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("Error: requests is required.")
    print("Install with: uv pip install requests")
    sys.exit(1)

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    print("Warning: tqdm not found. Progress bar will not be displayed.")
    print("Install with: uv pip install tqdm")
    TQDM_AVAILABLE = False
    
    # Create a dummy tqdm class that mimics tqdm interface
    class DummyTqdm:
        def __init__(self, iterable, *args, **kwargs):
            self.iterable = iterable
            self.desc = kwargs.get('desc', '')
            self.unit = kwargs.get('unit', '')
            self.ncols = kwargs.get('ncols', 100)
            self.bar_format = kwargs.get('bar_format', '')
        
        def __iter__(self):
            return iter(self.iterable)
        
        def set_description(self, desc):
            self.desc = desc
        
        def set_postfix(self, postfix):
            pass
        
        def write(self, s):
            print(s)
        
        def close(self):
            pass
    
    def tqdm(iterable, *args, **kwargs):
        return DummyTqdm(iterable, *args, **kwargs)

# Try to use ollama package if available, otherwise use requests
try:
    import ollama
    USE_OLLAMA_PACKAGE = True
except ImportError:
    USE_OLLAMA_PACKAGE = False
    print("Note: ollama package not found, using HTTP API instead.")
    print("You can install it with: uv pip install ollama (optional)")

# Model configuration
MODEL_NAME = "gemma3:4b"  # Gemma 3 4B model via Ollama
OLLAMA_API_URL = "http://localhost:11434/api/generate"  # Default Ollama API endpoint

# File paths relative to scrapper directory
from pathlib import Path
SCRAPPER_DIR = Path(__file__).parent
PROMPT_FILE = SCRAPPER_DIR.parent / 'prompts' / 'scrapper_prompt.txt'
RECIPE_DATA_FILE = SCRAPPER_DIR / 'recipe_data.json'
OUTPUT_FILE = SCRAPPER_DIR / 'recipe_ingredients_structured.json'

# Processing configuration
PAUSE_BETWEEN_RECIPES = 3.0  # seconds to pause between recipes (increased to avoid overheating)
PAUSE_AFTER_BATCH = 8.0  # seconds to pause after every batch save (increased for cooling)
PAUSE_AFTER_LLM_CALL = 1.0  # seconds to pause after each LLM call (to avoid overheating)
BATCH_SIZE = 5  # Save after every N recipes (changed from 10 to 5)
MAX_NEW_TOKENS = 512  # Maximum tokens for LLM response
TEMPERATURE = 0.3  # Lower temperature for more deterministic output (0.0-1.0)

# Test mode: Set to True to process only first 3 recipes for testing
TEST_MODE = False  # Changed to False to process all recipes
TEST_LIMIT = 3  # Number of recipes to process in test mode

def load_prompt_template(prompt_file=None):
    """Load the prompt template from file."""
    if prompt_file is None:
        prompt_file = PROMPT_FILE
    prompt_path = Path(prompt_file) if not isinstance(prompt_file, Path) else prompt_file
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            template = f.read()
        print(f"✓ Loaded prompt template from {prompt_file}")
        return template
    except FileNotFoundError:
        print(f"✗ Error: {prompt_file} not found!")
        return None
    except Exception as e:
        print(f"✗ Error loading prompt template: {e}")
        return None

def load_recipe_data(recipe_file=None):
    """Load recipe data from JSON file."""
    if recipe_file is None:
        recipe_file = RECIPE_DATA_FILE
    recipe_path = Path(recipe_file) if not isinstance(recipe_file, Path) else recipe_file
    try:
        with open(recipe_path, 'r', encoding='utf-8') as f:
            recipes = json.load(f)
        print(f"✓ Loaded {len(recipes)} recipes from {recipe_file}")
        return recipes
    except FileNotFoundError:
        print(f"✗ Error: {recipe_file} not found!")
        return None
    except json.JSONDecodeError as e:
        print(f"✗ Error parsing JSON: {e}")
        return None
    except Exception as e:
        print(f"✗ Error loading recipe data: {e}")
        return None

def load_existing_output(output_file=None):
    """Load existing processed recipes for resume functionality."""
    if output_file is None:
        output_file = OUTPUT_FILE
    output_path = Path(output_file) if not isinstance(output_file, Path) else output_file
    if not output_path.exists():
        return []
    
    try:
        with open(output_path, 'r', encoding='utf-8') as f:
            existing = json.load(f)
        print(f"✓ Found {len(existing)} existing processed recipes in {output_file}")
        return existing
    except Exception as e:
        print(f"⚠ Warning: Could not load existing output: {e}")
        return []

def create_full_prompt(template, ingredient_text):
    """Replace {INGREDIENT_TEXT} placeholder with actual ingredient text."""
    if '{INGREDIENT_TEXT}' not in template:
        print("⚠ Warning: {INGREDIENT_TEXT} placeholder not found in template!")
        return template + "\n\n" + ingredient_text
    return template.replace('{INGREDIENT_TEXT}', ingredient_text)

def extract_json_from_response(response_text):
    """Extract JSON from LLM response, handling markdown code blocks."""
    response_text = response_text.strip()
    
    # Try to find JSON in markdown code blocks
    if '```json' in response_text:
        start = response_text.find('```json') + 7
        end = response_text.find('```', start)
        if end != -1:
            response_text = response_text[start:end].strip()
    elif '```' in response_text:
        start = response_text.find('```') + 3
        end = response_text.find('```', start)
        if end != -1:
            response_text = response_text[start:end].strip()
    
    # Try to find JSON object boundaries
    start_idx = response_text.find('{')
    end_idx = response_text.rfind('}')
    
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = response_text[start_idx:end_idx + 1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass
    
    # If no valid JSON found, return empty dict
    print("⚠ Warning: Could not extract valid JSON from response")
    return {}

def clean_unclear_quantities(ingredients_dict):
    """Clean up unclear quantities - replace with empty string if quantity is unclear."""
    cleaned = {}
    unclear_keywords = ['optional', 'as needed', 'to taste', 'as required']
    
    for ingredient, quantity in ingredients_dict.items():
        quantity_str = str(quantity).strip()
        
        # If value equals key (e.g., "Rice": "Rice"), it's unclear
        if quantity_str.lower() == ingredient.lower():
            cleaned[ingredient] = ""
        # If quantity contains unclear keywords, make it empty
        elif any(keyword in quantity_str.lower() for keyword in unclear_keywords):
            cleaned[ingredient] = ""
        # If quantity is just the ingredient name repeated (case-insensitive partial match)
        elif ingredient.lower() in quantity_str.lower() and len(quantity_str) > len(ingredient) * 0.8:
            # Check if it's likely just the ingredient name without actual quantity
            # (e.g., "Rice": "Rice, chana" where chana is separate)
            if not any(char.isdigit() for char in quantity_str):
                # No numbers found, likely unclear
                cleaned[ingredient] = ""
            else:
                cleaned[ingredient] = quantity_str
        else:
            cleaned[ingredient] = quantity_str
    
    return cleaned

def check_ollama_connection():
    """Check if Ollama is running and model is available."""
    print(f"\n{'='*60}")
    print(f"Checking Ollama Connection")
    print(f"{'='*60}")
    
    try:
        # Check if Ollama service is running
        if USE_OLLAMA_PACKAGE:
            # Try to list models to verify connection
            try:
                models_response = ollama.list()
                print(f"✓ Ollama is running")
                
                # Handle different response formats
                # ollama.list() returns a ListResponse object with .models attribute
                if hasattr(models_response, 'models'):
                    models_list = models_response.models
                elif isinstance(models_response, dict) and 'models' in models_response:
                    models_list = models_response['models']
                elif isinstance(models_response, list):
                    models_list = models_response
                else:
                    models_list = []
                
                # Extract model names from the list
                model_names = []
                for m in models_list:
                    if hasattr(m, 'model'):  # Model object with .model attribute
                        model_names.append(m.model)
                    elif isinstance(m, dict):
                        model_names.append(m.get('name', m.get('model', str(m))))
                    else:
                        model_names.append(str(m))
                
                print(f"  Available models: {model_names}")
                
                # Check if our model is available (exact match or partial match)
                if MODEL_NAME not in model_names:
                    # Check for partial matches (e.g., "gemma3:4b" might be stored as "gemma3:4b" or "gemma3")
                    found = any(MODEL_NAME in name or name in MODEL_NAME for name in model_names)
                    if not found:
                        print(f"\n⚠ Warning: Model '{MODEL_NAME}' not found in available models.")
                        print(f"  Please pull it with: ollama pull {MODEL_NAME}")
                        return False
                
                return True
            except Exception as e:
                print(f"✗ Error connecting to Ollama: {e}")
                import traceback
                traceback.print_exc()
                return False
        else:
            # Use HTTP API
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code == 200:
                print(f"✓ Ollama is running")
                models_data = response.json()
                model_names = [m['name'] for m in models_data.get('models', [])]
                print(f"  Available models: {model_names}")
                
                if MODEL_NAME not in model_names:
                    print(f"\n⚠ Warning: Model '{MODEL_NAME}' not found in available models.")
                    print(f"  Please pull it with: ollama pull {MODEL_NAME}")
                    return False
                
                return True
            else:
                print(f"✗ Ollama API returned status {response.status_code}")
                return False
                
    except requests.exceptions.ConnectionError:
        print(f"✗ Cannot connect to Ollama at http://localhost:11434")
        print(f"\nPlease ensure Ollama is running:")
        print(f"  1. Install Ollama: https://ollama.com")
        print(f"  2. Start Ollama service")
        print(f"  3. Pull the model: ollama pull {MODEL_NAME}")
        return False
    except Exception as e:
        print(f"✗ Error checking Ollama: {e}")
        return False

def process_with_llm(prompt):
    """Process prompt with Ollama LLM and return response."""
    try:
        if USE_OLLAMA_PACKAGE:
            # Use ollama Python package
            response = ollama.generate(
                model=MODEL_NAME,
                prompt=prompt,
                options={
                    'temperature': TEMPERATURE,
                    'num_predict': MAX_NEW_TOKENS,
                }
            )
            return response.get('response', '')
        else:
            # Use HTTP API
            payload = {
                'model': MODEL_NAME,
                'prompt': prompt,
                'stream': False,
                'options': {
                    'temperature': TEMPERATURE,
                    'num_predict': MAX_NEW_TOKENS,
                }
            }
            
            response = requests.post(OLLAMA_API_URL, json=payload, timeout=120)
            response.raise_for_status()
            
            result = response.json()
            return result.get('response', '')
        
    except requests.exceptions.Timeout:
        print(f"  ⚠ Request timeout - model may be slow, consider increasing pause time")
        return ""
    except Exception as e:
        print(f"  ✗ Error during LLM processing: {e}")
        return ""

def save_results(results, output_file=None):
    """Save processed results to JSON file."""
    if output_file is None:
        output_file = OUTPUT_FILE
    output_path = Path(output_file) if not isinstance(output_file, Path) else output_file
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"✗ Error saving results: {e}")
        return False

def main():
    """Main processing function."""
    print("=" * 60)
    print("Recipe Ingredient Processing with Gemma 3 4B LLM")
    print("=" * 60)
    
    # Load prompt template
    prompt_template = load_prompt_template()
    if not prompt_template:
        return
    
    # Load recipe data
    recipes = load_recipe_data()
    if not recipes:
        return
    
    # Load existing results for resume
    processed_recipes = load_existing_output()
    processed_urls = {r.get('url') for r in processed_recipes}
    
    # Filter out already processed recipes
    remaining_recipes = [r for r in recipes if r.get('url') not in processed_urls]
    
    # Test mode: Limit to first N recipes
    if TEST_MODE:
        print(f"\n{'='*60}")
        print(f"🧪 TEST MODE: Processing only first {TEST_LIMIT} recipes")
        print(f"{'='*60}")
        remaining_recipes = remaining_recipes[:TEST_LIMIT]
        print(f"Limited to {len(remaining_recipes)} recipes for testing")
    
    if not remaining_recipes:
        if TEST_MODE:
            print(f"\n⚠ No recipes to process in test mode!")
        else:
            print(f"\n✓ All {len(recipes)} recipes have already been processed!")
        return
    
    if not TEST_MODE:
        print(f"\nProcessing {len(remaining_recipes)} remaining recipes...")
        print(f"(Skipping {len(recipes) - len(remaining_recipes)} already processed)")
    
    # Check Ollama connection and model availability
    if not check_ollama_connection():
        print(f"\n✗ Cannot proceed without Ollama connection.")
        print(f"Please ensure Ollama is running and model '{MODEL_NAME}' is available.")
        return
    
    print(f"\n{'='*60}")
    print("Starting Processing")
    print(f"{'='*60}\n")
    
    # Process each recipe with progress bar
    total_processed = len(processed_recipes)
    
    # Create progress bar
    pbar = tqdm(
        remaining_recipes,
        desc="Processing recipes",
        unit="recipe",
        ncols=100,
        bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
    )
    
    for recipe in pbar:
        dish_name = recipe.get('dish', 'Unknown')
        ingredient_text = recipe.get('ingredients', '')
        url = recipe.get('url', '')
        
        # Update progress bar description
        pbar.set_description(f"Processing: {dish_name[:30]}")
        
        if not ingredient_text:
            pbar.write(f"  ⚠ Skipping {dish_name}: No ingredient text found")
            continue
        
        # Create full prompt
        full_prompt = create_full_prompt(prompt_template, ingredient_text)
        
        # Process with LLM
        try:
            response = process_with_llm(full_prompt)
            
            # Pause after LLM call to avoid overheating
            time.sleep(PAUSE_AFTER_LLM_CALL)
            
            # Extract JSON from response
            structured_ingredients = extract_json_from_response(response)
            
            # Clean up unclear quantities
            structured_ingredients = clean_unclear_quantities(structured_ingredients)
            
            # Create result entry
            result_entry = {
                "url": url,
                "dish": dish_name,
                "ingredients_raw": ingredient_text,
                "ingredients_structured": structured_ingredients,
                "llm_response": response[:200] + "..." if len(response) > 200 else response  # Store first 200 chars for debugging
            }
            
            processed_recipes.append(result_entry)
            total_processed += 1
            
            # Update progress bar postfix
            pbar.set_postfix({
                'ingredients': len(structured_ingredients),
                'total': total_processed
            })
            
        except Exception as e:
            pbar.write(f"  ✗ Error processing {dish_name}: {e}")
            # Still save the entry with error info
            result_entry = {
                "url": url,
                "dish": dish_name,
                "ingredients_raw": ingredient_text,
                "ingredients_structured": {},
                "error": str(e)
            }
            processed_recipes.append(result_entry)
            total_processed += 1
        
        # Pause between recipes
        time.sleep(PAUSE_BETWEEN_RECIPES)
        
        # Save periodically
        if total_processed % BATCH_SIZE == 0:
            pbar.write(f"  💾 Saving progress... ({total_processed} recipes processed)")
            save_results(processed_recipes)
            time.sleep(PAUSE_AFTER_BATCH)
    
    # Close progress bar
    pbar.close()
    
    # Final save
    print(f"\n💾 Saving final results...")
    if save_results(processed_recipes):
        print(f"✓ Successfully saved {total_processed} processed recipes to {OUTPUT_FILE}")
    else:
        print(f"✗ Failed to save results!")
    
    print(f"\n{'='*60}")
    print("Processing Complete!")
    print(f"{'='*60}")
    print(f"Total recipes processed: {total_processed}")
    print(f"Output file: {OUTPUT_FILE}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠ Keyboard interrupt detected. Saving progress...")
        # Try to save current progress
        try:
            processed_recipes = load_existing_output()
            save_results(processed_recipes)
            print(f"✓ Progress saved. You can resume by running the script again.")
        except:
            print("✗ Could not save progress.")
        sys.exit(0)

