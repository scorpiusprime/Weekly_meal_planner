"""
Fix grocery list macros in user profiles by recalculating from CSV.
This corrects incorrect macro values that may have been saved.
"""
import json
import os
# Add backend directory to path (already in backend/)
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from macro_grocery_calculator import (
    load_profiles,
    save_profiles,
    recalculate_macros_from_csv
)


def fix_user_profile(username, profile):
    """Fix macros for a single user profile."""
    grocery_list = profile.get('weekly_grocery_list', {}).get('grocery_list', [])
    if not grocery_list:
        print(f"  No grocery list found for {username}")
        return False
    
    print(f"\n  Fixing grocery list for user: {username}")
    print(f"    Found {len(grocery_list)} items")
    
    total_protein = 0
    total_carbs = 0
    total_fat = 0
    total_energy = 0
    
    fixed_items = []
    for item in grocery_list:
        food_name = item.get('food_name', 'Unknown')
        quantity = item.get('quantity_grams', 0)
        
        # Recalculate macros from CSV
        macros = recalculate_macros_from_csv(item)
        
        fixed_item = item.copy()
        fixed_item['macros_per_item'] = macros
        
        fixed_items.append(fixed_item)
        
        # Sum totals
        total_protein += macros.get('protein_grams', 0)
        total_carbs += macros.get('carbs_grams', 0)
        total_fat += macros.get('fat_grams', 0)
        total_energy += macros.get('energy_kcal', 0)
        
        print(f"    {food_name}: {quantity}g → P:{macros.get('protein_grams', 0):.1f}g, C:{macros.get('carbs_grams', 0):.1f}g, F:{macros.get('fat_grams', 0):.1f}g")
    
    # Update grocery list
    profile['weekly_grocery_list']['grocery_list'] = fixed_items
    
    # Recalculate totals
    profile['weekly_grocery_list']['total_macros_purchased'] = {
        'protein_grams': round(total_protein, 2),
        'carbs_grams': round(total_carbs, 2),
        'fat_grams': round(total_fat, 2),
        'energy_kcal': round(total_energy, 2)
    }
    
    # Recalculate coverage
    weekly_macros = profile.get('calculations', {}).get('weekly_macros_grams', {})
    weekly_protein = weekly_macros.get('protein', 0)
    weekly_carbs = weekly_macros.get('carbs', 0)
    weekly_fat = weekly_macros.get('fat', 0)
    daily_calorie_goal = profile.get('calculations', {}).get('daily_calorie_goal', 0)
    weekly_energy = daily_calorie_goal * 7
    
    protein_pct = round((total_protein / weekly_protein * 100) if weekly_protein > 0 else 0, 2)
    carbs_pct = round((total_carbs / weekly_carbs * 100) if weekly_carbs > 0 else 0, 2)
    fat_pct = round((total_fat / weekly_fat * 100) if weekly_fat > 0 else 0, 2)
    energy_pct = round((total_energy / weekly_energy * 100) if weekly_energy > 0 else 0, 2)
    
    profile['weekly_grocery_list']['macro_coverage'] = {
        'protein_percentage': protein_pct,
        'carbs_percentage': carbs_pct,
        'fat_percentage': fat_pct,
        'energy_percentage': energy_pct
    }
    
    print(f"\n    Totals: P:{total_protein:.1f}g, C:{total_carbs:.1f}g, F:{total_fat:.1f}g, E:{total_energy:.0f}kcal")
    print(f"    Coverage: P:{protein_pct:.1f}%, C:{carbs_pct:.1f}%, F:{fat_pct:.1f}%, E:{energy_pct:.1f}%")
    
    return True


def main():
    """Fix all user profiles."""
    print("=" * 60)
    print("FIXING GROCERY LIST MACROS")
    print("=" * 60)
    print("\nRecalculating macros from CSV for all users...")
    
    profiles = load_profiles()
    if not profiles:
        print("No user profiles found.")
        return
    
    print(f"\nFound {len(profiles)} user profiles")
    
    fixed_count = 0
    for username, profile in profiles.items():
        if fix_user_profile(username, profile):
            fixed_count += 1
    
    # Save fixed profiles
    if save_profiles(profiles):
        print(f"\n✓ Fixed and saved {fixed_count} user profiles")
    else:
        print(f"\n✗ Error saving profiles")
    
    print("\n" + "=" * 60)
    print("Done!")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()

