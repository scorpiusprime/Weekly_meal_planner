"""
Weekly Meal Planner
Checks if user is new or existing, runs macro/grocery calculator for new users,
and generates a personalized weekly meal plan based on available groceries and recipes.
"""
import json
import os
import sys
from pathlib import Path

# Note: LLM is not used for meal planning anymore (using direct meal planner)
# These imports are kept for potential future use but not currently needed

# Import from macro_grocery_calculator
try:
    from macro_grocery_calculator import (
        load_profiles,
        save_profiles,
        calculate_macros
    )
except ImportError as e:
    print(f"Error: Could not import from macro_grocery_calculator: {e}")
    print("Please ensure macro_grocery_calculator.py is in the same directory.")
    sys.exit(1)

# Import recipe matcher
try:
    from recipe_matcher import RecipeMatcher
except ImportError as e:
    print(f"Error: Could not import recipe_matcher: {e}")
    print("Please ensure recipe_matcher.py is in the same directory.")
    sys.exit(1)

# Import direct meal planner
try:
    from direct_meal_planner import generate_direct_meal_plan
except ImportError as e:
    print(f"Error: Could not import direct_meal_planner: {e}")
    print("Please ensure direct_meal_planner.py is in the same directory.")
    sys.exit(1)

# File paths relative to backend directory
BACKEND_DIR = Path(__file__).parent
PROFILES_FILE = BACKEND_DIR / 'user_profiles.json'
RECIPE_DATA_FILE = BACKEND_DIR / 'scrapper' / 'recipe_ingredients_structured.json'


def find_matching_recipes_with_faiss(user_profile, top_k=100, min_similarity=0.2, verbose=True):
    """
    Find matching recipes using FAISS similarity search.
    Matches user's grocery list to available recipes based on ingredients and quantities.
    
    Args:
        user_profile: User profile dictionary containing grocery list
        top_k: Number of top matches to retrieve from FAISS
        min_similarity: Minimum similarity score to consider (0.0 to 1.0)
        verbose: Whether to print progress messages
    
    Returns:
        List of matching recipes with similarity scores
    """
    if verbose:
        print("  Finding matching recipes using FAISS...")
    
    # Check if FAISS embeddings exist
    embeddings_file = BACKEND_DIR / 'recipe_embeddings.faiss'
    if not embeddings_file.exists():
        if verbose:
            print("  ✗ FAISS embeddings not found!")
            print("  Please run 'uv run backend/generate_embeddings.py' first to create embeddings.")
        return []
    
    grocery_list = user_profile.get('weekly_grocery_list', {}).get('grocery_list', [])
    if not grocery_list:
        if verbose:
            print("  ⚠ No grocery list found. Cannot find matching recipes.")
        return []
    
    if verbose:
        print(f"  Grocery list contains {len(grocery_list)} items")
    
    # Initialize matcher (loads FAISS index)
    try:
        matcher = RecipeMatcher()
    except Exception as e:
        if verbose:
            print(f"  ✗ Error initializing RecipeMatcher: {e}")
        return []
    
    # Find matches using FAISS similarity search
    if verbose:
        print(f"  Searching for top {top_k} matching recipes...")
    matches = matcher.find_matching_recipes(grocery_list, top_k=top_k)
    
    if not matches:
        if verbose:
            print("  ⚠ No recipes found in FAISS search.")
        return []
    
    if verbose:
        print(f"  Found {len(matches)} candidate recipes from FAISS")
    
    # Filter by ingredient availability
    if verbose:
        print(f"  Filtering recipes by ingredient availability (min similarity: {min_similarity})...")
    filtered_matches = matcher.filter_recipes_by_ingredients(matches, grocery_list, min_similarity=min_similarity)
    
    if verbose:
        print(f"  ✓ Found {len(filtered_matches)} matching recipes that can be made with available groceries")
    
    # Show top 14 matches (for 7-day meal plan: 2 recipes per day)
    if filtered_matches and verbose:
        display_count = min(14, len(filtered_matches))
        print(f"\n  Top {display_count} matching recipes (for weekly meal plan):")
        for i, match in enumerate(filtered_matches[:display_count], 1):
            dish = match.get('dish', 'Unknown')
            similarity = match.get('similarity_score', 0)
            print(f"    {i}. {dish} (similarity: {similarity:.3f})")
        
        if len(filtered_matches) > 14:
            print(f"  ... and {len(filtered_matches) - 14} more matching recipes")
    
    # Return all filtered matches (caller will take top 14)
    return filtered_matches




def check_user_exists(username):
    """Check if a user profile exists."""
    profiles = load_profiles()
    return username in profiles


def get_user_profile(username):
    """Get user profile by username."""
    profiles = load_profiles()
    return profiles.get(username, None)


def save_meal_plan_to_profile(username, meal_plan_data):
    """Save meal plan to user profile."""
    profiles = load_profiles()
    if username not in profiles:
        print(f"⚠ Warning: User '{username}' not found in profiles.")
        return False
    
    # Add meal plan to profile
    profiles[username]['weekly_meal_plan'] = meal_plan_data
    
    if save_profiles(profiles):
        print(f"✓ Meal plan saved to profile for user '{username}'!")
        return True
    else:
        print(f"⚠ Warning: Could not save meal plan to profile.")
        return False


def main():
    """Main function to run the weekly meal planner."""
    print("=" * 60)
    print("WEEKLY MEAL PLANNER")
    print("=" * 60)
    
    # Step 1: Check if user is new or existing
    print("\n--- User Check ---")
    username = input("Enter your username: ").strip()
    
    if not username:
        print("✗ Username cannot be empty. Exiting.")
        return
    
    user_exists = check_user_exists(username)
    
    if not user_exists:
        print(f"\n✓ New user detected: '{username}'")
        print("  Running macro and grocery calculator to create profile...")
        print("=" * 60)
        
        # Run macro calculator (this will create the profile and generate grocery list)
        try:
            calculate_macros()
        except KeyboardInterrupt:
            print("\n⚠ Process interrupted. Exiting.")
            return
        except Exception as e:
            print(f"\n✗ Error during macro calculation: {e}")
            import traceback
            traceback.print_exc()
            return
        
        # Reload profiles to get the newly created one
        user_profile = get_user_profile(username)
        if not user_profile:
            print(f"\n✗ Error: Profile for '{username}' was not created. Exiting.")
            return
    else:
        print(f"\n✓ Existing user detected: '{username}'")
        print("  Loading profile...")
        user_profile = get_user_profile(username)
        
        if not user_profile:
            print(f"✗ Error: Could not load profile for '{username}'. Exiting.")
            return
        
        name = user_profile.get('name', 'User')
        print(f"  Welcome back, {name}!")
        
        # Check if grocery list exists
        grocery_list = user_profile.get('weekly_grocery_list', {}).get('grocery_list', [])
        if not grocery_list:
            print("\n⚠ Warning: No grocery list found in profile.")
            print("  You need to generate a grocery list first.")
            print("\n  Note: Grocery generation may take 2-5 minutes with gemma3:4b model.")
            print("  If it times out, consider:")
            print("    - Using a faster model (e.g., gemma3:4b)")
            print("    - Running macro_grocery_calculator.py separately")
            response = input("\n  Would you like to run the grocery calculator now? (y/n): ").strip().lower()
            if response == 'y':
                try:
                    calculate_macros()
                    user_profile = get_user_profile(username)
                    # Check if grocery list was successfully created
                    grocery_list = user_profile.get('weekly_grocery_list', {}).get('grocery_list', [])
                    if not grocery_list:
                        print("\n⚠ Grocery list generation failed or was interrupted.")
                        print("  Please try running macro_grocery_calculator.py separately.")
                        return
                except KeyboardInterrupt:
                    print("\n⚠ Process interrupted. Exiting.")
                    return
                except Exception as e:
                    print(f"\n✗ Error during macro calculation: {e}")
                    print("  You can try running macro_grocery_calculator.py separately.")
                    return
            else:
                print("  Exiting. Please generate a grocery list first.")
                return
    
    # Step 2: Find matching recipes using FAISS
    print("\n" + "=" * 60)
    print("Finding Matching Recipes (FAISS)...")
    print("=" * 60)
    print("  Matching available groceries to recipes based on ingredients and quantities...")
    
    # Get top 14 matching recipes (for 7-day meal plan: 2 recipes per day)
    matching_recipes = find_matching_recipes_with_faiss(user_profile, top_k=150, min_similarity=0.2, verbose=True)
    if not matching_recipes:
        print("\n✗ No matching recipes found. Cannot generate meal plan.")
        print("\n  Troubleshooting:")
        print("    1. Make sure you have run: uv run backend/generate_embeddings.py")
        print("    2. Check that backend/recipe_embeddings.faiss exists")
        print("    3. Verify your grocery list contains valid items")
        return
    
    # Ensure we have at least 14 recipes for the meal plan
    if len(matching_recipes) < 14:
        print(f"\n⚠ Warning: Only {len(matching_recipes)} matching recipes found.")
        print("  Need at least 14 recipes for a 7-day meal plan (2 per day).")
        print("  Trying with lower similarity threshold to find more matches...")
        
        # Try with lower similarity threshold to get more matches (silent mode to avoid duplicate output)
        matching_recipes_extended = find_matching_recipes_with_faiss(
            user_profile, top_k=200, min_similarity=0.15, verbose=False
        )
        if len(matching_recipes_extended) >= 14:
            matching_recipes = matching_recipes_extended[:14]
            print(f"  ✓ Found {len(matching_recipes)} recipes with relaxed criteria")
        else:
            print(f"  ⚠ Still only {len(matching_recipes_extended)} recipes found.")
            print("  The meal plan may have limited variety or repeat recipes.")
            matching_recipes = matching_recipes_extended  # Use what we have
            response = input("  Continue anyway? (y/n): ").strip().lower()
            if response != 'y':
                print("  Exiting.")
                return
    else:
        # Use exactly top 14 recipes
        matching_recipes = matching_recipes[:14]
        print(f"\n✓ Using top {len(matching_recipes)} matching recipes for meal plan")
    
    # Step 3: Generate meal plan directly (without LLM)
    print("\n" + "=" * 60)
    print("Generating Weekly Meal Plan (Direct - No LLM)...")
    print("=" * 60)
    print("  Arranging top 14 recipes into 7-day meal plan...")
    print("  Calculating ingredient usage and grocery tracking...")
    
    meal_plan_data = generate_direct_meal_plan(matching_recipes, user_profile)
    
    if not meal_plan_data:
        print("✗ Failed to generate meal plan.")
        return
    
    print("✓ Meal plan generated successfully")
    
    # Step 8: Save meal plan to profile
    print("\n--- Saving Meal Plan ---")
    if save_meal_plan_to_profile(username, meal_plan_data):
        print("✓ Meal plan saved successfully!")
    else:
        print("⚠ Warning: Meal plan generated but could not be saved.")
        print("  Saving to temporary file instead...")
        temp_file = BACKEND_DIR / f"meal_plan_{username}.json"
        try:
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(meal_plan_data, f, indent=2, ensure_ascii=False)
            print(f"✓ Meal plan saved to {temp_file}")
        except Exception as e:
            print(f"✗ Could not save to temporary file: {e}")
    
    # Step 9: Display summary
    print("\n" + "=" * 60)
    print("MEAL PLAN SUMMARY")
    print("=" * 60)
    
    if 'weekly_meal_plan' in meal_plan_data:
        meal_plan = meal_plan_data['weekly_meal_plan']
        print("\n--- Weekly Meal Plan (7 Days, 2 Recipes per Day) ---")
        for day_key in sorted(meal_plan.keys()):
            day_data = meal_plan[day_key]
            print(f"\n{day_data.get('date', day_key)}:")
            recipes = day_data.get('recipes', [])
            for i, recipe in enumerate(recipes, 1):
                recipe_name = recipe.get('recipe_name', 'Unknown')
                meal_type = recipe.get('meal_type', 'Unknown')
                print(f"  {i}. {recipe_name} ({meal_type})")
        
        # Show ingredient usage summary
        if 'ingredient_usage_summary' in meal_plan_data:
            print("\n--- Ingredient Usage Summary ---")
            usage_summary = meal_plan_data['ingredient_usage_summary']
            print(f"{'Ingredient':<30} {'Available':<12} {'Used':<12} {'Remaining':<12}")
            print("-" * 70)
            for ingredient, usage in usage_summary.items():
                available = usage.get('available_grams', 0)
                used = usage.get('used_grams', 0)
                remaining = usage.get('remaining_grams', 0)
                if used > 0:  # Only show items that were used
                    print(f"{ingredient[:28]:<30} {available:>10.1f}g {used:>10.1f}g {remaining:>10.1f}g")
        
        # Show extra items needed
        if 'extra_items_needed' in meal_plan_data and meal_plan_data['extra_items_needed']:
            print("\n--- Extra Items Needed (Not in Grocery List) ---")
            for item in meal_plan_data['extra_items_needed']:
                ingredient = item.get('ingredient_name', 'Unknown')
                quantity = item.get('quantity_needed', 'Unknown')
                recipe_used = item.get('used_in_recipe', 'Unknown')
                print(f"  - {ingredient}: {quantity} (used in: {recipe_used})")
        else:
            print("\n✓ All ingredients available from grocery list!")
        
        # Show macro summary if available
        if 'weekly_macro_summary' in meal_plan_data:
            macro_summary = meal_plan_data['weekly_macro_summary']
            print("\n--- Weekly Macro Summary ---")
            required = macro_summary.get('required', {})
            planned = macro_summary.get('planned', {})
            coverage = macro_summary.get('coverage', {})
            print(f"{'Macro':<15} {'Required':<15} {'Planned':<15} {'Coverage':<15}")
            print("-" * 60)
            print(f"{'Protein':<15} {required.get('protein_grams', 0):>13.1f}g {planned.get('protein_grams', 0):>13.1f}g {coverage.get('protein_percentage', 0):>13.1f}%")
            print(f"{'Carbs':<15} {required.get('carbs_grams', 0):>13.1f}g {planned.get('carbs_grams', 0):>13.1f}g {coverage.get('carbs_percentage', 0):>13.1f}%")
            print(f"{'Fat':<15} {required.get('fat_grams', 0):>13.1f}g {planned.get('fat_grams', 0):>13.1f}g {coverage.get('fat_percentage', 0):>13.1f}%")
            print(f"{'Energy':<15} {required.get('energy_kcal', 0):>13.0f}kcal {planned.get('energy_kcal', 0):>13.0f}kcal {coverage.get('energy_percentage', 0):>13.1f}%")
    
    print("\n" + "=" * 60)
    print("Meal planning complete!")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠ Process interrupted by user. Exiting.")
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

