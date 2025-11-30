"""
Flask backend server for Weekly Meal Planner Chrome Extension
Handles API requests from the extension UI
"""
import os
import sys
import json
from flask import Flask, request, jsonify
from flask_cors import CORS
from pathlib import Path

# Add parent directory to path to import meal planner modules
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Change to project root directory for file access
os.chdir(project_root)

from macro_grocery_calculator import (
    load_profiles,
    save_profiles,
    check_username_unique,
    load_grocery_prompt,
    create_grocery_prompt,
    generate_grocery_list_with_llm,
    extract_json_from_response,
    recalculate_macros_from_csv,
    check_ollama_connection
)
from weekly_meal_planner import (
    check_user_exists,
    get_user_profile,
    find_matching_recipes_with_faiss,
    save_meal_plan_to_profile
)
from direct_meal_planner import generate_direct_meal_plan

app = Flask(__name__)
CORS(app)  # Enable CORS for Chrome extension

# Configuration
from pathlib import Path
BACKEND_DIR = Path(__file__).parent
PROFILES_FILE = BACKEND_DIR / 'user_profiles.json'
BACKEND_PORT = 5000


@app.route('/api/check-user', methods=['POST'])
def check_user():
    """Check if a user exists."""
    try:
        data = request.json
        username = data.get('username', '').strip()
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        exists = check_user_exists(username)
        return jsonify({
            'exists': exists,
            'username': username
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/get-profile', methods=['POST'])
def get_profile():
    """Get user profile."""
    try:
        data = request.json
        username = data.get('username', '').strip()
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        profile = get_user_profile(username)
        if not profile:
            return jsonify({'error': 'Profile not found'}), 404
        
        # Return profile without sensitive data if needed
        return jsonify({
            'profile': profile,
            'has_grocery_list': bool(profile.get('weekly_grocery_list', {}).get('grocery_list')),
            'has_meal_plan': bool(profile.get('weekly_meal_plan'))
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions for macro calculations
def calculate_bmr(weight_kg, height_cm, age, gender):
    """Calculate BMR using Mifflin-St Jeor Formula."""
    if gender == 'M':
        return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
    else:
        return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161

def get_activity_level_multiplier(activity_level_name):
    """Get activity level multiplier."""
    activity_levels = {
        'Sedentary': 1.2,
        'Lightly Active': 1.375,
        'Moderately Active': 1.55,
        'Very Active': 1.725,
        'Super Active': 1.9
    }
    return activity_levels.get(activity_level_name, 1.55)

def get_fitness_goal_settings(fitness_goal_name):
    """Get fitness goal settings."""
    goals = {
        'Muscle Gain (Bulk)': {
            'calorie_adjustment': 400,
            'macro_split': {'Protein': 30, 'Carbs': 50, 'Fat': 20}
        },
        'Fat Loss (Cut)': {
            'calorie_adjustment': -500,
            'macro_split': {'Protein': 40, 'Carbs': 35, 'Fat': 25}
        },
        'Maintenance': {
            'calorie_adjustment': 0,
            'macro_split': {'Protein': 30, 'Carbs': 40, 'Fat': 30}
        }
    }
    return goals.get(fitness_goal_name, goals['Muscle Gain (Bulk)'])

def calculate_daily_macros(daily_calorie_goal, macro_split):
    """Calculate daily macros in grams."""
    CAL_PROTEIN = 4
    CAL_CARB = 4
    CAL_FAT = 9
    
    protein_cal = daily_calorie_goal * (macro_split['Protein'] / 100)
    carb_cal = daily_calorie_goal * (macro_split['Carbs'] / 100)
    fat_cal = daily_calorie_goal * (macro_split['Fat'] / 100)
    
    return {
        'protein': round(protein_cal / CAL_PROTEIN, 2),
        'carbs': round(carb_cal / CAL_CARB, 2),
        'fat': round(fat_cal / CAL_FAT, 2)
    }

@app.route('/api/create-profile', methods=['POST'])
def create_profile():
    """Create a new user profile with macro calculations."""
    try:
        data = request.json
        
        # Extract user data
        username = data.get('username', '').strip()
        name = data.get('name', '').strip()
        weight_kg = float(data.get('weight_kg', 0))
        height_cm = float(data.get('height_cm', 0))
        age = int(data.get('age', 0))
        gender = data.get('gender', 'M').upper()
        activity_level = data.get('activity_level', 'Moderately Active')
        fitness_goal = data.get('fitness_goal', 'Muscle Gain (Bulk)')
        
        # Validate inputs
        if not username or not name:
            return jsonify({'error': 'Username and name are required'}), 400
        
        if weight_kg <= 0 or height_cm <= 0 or age <= 0:
            return jsonify({'error': 'Invalid physical parameters'}), 400
        
        # Check if username already exists
        profiles = load_profiles()
        if not check_username_unique(username, profiles):
            return jsonify({'error': 'Username already exists'}), 400
        
        # Calculate macros
        bmr = calculate_bmr(weight_kg, height_cm, age, gender)
        activity_multiplier = get_activity_level_multiplier(activity_level)
        tdee = bmr * activity_multiplier
        goal_settings = get_fitness_goal_settings(fitness_goal)
        daily_calorie_goal = tdee + goal_settings['calorie_adjustment']
        daily_macros = calculate_daily_macros(daily_calorie_goal, goal_settings['macro_split'])
        
        weekly_macros = {
            'protein': round(daily_macros['protein'] * 7, 2),
            'carbs': round(daily_macros['carbs'] * 7, 2),
            'fat': round(daily_macros['fat'] * 7, 2)
        }
        
        # Create profile structure
        profile = {
            'name': name,
            'username': username,
            'personal_info': {
                'weight_kg': weight_kg,
                'height_cm': height_cm,
                'age': age,
                'gender': gender
            },
            'activity_level': {
                'name': activity_level,
                'multiplier': activity_multiplier
            },
            'fitness_goal': {
                'name': fitness_goal,
                'calorie_adjustment': goal_settings['calorie_adjustment'],
                'macro_split': goal_settings['macro_split']
            },
            'calculations': {
                'bmr_kcal_per_day': round(bmr, 2),
                'tdee_kcal_per_day': round(tdee, 2),
                'daily_calorie_goal': round(daily_calorie_goal, 2),
                'daily_macros_grams': daily_macros,
                'weekly_macros_grams': weekly_macros
            }
        }
        
        # Save profile
        profiles[username] = profile
        save_profiles(profiles)
        
        return jsonify({
            'success': True,
            'profile': profile
        })
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500


@app.route('/api/generate-grocery-list', methods=['POST'])
def generate_grocery_list():
    """Generate grocery list for a user using LLM."""
    try:
        data = request.json
        username = data.get('username', '').strip()
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        # Get user profile
        profile = get_user_profile(username)
        if not profile:
            return jsonify({'error': 'Profile not found'}), 404
        
        # Check Ollama connection
        if not check_ollama_connection():
            return jsonify({'error': 'Ollama is not running or model is not available. Please ensure Ollama is running and gemma3:4b model is pulled.'}), 500
        
        # Get weekly macros
        weekly_macros = profile['calculations']['weekly_macros_grams']
        weekly_protein = weekly_macros['protein']
        weekly_carbs = weekly_macros['carbs']
        weekly_fat = weekly_macros['fat']
        daily_calorie_goal = profile['calculations']['daily_calorie_goal']
        weekly_energy = daily_calorie_goal * 7
        
        # Load grocery prompt template
        grocery_template = load_grocery_prompt()
        if not grocery_template:
            return jsonify({'error': 'Grocery prompt template not found'}), 500
        
        # Create full prompt
        full_prompt = create_grocery_prompt(
            grocery_template,
            profile['name'],
            username,
            weekly_protein,
            weekly_carbs,
            weekly_fat,
            weekly_energy,
            profile['fitness_goal']['name']
        )
        
        # Generate grocery list with LLM (may take 2-5 minutes)
        llm_response = generate_grocery_list_with_llm(full_prompt)
        
        if not llm_response:
            return jsonify({'error': 'Failed to generate grocery list from LLM'}), 500
        
        # Extract JSON from response
        grocery_data = extract_json_from_response(llm_response)
        
        if not grocery_data:
            return jsonify({'error': 'Failed to parse grocery list from LLM response'}), 500
        
        # Normalize grocery list structure
        grocery_items = grocery_data.get('grocery_list') or grocery_data.get('items') or []
        
        if not grocery_items:
            return jsonify({'error': 'No grocery items found in LLM response'}), 500
        
        normalized_list = []
        total_protein = 0
        total_carbs = 0
        total_fat = 0
        total_energy = 0
        
        for item in grocery_items:
            normalized_item = {}
            normalized_item['food_name'] = item.get('food_name') or item.get('item_name') or item.get('name', 'Unknown')
            normalized_item['food_code'] = item.get('food_code', '')
            normalized_item['quantity_grams'] = item.get('quantity_grams') or item.get('quantity', 0)
            
            # Recalculate macros from CSV
            macros_item = recalculate_macros_from_csv(normalized_item)
            normalized_item['macros_per_item'] = macros_item
            
            # Sum totals
            total_protein += macros_item.get('protein_grams', 0) or 0
            total_carbs += macros_item.get('carbs_grams', 0) or macros_item.get('carbohydrate_grams', 0) or 0
            total_fat += macros_item.get('fat_grams', 0) or 0
            total_energy += macros_item.get('energy_kcal', 0) or 0
            
            normalized_list.append(normalized_item)
        
        # Create grocery list structure
        grocery_list_data = {
            'grocery_list': normalized_list,
            'total_macros_purchased': {
                'protein_grams': round(total_protein, 2),
                'carbs_grams': round(total_carbs, 2),
                'fat_grams': round(total_fat, 2),
                'energy_kcal': round(total_energy, 2)
            },
            'macro_coverage': {
                'protein_percentage': round((total_protein / weekly_protein * 100) if weekly_protein > 0 else 0, 2),
                'carbs_percentage': round((total_carbs / weekly_carbs * 100) if weekly_carbs > 0 else 0, 2),
                'fat_percentage': round((total_fat / weekly_fat * 100) if weekly_fat > 0 else 0, 2),
                'energy_percentage': round((total_energy / weekly_energy * 100) if weekly_energy > 0 else 0, 2)
            },
            'coverage_warning': False,
            'corrected': False
        }
        
        # Update profile with grocery list
        profiles = load_profiles()
        profiles[username]['weekly_grocery_list'] = grocery_list_data
        save_profiles(profiles)
        
        # Reload profile
        profile = get_user_profile(username)
        
        return jsonify({
            'success': True,
            'profile': profile
        })
            
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500


@app.route('/api/generate-meal-plan', methods=['POST'])
def generate_meal_plan():
    """Generate weekly meal plan for a user."""
    try:
        data = request.json
        username = data.get('username', '').strip()
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        # Get user profile
        profile = get_user_profile(username)
        if not profile:
            return jsonify({'error': 'Profile not found'}), 404
        
        # Check if grocery list exists
        grocery_list = profile.get('weekly_grocery_list', {}).get('grocery_list', [])
        if not grocery_list:
            return jsonify({'error': 'Grocery list not found. Please generate grocery list first.'}), 400
        
        # Find matching recipes using FAISS
        matching_recipes = find_matching_recipes_with_faiss(
            profile, top_k=150, min_similarity=0.2, verbose=False
        )
        
        if not matching_recipes:
            return jsonify({'error': 'No matching recipes found'}), 404
        
        # Ensure we have at least 14 recipes
        if len(matching_recipes) < 14:
            matching_recipes_extended = find_matching_recipes_with_faiss(
                profile, top_k=200, min_similarity=0.15, verbose=False
            )
            if len(matching_recipes_extended) >= 14:
                matching_recipes = matching_recipes_extended[:14]
            else:
                matching_recipes = matching_recipes_extended
        
        # Use top 14 recipes
        matching_recipes = matching_recipes[:14]
        
        # Generate meal plan
        meal_plan_data = generate_direct_meal_plan(matching_recipes, profile)
        
        if not meal_plan_data:
            return jsonify({'error': 'Failed to generate meal plan'}), 500
        
        # Save meal plan to profile
        save_meal_plan_to_profile(username, meal_plan_data)
        
        return jsonify({
            'success': True,
            'meal_plan': meal_plan_data
        })
        
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok', 'service': 'Weekly Meal Planner API'})


if __name__ == '__main__':
    print(f"Starting Weekly Meal Planner API server on http://localhost:{BACKEND_PORT}")
    print("Make sure Ollama is running: ollama serve")
    app.run(host='localhost', port=BACKEND_PORT, debug=True)

