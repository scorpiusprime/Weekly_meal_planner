// API Base URL
const API_BASE_URL = 'http://localhost:5000/api';

// State
let currentUsername = '';
let currentProfile = null;

// Screen management
function showScreen(screenId) {
    document.querySelectorAll('.screen').forEach(screen => {
        screen.classList.remove('active');
    });
    document.getElementById(screenId).classList.add('active');
}

function showLoading(message = 'Processing...') {
    document.getElementById('loading-message').textContent = message;
    showScreen('loading-screen');
}

function showError(message) {
    document.getElementById('error-message').textContent = message;
    showScreen('error-screen');
}

// API calls
async function apiCall(endpoint, method = 'GET', data = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json',
        },
    };
    
    if (data) {
        options.body = JSON.stringify(data);
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
        const result = await response.json();
        
        if (!response.ok) {
            throw new Error(result.error || 'API request failed');
        }
        
        return result;
    } catch (error) {
        throw new Error(error.message || 'Network error');
    }
}

// Check if user exists
async function checkUser(username) {
    try {
        const result = await apiCall('/check-user', 'POST', { username });
        return result.exists;
    } catch (error) {
        throw error;
    }
}

// Get user profile
async function getUserProfile(username) {
    try {
        const result = await apiCall('/get-profile', 'POST', { username });
        return result.profile;
    } catch (error) {
        throw error;
    }
}

// Create new profile
async function createProfile(userData) {
    try {
        const result = await apiCall('/create-profile', 'POST', userData);
        return result.profile;
    } catch (error) {
        throw error;
    }
}

// Generate grocery list
async function generateGroceryList(username) {
    try {
        const result = await apiCall('/generate-grocery-list', 'POST', { username });
        return result.profile;
    } catch (error) {
        throw error;
    }
}

// Generate meal plan
async function generateMealPlan(username) {
    try {
        const result = await apiCall('/generate-meal-plan', 'POST', { username });
        return result.meal_plan;
    } catch (error) {
        throw error;
    }
}

// Display macro summary
function displayMacroSummary(profile) {
    const calculations = profile.calculations;
    const weeklyMacros = calculations.weekly_macros_grams;
    const dailyMacros = calculations.daily_macros_grams;
    const dailyCalorieGoal = calculations.daily_calorie_goal;
    
    const macroSummaryDiv = document.getElementById('macro-summary');
    macroSummaryDiv.innerHTML = `
        <h3>Weekly Macro Requirements</h3>
        <div class="macro-grid">
            <div class="macro-item">
                <h4>Protein</h4>
                <div class="value">${weeklyMacros.protein.toFixed(1)}g</div>
                <div style="font-size: 0.8em; color: #666;">Daily: ${dailyMacros.protein.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Carbs</h4>
                <div class="value">${weeklyMacros.carbs.toFixed(1)}g</div>
                <div style="font-size: 0.8em; color: #666;">Daily: ${dailyMacros.carbs.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Fat</h4>
                <div class="value">${weeklyMacros.fat.toFixed(1)}g</div>
                <div style="font-size: 0.8em; color: #666;">Daily: ${dailyMacros.fat.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Energy</h4>
                <div class="value">${(dailyCalorieGoal * 7).toFixed(0)} kcal</div>
                <div style="font-size: 0.8em; color: #666;">Daily: ${dailyCalorieGoal.toFixed(0)} kcal</div>
            </div>
        </div>
    `;
}

// Display meal plan
function displayMealPlan(mealPlanData) {
    const mealPlanContent = document.getElementById('meal-plan-content');
    const weeklyMealPlan = mealPlanData.weekly_meal_plan;
    
    let html = '<h3 style="margin-bottom: 20px; color: #667eea;">7-Day Meal Plan</h3>';
    
    // Sort days
    const days = Object.keys(weeklyMealPlan).sort();
    
    days.forEach(dayKey => {
        const dayData = weeklyMealPlan[dayKey];
        html += `
            <div class="day-card">
                <h3>${dayData.date}</h3>
        `;
        
        dayData.recipes.forEach(recipe => {
            html += `
                <div class="recipe-item">
                    <div class="recipe-info">
                        <div class="recipe-name">${recipe.recipe_name}</div>
                        <div class="meal-type">${recipe.meal_type}</div>
                    </div>
                    <a href="${recipe.recipe_url}" target="_blank" class="recipe-link">View Recipe</a>
                </div>
            `;
        });
        
        html += '</div>';
    });
    
    mealPlanContent.innerHTML = html;
    
    // Display ingredient usage summary if available
    if (mealPlanData.ingredient_usage_summary) {
        displayIngredientSummary(mealPlanData.ingredient_usage_summary);
    }
    
    // Display weekly macro summary if available
    if (mealPlanData.weekly_macro_summary) {
        displayWeeklyMacroSummary(mealPlanData.weekly_macro_summary);
    }
}

// Display ingredient usage summary
function displayIngredientSummary(ingredientUsage) {
    const ingredientSummaryDiv = document.getElementById('ingredient-summary');
    
    let html = '<h3>Ingredient Usage Summary</h3><table class="ingredient-table"><thead><tr><th>Ingredient</th><th>Available</th><th>Used</th><th>Remaining</th></tr></thead><tbody>';
    
    Object.entries(ingredientUsage).forEach(([ingredient, usage]) => {
        if (usage.used_grams > 0) {
            html += `
                <tr>
                    <td>${ingredient}</td>
                    <td>${usage.available_grams.toFixed(1)}g</td>
                    <td>${usage.used_grams.toFixed(1)}g</td>
                    <td>${usage.remaining_grams.toFixed(1)}g</td>
                </tr>
            `;
        }
    });
    
    html += '</tbody></table>';
    ingredientSummaryDiv.innerHTML = html;
}

// Display weekly macro summary
function displayWeeklyMacroSummary(macroSummary) {
    const required = macroSummary.required;
    const planned = macroSummary.planned;
    const coverage = macroSummary.coverage;
    
    const macroSummaryDiv = document.getElementById('macro-summary');
    const existingContent = macroSummaryDiv.innerHTML;
    
    macroSummaryDiv.innerHTML = existingContent + `
        <h3 style="margin-top: 30px;">Meal Plan Coverage</h3>
        <div class="macro-grid">
            <div class="macro-item">
                <h4>Protein Coverage</h4>
                <div class="value">${coverage.protein_percentage.toFixed(1)}%</div>
                <div style="font-size: 0.8em; color: #666;">Required: ${required.protein_grams.toFixed(1)}g | Planned: ${planned.protein_grams.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Carbs Coverage</h4>
                <div class="value">${coverage.carbs_percentage.toFixed(1)}%</div>
                <div style="font-size: 0.8em; color: #666;">Required: ${required.carbs_grams.toFixed(1)}g | Planned: ${planned.carbs_grams.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Fat Coverage</h4>
                <div class="value">${coverage.fat_percentage.toFixed(1)}%</div>
                <div style="font-size: 0.8em; color: #666;">Required: ${required.fat_grams.toFixed(1)}g | Planned: ${planned.fat_grams.toFixed(1)}g</div>
            </div>
            <div class="macro-item">
                <h4>Energy Coverage</h4>
                <div class="value">${coverage.energy_percentage.toFixed(1)}%</div>
                <div style="font-size: 0.8em; color: #666;">Required: ${required.energy_kcal.toFixed(0)} kcal | Planned: ${planned.energy_kcal.toFixed(0)} kcal</div>
            </div>
        </div>
    `;
}

// Event listeners
document.getElementById('username-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username-input').value.trim();
    
    if (!username) {
        alert('Please enter a username');
        return;
    }
    
    currentUsername = username;
    showLoading('Checking user...');
    
    try {
        const exists = await checkUser(username);
        
        if (exists) {
            // Existing user - get profile and check if meal plan exists
            const profile = await getUserProfile(username);
            currentProfile = profile;
            
            if (profile.weekly_meal_plan) {
                // Meal plan exists - show it
                displayMacroSummary(profile);
                displayMealPlan(profile.weekly_meal_plan);
                showScreen('meal-plan-screen');
            } else if (profile.weekly_grocery_list && profile.weekly_grocery_list.grocery_list) {
                // Grocery list exists but no meal plan - generate meal plan
                showLoading('Generating meal plan...');
                const mealPlan = await generateMealPlan(username);
                displayMacroSummary(profile);
                displayMealPlan(mealPlan);
                showScreen('meal-plan-screen');
            } else {
                // No grocery list - need to generate it first
                showScreen('grocery-screen');
            }
        } else {
            // New user - show form
            showScreen('new-user-screen');
        }
    } catch (error) {
        showError(`Error: ${error.message}`);
    }
});

document.getElementById('new-user-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const userData = {
        username: currentUsername,
        name: document.getElementById('name-input').value.trim(),
        weight_kg: parseFloat(document.getElementById('weight-input').value),
        height_cm: parseFloat(document.getElementById('height-input').value),
        age: parseInt(document.getElementById('age-input').value),
        gender: document.getElementById('gender-select').value,
        activity_level: document.getElementById('activity-select').value,
        fitness_goal: document.getElementById('fitness-select').value
    };
    
    showLoading('Creating profile...');
    
    try {
        const profile = await createProfile(userData);
        currentProfile = profile;
        showScreen('grocery-screen');
    } catch (error) {
        showError(`Error creating profile: ${error.message}`);
    }
});

document.getElementById('generate-grocery-btn').addEventListener('click', async () => {
    showLoading('Generating grocery list... This may take 2-5 minutes.');
    
    try {
        const profile = await generateGroceryList(currentUsername);
        currentProfile = profile;
        
        // After grocery list is generated, generate meal plan
        showLoading('Generating meal plan...');
        const mealPlan = await generateMealPlan(currentUsername);
        
        displayMacroSummary(profile);
        displayMealPlan(mealPlan);
        showScreen('meal-plan-screen');
    } catch (error) {
        showError(`Error generating grocery list: ${error.message}`);
    }
});

document.getElementById('back-btn').addEventListener('click', () => {
    currentUsername = '';
    currentProfile = null;
    document.getElementById('username-input').value = '';
    showScreen('login-screen');
});

document.getElementById('error-back-btn').addEventListener('click', () => {
    showScreen('login-screen');
});

// Check API connection on load
window.addEventListener('load', async () => {
    try {
        await apiCall('/health');
    } catch (error) {
        showError(`Cannot connect to backend server. Please ensure the Flask server is running on http://localhost:5000`);
    }
});

