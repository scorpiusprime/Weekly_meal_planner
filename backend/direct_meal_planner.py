"""
Direct meal plan generator without LLM.
Arranges top 14 FAISS-matched recipes into a 7-day meal plan and calculates ingredient usage.
"""
import json
import re
from collections import defaultdict


def parse_quantity_to_grams(quantity_str, ingredient_name=""):
    """
    Parse quantity string and convert to grams.
    Handles various formats: "100g", "100 gm", "200ml", "1 cup", "2 tbsp", etc.
    
    Returns:
        float: Quantity in grams, or 0 if cannot parse
    """
    if not quantity_str or quantity_str.strip() == "":
        return 0.0
    
    quantity_str = str(quantity_str).strip().lower()
    
    # Remove common words
    quantity_str = quantity_str.replace('grams', 'g').replace('gram', 'g')
    quantity_str = quantity_str.replace('milliliters', 'ml').replace('milliliter', 'ml')
    quantity_str = quantity_str.replace('kilograms', 'kg').replace('kilogram', 'kg')
    
    # Extract number
    numbers = re.findall(r'[\d.]+', quantity_str)
    if not numbers:
        return 0.0
    
    try:
        value = float(numbers[0])
    except ValueError:
        return 0.0
    
    # Convert based on unit
    if 'kg' in quantity_str or 'kilogram' in quantity_str:
        return value * 1000
    elif 'g' in quantity_str or 'gm' in quantity_str or 'gram' in quantity_str:
        return value
    elif 'ml' in quantity_str or 'milliliter' in quantity_str:
        # Approximate: 1ml ≈ 1g for most liquids (water, milk, etc.)
        return value
    elif 'cup' in quantity_str:
        # Approximate: 1 cup ≈ 240g (varies by ingredient, but rough estimate)
        return value * 240
    elif 'tbsp' in quantity_str or 'tablespoon' in quantity_str:
        # Approximate: 1 tbsp ≈ 15g
        return value * 15
    elif 'tsp' in quantity_str or 'teaspoon' in quantity_str:
        # Approximate: 1 tsp ≈ 5g
        return value * 5
    elif 'piece' in quantity_str or 'pcs' in quantity_str or quantity_str.isdigit():
        # For items like "1 egg", "2 pieces", estimate based on ingredient
        if 'egg' in ingredient_name.lower():
            return value * 50  # ~50g per egg
        elif 'slice' in quantity_str or 'bread' in ingredient_name.lower():
            return value * 25  # ~25g per slice
        else:
            return value * 50  # Default estimate
    else:
        # Default: assume grams if no unit specified
        return value


def normalize_ingredient_name(name):
    """Normalize ingredient name for matching."""
    name = name.lower().strip()
    # Remove common prefixes/suffixes
    name = re.sub(r'\s*\(.*?\)', '', name)  # Remove parentheses content
    name = re.sub(r'\s*,\s*.*', '', name)  # Remove after comma
    return name


def match_ingredient_to_grocery(ingredient_name, grocery_list):
    """
    Match a recipe ingredient to a grocery item.
    Returns (grocery_item, match_score) or (None, 0)
    """
    ingredient_normalized = normalize_ingredient_name(ingredient_name)
    
    best_match = None
    best_score = 0
    
    for grocery in grocery_list:
        grocery_name = grocery.get('food_name', '').lower()
        grocery_normalized = normalize_ingredient_name(grocery_name)
        
        # Exact match
        if ingredient_normalized == grocery_normalized:
            return grocery, 1.0
        
        # Check if ingredient name contains grocery name or vice versa
        if ingredient_normalized in grocery_normalized or grocery_normalized in ingredient_normalized:
            score = min(len(ingredient_normalized), len(grocery_normalized)) / max(len(ingredient_normalized), len(grocery_normalized))
            if score > best_score:
                best_match = grocery
                best_score = score
        
        # Check for common variations
        ingredient_words = set(ingredient_normalized.split())
        grocery_words = set(grocery_normalized.split())
        
        # If significant word overlap
        if ingredient_words & grocery_words:
            overlap = len(ingredient_words & grocery_words) / max(len(ingredient_words), len(grocery_words))
            if overlap > best_score:
                best_match = grocery
                best_score = overlap
    
    # Only return if match score is reasonable (>0.3)
    if best_score > 0.3:
        return best_match, best_score
    
    return None, 0


def arrange_recipes_into_meal_plan(matching_recipes):
    """
    Arrange 14 recipes into a 7-day meal plan (2 recipes per day).
    Tries to distribute meal types (breakfast, lunch, dinner, snack) across the week.
    
    Returns:
        dict: Meal plan structure with day_1 through day_7
    """
    if len(matching_recipes) < 14:
        # Repeat recipes if needed
        recipes = matching_recipes * ((14 // len(matching_recipes)) + 1)
        recipes = recipes[:14]
    else:
        recipes = matching_recipes[:14]
    
    meal_plan = {}
    
    # Simple round-robin assignment
    for day_num in range(1, 8):
        day_key = f"day_{day_num}"
        day_recipes = recipes[(day_num-1)*2:day_num*2]
        
        meal_plan[day_key] = {
            "date": f"Day {day_num}",
            "recipes": []
        }
        
        for i, match in enumerate(day_recipes):
            recipe_data = match.get('full_recipe') or {}
            dish = match.get('dish', recipe_data.get('dish', 'Unknown'))
            url = match.get('url', recipe_data.get('url', ''))
            ingredients = match.get('ingredients_structured', recipe_data.get('ingredients_structured', {}))
            
            # Assign meal type based on position
            meal_types = ['Breakfast', 'Lunch', 'Dinner', 'Snack']
            meal_type = meal_types[i % len(meal_types)]
            
            meal_plan[day_key]["recipes"].append({
                "recipe_name": dish,
                "recipe_url": url,
                "meal_type": meal_type,
                "ingredients_used": ingredients,
                "macros": {
                    "protein_grams": 0.0,
                    "carbs_grams": 0.0,
                    "fat_grams": 0.0,
                    "energy_kcal": 0.0
                }
            })
        
        # Calculate daily totals (placeholder, will be calculated later)
        meal_plan[day_key]["daily_totals"] = {
            "protein_grams": 0.0,
            "carbs_grams": 0.0,
            "fat_grams": 0.0,
            "energy_kcal": 0.0
        }
    
    return meal_plan


def calculate_ingredient_usage(meal_plan, grocery_list):
    """
    Calculate ingredient usage across the week and compare with available groceries.
    
    Returns:
        dict: Usage summary with available, used, remaining, and extra items needed
    """
    ingredient_usage = defaultdict(lambda: {'available_grams': 0, 'used_grams': 0, 'recipes_used_in': []})
    extra_items_needed = []
    
    # Initialize available quantities from grocery list
    for grocery in grocery_list:
        food_name = grocery.get('food_name', '')
        quantity = grocery.get('quantity_grams', 0)
        ingredient_usage[normalize_ingredient_name(food_name)]['available_grams'] = quantity
        ingredient_usage[normalize_ingredient_name(food_name)]['grocery_item'] = grocery
    
    # Calculate usage from meal plan
    for day_key, day_data in meal_plan.items():
        for recipe in day_data.get('recipes', []):
            recipe_name = recipe.get('recipe_name', '')
            ingredients_used = recipe.get('ingredients_used', {})
            
            for ingredient_name, quantity_str in ingredients_used.items():
                if not quantity_str or quantity_str.strip() == "":
                    continue
                
                # Parse quantity
                quantity_grams = parse_quantity_to_grams(quantity_str, ingredient_name)
                
                # Match to grocery item
                grocery_item, match_score = match_ingredient_to_grocery(ingredient_name, grocery_list)
                
                if grocery_item:
                    grocery_name_normalized = normalize_ingredient_name(grocery_item.get('food_name', ''))
                    ingredient_usage[grocery_name_normalized]['used_grams'] += quantity_grams
                    ingredient_usage[grocery_name_normalized]['recipes_used_in'].append(recipe_name)
                else:
                    # Ingredient not found in grocery list
                    extra_items_needed.append({
                        'ingredient_name': ingredient_name,
                        'quantity_needed': quantity_str,
                        'quantity_grams': quantity_grams,
                        'used_in_recipe': recipe_name
                    })
    
    # Create summary
    usage_summary = {}
    for ingredient_normalized, usage_data in ingredient_usage.items():
        grocery_item = usage_data.get('grocery_item', {})
        food_name = grocery_item.get('food_name', ingredient_normalized)
        
        available = usage_data['available_grams']
        used = usage_data['used_grams']
        remaining = available - used
        
        usage_summary[food_name] = {
            'available_grams': available,
            'used_grams': round(used, 2),
            'remaining_grams': round(remaining, 2),
            'recipes_used_in': list(set(usage_data['recipes_used_in']))
        }
    
    return usage_summary, extra_items_needed


def generate_direct_meal_plan(matching_recipes, user_profile):
    """
    Generate a weekly meal plan directly from FAISS-matched recipes without LLM.
    
    Args:
        matching_recipes: List of top 14 matching recipes from FAISS
        user_profile: User profile dictionary
    
    Returns:
        dict: Complete meal plan structure
    """
    if len(matching_recipes) < 14:
        print(f"⚠ Warning: Only {len(matching_recipes)} recipes available, will repeat some recipes")
    
    # Arrange recipes into meal plan
    meal_plan = arrange_recipes_into_meal_plan(matching_recipes)
    
    # Get grocery list
    grocery_list = user_profile.get('weekly_grocery_list', {}).get('grocery_list', [])
    
    # Calculate ingredient usage
    ingredient_usage_summary, extra_items_needed = calculate_ingredient_usage(meal_plan, grocery_list)
    
    # Get macro requirements
    weekly_macros = user_profile.get('calculations', {}).get('weekly_macros_grams', {})
    weekly_protein = weekly_macros.get('protein', 0)
    weekly_carbs = weekly_macros.get('carbs', 0)
    weekly_fat = weekly_macros.get('fat', 0)
    daily_calorie_goal = user_profile.get('calculations', {}).get('daily_calorie_goal', 0)
    weekly_energy = daily_calorie_goal * 7
    
    # Calculate planned macros (simplified - would need recipe macro data for accurate calculation)
    # For now, we'll estimate based on grocery usage
    total_macros_purchased = user_profile.get('weekly_grocery_list', {}).get('total_macros_purchased', {})
    planned_protein = total_macros_purchased.get('protein_grams', 0) * 0.8  # Estimate 80% usage
    planned_carbs = total_macros_purchased.get('carbs_grams', 0) * 0.8
    planned_fat = total_macros_purchased.get('fat_grams', 0) * 0.8
    planned_energy = total_macros_purchased.get('energy_kcal', 0) * 0.8
    
    # Create final meal plan structure
    result = {
        "user": {
            "username": user_profile.get('username', ''),
            "name": user_profile.get('name', ''),
            "fitness_goal": user_profile.get('fitness_goal', {}).get('name', 'Unknown')
        },
        "weekly_meal_plan": meal_plan,
        "ingredient_usage_summary": ingredient_usage_summary,
        "extra_items_needed": extra_items_needed,
        "weekly_macro_summary": {
            "required": {
                "protein_grams": round(weekly_protein, 2),
                "carbs_grams": round(weekly_carbs, 2),
                "fat_grams": round(weekly_fat, 2),
                "energy_kcal": round(weekly_energy, 0)
            },
            "planned": {
                "protein_grams": round(planned_protein, 2),
                "carbs_grams": round(planned_carbs, 2),
                "fat_grams": round(planned_fat, 2),
                "energy_kcal": round(planned_energy, 0)
            },
            "coverage": {
                "protein_percentage": round((planned_protein / weekly_protein * 100) if weekly_protein > 0 else 0, 2),
                "carbs_percentage": round((planned_carbs / weekly_carbs * 100) if weekly_carbs > 0 else 0, 2),
                "fat_percentage": round((planned_fat / weekly_fat * 100) if weekly_fat > 0 else 0, 2),
                "energy_percentage": round((planned_energy / weekly_energy * 100) if weekly_energy > 0 else 0, 2)
            }
        },
        "notes": f"Meal plan generated directly from {len(matching_recipes)} FAISS-matched recipes. "
                 f"{len(extra_items_needed)} additional ingredients may be needed."
    }
    
    return result

