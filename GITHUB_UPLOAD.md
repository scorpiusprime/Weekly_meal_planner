# Uploading to GitHub

Your repository has been initialized and all files have been committed locally. To push to GitHub, you need to authenticate.

## Quick Steps to Push:

### Option 1: Using Personal Access Token (Recommended)

1. **Create a Personal Access Token:**
   - Go to: https://github.com/settings/tokens
   - Click "Generate new token" → "Generate new token (classic)"
   - Give it a name (e.g., "Weekly Meal Planner")
   - Select scope: `repo` (full control of private repositories)
   - Click "Generate token"
   - **Copy the token immediately** (you won't see it again!)

2. **Push using the token:**
   ```bash
   cd "/Users/harish/Documents/EAG V2/weekly_diet_planner"
   git push -u origin main
   ```
   
   When prompted:
   - Username: `scorpiusprime`
   - Password: **Paste your Personal Access Token** (not your GitHub password)

### Option 2: Using GitHub CLI

If you have GitHub CLI installed:

```bash
gh auth login
gh repo set-default scorpiusprime/Weekly_meal_planner
git push -u origin main
```

### Option 3: Configure Git Credential Helper

```bash
git config --global credential.helper osxkeychain
git push -u origin main
```

Then enter your username and Personal Access Token when prompted.

## What's Already Done:

✅ Git repository initialized  
✅ `.gitignore` created (excludes `__pycache__`, `.faiss`, `.pkl`, `user_profiles.json`, etc.)  
✅ All files committed (46 files, 19,164 lines)  
✅ Remote repository configured  
✅ Branch set to `main`

## Files Excluded from Git:

- `__pycache__/` directories
- `*.faiss` files (large binary embeddings)
- `*.pkl` files (pickle files)
- `user_profiles.json` (user data)
- `*.app/` directories (can be regenerated)
- `.venv/` and virtual environments

## Next Steps After Pushing:

Once pushed, your repository will be available at:
**https://github.com/scorpiusprime/Weekly_meal_planner**

You can then:
- View your code online
- Share the repository
- Set up GitHub Actions for CI/CD
- Add collaborators
- Create releases

