import json
import os
import csv
from pathlib import Path

# Try to import requests for Ollama HTTP API
try:
    import requests
except ImportError:
    print("Error: requests is required for grocery list generation.")
    print("Install with: uv pip install requests")
    requests = None

# Try to use ollama package if available, otherwise use requests
try:
    import ollama
    USE_OLLAMA_PACKAGE = True
except ImportError:
    USE_OLLAMA_PACKAGE = False

# File paths relative to backend directory
BACKEND_DIR = Path(__file__).parent
PROFILES_FILE = BACKEND_DIR / 'user_profiles.json'
GROCERY_PROMPT_FILE = BACKEND_DIR / 'prompts' / 'grocery_prompt.txt'
CORRECTION_PROMPT_FILE = BACKEND_DIR / 'prompts' / 'correction_prompt.txt'
CSV_FILE = BACKEND_DIR / 'ifct2017_compositions.csv'

# LLM Configuration
MODEL_NAME = "gemma3:4b"  # Gemma 3 4B model via Ollama
OLLAMA_API_URL = "http://localhost:11434/api/generate"
MAX_NEW_TOKENS = 2048  # Increased for grocery list generation
TEMPERATURE = 0.1  # Very low temperature for more deterministic, consistent output based on user-specific requirements  # Lower temperature for more deterministic output (increased slightly from 0.1 to allow some variation while maintaining consistency)


def load_profiles():
    """Load existing user profiles from JSON file."""
    if PROFILES_FILE.exists():
        try:
            with open(PROFILES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def save_profiles(profiles):
    """Save user profiles to JSON file."""
    try:
        with open(PROFILES_FILE, 'w', encoding='utf-8') as f:
            json.dump(profiles, f, indent=2, ensure_ascii=False)
        return True
    except IOError as e:
        print(f"Error saving profile: {e}")
        return False


def check_username_unique(username, profiles):
    """Check if username is already taken."""
    return username not in profiles


def get_food_macros_from_csv(food_name, csv_file=None):
    if csv_file is None:
        csv_file = CSV_FILE
    """
    Get macros per 100g for a food item from the CSV file.
    Returns dict with protein_grams, carbs_grams, fat_grams, energy_kcal per 100g.
    """
    csv_path = Path(csv_file) if not isinstance(csv_file, Path) else csv_file
    if not csv_path.exists():
        return None
    
    food_name_lower = food_name.lower().strip()
    
    try:
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                csv_food_name = row.get('Food Name', '').strip()
                csv_food_name_lower = csv_food_name.lower()
                
                # Try exact match first
                if csv_food_name_lower == food_name_lower:
                    return extract_macros_from_row(row)
                
                # Try partial match (food name contains CSV name or vice versa)
                if food_name_lower in csv_food_name_lower or csv_food_name_lower in food_name_lower:
                    return extract_macros_from_row(row)
                
                # Try matching key words (e.g., "Rice, raw, milled" matches "Rice")
                food_words = set(food_name_lower.split(','))
                csv_words = set(csv_food_name_lower.split(','))
                if food_words & csv_words:  # If there's any word overlap
                    return extract_macros_from_row(row)
    except Exception as e:
        print(f"⚠ Warning: Error reading CSV file: {e}")
    
    return None


def extract_macros_from_row(row):
    """Extract macros from a CSV row."""
    protein = float(row.get('Protein', 0) or 0)
    carbs = float(row.get('Carbohydrate', 0) or 0)
    fat = float(row.get('Total Fat', 0) or 0)
    energy = float(row.get('Energy', 0) or 0)
    
    # Calculate fat from fatty acids if Total Fat is 0
    if fat == 0:
        sat_fat = float(row.get('Saturated Fatty acids', 0) or 0)
        mono_fat = float(row.get('Monounsaturated Fatty acids', 0) or 0)
        poly_fat = float(row.get('Polyunsaturated Fatty acids', 0) or 0)
        total_fa = sat_fat + mono_fat + poly_fat
        if total_fa > 0:
            fat = total_fa
    
    # Calculate energy if missing
    if energy == 0 and (protein > 0 or carbs > 0 or fat > 0):
        energy = (protein * 4) + (carbs * 4) + (fat * 9)
    
    return {
        'protein_grams': protein,
        'carbs_grams': carbs,
        'fat_grams': fat,
        'energy_kcal': energy
    }


def recalculate_macros_from_csv(grocery_item):
    """
    Recalculate macros_per_item for a grocery item from CSV.
    Returns updated macros_per_item dict.
    """
    food_name = grocery_item.get('food_name', '')
    quantity_grams = grocery_item.get('quantity_grams', 0)
    
    if not food_name or quantity_grams <= 0:
        return {
            'protein_grams': 0,
            'carbs_grams': 0,
            'fat_grams': 0,
            'energy_kcal': 0
        }
    
    macros_per_100g = get_food_macros_from_csv(food_name)
    
    if macros_per_100g:
        # Calculate macros for the quantity
        return {
            'protein_grams': round(macros_per_100g['protein_grams'] * quantity_grams / 100, 2),
            'carbs_grams': round(macros_per_100g['carbs_grams'] * quantity_grams / 100, 2),
            'fat_grams': round(macros_per_100g['fat_grams'] * quantity_grams / 100, 2),
            'energy_kcal': round(macros_per_100g['energy_kcal'] * quantity_grams / 100, 2)
        }
    
    # If not found in CSV, return existing macros or 0
    existing_macros = grocery_item.get('macros_per_item', {})
    return existing_macros if existing_macros else {
        'protein_grams': 0,
        'carbs_grams': 0,
        'fat_grams': 0,
        'energy_kcal': 0
    }


def load_grocery_prompt(prompt_file=None):
    if prompt_file is None:
        prompt_file = GROCERY_PROMPT_FILE
    """Load the grocery prompt template from file."""
    prompt_path = Path(prompt_file) if not isinstance(prompt_file, Path) else prompt_file
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            template = f.read()
        return template
    except FileNotFoundError:
        print(f"⚠ Warning: {prompt_file} not found! Grocery list generation will be skipped.")
        return None
    except Exception as e:
        print(f"⚠ Warning: Error loading grocery prompt: {e}")
        return None


def extract_food_items_from_grocery_prompt(grocery_prompt_file=None):
    """Extract the food items list from grocery_prompt.txt."""
    if grocery_prompt_file is None:
        grocery_prompt_file = GROCERY_PROMPT_FILE
    prompt_path = Path(grocery_prompt_file) if not isinstance(grocery_prompt_file, Path) else grocery_prompt_file
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Find where food items start (line with 'Soya bean, white' or similar pattern)
        start_idx = None
        for i, line in enumerate(lines):
            if '| Protein:' in line and ('Soya bean' in line or 'Eggs' in line or 'Tuna' in line or 'Lentil dal' in line):
                start_idx = i
                break
        
        # Find where food items end (before '## Requirements')
        end_idx = None
        if start_idx:
            for i in range(start_idx, len(lines)):
                if '## Requirements' in lines[i]:
                    end_idx = i
                    break
        
        if start_idx and end_idx:
            food_items = ''.join(lines[start_idx:end_idx]).strip()
            return food_items
        else:
            print(f"⚠ Warning: Could not find food items section in {grocery_prompt_file}")
            return ""
    except Exception as e:
        print(f"⚠ Warning: Error extracting food items from grocery prompt: {e}")
        return ""


def load_correction_prompt(prompt_file=None):
    """Load the correction prompt template from file."""
    if prompt_file is None:
        prompt_file = CORRECTION_PROMPT_FILE
    prompt_path = Path(prompt_file) if not isinstance(prompt_file, Path) else prompt_file
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            template = f.read()
        return template
    except FileNotFoundError:
        print(f"⚠ Warning: {prompt_file} not found! Correction will be skipped.")
        return None
    except Exception as e:
        print(f"⚠ Warning: Error loading correction prompt: {e}")
        return None


def create_correction_prompt(template, previous_grocery_json, required_protein, required_carbs, required_fat, required_energy,
                             current_protein, current_carbs, current_fat, current_energy,
                             protein_coverage, carbs_coverage, fat_coverage, energy_coverage):
    """Fill in the correction prompt template with grocery data and requirements."""
    # Extract food items list from grocery prompt
    food_items_list = extract_food_items_from_grocery_prompt()
    
    prompt = template.replace('{PREVIOUS_GROCERY_JSON}', json.dumps(previous_grocery_json, indent=2))
    prompt = prompt.replace('{REQUIRED_PROTEIN}', str(round(required_protein, 2)))
    prompt = prompt.replace('{REQUIRED_CARBS}', str(round(required_carbs, 2)))
    prompt = prompt.replace('{REQUIRED_FAT}', str(round(required_fat, 2)))
    prompt = prompt.replace('{REQUIRED_ENERGY}', str(round(required_energy, 0)))
    prompt = prompt.replace('{CURRENT_PROTEIN}', str(round(current_protein, 2)))
    prompt = prompt.replace('{CURRENT_CARBS}', str(round(current_carbs, 2)))
    prompt = prompt.replace('{CURRENT_FAT}', str(round(current_fat, 2)))
    prompt = prompt.replace('{CURRENT_ENERGY}', str(round(current_energy, 2)))
    prompt = prompt.replace('{PROTEIN_COVERAGE}', str(round(protein_coverage, 2)))
    prompt = prompt.replace('{CARBS_COVERAGE}', str(round(carbs_coverage, 2)))
    prompt = prompt.replace('{FAT_COVERAGE}', str(round(fat_coverage, 2)))
    prompt = prompt.replace('{ENERGY_COVERAGE}', str(round(energy_coverage, 2)))
    prompt = prompt.replace('{FOOD_ITEMS_LIST}', food_items_list)
    return prompt


def create_grocery_prompt(template, user_name, username, weekly_protein, weekly_carbs, weekly_fat, weekly_energy, fitness_goal):
    """Fill in the grocery prompt template with user data."""
    prompt = template.replace('{USER_NAME}', user_name)
    prompt = prompt.replace('{USERNAME}', username)
    prompt = prompt.replace('{WEEKLY_PROTEIN}', str(round(weekly_protein, 2)))
    prompt = prompt.replace('{WEEKLY_CARBS}', str(round(weekly_carbs, 2)))
    prompt = prompt.replace('{WEEKLY_FAT}', str(round(weekly_fat, 2)))
    prompt = prompt.replace('{WEEKLY_ENERGY}', str(round(weekly_energy, 0)))
    prompt = prompt.replace('{FITNESS_GOAL}', fitness_goal)
    return prompt


def check_ollama_connection():
    """Check if Ollama is running and model is available."""
    if requests is None:
        return False
    
    try:
        if USE_OLLAMA_PACKAGE:
            try:
                models_response = ollama.list()
                if hasattr(models_response, 'models'):
                    models_list = models_response.models
                elif isinstance(models_response, dict) and 'models' in models_response:
                    models_list = models_response['models']
                elif isinstance(models_response, list):
                    models_list = models_response
                else:
                    models_list = []
                
                model_names = []
                for m in models_list:
                    if hasattr(m, 'model'):
                        model_names.append(m.model)
                    elif isinstance(m, dict):
                        model_names.append(m.get('name', m.get('model', str(m))))
                    else:
                        model_names.append(str(m))
                
                if MODEL_NAME not in model_names:
                    found = any(MODEL_NAME in name or name in MODEL_NAME for name in model_names)
                    if not found:
                        return False
                return True
            except Exception:
                return False
        else:
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m.get('name', '') for m in models]
                if MODEL_NAME not in model_names:
                    found = any(MODEL_NAME in name or name in MODEL_NAME for name in model_names)
                    if not found:
                        return False
                return True
            return False
    except requests.exceptions.ConnectionError:
        return False
    except Exception:
        return False


def generate_grocery_list_with_llm(prompt):
    """Generate grocery list using Ollama LLM."""
    if requests is None:
        return None
    
    # Add system instruction to enforce JSON-only output
    system_instruction = """You are a JSON generator. You MUST return ONLY valid JSON. Do NOT return markdown, text, explanations, or any other format. Your response must start with { and end with }. Return ONLY the JSON object."""
    
    # Prepend system instruction to prompt
    full_prompt = f"{system_instruction}\n\n{prompt}"
    
    try:
        if USE_OLLAMA_PACKAGE:
            response = ollama.generate(
                model=MODEL_NAME,
                prompt=full_prompt,
                options={
                    'temperature': TEMPERATURE,
                    'num_predict': MAX_NEW_TOKENS,
                }
            )
            return response.get('response', '')
        else:
            payload = {
                'model': MODEL_NAME,
                'prompt': full_prompt,
                'stream': False,
                'options': {
                    'temperature': TEMPERATURE,
                    'num_predict': MAX_NEW_TOKENS,
                }
            }
            # Timeout for gemma3:4b model
            # Large prompts with many food items can take 2-5 minutes
            response = requests.post(OLLAMA_API_URL, json=payload, timeout=300)  # 5 minutes
            response.raise_for_status()
            result = response.json()
            return result.get('response', '')
    except requests.exceptions.Timeout:
        print("  ⚠ Request timeout after 5 minutes - LLM model may be too slow")
        print("  Consider:")
        print("    1. Reducing the food items list in grocery_prompt.txt")
        print("    2. Checking if Ollama is running properly")
        print("    3. Ensuring gemma3:4b model is pulled: ollama pull gemma3:4b")
        return None
    except Exception as e:
        print(f"  ✗ Error during LLM processing: {e}")
        return None


def extract_json_from_response(response_text):
    """Extract JSON object from LLM response text."""
    if not response_text:
        return None
    
    import re
    
    # Remove markdown code blocks if present
    json_str = response_text.strip()
    if json_str.startswith('```'):
        # Remove ```json or ``` markers
        json_str = re.sub(r'^```(?:json)?\s*', '', json_str)
        json_str = re.sub(r'\s*```$', '', json_str)
        json_str = json_str.strip()
    
    # Try to parse as single JSON object first
    try:
        parsed = json.loads(json_str)
        if isinstance(parsed, dict) and ('grocery_list' in parsed or 'weekly_requirements' in parsed):
            return parsed
    except json.JSONDecodeError:
        pass
    
    # Try to find JSON object boundaries
    start_idx = json_str.find('{')
    end_idx = json_str.rfind('}')
    
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = json_str[start_idx:end_idx + 1]
        try:
            parsed = json.loads(json_str)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    
    # Handle multiple JSON objects (comma-separated)
    # Try to extract all JSON objects and combine them
    json_objects = []
    brace_count = 0
    start = -1
    
    for i, char in enumerate(json_str):
        if char == '{':
            if brace_count == 0:
                start = i
            brace_count += 1
        elif char == '}':
            brace_count -= 1
            if brace_count == 0 and start != -1:
                obj_str = json_str[start:i+1]
                try:
                    obj = json.loads(obj_str)
                    json_objects.append(obj)
                except json.JSONDecodeError:
                    pass
                start = -1
    
    # If we found multiple objects, try to combine them into expected structure
    if json_objects:
        # Check if objects have 'item' or 'food_name' field (individual grocery items)
        grocery_items = []
        for obj in json_objects:
            if isinstance(obj, dict):
                # Check if this looks like a grocery item
                if 'item' in obj or 'food_name' in obj or 'item_name' in obj or 'quantity' in obj or 'quantity_grams' in obj:
                    grocery_items.append(obj)
        
        if grocery_items:
            # Create proper structure
            return {
                'grocery_list': grocery_items
            }
        
        # If first object has expected structure, return it
        if isinstance(json_objects[0], dict) and ('grocery_list' in json_objects[0] or 'weekly_requirements' in json_objects[0]):
            return json_objects[0]
    
    # Last resort: try regex to find JSON objects
    json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
    matches = re.findall(json_pattern, json_str, re.DOTALL)
    for match in matches:
        try:
            parsed = json.loads(match)
            if isinstance(parsed, dict):
                if 'grocery_list' in parsed or 'weekly_requirements' in parsed:
                    return parsed
                # If it looks like a grocery item, wrap it
                if 'item' in parsed or 'food_name' in parsed or 'quantity' in parsed:
                    return {'grocery_list': [parsed]}
        except json.JSONDecodeError:
            continue
    
    return None


def calculate_macros():
    """
    Calculates the Total Daily Energy Expenditure (TDEE) and required
    macronutrients in grams for one week based on user input and fitness goals.
    Saves user profile to JSON file.
    """
    # --- 0. Load existing profiles ---
    profiles = load_profiles()
    
    # --- 1. Get User Personal Information ---
    print("--- Macronutrient Calculator ---")
    
    # Get Name
    while True:
        name = input("Enter your name: ").strip()
        if name:
            break
        else:
            print("Name cannot be empty. Please enter your name.")
    
    # Get Username (will update if exists with same name, reject if different name)
    username_exists = False
    while True:
        username = input("Enter your username: ").strip()
        if not username:
            print("Username cannot be empty. Please enter a username.")
            continue
        
        # Check if username exists
        username_exists = username in profiles
        if username_exists:
            existing_name = profiles[username].get('name', 'Unknown')
            # Check if the name matches
            if existing_name.lower() == name.lower():
                print(f"Username '{username}' found for '{existing_name}'. Profile will be updated.")
                break
            else:
                print(f"⚠ Username '{username}' is already taken by '{existing_name}'.")
                print(f"   Please choose a different username or use your correct name.")
                continue
        else:
            print(f"Creating new profile for '{username}'...")
            break
    
    print("\n--- Macronutrient Calculator ---")

    # Get Weight and Height
    while True:
        try:
            weight_kg = float(input("Enter weight (in kilograms, e.g., 70): "))
            height_cm = float(input("Enter height (in centimeters, e.g., 175): "))
            age = int(input("Enter age (in years, e.g., 30): "))
            if weight_kg > 0 and height_cm > 0 and age > 0:
                break
            else:
                print("Weight, height, and age must be positive numbers. Please try again.")
        except ValueError:
            print("Invalid input. Please enter numbers for weight, height, and age.")

    # Get Gender
    while True:
        gender_input = input("Enter gender (M for Male, F for Female): ").upper()
        if gender_input in ['M', 'F']:
            gender = gender_input
            break
        else:
            print("Invalid input. Please enter 'M' or 'F'.")

    # Get Activity Level (for TDEE multiplier)
    print("\n--- Select Your Activity Level ---")
    activity_levels = {
        '1': ('Sedentary', 1.2, 'Little to no exercise, desk job'),
        '2': ('Lightly Active', 1.375, 'Light exercise/sports 1-3 days/week'),
        '3': ('Moderately Active', 1.55, 'Moderate exercise/sports 3-5 days/week'),
        '4': ('Very Active', 1.725, 'Hard exercise/sports 6-7 days/week'),
        '5': ('Super Active', 1.9, 'Very hard exercise, physical job, or 2x training')
    }

    for key, (activity_name, _, desc) in activity_levels.items():
        print(f"[{key}] {activity_name} ({desc})")

    while True:
        activity_choice = input("Enter the number for your activity level: ")
        if activity_choice in activity_levels:
            _, activity_multiplier, _ = activity_levels[activity_choice]
            break
        else:
            print("Invalid choice. Please enter a number from 1 to 5.")

    # Get Fitness Goal (for Calorie Adjustment and Macro Split)
    print("\n--- Select Your Fitness Goal ---")
    goals = {
        '1': ('Muscle Gain (Bulk)', 400, {'Protein': 30, 'Carbs': 50, 'Fat': 20}, 'Gain ~0.5-1 kg/week'),
        '2': ('Fat Loss (Cut)', -500, {'Protein': 40, 'Carbs': 35, 'Fat': 25}, 'Loss ~0.5 kg/week'),
        '3': ('Maintenance', 0, {'Protein': 30, 'Carbs': 40, 'Fat': 30}, 'Maintain current weight')
    }

    for key, (goal_name_display, adj, _, _) in goals.items():
        adjustment_text = f"({'+' if adj > 0 else ''}{adj} kcal/day)" if adj != 0 else ""
        print(f"[{key}] {goal_name_display} {adjustment_text}")

    while True:
        goal_choice = input("Enter the number for your fitness goal: ")
        if goal_choice in goals:
            goal_name, calorie_adjustment, macro_split, _ = goals[goal_choice]
            break
        else:
            print("Invalid choice. Please enter a number from 1 to 3.")

    # --- 2. Calculate BMR and TDEE ---
    # Mifflin-St Jeor Formula
    if gender == 'M':
        # Men: (10 × weight in kg) + (6.25 × height in cm) - (5 × age in years) + 5
        bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
    else:
        # Women: (10 × weight in kg) + (6.25 × height in cm) - (5 × age in years) - 161
        bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161

    # TDEE = BMR x Activity Multiplier
    tdee = bmr * activity_multiplier

    # --- 3. Determine Daily Caloric Goal ---
    daily_calorie_goal = tdee + calorie_adjustment

    # --- 4. Calculate Daily and Weekly Macros in Grams ---
    # Calorie values per gram
    CAL_PROTEIN = 4
    CAL_CARB = 4
    CAL_FAT = 9

    # Calculate daily calories for each macro
    protein_cal = daily_calorie_goal * (macro_split['Protein'] / 100)
    carb_cal = daily_calorie_goal * (macro_split['Carbs'] / 100)
    fat_cal = daily_calorie_goal * (macro_split['Fat'] / 100)

    # Convert daily calories to grams
    daily_protein_g = protein_cal / CAL_PROTEIN
    daily_carb_g = carb_cal / CAL_CARB
    daily_fat_g = fat_cal / CAL_FAT

    # Calculate weekly macros
    WEEKLY_DAYS = 7
    weekly_protein_g = daily_protein_g * WEEKLY_DAYS
    weekly_carb_g = daily_carb_g * WEEKLY_DAYS
    weekly_fat_g = daily_fat_g * WEEKLY_DAYS
    weekly_energy_kcal = daily_calorie_goal * WEEKLY_DAYS

    # --- 5. Print Results ---
    print("\n" + "="*40)
    print(f"Goal: {goal_name} (Using a {macro_split['Protein']}/{macro_split['Carbs']}/{macro_split['Fat']} Split)")
    print("="*40)
    print(f"Estimated BMR (Basal Metabolic Rate): {bmr:.0f} kcal/day")
    print(f"Estimated TDEE (Total Daily Energy Expenditure): {tdee:.0f} kcal/day")
    print("-" * 40)
    print(f"DAILY Calorie Goal: {daily_calorie_goal:.0f} kcal")
    print(f"DAILY Macro Requirements:")
    print(f"  Protein: {daily_protein_g:.0f} grams")
    print(f"  Carbs:   {daily_carb_g:.0f} grams")
    print(f"  Fat:     {daily_fat_g:.0f} grams")
    print("-" * 40)
    print(f"WEEKLY Macro Requirements (in grams):")
    print(f"  Total Protein: {weekly_protein_g:.0f} grams")
    print(f"  Total Carbs:   {weekly_carb_g:.0f} grams")
    print(f"  Total Fat:     {weekly_fat_g:.0f} grams")
    print("="*40)
    
    # --- 6. Save User Profile ---
    # Get activity level name
    activity_name = activity_levels[activity_choice][0]
    
    # Create user profile
    user_profile = {
        "name": name,
        "username": username,
        "personal_info": {
            "weight_kg": weight_kg,
            "height_cm": height_cm,
            "age": age,
            "gender": gender
        },
        "activity_level": {
            "name": activity_name,
            "multiplier": activity_multiplier
        },
        "fitness_goal": {
            "name": goal_name,
            "calorie_adjustment": calorie_adjustment,
            "macro_split": macro_split
        },
        "calculations": {
            "bmr_kcal_per_day": round(bmr, 2),
            "tdee_kcal_per_day": round(tdee, 2),
            "daily_calorie_goal": round(daily_calorie_goal, 2),
            "daily_macros_grams": {
                "protein": round(daily_protein_g, 2),
                "carbs": round(daily_carb_g, 2),
                "fat": round(daily_fat_g, 2)
            },
            "weekly_macros_grams": {
                "protein": round(weekly_protein_g, 2),
                "carbs": round(weekly_carb_g, 2),
                "fat": round(weekly_fat_g, 2)
            }
        }
    }
    
    # Save profile to JSON file
    # If username exists, this will update the existing entry
    # If username is new, this will append/add the new entry
    profiles[username] = user_profile
    
    if save_profiles(profiles):
        if username_exists:
            print(f"\n✓ Profile updated successfully for user '{username}'!")
        else:
            print(f"\n✓ Profile saved successfully for user '{username}'!")
    else:
        print(f"\n⚠ Warning: Could not save profile. Results are still displayed above.")
    
    # --- 7. Generate Weekly Grocery List using LLM ---
    print("\n" + "="*40)
    print("Generating Weekly Grocery List...")
    print("="*40)
    
    # Load grocery prompt template
    grocery_template = load_grocery_prompt()
    
    if grocery_template:
        # Check Ollama connection
        if not check_ollama_connection():
            print("⚠ Ollama is not running or model is not available.")
            print("  Skipping grocery list generation.")
            print("  To enable grocery list generation:")
            print(f"    1. Ensure Ollama is running: https://ollama.com")
            print(f"    2. Pull the model: ollama pull {MODEL_NAME}")
        else:
            print("✓ Ollama connection verified")
            print("  Generating grocery list with LLM (this may take a minute)...")
            
            # Create full prompt with user data
            full_prompt = create_grocery_prompt(
                grocery_template,
                name,
                username,
                weekly_protein_g,
                weekly_carb_g,
                weekly_fat_g,
                weekly_energy_kcal,
                goal_name
            )
            
            # Debug: Verify prompt has user-specific data
            if '{USER_NAME}' in full_prompt or '{WEEKLY_PROTEIN}' in full_prompt:
                print("  ⚠ Warning: Prompt template placeholders not replaced!")
                print(f"    User: {name}, Weekly Protein: {weekly_protein_g:.0f}g")
            else:
                # Verify user-specific data is in prompt
                user_name_in_prompt = name in full_prompt
                protein_in_prompt = str(round(weekly_protein_g, 2)) in full_prompt
                carbs_in_prompt = str(round(weekly_carb_g, 2)) in full_prompt
                fat_in_prompt = str(round(weekly_fat_g, 2)) in full_prompt
                
                # Debug output to verify user-specific values
                print(f"  Debug: User-specific values in prompt:")
                print(f"    User: {name} (in prompt: {user_name_in_prompt})")
                print(f"    Required Protein: {weekly_protein_g:.2f}g (in prompt: {protein_in_prompt})")
                print(f"    Required Carbs: {weekly_carb_g:.2f}g (in prompt: {carbs_in_prompt})")
                print(f"    Required Fat: {weekly_fat_g:.2f}g (in prompt: {fat_in_prompt})")
                
                if not (user_name_in_prompt and protein_in_prompt and carbs_in_prompt and fat_in_prompt):
                    print(f"  ⚠ Warning: User-specific data may not be properly included in prompt!")
            
            # Generate grocery list
            print(f"  Requesting grocery list for: {name}")
            print(f"    Weekly Requirements: P:{weekly_protein_g:.2f}g C:{weekly_carb_g:.2f}g F:{weekly_fat_g:.2f}g E:{weekly_energy_kcal:.2f}kcal")
            print(f"    Fitness Goal: {goal_name}")
            llm_response = generate_grocery_list_with_llm(full_prompt)
            
            if llm_response:
                # Extract JSON from response
                grocery_data = extract_json_from_response(llm_response)
                
                # Debug: Print a snippet of the response to help diagnose issues
                if not grocery_data:
                    print(f"  ⚠ Debug: LLM response preview (first 500 chars):")
                    print(f"    {llm_response[:500]}")
                    print(f"\n  Attempting to parse multiple JSON objects...")
                    
                    # Try manual parsing for comma-separated JSON objects
                    import re
                    # Remove markdown code blocks
                    cleaned = llm_response.strip()
                    if cleaned.startswith('```'):
                        cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned)
                        cleaned = re.sub(r'\s*```$', '', cleaned)
                    
                    # Try to extract individual JSON objects
                    json_objects = []
                    brace_count = 0
                    start = -1
                    for i, char in enumerate(cleaned):
                        if char == '{':
                            if brace_count == 0:
                                start = i
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0 and start != -1:
                                obj_str = cleaned[start:i+1]
                                try:
                                    obj = json.loads(obj_str)
                                    json_objects.append(obj)
                                except json.JSONDecodeError:
                                    pass
                                start = -1
                    
                    if json_objects:
                        print(f"  Found {len(json_objects)} JSON objects, combining into grocery_list...")
                        grocery_data = {'grocery_list': json_objects}
                
                if grocery_data:
                    # Normalize the grocery list structure to handle different formats
                    # LLM might return 'item_name' or 'food_name', 'quantity' or 'quantity_grams'
                    # Handle both 'grocery_list' and 'items' keys
                    grocery_items = grocery_data.get('grocery_list') or grocery_data.get('items') or []
                    
                    if grocery_items:
                        normalized_list = []
                        total_protein = 0
                        total_carbs = 0
                        total_fat = 0
                        total_energy = 0
                        
                        for item in grocery_items:
                            normalized_item = {}
                            # Handle different field names
                            normalized_item['food_name'] = item.get('food_name') or item.get('item_name') or item.get('name', 'Unknown')
                            normalized_item['food_code'] = item.get('food_code', '')
                            normalized_item['quantity_grams'] = item.get('quantity_grams') or item.get('quantity', 0)
                            
                            # ALWAYS recalculate macros from CSV to ensure accuracy
                            # This fixes incorrect values from LLM
                            macros_item = recalculate_macros_from_csv(normalized_item)
                            normalized_item['macros_per_item'] = macros_item
                            
                            # Sum totals
                            total_protein += macros_item.get('protein_grams', 0) or 0
                            total_carbs += macros_item.get('carbs_grams', 0) or macros_item.get('carbohydrate_grams', 0) or 0
                            total_fat += macros_item.get('fat_grams', 0) or 0
                            total_energy += macros_item.get('energy_kcal', 0) or 0
                            
                            normalized_list.append(normalized_item)
                        
                        grocery_data['grocery_list'] = normalized_list
                        
                        # Add total macros purchased to grocery_data
                        grocery_data['total_macros_purchased'] = {
                            'protein_grams': round(total_protein, 2),
                            'carbs_grams': round(total_carbs, 2),
                            'fat_grams': round(total_fat, 2),
                            'energy_kcal': round(total_energy, 2)
                        }
                        
                        # Calculate macro coverage percentage
                        protein_pct = round((total_protein / weekly_protein_g * 100) if weekly_protein_g > 0 else 0, 2)
                        carbs_pct = round((total_carbs / weekly_carb_g * 100) if weekly_carb_g > 0 else 0, 2)
                        fat_pct = round((total_fat / weekly_fat_g * 100) if weekly_fat_g > 0 else 0, 2)
                        energy_pct = round((total_energy / weekly_energy_kcal * 100) if weekly_energy_kcal > 0 else 0, 2)
                        
                        grocery_data['macro_coverage'] = {
                            'protein_percentage': protein_pct,
                            'carbs_percentage': carbs_pct,
                            'fat_percentage': fat_pct,
                            'energy_percentage': energy_pct
                        }
                        
                        # Check if coverage is acceptable (within 20% for protein and carbs)
                        protein_diff = abs(protein_pct - 100)
                        carbs_diff = abs(carbs_pct - 100)
                        fat_diff = abs(fat_pct - 100)
                        
                        # Flag if coverage is poor
                        poor_coverage = protein_diff > 30 or carbs_diff > 30 or fat_diff > 40
                        grocery_data['coverage_warning'] = poor_coverage
                        if poor_coverage:
                            grocery_data['coverage_issues'] = []
                            if protein_diff > 30:
                                grocery_data['coverage_issues'].append(f"Protein coverage {protein_pct:.1f}% (target: 100%, difference: {protein_diff:.1f}%)")
                            if carbs_diff > 30:
                                grocery_data['coverage_issues'].append(f"Carbs coverage {carbs_pct:.1f}% (target: 100%, difference: {carbs_diff:.1f}%)")
                            if fat_diff > 40:
                                grocery_data['coverage_issues'].append(f"Fat coverage {fat_pct:.1f}% (target: 100%, difference: {fat_diff:.1f}%)")
                            
                            # Try to correct the grocery list using correction prompt
                            print(f"\n  ⚠ Coverage is poor. Attempting to correct quantities...")
                            correction_template = load_correction_prompt()
                            
                            if correction_template:
                                # Create correction prompt
                                correction_prompt = create_correction_prompt(
                                    correction_template,
                                    grocery_data,  # Previous grocery JSON
                                    weekly_protein_g, weekly_carb_g, weekly_fat_g, weekly_energy_kcal,  # Required
                                    total_protein, total_carbs, total_fat, total_energy,  # Current
                                    protein_pct, carbs_pct, fat_pct, energy_pct  # Coverage percentages
                                )
                                
                                # Generate corrected grocery list
                                print(f"  Requesting corrected grocery list from LLM...")
                                corrected_response = generate_grocery_list_with_llm(correction_prompt)
                                
                                if corrected_response:
                                    corrected_data = extract_json_from_response(corrected_response)
                                    
                                    if corrected_data and 'grocery_list' in corrected_data:
                                        # Use corrected grocery list
                                        print(f"  ✓ Received corrected grocery list from LLM")
                                        grocery_data = corrected_data
                                        
                                        # Recalculate totals and coverage from corrected data
                                        corrected_items = grocery_data.get('grocery_list', [])
                                        if corrected_items:
                                            # Recalculate totals if not already present
                                            if 'total_macros_purchased' not in grocery_data:
                                                total_protein_corrected = 0
                                                total_carbs_corrected = 0
                                                total_fat_corrected = 0
                                                total_energy_corrected = 0
                                                
                                                for item in corrected_items:
                                                    macros = item.get('macros_per_item', {})
                                                    total_protein_corrected += macros.get('protein_grams', 0) or 0
                                                    total_carbs_corrected += macros.get('carbs_grams', 0) or macros.get('carbohydrate_grams', 0) or 0
                                                    total_fat_corrected += macros.get('fat_grams', 0) or 0
                                                    total_energy_corrected += macros.get('energy_kcal', 0) or 0
                                                
                                                grocery_data['total_macros_purchased'] = {
                                                    'protein_grams': round(total_protein_corrected, 2),
                                                    'carbs_grams': round(total_carbs_corrected, 2),
                                                    'fat_grams': round(total_fat_corrected, 2),
                                                    'energy_kcal': round(total_energy_corrected, 2)
                                                }
                                            
                                            # Recalculate coverage if not already present
                                            if 'macro_coverage' not in grocery_data:
                                                totals = grocery_data.get('total_macros_purchased', {})
                                                total_protein_corrected = totals.get('protein_grams', 0)
                                                total_carbs_corrected = totals.get('carbs_grams', 0)
                                                total_fat_corrected = totals.get('fat_grams', 0)
                                                total_energy_corrected = totals.get('energy_kcal', 0)
                                                
                                                protein_pct_corrected = round((total_protein_corrected / weekly_protein_g * 100) if weekly_protein_g > 0 else 0, 2)
                                                carbs_pct_corrected = round((total_carbs_corrected / weekly_carb_g * 100) if weekly_carb_g > 0 else 0, 2)
                                                fat_pct_corrected = round((total_fat_corrected / weekly_fat_g * 100) if weekly_fat_g > 0 else 0, 2)
                                                energy_pct_corrected = round((total_energy_corrected / weekly_energy_kcal * 100) if weekly_energy_kcal > 0 else 0, 2)
                                                
                                                grocery_data['macro_coverage'] = {
                                                    'protein_percentage': protein_pct_corrected,
                                                    'carbs_percentage': carbs_pct_corrected,
                                                    'fat_percentage': fat_pct_corrected,
                                                    'energy_percentage': energy_pct_corrected
                                                }
                                            
                                            # Check if correction improved coverage
                                            coverage = grocery_data.get('macro_coverage', {})
                                            protein_pct_corrected = coverage.get('protein_percentage', 0)
                                            carbs_pct_corrected = coverage.get('carbs_percentage', 0)
                                            fat_pct_corrected = coverage.get('fat_percentage', 0)
                                            
                                            protein_diff_corrected = abs(protein_pct_corrected - 100)
                                            carbs_diff_corrected = abs(carbs_pct_corrected - 100)
                                            fat_diff_corrected = abs(fat_pct_corrected - 100)
                                            
                                            poor_coverage_corrected = protein_diff_corrected > 30 or carbs_diff_corrected > 30 or fat_diff_corrected > 40
                                            grocery_data['coverage_warning'] = poor_coverage_corrected
                                            
                                            if not poor_coverage_corrected:
                                                print(f"  ✓ Correction successful! Coverage is now within acceptable range.")
                                            else:
                                                print(f"  ⚠ Correction attempted but coverage still needs improvement.")
                                            
                                            # Mark as corrected
                                            grocery_data['corrected'] = True
                                    else:
                                        print(f"  ⚠ Could not parse corrected grocery list. Using original list.")
                            else:
                                print(f"  ⚠ Correction prompt not available. Using original grocery list.")
                    
                    # Add grocery list to user profile
                    user_profile['weekly_grocery_list'] = grocery_data
                    
                    # Update profiles and save
                    profiles[username] = user_profile
                    
                    if save_profiles(profiles):
                        print("✓ Weekly grocery list generated and saved to profile!")
                        print(f"\n  {'='*60}")
                        print(f"  GROCERY LIST SUMMARY")
                        print(f"  {'='*60}")
                        
                        # Display grocery items (use normalized list)
                        display_items = grocery_data.get('grocery_list', [])
                        
                        # Debug: Check if we have items
                        if not display_items:
                            print(f"  ⚠ Debug: No 'grocery_list' found, checking 'items'...")
                            display_items = grocery_data.get('items', [])
                            if display_items:
                                print(f"  ✓ Found {len(display_items)} items in 'items' key")
                        
                        if display_items:
                            print(f"\n  Items ({len(display_items)}):")
                            for idx, item in enumerate(display_items, 1):
                                # Handle both formats: 'food_name'/'quantity_grams' or 'item_name'/'quantity'
                                food_name = item.get('food_name') or item.get('item_name') or item.get('name', 'Unknown')
                                quantity = item.get('quantity_grams') or item.get('quantity', 0)
                                macros = item.get('macros_per_item', {})
                                print(f"    {idx}. {food_name}: {quantity}g")
                                if macros and (macros.get('protein_grams', 0) > 0 or macros.get('carbs_grams', 0) > 0 or macros.get('fat_grams', 0) > 0):
                                    print(f"       Macros: P:{macros.get('protein_grams', 0):.1f}g, C:{macros.get('carbs_grams', 0):.1f}g, F:{macros.get('fat_grams', 0):.1f}g, E:{macros.get('energy_kcal', 0):.1f}kcal")
                        else:
                            print("  ⚠ No items found in grocery list!")
                        
                        # Display comparison: Required vs Purchased
                        if 'total_macros_purchased' in grocery_data:
                            totals = grocery_data['total_macros_purchased']
                            print(f"\n  {'='*60}")
                            print(f"  MACRO COMPARISON: REQUIRED vs PURCHASED")
                            print(f"  {'='*60}")
                            print(f"\n  {'Macro':<15} {'Required':>15} {'Purchased':>15} {'Difference':>15} {'Coverage':>10}")
                            print(f"  {'-'*70}")
                            
                            # Protein
                            req_protein = weekly_protein_g
                            pur_protein = totals.get('protein_grams', 0)
                            diff_protein = pur_protein - req_protein
                            pct_protein = (pur_protein / req_protein * 100) if req_protein > 0 else 0
                            print(f"  {'Protein':<15} {req_protein:>15.2f}g {pur_protein:>15.2f}g {diff_protein:>+15.2f}g {pct_protein:>9.1f}%")
                            
                            # Carbs
                            req_carbs = weekly_carb_g
                            pur_carbs = totals.get('carbs_grams', 0)
                            diff_carbs = pur_carbs - req_carbs
                            pct_carbs = (pur_carbs / req_carbs * 100) if req_carbs > 0 else 0
                            print(f"  {'Carbs':<15} {req_carbs:>15.2f}g {pur_carbs:>15.2f}g {diff_carbs:>+15.2f}g {pct_carbs:>9.1f}%")
                            
                            # Fat
                            req_fat = weekly_fat_g
                            pur_fat = totals.get('fat_grams', 0)
                            diff_fat = pur_fat - req_fat
                            pct_fat = (pur_fat / req_fat * 100) if req_fat > 0 else 0
                            print(f"  {'Fat':<15} {req_fat:>15.2f}g {pur_fat:>15.2f}g {diff_fat:>+15.2f}g {pct_fat:>9.1f}%")
                            
                            # Energy
                            req_energy = weekly_energy_kcal
                            pur_energy = totals.get('energy_kcal', 0)
                            diff_energy = pur_energy - req_energy
                            pct_energy = (pur_energy / req_energy * 100) if req_energy > 0 else 0
                            print(f"  {'Energy':<15} {req_energy:>15.2f}kcal {pur_energy:>15.2f}kcal {diff_energy:>+15.2f}kcal {pct_energy:>9.1f}%")
                            
                            print(f"  {'-'*70}")
                            
                            # Display macro coverage with warnings
                            if 'macro_coverage' in grocery_data:
                                coverage = grocery_data['macro_coverage']
                                print(f"\n  📊 Coverage Summary:")
                                print(f"      Protein: {coverage.get('protein_percentage', 0):.1f}% coverage")
                                print(f"      Carbs: {coverage.get('carbs_percentage', 0):.1f}% coverage")
                                print(f"      Fat: {coverage.get('fat_percentage', 0):.1f}% coverage")
                                print(f"      Energy: {coverage.get('energy_percentage', 0):.1f}% coverage")
                                
                                # Warning if grocery list seems generic (coverage is way off)
                                protein_diff = abs(coverage.get('protein_percentage', 0) - 100)
                                carbs_diff = abs(coverage.get('carbs_percentage', 0) - 100)
                                fat_diff = abs(coverage.get('fat_percentage', 0) - 100)
                                
                                if protein_diff > 30 or carbs_diff > 30 or fat_diff > 40:
                                    print(f"\n  ⚠⚠⚠ CRITICAL WARNING: Grocery list does NOT match user-specific requirements! ⚠⚠⚠")
                                    print(f"     Coverage Issues:")
                                    if protein_diff > 30:
                                        print(f"       - Protein: {coverage.get('protein_percentage', 0):.1f}% (needs to be ~100%, off by {protein_diff:.1f}%)")
                                    if carbs_diff > 30:
                                        print(f"       - Carbs: {coverage.get('carbs_percentage', 0):.1f}% (needs to be ~100%, off by {carbs_diff:.1f}%)")
                                    if fat_diff > 40:
                                        print(f"       - Fat: {coverage.get('fat_percentage', 0):.1f}% (needs to be ~100%, off by {fat_diff:.1f}%)")
                                    print(f"\n     This indicates the LLM generated a generic list instead of calculating quantities")
                                    print(f"     based on THIS USER's specific requirements:")
                                    print(f"       Required: P:{weekly_protein_g:.2f}g C:{weekly_carb_g:.2f}g F:{weekly_fat_g:.2f}g")
                                    print(f"       Purchased: P:{totals.get('protein_grams', 0):.2f}g C:{totals.get('carbs_grams', 0):.2f}g F:{totals.get('fat_grams', 0):.2f}g")
                                    print(f"\n     The grocery list has been saved, but quantities need to be recalculated.")
                                    
                                    # Save coverage issues to JSON
                                    if 'coverage_issues' in grocery_data:
                                        print(f"\n     Coverage issues saved to profile for review.")
                    else:
                        print("⚠ Warning: Could not save grocery list to profile.")
                else:
                    print("⚠ Warning: Could not parse grocery list from LLM response.")
                    print(f"  Response preview (first 500 chars): {llm_response[:500]}")
                    print("  LLM response saved to profile as raw text.")
                    user_profile['weekly_grocery_list'] = {
                        'raw_llm_response': llm_response,
                        'error': 'Failed to parse JSON'
                    }
                    profiles[username] = user_profile
                    save_profiles(profiles)
            else:
                print("⚠ Warning: LLM did not return a response.")
                print("  Grocery list generation failed.")
    else:
        print("⚠ Grocery prompt template not found. Skipping grocery list generation.")


if __name__ == "__main__":
    calculate_macros()

