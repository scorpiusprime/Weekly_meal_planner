"""
Generate FAISS embeddings for recipes and user grocery lists.
Stores embeddings in FAISS index files for efficient similarity search.
"""
import json
import os
import pickle
import sys
from pathlib import Path

try:
    import numpy as np
except ImportError:
    print("Error: numpy is required. Install with: uv pip install numpy")
    sys.exit(1)

try:
    import faiss
except ImportError:
    print("Error: faiss-cpu is required. Install with: uv pip install faiss-cpu")
    print("  Or for GPU: uv pip install faiss-gpu")
    sys.exit(1)

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("Error: sentence-transformers is required. Install with: uv pip install sentence-transformers")
    sys.exit(1)

# File paths relative to backend directory
BACKEND_DIR = Path(__file__).parent
RECIPE_DATA_FILE = BACKEND_DIR / 'scrapper' / 'recipe_ingredients_structured.json'
PROFILES_FILE = BACKEND_DIR / 'user_profiles.json'
RECIPE_EMBEDDINGS_FILE = BACKEND_DIR / 'recipe_embeddings.faiss'
RECIPE_METADATA_FILE = BACKEND_DIR / 'recipe_metadata.pkl'
GROCERY_EMBEDDINGS_FILE = BACKEND_DIR / 'grocery_embeddings.faiss'
GROCERY_METADATA_FILE = BACKEND_DIR / 'grocery_metadata.pkl'

# Embedding model (using a lightweight model for offline use)
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'  # Fast, lightweight, good quality


def load_recipe_database(recipe_file=None):
    """Load recipe database from JSON file."""
    if recipe_file is None:
        recipe_file = RECIPE_DATA_FILE
    recipe_path = Path(recipe_file) if not isinstance(recipe_file, Path) else recipe_file
    try:
        with open(recipe_path, 'r', encoding='utf-8') as f:
            recipes = json.load(f)
        return recipes
    except FileNotFoundError:
        print(f"✗ Error: {recipe_file} not found!")
        return None
    except json.JSONDecodeError as e:
        print(f"✗ Error parsing recipe database JSON: {e}")
        return None
    except Exception as e:
        print(f"✗ Error loading recipe database: {e}")
        return None


def load_user_profiles(profiles_file=None):
    """Load user profiles from JSON file."""
    if profiles_file is None:
        profiles_file = PROFILES_FILE
    profiles_path = Path(profiles_file) if not isinstance(profiles_file, Path) else profiles_file
    try:
        if profiles_path.exists():
            with open(profiles_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except Exception as e:
        print(f"✗ Error loading user profiles: {e}")
        return {}


def create_recipe_text(recipe):
    """Create a text representation of a recipe for embedding.
    Focuses ONLY on ingredients and quantities for matching purposes."""
    ingredients = recipe.get('ingredients_structured', {})
    
    # Create a structured text representation with ONLY ingredients and quantities
    ingredient_list = []
    for ingredient, quantity in ingredients.items():
        if quantity:
            ingredient_list.append(f"{ingredient}: {quantity}")
        else:
            # Include ingredient even if quantity is missing (might be optional/spices)
            ingredient_list.append(ingredient)
    
    # Use ONLY ingredients and quantities (no dish name)
    recipe_text = ', '.join(ingredient_list)
    return recipe_text


def create_grocery_text(grocery_list):
    """Create a text representation of a grocery list for embedding.
    Focuses ONLY on ingredients and quantities for matching purposes."""
    items = []
    for item in grocery_list:
        food_name = item.get('food_name', '')
        quantity = item.get('quantity_grams', 0)
        items.append(f"{food_name}: {quantity}g")
    
    # Use ONLY ingredients and quantities (no prefix)
    grocery_text = ', '.join(items)
    return grocery_text


def generate_recipe_embeddings(recipes, model):
    """Generate embeddings for all recipes."""
    print("Generating embeddings for recipes...")
    
    recipe_texts = []
    recipe_metadata = []
    
    for idx, recipe in enumerate(recipes):
        recipe_text = create_recipe_text(recipe)
        recipe_texts.append(recipe_text)
        recipe_metadata.append({
            'index': idx,
            'dish': recipe.get('dish', ''),
            'url': recipe.get('url', ''),
            'ingredients_structured': recipe.get('ingredients_structured', {})
        })
    
    print(f"  Processing {len(recipe_texts)} recipes...")
    embeddings = model.encode(recipe_texts, show_progress_bar=True, batch_size=32)
    
    return embeddings, recipe_metadata


def generate_grocery_embeddings(profiles, model):
    """Generate embeddings for all user grocery lists."""
    print("Generating embeddings for user grocery lists...")
    
    grocery_texts = []
    grocery_metadata = []
    
    for username, profile in profiles.items():
        grocery_list = profile.get('weekly_grocery_list', {}).get('grocery_list', [])
        if not grocery_list:
            continue
        
        grocery_text = create_grocery_text(grocery_list)
        grocery_texts.append(grocery_text)
        grocery_metadata.append({
            'username': username,
            'name': profile.get('name', ''),
            'grocery_list': grocery_list
        })
    
    if not grocery_texts:
        print("  No grocery lists found in user profiles.")
        return None, None
    
    print(f"  Processing {len(grocery_texts)} grocery lists...")
    embeddings = model.encode(grocery_texts, show_progress_bar=True, batch_size=32)
    
    return embeddings, grocery_metadata


def create_faiss_index(embeddings):
    """Create a FAISS index from embeddings."""
    dimension = embeddings.shape[1]
    
    # Use IndexFlatIP (Inner Product) for cosine similarity
    # Normalize embeddings for cosine similarity
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    normalized_embeddings = embeddings / norms
    
    # Create FAISS index
    index = faiss.IndexFlatIP(dimension)  # Inner Product for cosine similarity
    index.add(normalized_embeddings.astype('float32'))
    
    return index


def save_faiss_index(index, index_file):
    """Save FAISS index to file."""
    index_path = Path(index_file) if not isinstance(index_file, Path) else index_file
    faiss.write_index(index, str(index_path))
    print(f"✓ Saved FAISS index to {index_path}")


def load_faiss_index(index_file):
    """Load FAISS index from file."""
    index_path = Path(index_file) if not isinstance(index_file, Path) else index_file
    if index_path.exists():
        index = faiss.read_index(str(index_path))
        print(f"✓ Loaded FAISS index from {index_path}")
        return index
    return None


def main():
    """Main function to generate and save embeddings."""
    print("=" * 60)
    print("FAISS EMBEDDING GENERATOR")
    print("=" * 60)
    
    # Load embedding model
    print("\n--- Loading Embedding Model ---")
    print(f"  Model: {EMBEDDING_MODEL}")
    print("  (This may take a minute on first run to download the model)...")
    try:
        model = SentenceTransformer(EMBEDDING_MODEL)
        print("✓ Model loaded successfully")
    except Exception as e:
        print(f"✗ Error loading embedding model: {e}")
        return
    
    # Generate recipe embeddings
    print("\n--- Processing Recipes ---")
    recipes = load_recipe_database()
    if not recipes:
        print("✗ Cannot proceed without recipes. Exiting.")
        return
    
    print(f"✓ Loaded {len(recipes)} recipes")
    
    recipe_embeddings, recipe_metadata = generate_recipe_embeddings(recipes, model)
    
    # Create and save recipe FAISS index
    print("\n--- Creating Recipe FAISS Index ---")
    recipe_index = create_faiss_index(recipe_embeddings)
    save_faiss_index(recipe_index, RECIPE_EMBEDDINGS_FILE)
    
    # Save recipe metadata
    metadata_path = Path(RECIPE_METADATA_FILE) if not isinstance(RECIPE_METADATA_FILE, Path) else RECIPE_METADATA_FILE
    with open(metadata_path, 'wb') as f:
        pickle.dump(recipe_metadata, f)
    print(f"✓ Saved recipe metadata to {metadata_path}")
    
    # Generate grocery list embeddings
    print("\n--- Processing User Grocery Lists ---")
    profiles = load_user_profiles()
    if not profiles:
        print("⚠ No user profiles found. Skipping grocery list embeddings.")
    else:
        print(f"✓ Loaded {len(profiles)} user profiles")
        
        grocery_embeddings, grocery_metadata = generate_grocery_embeddings(profiles, model)
        
        if grocery_embeddings is not None:
            # Create and save grocery FAISS index
            print("\n--- Creating Grocery FAISS Index ---")
            grocery_index = create_faiss_index(grocery_embeddings)
            save_faiss_index(grocery_index, GROCERY_EMBEDDINGS_FILE)
            
            # Save grocery metadata
            grocery_metadata_path = Path(GROCERY_METADATA_FILE) if not isinstance(GROCERY_METADATA_FILE, Path) else GROCERY_METADATA_FILE
            with open(grocery_metadata_path, 'wb') as f:
                pickle.dump(grocery_metadata, f)
            print(f"✓ Saved grocery metadata to {grocery_metadata_path}")
    
    print("\n" + "=" * 60)
    print("Embedding generation complete!")
    print("=" * 60)
    print(f"\nGenerated files:")
    print(f"  - {RECIPE_EMBEDDINGS_FILE}")
    print(f"  - {RECIPE_METADATA_FILE}")
    if GROCERY_EMBEDDINGS_FILE.exists():
        print(f"  - {GROCERY_EMBEDDINGS_FILE}")
        print(f"  - {GROCERY_METADATA_FILE}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠ Process interrupted by user. Exiting.")
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

