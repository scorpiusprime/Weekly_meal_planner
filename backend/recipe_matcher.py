"""
FAISS-based recipe matcher.
Finds recipes that match user grocery lists using FAISS similarity search.
"""
import json
import os
import pickle
import numpy as np
from pathlib import Path

try:
    import faiss
except ImportError:
    print("Error: faiss-cpu is required. Install with: uv pip install faiss-cpu")
    import sys
    sys.exit(1)

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("Error: sentence-transformers is required. Install with: uv pip install sentence-transformers")
    import sys
    sys.exit(1)

# File paths relative to backend directory
BACKEND_DIR = Path(__file__).parent
RECIPE_EMBEDDINGS_FILE = BACKEND_DIR / 'recipe_embeddings.faiss'
RECIPE_METADATA_FILE = BACKEND_DIR / 'recipe_metadata.pkl'
RECIPE_DATA_FILE = BACKEND_DIR / 'scrapper' / 'recipe_ingredients_structured.json'

# Embedding model (must match the one used for generation)
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'


class RecipeMatcher:
    """Class to handle recipe matching using FAISS."""
    
    def __init__(self):
        """Initialize the recipe matcher."""
        self.model = None
        self.recipe_index = None
        self.recipe_metadata = None
        self.recipe_database = None
        self._load_model()
        self._load_indexes()
    
    def _load_model(self):
        """Load the embedding model."""
        if self.model is None:
            print("Loading embedding model...")
            self.model = SentenceTransformer(EMBEDDING_MODEL)
            print("✓ Model loaded")
    
    def _load_indexes(self):
        """Load FAISS index and metadata."""
        if RECIPE_EMBEDDINGS_FILE.exists():
            self.recipe_index = faiss.read_index(str(RECIPE_EMBEDDINGS_FILE))
            print(f"✓ Loaded recipe FAISS index ({self.recipe_index.ntotal} recipes)")
        else:
            print(f"⚠ Recipe FAISS index not found: {RECIPE_EMBEDDINGS_FILE}")
            print("  Run generate_embeddings.py first to create embeddings.")
            return
        
        if RECIPE_METADATA_FILE.exists():
            with open(RECIPE_METADATA_FILE, 'rb') as f:
                self.recipe_metadata = pickle.load(f)
            print(f"✓ Loaded recipe metadata ({len(self.recipe_metadata)} entries)")
        else:
            print(f"⚠ Recipe metadata not found: {RECIPE_METADATA_FILE}")
            return
        
        # Load full recipe database for detailed information
        try:
            with open(RECIPE_DATA_FILE, 'r', encoding='utf-8') as f:
                self.recipe_database = json.load(f)
            print(f"✓ Loaded recipe database ({len(self.recipe_database)} recipes)")
        except Exception as e:
            print(f"⚠ Could not load recipe database: {e}")
    
    def create_grocery_text(self, grocery_list):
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
    
    def find_matching_recipes(self, grocery_list, top_k=50):
        """
        Find recipes that match the grocery list.
        
        Args:
            grocery_list: List of grocery items (from user profile)
            top_k: Number of top matches to return
        
        Returns:
            List of (recipe_index, similarity_score, recipe_data) tuples
        """
        if self.recipe_index is None or self.recipe_metadata is None:
            print("✗ Recipe index not loaded. Cannot find matches.")
            return []
        
        # Create embedding for grocery list
        grocery_text = self.create_grocery_text(grocery_list)
        query_embedding = self.model.encode([grocery_text])
        
        # Normalize for cosine similarity
        query_norm = np.linalg.norm(query_embedding, axis=1, keepdims=True)
        query_embedding = query_embedding / query_norm
        
        # Search FAISS index
        query_embedding = query_embedding.astype('float32')
        similarities, indices = self.recipe_index.search(query_embedding, min(top_k, self.recipe_index.ntotal))
        
        # Get matching recipes
        matches = []
        for idx, similarity in zip(indices[0], similarities[0]):
            if idx < len(self.recipe_metadata):
                metadata = self.recipe_metadata[idx]
                recipe_idx = metadata['index']
                
                # Get full recipe data
                recipe_data = None
                if self.recipe_database and recipe_idx < len(self.recipe_database):
                    recipe_data = self.recipe_database[recipe_idx]
                
                matches.append({
                    'recipe_index': recipe_idx,
                    'similarity_score': float(similarity),
                    'dish': metadata.get('dish', ''),
                    'url': metadata.get('url', ''),
                    'ingredients_structured': metadata.get('ingredients_structured', {}),
                    'full_recipe': recipe_data
                })
        
        return matches
    
    def filter_recipes_by_ingredients(self, matches, grocery_list, min_similarity=0.3):
        """
        Filter recipes to ensure they can be made with available ingredients.
        
        Args:
            matches: List of recipe matches from FAISS
            grocery_list: User's grocery list
            min_similarity: Minimum similarity score to consider
        
        Returns:
            Filtered list of recipes that can be made with available ingredients
        """
        # Create a set of available ingredients (normalized)
        available_ingredients = {}
        for item in grocery_list:
            food_name = item.get('food_name', '').lower().strip()
            quantity = item.get('quantity_grams', 0)
            available_ingredients[food_name] = quantity
        
        filtered_matches = []
        for match in matches:
            if match['similarity_score'] < min_similarity:
                continue
            
            # Check if recipe ingredients are available
            recipe_ingredients = match.get('ingredients_structured', {})
            can_make = True
            
            for ingredient, quantity in recipe_ingredients.items():
                ingredient_lower = ingredient.lower().strip()
                
                # Try to match ingredient to available groceries
                # Simple matching: check if ingredient name contains grocery name or vice versa
                found = False
                for grocery_name, grocery_qty in available_ingredients.items():
                    if grocery_name in ingredient_lower or ingredient_lower in grocery_name:
                        found = True
                        break
                    # Also check common variations
                    if any(word in ingredient_lower for word in grocery_name.split(',') if len(word) > 3):
                        found = True
                        break
                
                # Skip optional ingredients or spices
                if not found and quantity == "":
                    continue
                
                # If ingredient is required but not found, mark as cannot make
                if not found and quantity:
                    # Allow some flexibility for spices, salt, water, etc.
                    skip_ingredients = ['salt', 'water', 'spice', 'oil', 'pepper', 'chili', 'garlic', 'ginger']
                    if not any(skip in ingredient_lower for skip in skip_ingredients):
                        can_make = False
                        break
            
            if can_make:
                filtered_matches.append(match)
        
        return filtered_matches


def get_matching_recipes_for_user(username, top_k=50, min_similarity=0.3):
    """
    Get matching recipes for a specific user.
    
    Args:
        username: Username to get recipes for
        top_k: Number of top matches to return
        min_similarity: Minimum similarity score
    
    Returns:
        List of matching recipes
    """
    # Load user profile
    profiles_file = 'user_profiles.json'
    if not os.path.exists(profiles_file):
        print(f"✗ User profiles file not found: {profiles_file}")
        return []
    
    with open(profiles_file, 'r', encoding='utf-8') as f:
        profiles = json.load(f)
    
    if username not in profiles:
        print(f"✗ User '{username}' not found in profiles")
        return []
    
    profile = profiles[username]
    grocery_list = profile.get('weekly_grocery_list', {}).get('grocery_list', [])
    
    if not grocery_list:
        print(f"✗ No grocery list found for user '{username}'")
        return []
    
    # Initialize matcher
    matcher = RecipeMatcher()
    
    # Find matches
    matches = matcher.find_matching_recipes(grocery_list, top_k=top_k)
    
    # Filter by ingredient availability
    filtered_matches = matcher.filter_recipes_by_ingredients(matches, grocery_list, min_similarity=min_similarity)
    
    return filtered_matches


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python recipe_matcher.py <username> [top_k] [min_similarity]")
        print("Example: python recipe_matcher.py scorpion 50 0.3")
        sys.exit(1)
    
    username = sys.argv[1]
    top_k = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    min_similarity = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
    
    print(f"Finding recipes for user: {username}")
    print(f"Top K: {top_k}, Min Similarity: {min_similarity}")
    print("=" * 60)
    
    matches = get_matching_recipes_for_user(username, top_k=top_k, min_similarity=min_similarity)
    
    print(f"\nFound {len(matches)} matching recipes:\n")
    for i, match in enumerate(matches[:20], 1):  # Show top 20
        print(f"{i}. {match['dish']}")
        print(f"   Similarity: {match['similarity_score']:.3f}")
        print(f"   URL: {match['url']}")
        print()

