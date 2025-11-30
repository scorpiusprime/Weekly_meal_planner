"""
Weekly Meal Planner - Standalone GUI Application
No server required - runs everything locally
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import platform
import threading
import sys
import os
from pathlib import Path
from datetime import datetime

# Add backend directory to path
project_root = Path(__file__).parent.parent
backend_dir = project_root / 'backend'
sys.path.insert(0, str(backend_dir))
os.chdir(project_root)  # Change to project root for data files

from macro_grocery_calculator import (
    load_profiles, save_profiles, check_username_unique,
    load_grocery_prompt, create_grocery_prompt,
    generate_grocery_list_with_llm, extract_json_from_response,
    recalculate_macros_from_csv, check_ollama_connection
)
from weekly_meal_planner import (
    check_user_exists, get_user_profile,
    find_matching_recipes_with_faiss, save_meal_plan_to_profile
)
from direct_meal_planner import generate_direct_meal_plan


class TerminalOutput:
    """Capture print statements and redirect to GUI"""
    def __init__(self, text_widget):
        self.text_widget = text_widget
        self.buffer = []
    
    def write(self, text):
        if text.strip():
            self.buffer.append(text.rstrip())
            self.text_widget.insert(tk.END, text)
            self.text_widget.see(tk.END)
    
    def flush(self):
        pass
    
    def clear(self):
        self.text_widget.delete(1.0, tk.END)


class MealPlannerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("🍽️ Weekly Meal Planner")
        self.root.geometry("1200x1000")
        self.root.resizable(True, True)
        self.root.configure(bg='#667eea')
        
        # Style
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Force button appearance on macOS
        if platform.system() == 'Darwin':  # macOS
            # Disable native button appearance on macOS
            try:
                self.root.tk.call('::tk::unsupported::MacWindowStyle', 'style', self.root._w, 'documentProc')
            except:
                pass
            
            # Set button defaults to ensure colors work
            self.root.option_add('*Button.background', '#667eea')
            self.root.option_add('*Button.foreground', 'white')
            self.root.option_add('*Button.activeBackground', '#5568d3')
            self.root.option_add('*Button.activeForeground', 'white')
            self.root.option_add('*Button.highlightBackground', '#667eea')
            self.root.option_add('*Button.highlightColor', '#667eea')
            self.root.option_add('*Button.borderWidth', 0)
            self.root.option_add('*Button.relief', 'flat')
        
        # Variables
        self.current_username = None
        self.current_profile = None
        self.username_frame = None  # Username-only screen
        self.full_form_frame = None  # Full form screen
        
        self.setup_ui()
    
    def create_colored_button(self, parent, text, bg_color, fg_color='white', command=None, **kwargs):
        """Create a button with guaranteed colors on macOS"""
        btn = tk.Button(
            parent,
            text=text,
            cursor='hand2',
            command=command,
            **kwargs
        )
        # Configure colors - use black text if background might appear white on macOS
        # Check if we're on macOS and if so, use black text for better visibility
        if platform.system() == 'Darwin':
            # On macOS, if button background might render as white, use black text
            # But for colored backgrounds, try white first, then fallback to black
            actual_fg = fg_color
        else:
            actual_fg = fg_color
        
        btn.config(
            bg=bg_color,
            fg=actual_fg,
            activebackground=self.darken_color(bg_color),
            activeforeground=actual_fg,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            highlightbackground=bg_color,
            highlightcolor=bg_color,
            borderwidth=0
        )
        # Force colors multiple times for macOS using multiple methods
        def force_colors():
            # Method 1: Standard config
            btn.config(bg=bg_color, fg=actual_fg)
            # Method 2: Dictionary access
            btn['bg'] = bg_color
            btn['fg'] = actual_fg
            # Method 3: Direct tk call
            try:
                btn.tk.call(btn._w, 'configure', '-background', bg_color)
                btn.tk.call(btn._w, 'configure', '-foreground', actual_fg)
            except:
                pass
            # Method 4: Update widget
            btn.update_idletasks()
        # Apply multiple times at different intervals
        self.root.after(10, force_colors)
        self.root.after(50, force_colors)
        self.root.after(100, force_colors)
        self.root.after(200, force_colors)
        self.root.after(500, force_colors)
        # Also bind to map event (when widget becomes visible)
        btn.bind('<Map>', lambda e: force_colors())
        return btn
    
    def darken_color(self, color):
        """Darken a hex color slightly"""
        if color == '#667eea':
            return '#5568d3'
        elif color == '#6c757d':
            return '#5a6268'
        elif color == '#28a745':
            return '#218838'
        return color
    
    def setup_ui(self):
        # Header
        header_frame = tk.Frame(self.root, bg='#667eea', pady=30)
        header_frame.pack(fill=tk.X)
        
        title_label = tk.Label(
            header_frame,
            text="🍽️ Weekly Meal Planner",
            font=('Arial', 32, 'bold'),
            bg='#667eea',
            fg='white'
        )
        title_label.pack()
        
        subtitle_label = tk.Label(
            header_frame,
            text="Personalized meal planning with macro calculations",
            font=('Arial', 14),
            bg='#667eea',
            fg='white'
        )
        subtitle_label.pack()
        
        # Main container
        main_frame = tk.Frame(self.root, bg='#f0f0f0', padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Input form frame
        self.input_frame = tk.Frame(main_frame, bg='white', relief=tk.RAISED, bd=2)
        self.input_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Create username-only screen (shown first)
        self.setup_username_screen()
        
        # Create full form screen (hidden initially)
        self.setup_input_form()
        
        # Output frame (initially hidden)
        self.output_frame = tk.Frame(main_frame, bg='white', relief=tk.RAISED, bd=2)
        
        self.setup_output_display()
    
    def setup_username_screen(self):
        """Create username-only screen (shown first)"""
        # Username frame
        self.username_frame = tk.Frame(self.input_frame, bg='white')
        self.username_frame.pack(fill=tk.BOTH, expand=True)
        
        # Form title
        form_title = tk.Label(
            self.username_frame,
            text="Welcome Back!",
            font=('Arial', 24, 'bold'),
            bg='white',
            fg='#667eea',
            pady=20
        )
        form_title.pack()
        
        # Username field
        fields_frame = tk.Frame(self.username_frame, bg='white', padx=40, pady=20)
        fields_frame.pack(fill=tk.BOTH, expand=True)
        
        username_label = tk.Label(fields_frame, text="Username *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        username_label.grid(row=0, column=0, sticky='w', pady=12, padx=(0, 15))
        self.username_var = tk.StringVar()
        username_entry = tk.Entry(fields_frame, textvariable=self.username_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1)
        username_entry.insert(0, "Enter your username")
        username_entry.config(fg='#999', bg='white')
        username_entry.grid(row=0, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        username_entry.bind('<FocusIn>', lambda e: self.clear_placeholder(username_entry, "Enter your username"))
        username_entry.bind('<FocusOut>', lambda e: self.restore_placeholder(username_entry, "Enter your username", self.username_var))
        
        fields_frame.columnconfigure(1, weight=1)
        
        # Info text
        info_text = tk.Label(
            fields_frame,
            text="New user? If your username is not found, you'll be asked to fill in your details.",
            font=('Arial', 10),
            bg='white',
            fg='#666',
            justify=tk.LEFT,
            anchor='w'
        )
        info_text.grid(row=1, column=0, columnspan=2, pady=(10, 20), sticky='w', padx=(0, 10))
        
        # Generate button - use helper function
        self.generate_button = self.create_colored_button(
            fields_frame,
            "Generate Meal Plan",
            '#667eea',
            'white',
            self.check_username_and_generate,
            font=('Arial', 14, 'bold'),
            padx=30,
            pady=12
        )
        self.generate_button.grid(row=2, column=0, columnspan=2, pady=20)
    
    def setup_input_form(self):
        """Create full form screen (hidden initially, shown when user doesn't exist)"""
        # Full form frame
        self.full_form_frame = tk.Frame(self.input_frame, bg='white')
        # Don't pack it initially - it will be shown when needed
        
        # Form title
        form_title = tk.Label(
            self.full_form_frame,
            text="Enter Your Details",
            font=('Arial', 24, 'bold'),
            bg='white',
            fg='#667eea',
            pady=20
        )
        form_title.pack()
        
        # Form fields
        fields_frame = tk.Frame(self.full_form_frame, bg='white', padx=40, pady=20)
        fields_frame.pack(fill=tk.BOTH, expand=True)
        
        # Username (pre-filled from username screen)
        username_label = tk.Label(fields_frame, text="Username *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        username_label.grid(row=0, column=0, sticky='w', pady=12, padx=(0, 15))
        # Note: username_var is already created in setup_username_screen, so we'll reuse it
        username_entry = tk.Entry(fields_frame, textvariable=self.username_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1, state='readonly')
        username_entry.grid(row=0, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        
        # Name
        name_label = tk.Label(fields_frame, text="Name *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        name_label.grid(row=1, column=0, sticky='w', pady=12, padx=(0, 15))
        self.name_var = tk.StringVar()
        name_entry = tk.Entry(fields_frame, textvariable=self.name_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1)
        name_entry.insert(0, "Enter your full name")
        name_entry.config(fg='#999', bg='white')
        name_entry.grid(row=1, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        name_entry.bind('<FocusIn>', lambda e: self.clear_placeholder(name_entry, "Enter your full name"))
        name_entry.bind('<FocusOut>', lambda e: self.restore_placeholder(name_entry, "Enter your full name", self.name_var))
        
        # Weight
        weight_label = tk.Label(fields_frame, text="Weight (kg) *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        weight_label.grid(row=2, column=0, sticky='w', pady=12, padx=(0, 15))
        self.weight_var = tk.StringVar()
        weight_entry = tk.Entry(fields_frame, textvariable=self.weight_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1)
        weight_entry.insert(0, "Enter weight in kg (e.g., 70)")
        weight_entry.config(fg='#999', bg='white')
        weight_entry.grid(row=2, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        weight_entry.bind('<FocusIn>', lambda e: self.clear_placeholder(weight_entry, "Enter weight in kg (e.g., 70)"))
        weight_entry.bind('<FocusOut>', lambda e: self.restore_placeholder(weight_entry, "Enter weight in kg (e.g., 70)", self.weight_var))
        
        # Height
        height_label = tk.Label(fields_frame, text="Height (cm) *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        height_label.grid(row=3, column=0, sticky='w', pady=12, padx=(0, 15))
        self.height_var = tk.StringVar()
        height_entry = tk.Entry(fields_frame, textvariable=self.height_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1)
        height_entry.insert(0, "Enter height in cm (e.g., 175)")
        height_entry.config(fg='#999', bg='white')
        height_entry.grid(row=3, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        height_entry.bind('<FocusIn>', lambda e: self.clear_placeholder(height_entry, "Enter height in cm (e.g., 175)"))
        height_entry.bind('<FocusOut>', lambda e: self.restore_placeholder(height_entry, "Enter height in cm (e.g., 175)", self.height_var))
        
        # Age
        age_label = tk.Label(fields_frame, text="Age *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        age_label.grid(row=4, column=0, sticky='w', pady=12, padx=(0, 15))
        self.age_var = tk.StringVar()
        age_entry = tk.Entry(fields_frame, textvariable=self.age_var, font=('Arial', 12), width=40, relief=tk.SOLID, bd=1)
        age_entry.insert(0, "Enter your age (e.g., 30)")
        age_entry.config(fg='#999', bg='white')
        age_entry.grid(row=4, column=1, pady=12, padx=10, sticky='ew', ipady=5)
        age_entry.bind('<FocusIn>', lambda e: self.clear_placeholder(age_entry, "Enter your age (e.g., 30)"))
        age_entry.bind('<FocusOut>', lambda e: self.restore_placeholder(age_entry, "Enter your age (e.g., 30)", self.age_var))
        
        # Gender
        gender_label = tk.Label(fields_frame, text="Gender *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        gender_label.grid(row=5, column=0, sticky='w', pady=12, padx=(0, 15))
        self.gender_var = tk.StringVar(value='M')
        gender_frame = tk.Frame(fields_frame, bg='white')
        gender_frame.grid(row=5, column=1, pady=12, padx=10, sticky='w')
        tk.Radiobutton(gender_frame, text="Male", variable=self.gender_var, value='M', bg='white', font=('Arial', 12), fg='#333', activebackground='white', selectcolor='white').pack(side=tk.LEFT, padx=15)
        tk.Radiobutton(gender_frame, text="Female", variable=self.gender_var, value='F', bg='white', font=('Arial', 12), fg='#333', activebackground='white', selectcolor='white').pack(side=tk.LEFT, padx=15)
        
        # Activity Level
        activity_label = tk.Label(fields_frame, text="Activity Level *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        activity_label.grid(row=6, column=0, sticky='w', pady=12, padx=(0, 15))
        activity_help = tk.Label(fields_frame, text="How active are you?", font=('Arial', 9), bg='white', fg='#666', anchor='w', width=20)
        activity_help.grid(row=6, column=0, sticky='w', pady=(35, 0), padx=(0, 15))
        self.activity_var = tk.StringVar(value='Moderately Active')
        activity_combo = ttk.Combobox(
            fields_frame,
            textvariable=self.activity_var,
            values=['Sedentary', 'Lightly Active', 'Moderately Active', 'Very Active', 'Super Active'],
            font=('Arial', 12),
            width=37,
            state='readonly'
        )
        activity_combo.grid(row=6, column=1, pady=12, padx=10, sticky='ew', ipady=3)
        
        # Fitness Goal
        goal_label = tk.Label(fields_frame, text="Fitness Goal *", font=('Arial', 13, 'bold'), bg='white', fg='#333', anchor='w', width=20)
        goal_label.grid(row=7, column=0, sticky='w', pady=12, padx=(0, 15))
        goal_help = tk.Label(fields_frame, text="What's your goal?", font=('Arial', 9), bg='white', fg='#666', anchor='w', width=20)
        goal_help.grid(row=7, column=0, sticky='w', pady=(35, 0), padx=(0, 15))
        self.goal_var = tk.StringVar(value='Muscle Gain (Bulk)')
        goal_combo = ttk.Combobox(
            fields_frame,
            textvariable=self.goal_var,
            values=['Muscle Gain (Bulk)', 'Fat Loss (Cut)', 'Maintenance'],
            font=('Arial', 12),
            width=37,
            state='readonly'
        )
        goal_combo.grid(row=7, column=1, pady=12, padx=10, sticky='ew', ipady=3)
        
        fields_frame.columnconfigure(1, weight=1)
        
        # Required fields note
        required_note = tk.Label(
            fields_frame,
            text="* Required fields",
            font=('Arial', 9, 'italic'),
            bg='white',
            fg='#999',
            anchor='w'
        )
        required_note.grid(row=8, column=0, columnspan=2, pady=(10, 5), sticky='w', padx=(0, 10))
        
        # Info text
        info_text = tk.Label(
            fields_frame,
            text="This will automatically create/update your profile, calculate macros,\ngenerate grocery list, and create your weekly meal plan.",
            font=('Arial', 10),
            bg='white',
            fg='#666',
            justify=tk.LEFT,
            anchor='w'
        )
        info_text.grid(row=9, column=0, columnspan=2, pady=(10, 20), sticky='w', padx=(0, 10))
        
        # Back button - use helper function
        back_btn = self.create_colored_button(
            fields_frame,
            "Back to Username",
            '#6c757d',
            'white',
            self.show_username_screen,
            font=('Arial', 12),
            padx=20,
            pady=8
        )
        back_btn.grid(row=10, column=0, columnspan=2, pady=(10, 5))
        
        # Generate button - use helper function
        self.full_form_generate_btn = self.create_colored_button(
            fields_frame,
            "Generate Meal Plan",
            '#667eea',
            'white',
            self.start_generation,
            font=('Arial', 14, 'bold'),
            padx=30,
            pady=12
        )
        self.full_form_generate_btn.grid(row=11, column=0, columnspan=2, pady=20)
    
    def setup_output_display(self):
        # Title - reduced padding
        output_title = tk.Label(
            self.output_frame,
            text="Your Weekly Meal Plan",
            font=('Arial', 24, 'bold'),
            bg='white',
            fg='#667eea',
            pady=10
        )
        output_title.pack()
        
        # Terminal output - reduced spacing
        terminal_label = tk.Label(
            self.output_frame,
            text="Progress Output:",
            font=('Arial', 12, 'bold'),
            bg='white',
            anchor='w'
        )
        terminal_label.pack(fill=tk.X, padx=20, pady=(5, 2))
        
        self.terminal_text = scrolledtext.ScrolledText(
            self.output_frame,
            height=4,
            bg='#1e1e1e',
            fg='#d4d4d4',
            font=('Courier New', 9),
            wrap=tk.WORD
        )
        self.terminal_text.pack(fill=tk.BOTH, expand=False, padx=20, pady=(0, 5))
        
        # Results frame - use grid for better control of proportions
        results_frame = tk.Frame(self.output_frame, bg='white')
        results_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(5, 10))
        # Configure row weights: macros = 1 part (small), meal plan = 20 parts (much larger)
        # Macros: 1/(1+20) = ~4.8%, Meal plan: 20/(1+20) = ~95.2% of results area
        results_frame.grid_rowconfigure(0, weight=1)  # Macros frame - ~5% of results area
        results_frame.grid_rowconfigure(1, weight=20)  # Meal plan - ~95% of results area (maximized)
        
        # Macros frame (half size, at top) - takes ~5% of results area
        self.macros_frame = tk.Frame(results_frame, bg='#f8f9fa', relief=tk.RAISED, bd=1)
        self.macros_frame.grid(row=0, column=0, sticky='ew', pady=(0, 5))
        
        # Meal plan section (60% of screen) - takes ~75% of results area (~60% of total screen)
        meal_plan_container = tk.Frame(results_frame, bg='white')
        meal_plan_container.grid(row=1, column=0, sticky='nsew', pady=0)
        results_frame.grid_columnconfigure(0, weight=1)
        
        # Meal plan label (store as instance variable)
        self.meal_plan_label = tk.Label(
            meal_plan_container,
            text="📋 Weekly Meal Plan",
            font=('Arial', 18, 'bold'),
            bg='white',
            fg='#667eea',
            anchor='w'
        )
        self.meal_plan_label.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        # Meal plan frame with visible border (60% of screen height)
        self.meal_plan_frame = tk.Frame(meal_plan_container, bg='#e0e0e0', relief=tk.SOLID, bd=2)
        self.meal_plan_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Inner frame for padding
        meal_plan_inner = tk.Frame(self.meal_plan_frame, bg='white')
        meal_plan_inner.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)
        
        # Scrollable meal plan (takes 60% of screen - use weight instead of fixed height)
        meal_plan_scroll = scrolledtext.ScrolledText(
            meal_plan_inner,
            bg='white',
            fg='black',
            font=('Courier New', 10),
            wrap=tk.WORD,
            state=tk.DISABLED,
            relief=tk.FLAT,
            bd=0,
            padx=15,
            pady=15
        )
        meal_plan_scroll.pack(fill=tk.BOTH, expand=True)
        self.meal_plan_text = meal_plan_scroll
        
        # Button frame for action buttons
        button_frame = tk.Frame(self.output_frame, bg='white')
        button_frame.pack(pady=20)
        
        # Export Meal Plan button - use helper function
        export_meal_btn = self.create_colored_button(
            button_frame,
            "Export Meal Plan (.txt)",
            '#667eea',
            'white',
            self.export_meal_plan,
            font=('Arial', 12),
            padx=20,
            pady=10
        )
        export_meal_btn.pack(side=tk.LEFT, padx=10)
        
        # Export Grocery List button - use helper function
        export_grocery_btn = self.create_colored_button(
            button_frame,
            "Export Grocery List (.txt)",
            '#28a745',
            'white',
            self.export_grocery_list,
            font=('Arial', 12),
            padx=20,
            pady=10
        )
        export_grocery_btn.pack(side=tk.LEFT, padx=10)
        
        # Back button - use helper function
        back_btn = self.create_colored_button(
            button_frame,
            "Start Over",
            '#6c757d',
            'white',
            self.show_input_form,
            font=('Arial', 12),
            padx=20,
            pady=10
        )
        back_btn.pack(side=tk.LEFT, padx=10)
    
    def check_username_and_generate(self):
        """Check if username exists, then generate meal plan or show full form"""
        # Get username and clear placeholder
        username = self.username_var.get().strip()
        placeholders = ["Enter your username", "Enter username (e.g., john)"]
        if username in placeholders:
            username = ""
        
        # Validate username
        if not username:
            messagebox.showerror("Error", "Please enter a username")
            return
        
        # Check if user exists
        user_exists = check_user_exists(username)
        
        if user_exists:
            # Existing user - generate meal plan directly
            self.username_frame.pack_forget()
            self.input_frame.pack_forget()
            self.output_frame.pack(fill=tk.BOTH, expand=True)
            self.terminal_text.delete(1.0, tk.END)
            self.generate_button.config(state=tk.DISABLED, text="Generating...")
            threading.Thread(target=self.generate_meal_plan_for_existing_user, args=(username,), daemon=True).start()
        else:
            # User doesn't exist - show full form
            self.show_full_form(username)
    
    def show_username_screen(self):
        """Show username-only screen"""
        if self.full_form_frame:
            self.full_form_frame.pack_forget()
        if self.username_frame:
            self.username_frame.pack(fill=tk.BOTH, expand=True)
    
    def show_full_form(self, username):
        """Show full form with username pre-filled"""
        if self.username_frame:
            self.username_frame.pack_forget()
        if self.full_form_frame:
            self.full_form_frame.pack(fill=tk.BOTH, expand=True)
        # Username is already set in username_var, so it will show in the readonly field
    
    def start_generation(self):
        # Get username and clear placeholder
        username = self.username_var.get().strip()
        placeholders = ["Enter username (e.g., john)"]
        if username in placeholders:
            username = ""
        
        # Validate username
        if not username:
            messagebox.showerror("Error", "Please enter a username")
            return
        
        # Check if user exists FIRST
        user_exists = check_user_exists(username)
        
        if user_exists:
            # Existing user - just generate meal plan with username
            self.input_frame.pack_forget()
            self.output_frame.pack(fill=tk.BOTH, expand=True)
            self.terminal_text.delete(1.0, tk.END)
            self.generate_button.config(state=tk.DISABLED, text="Generating...")
            threading.Thread(target=self.generate_meal_plan_for_existing_user, args=(username,), daemon=True).start()
        else:
            # New user - need all details
            name = self.name_var.get().strip()
            weight_str = self.weight_var.get().strip()
            height_str = self.height_var.get().strip()
            age_str = self.age_var.get().strip()
            
            # Remove placeholder text
            placeholders = [
                "Enter your full name",
                "Enter weight in kilograms (e.g., 70)",
                "Enter weight in kg (e.g., 70)",
                "Enter height in centimeters (e.g., 175)",
                "Enter height in cm (e.g., 175)",
                "Enter your age (e.g., 30)"
            ]
            
            if name in placeholders:
                name = ""
            if weight_str in placeholders:
                weight_str = ""
            if height_str in placeholders:
                height_str = ""
            if age_str in placeholders:
                age_str = ""
            
            # Validate inputs
            if not name:
                messagebox.showerror("Error", "Please enter your name")
                return
            
            try:
                weight = float(weight_str) if weight_str else 0
                height = float(height_str) if height_str else 0
                age = int(age_str) if age_str else 0
                
                if weight <= 0 or height <= 0 or age <= 0:
                    raise ValueError("Invalid values")
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numbers for weight, height, and age")
                return
            
            gender = self.gender_var.get()
            activity = self.activity_var.get()
            goal = self.goal_var.get()
            
            # Switch to output screen
            self.input_frame.pack_forget()
            self.output_frame.pack(fill=tk.BOTH, expand=True)
            
            # Clear terminal
            self.terminal_text.delete(1.0, tk.END)
            
            # Start generation in thread
            if hasattr(self, 'full_form_generate_btn'):
                self.full_form_generate_btn.config(state=tk.DISABLED, text="Generating...")
            threading.Thread(target=self.generate_meal_plan_thread, daemon=True).start()
    
    def generate_meal_plan_for_existing_user(self, username):
        """Generate meal plan for existing user (just username needed)"""
        try:
            self.log_terminal(f"Checking user: {username}...", '#569cd6')
            profile = get_user_profile(username)
            
            if not profile:
                self.log_terminal(f"✗ User '{username}' not found", '#f48771')
                messagebox.showerror("Error", f"User '{username}' not found")
                return
            
            self.current_profile = profile
            self.current_username = username
            
            # Run meal planner
            self.run_meal_planner_for_existing_user(profile, username)
        except Exception as e:
            self.log_terminal(f"✗ Error: {str(e)}", '#f48771')
            import traceback
            self.log_terminal(traceback.format_exc(), '#f48771')
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
        finally:
            self.root.after(0, lambda: self.generate_button.config(state=tk.NORMAL, text="Generate Meal Plan"))
            if hasattr(self, 'full_form_generate_btn'):
                self.root.after(0, lambda: self.full_form_generate_btn.config(state=tk.NORMAL, text="Generate Meal Plan"))
    
    def log_terminal(self, message, color='#d4d4d4'):
        self.terminal_text.insert(tk.END, message + '\n')
        self.terminal_text.tag_add(color, f"end-{len(message)+1}c", tk.END)
        self.terminal_text.tag_config(color, foreground=color)
        self.terminal_text.see(tk.END)
        self.root.update()
    
    def generate_meal_plan_thread(self):
        try:
            username = self.username_var.get().strip()
            name = self.name_var.get().strip()
            weight = float(self.weight_var.get())
            height = float(self.height_var.get())
            age = int(self.age_var.get())
            gender = self.gender_var.get()
            activity = self.activity_var.get()
            goal = self.goal_var.get()
            
            self.log_terminal("Starting meal plan generation...", '#569cd6')
            
            # Check if user exists
            self.log_terminal("Checking if user exists...")
            user_exists = check_user_exists(username)
            
            if user_exists:
                self.log_terminal("✓ Existing user found", '#4ec9b0')
                profile = get_user_profile(username)
                self.current_profile = profile
                self.current_username = username
                
                # Run meal planner
                self.run_meal_planner_for_existing_user(profile, username)
            else:
                self.log_terminal("⚠ New user - creating profile...", '#569cd6')
                self.create_profile_and_generate(username, name, weight, height, age, gender, activity, goal)
                
        except Exception as e:
            self.log_terminal(f"✗ Error: {str(e)}", '#f48771')
            import traceback
            self.log_terminal(traceback.format_exc(), '#f48771')
    
    def calculate_bmr(self, weight_kg, height_cm, age, gender):
        if gender == 'M':
            return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
        else:
            return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161
    
    def get_activity_multiplier(self, activity_name):
        multipliers = {
            'Sedentary': 1.2,
            'Lightly Active': 1.375,
            'Moderately Active': 1.55,
            'Very Active': 1.725,
            'Super Active': 1.9
        }
        return multipliers.get(activity_name, 1.55)
    
    def get_fitness_goal_settings(self, goal_name):
        goals = {
            'Muscle Gain (Bulk)': {'adjustment': 400, 'split': {'Protein': 30, 'Carbs': 50, 'Fat': 20}},
            'Fat Loss (Cut)': {'adjustment': -500, 'split': {'Protein': 40, 'Carbs': 35, 'Fat': 25}},
            'Maintenance': {'adjustment': 0, 'split': {'Protein': 30, 'Carbs': 40, 'Fat': 30}}
        }
        return goals.get(goal_name, goals['Muscle Gain (Bulk)'])
    
    def calculate_daily_macros(self, daily_calorie_goal, macro_split):
        protein_cal = daily_calorie_goal * (macro_split['Protein'] / 100)
        carb_cal = daily_calorie_goal * (macro_split['Carbs'] / 100)
        fat_cal = daily_calorie_goal * (macro_split['Fat'] / 100)
        return {
            'protein': round(protein_cal / 4, 2),
            'carbs': round(carb_cal / 4, 2),
            'fat': round(fat_cal / 9, 2)
        }
    
    def create_profile_and_generate(self, username, name, weight, height, age, gender, activity, goal):
        
        # Calculate macros
        self.log_terminal("Creating profile and calculating macros...")
        bmr = self.calculate_bmr(weight, height, age, gender)
        activity_multiplier = self.get_activity_multiplier(activity)
        tdee = bmr * activity_multiplier
        goal_settings = self.get_fitness_goal_settings(goal)
        daily_calorie_goal = tdee + goal_settings['adjustment']
        daily_macros = self.calculate_daily_macros(daily_calorie_goal, goal_settings['split'])
        
        weekly_macros = {
            'protein': round(daily_macros['protein'] * 7, 2),
            'carbs': round(daily_macros['carbs'] * 7, 2),
            'fat': round(daily_macros['fat'] * 7, 2)
        }
        
        # Create profile
        profiles = load_profiles()
        profile = {
            'name': name,
            'username': username,
            'personal_info': {
                'weight_kg': weight,
                'height_cm': height,
                'age': age,
                'gender': gender
            },
            'activity_level': {
                'name': activity,
                'multiplier': activity_multiplier
            },
            'fitness_goal': {
                'name': goal,
                'calorie_adjustment': goal_settings['adjustment'],
                'macro_split': goal_settings['split']
            },
            'calculations': {
                'bmr_kcal_per_day': round(bmr, 2),
                'tdee_kcal_per_day': round(tdee, 2),
                'daily_calorie_goal': round(daily_calorie_goal, 2),
                'daily_macros_grams': daily_macros,
                'weekly_macros_grams': weekly_macros
            }
        }
        profiles[username] = profile
        save_profiles(profiles)
        
        self.log_terminal("✓ Profile created successfully", '#4ec9b0')
        
        # Show macros
        self.display_macros(profile)
        
        # Generate grocery list
        if check_ollama_connection():
            self.log_terminal("Generating grocery list (this may take 2-5 minutes)...", '#569cd6')
            try:
                weekly_protein = weekly_macros['protein']
                weekly_carbs = weekly_macros['carbs']
                weekly_fat = weekly_macros['fat']
                weekly_energy = daily_calorie_goal * 7
                
                grocery_template = load_grocery_prompt()
                if grocery_template:
                    full_prompt = create_grocery_prompt(
                        grocery_template, name, username,
                        weekly_protein, weekly_carbs, weekly_fat,
                        weekly_energy, goal
                    )
                    
                    llm_response = generate_grocery_list_with_llm(full_prompt)
                    if llm_response:
                        grocery_data = extract_json_from_response(llm_response)
                        if grocery_data:
                            grocery_items = grocery_data.get('grocery_list') or grocery_data.get('items') or []
                            if grocery_items:
                                normalized_list = []
                                total_protein = total_carbs = total_fat = total_energy = 0
                                
                                for item in grocery_items:
                                    normalized_item = {
                                        'food_name': item.get('food_name') or item.get('item_name') or item.get('name', 'Unknown'),
                                        'food_code': item.get('food_code', ''),
                                        'quantity_grams': item.get('quantity_grams') or item.get('quantity', 0)
                                    }
                                    macros_item = recalculate_macros_from_csv(normalized_item)
                                    normalized_item['macros_per_item'] = macros_item
                                    total_protein += macros_item.get('protein_grams', 0) or 0
                                    total_carbs += macros_item.get('carbs_grams', 0) or 0
                                    total_fat += macros_item.get('fat_grams', 0) or 0
                                    total_energy += macros_item.get('energy_kcal', 0) or 0
                                    normalized_list.append(normalized_item)
                                
                                profile['weekly_grocery_list'] = {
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
                                save_profiles(profiles)
                                self.log_terminal("✓ Grocery list generated", '#4ec9b0')
            except Exception as e:
                self.log_terminal(f"⚠ Grocery generation error: {str(e)}", '#569cd6')
        else:
            self.log_terminal("⚠ Ollama not available - skipping grocery list generation", '#569cd6')
        
        # Generate meal plan
        self.current_profile = profile
        self.current_username = username
        self.run_meal_planner_for_existing_user(profile, username)
    
    def run_meal_planner_for_existing_user(self, profile, username):
        self.log_terminal("")
        self.log_terminal("=" * 60)
        self.log_terminal("Finding Matching Recipes (FAISS)...")
        self.log_terminal("=" * 60)
        self.log_terminal("  Matching available groceries to recipes...")
        
        grocery_list = profile.get('weekly_grocery_list', {}).get('grocery_list', [])
        if not grocery_list:
            self.log_terminal("✗ No grocery list found. Cannot generate meal plan.", '#f48771')
            return
        
        matching_recipes = find_matching_recipes_with_faiss(
            profile, top_k=150, min_similarity=0.2, verbose=False
        )
        
        if not matching_recipes:
            self.log_terminal("✗ No matching recipes found.", '#f48771')
            return
        
        self.log_terminal(f"  Found {len(matching_recipes)} candidate recipes from FAISS")
        
        if len(matching_recipes) < 14:
            matching_recipes_extended = find_matching_recipes_with_faiss(
                profile, top_k=200, min_similarity=0.15, verbose=False
            )
            if len(matching_recipes_extended) >= 14:
                matching_recipes = matching_recipes_extended[:14]
                self.log_terminal(f"  ✓ Found {len(matching_recipes)} recipes with relaxed criteria", '#4ec9b0')
            else:
                matching_recipes = matching_recipes_extended
        
        matching_recipes = matching_recipes[:14]
        self.log_terminal(f"✓ Using top {len(matching_recipes)} matching recipes for meal plan", '#4ec9b0')
        
        self.log_terminal("")
        self.log_terminal("=" * 60)
        self.log_terminal("Generating Weekly Meal Plan...")
        self.log_terminal("=" * 60)
        
        meal_plan_data = generate_direct_meal_plan(matching_recipes, profile)
        
        if meal_plan_data:
            save_meal_plan_to_profile(username, meal_plan_data)
            self.log_terminal("✓ Meal plan generated successfully", '#4ec9b0')
            
            # Reload profile
            profile = get_user_profile(username)
            self.current_profile = profile
            
            # Ensure output frame is visible
            self.input_frame.pack_forget()
            self.output_frame.pack(fill=tk.BOTH, expand=True)
            
            # Force update
            self.root.update_idletasks()
            
            # Display macros
            self.display_macros(profile)
            
            # Display meal plan
            self.display_meal_plan(profile)
            
            # Force update again
            self.root.update_idletasks()
            
            self.log_terminal("✓ All results displayed", '#4ec9b0')
        else:
            self.log_terminal("✗ Failed to generate meal plan", '#f48771')
    
    def display_macros(self, profile):
        calculations = profile['calculations']
        weekly_macros = calculations['weekly_macros_grams']
        daily_macros = calculations['daily_macros_grams']
        
        # Clear macros frame
        for widget in self.macros_frame.winfo_children():
            widget.destroy()
        
        title = tk.Label(
            self.macros_frame,
            text="Your Weekly Macro Requirements",
            font=('Arial', 12, 'bold'),
            bg='#f8f9fa',
            fg='#667eea'
        )
        title.pack(pady=5)
        
        macros_grid = tk.Frame(self.macros_frame, bg='#f8f9fa')
        macros_grid.pack(pady=5, padx=15)
        
        macros = [
            ('Protein', weekly_macros['protein'], daily_macros['protein'], 'g'),
            ('Carbs', weekly_macros['carbs'], daily_macros['carbs'], 'g'),
            ('Fat', weekly_macros['fat'], daily_macros['fat'], 'g'),
            ('Energy', calculations['daily_calorie_goal'] * 7, calculations['daily_calorie_goal'], 'kcal')
        ]
        
        for i, (name, weekly, daily, unit) in enumerate(macros):
            macro_frame = tk.Frame(macros_grid, bg='white', relief=tk.RAISED, bd=1)
            macro_frame.grid(row=0, column=i, padx=5, pady=5, sticky='nsew')
            
            tk.Label(macro_frame, text=name, font=('Arial', 9, 'bold'), bg='white').pack(pady=2)
            tk.Label(
                macro_frame,
                text=f"{weekly:.1f}{unit}",
                font=('Arial', 14, 'bold'),
                bg='white',
                fg='#667eea'
            ).pack()
            tk.Label(
                macro_frame,
                text=f"Daily: {daily:.1f}{unit}",
                font=('Arial', 8),
                bg='white',
                fg='#666'
            ).pack(pady=2)
        
        macros_grid.columnconfigure(0, weight=1)
        macros_grid.columnconfigure(1, weight=1)
        macros_grid.columnconfigure(2, weight=1)
        macros_grid.columnconfigure(3, weight=1)
    
    def display_meal_plan(self, profile):
        meal_plan_data = profile.get('weekly_meal_plan', {})
        
        self.log_terminal(f"Debug: meal_plan_data type: {type(meal_plan_data)}", '#569cd6')
        self.log_terminal(f"Debug: meal_plan_data keys: {list(meal_plan_data.keys()) if isinstance(meal_plan_data, dict) else 'N/A'}", '#569cd6')
        
        if not meal_plan_data:
            self.log_terminal("⚠ No meal plan data found in profile", '#f48771')
            # Show error message in meal plan text
            self.meal_plan_text.config(state=tk.NORMAL, fg='red')
            self.meal_plan_text.delete(1.0, tk.END)
            self.meal_plan_text.insert(1.0, "⚠ No meal plan data found. Please generate a meal plan first.")
            self.meal_plan_text.config(state=tk.DISABLED)
            # Make sure frame is visible
            self.meal_plan_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
            self.root.update_idletasks()
            return
        
        # Handle nested structure: meal_plan_data may have 'weekly_meal_plan' key
        if 'weekly_meal_plan' in meal_plan_data:
            weekly_plan = meal_plan_data['weekly_meal_plan']
        else:
            # If it's already the weekly_plan structure
            weekly_plan = meal_plan_data
        
        if not weekly_plan or not isinstance(weekly_plan, dict):
            self.log_terminal(f"⚠ Invalid meal plan structure. Type: {type(weekly_plan)}", '#f48771')
            # Show error message in meal plan text
            self.meal_plan_text.config(state=tk.NORMAL)
            self.meal_plan_text.delete(1.0, tk.END)
            self.meal_plan_text.insert(1.0, f"⚠ Invalid meal plan structure. Expected dict, got {type(weekly_plan)}")
            self.meal_plan_text.config(state=tk.DISABLED)
            return
        
        self.log_terminal(f"Debug: weekly_plan keys: {list(weekly_plan.keys())[:5]}...", '#569cd6')
        
        # Ensure meal plan frame is visible (already packed, just ensure it's shown)
        self.meal_plan_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        self.meal_plan_text.config(state=tk.NORMAL, fg='black', bg='white')
        self.meal_plan_text.delete(1.0, tk.END)
        
        content = "🍽️ YOUR WEEKLY MEAL PLAN\n"
        content += "=" * 60 + "\n\n"
        
        # Sort days (day_1, day_2, etc.)
        days = sorted([k for k in weekly_plan.keys() if k.startswith('day_')], 
                     key=lambda x: int(x.split('_')[1]) if x.split('_')[1].isdigit() else 999)
        
        if not days:
            # Try alternative key format
            days = sorted(weekly_plan.keys())
        
        for day_key in days:
            day_data = weekly_plan[day_key]
            if not isinstance(day_data, dict):
                continue
                
            date_str = day_data.get('date', day_key.replace('_', ' ').title())
            content += f"{date_str.upper()}\n"
            content += "-" * 60 + "\n"
            
            recipes = day_data.get('recipes', [])
            if not recipes:
                content += "  No recipes assigned\n\n"
            else:
                for i, recipe in enumerate(recipes, 1):
                    if not isinstance(recipe, dict):
                        continue
                    recipe_name = recipe.get('recipe_name', 'Unknown Recipe')
                    meal_type = recipe.get('meal_type', 'Unknown')
                    recipe_url = recipe.get('recipe_url', '')
                    
                    content += f"  {i}. {recipe_name} ({meal_type})\n"
                    if recipe_url:
                        content += f"     🔗 {recipe_url}\n"
                    content += "\n"
            
            content += "\n"
        
        # Ingredient usage summary
        if meal_plan_data.get('ingredient_usage_summary'):
            content += "\n" + "=" * 60 + "\n"
            content += "INGREDIENT USAGE SUMMARY\n"
            content += "=" * 60 + "\n\n"
            content += f"{'Ingredient':<30} {'Available':<15} {'Used':<15} {'Remaining':<15}\n"
            content += "-" * 60 + "\n"
            
            usage_summary = meal_plan_data['ingredient_usage_summary']
            for ingredient, usage in usage_summary.items():
                available = usage.get('available_grams', 0)
                used = usage.get('used_grams', 0)
                remaining = usage.get('remaining_grams', 0)
                if used > 0:
                    content += f"{ingredient[:28]:<30} {available:>13.1f}g {used:>13.1f}g {remaining:>13.1f}g\n"
            content += "\n"
        
        # Extra items needed
        if meal_plan_data.get('extra_items_needed'):
            extra_items = meal_plan_data['extra_items_needed']
            if extra_items:
                content += "\n" + "=" * 60 + "\n"
                content += "EXTRA ITEMS NEEDED (Not in Grocery List)\n"
                content += "=" * 60 + "\n\n"
                for item in extra_items:
                    ingredient = item.get('ingredient_name', 'Unknown')
                    quantity = item.get('quantity_needed', 'Unknown')
                    recipe_used = item.get('used_in_recipe', 'Unknown')
                    content += f"  • {ingredient}: {quantity} (used in: {recipe_used})\n"
                content += "\n"
        
        # Macro summary
        if meal_plan_data.get('weekly_macro_summary'):
            summary = meal_plan_data['weekly_macro_summary']
            content += "\n" + "=" * 60 + "\n"
            content += "MEAL PLAN MACRO COVERAGE\n"
            content += "=" * 60 + "\n\n"
            content += f"{'Macro':<15} {'Required':<15} {'Planned':<15} {'Coverage':<15}\n"
            content += "-" * 60 + "\n"
            
            macros = ['protein', 'carbs', 'fat', 'energy']
            labels = ['Protein', 'Carbs', 'Fat', 'Energy']
            units = ['g', 'g', 'g', 'kcal']
            
            for macro, label, unit in zip(macros, labels, units):
                required = summary.get('required', {}).get(f'{macro}_grams', summary.get('required', {}).get(f'{macro}_kcal', 0))
                planned = summary.get('planned', {}).get(f'{macro}_grams', summary.get('planned', {}).get(f'{macro}_kcal', 0))
                coverage = summary.get('coverage', {}).get(f'{macro}_percentage', 0)
                
                content += f"{label:<15} {required:.1f}{unit:<12} {planned:.1f}{unit:<12} {coverage:.1f}%\n"
            
            content += "\n"
        
        self.meal_plan_text.insert(1.0, content)
        self.meal_plan_text.config(state=tk.DISABLED)
        self.meal_plan_text.see(1.0)  # Scroll to top
        
        # Ensure visibility - repack to make sure it's shown
        if hasattr(self, 'meal_plan_label'):
            self.meal_plan_label.pack(fill=tk.X, padx=20, pady=(20, 5))
        self.meal_plan_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Force update to ensure visibility
        self.root.update_idletasks()
        self.root.update()
        
        self.log_terminal(f"✓ Meal plan displayed successfully ({len(content)} chars)", '#4ec9b0')
        self.log_terminal(f"Debug: Content length: {len(content)}, First 100 chars: {content[:100]}", '#569cd6')
        
        # Store content for export
        self.meal_plan_content = content
    
    def export_meal_plan(self):
        """Export the weekly meal plan to a .txt file"""
        if not hasattr(self, 'current_profile') or not self.current_profile:
            messagebox.showwarning("No Meal Plan", "Please generate a meal plan first before exporting.")
            return
        
        # Get meal plan content from widget or rebuild it
        if hasattr(self, 'meal_plan_content') and self.meal_plan_content:
            content = self.meal_plan_content
        else:
            # Rebuild content from profile
            try:
                # Enable text widget to read content
                self.meal_plan_text.config(state=tk.NORMAL)
                content = self.meal_plan_text.get(1.0, tk.END)
                self.meal_plan_text.config(state=tk.DISABLED)
            except:
                messagebox.showerror("Export Error", "Could not retrieve meal plan content. Please try generating the meal plan again.")
                return
        
        if not content or len(content.strip()) < 10:
            messagebox.showwarning("No Meal Plan", "No meal plan content available to export.")
            return
        
        # Generate default filename with username and date
        username = self.current_profile.get('username', 'meal_plan')
        date_str = datetime.now().strftime('%Y%m%d')
        default_filename = f"{username}_weekly_meal_plan_{date_str}.txt"
        
        # Open file save dialog
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=default_filename,
            title="Save Meal Plan As"
        )
        
        if file_path:
            try:
                # Write content to file
                with open(file_path, 'w', encoding='utf-8') as f:
                    # Add header with user info
                    header = f"Weekly Meal Plan\n"
                    header += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    if self.current_profile:
                        header += f"User: {self.current_profile.get('name', 'Unknown')} ({self.current_profile.get('username', 'Unknown')})\n"
                    header += "=" * 60 + "\n\n"
                    f.write(header)
                    f.write(content)
                
                messagebox.showinfo("Export Successful", f"Meal plan exported successfully to:\n{file_path}")
                self.log_terminal(f"✓ Meal plan exported to: {file_path}", '#4ec9b0')
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export meal plan:\n{str(e)}")
                self.log_terminal(f"✗ Export error: {str(e)}", '#f48771')
    
    def export_grocery_list(self):
        """Export the weekly grocery list to a .txt file"""
        if not hasattr(self, 'current_profile') or not self.current_profile:
            messagebox.showwarning("No Grocery List", "Please generate a grocery list first before exporting.")
            return
        
        grocery_data = self.current_profile.get('weekly_grocery_list', {})
        if not grocery_data or not grocery_data.get('grocery_list'):
            messagebox.showwarning("No Grocery List", "No grocery list available to export. Please generate a meal plan first.")
            return
        
        grocery_list = grocery_data.get('grocery_list', [])
        total_macros = grocery_data.get('total_macros_purchased', {})
        macro_coverage = grocery_data.get('macro_coverage', {})
        
        # Build content
        content = "🛒 WEEKLY GROCERY LIST\n"
        content += "=" * 60 + "\n\n"
        
        # Add user info
        content += f"User: {self.current_profile.get('name', 'Unknown')} ({self.current_profile.get('username', 'Unknown')})\n"
        content += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        content += "\n" + "=" * 60 + "\n\n"
        
        # Grocery items
        content += "GROCERY ITEMS\n"
        content += "-" * 60 + "\n\n"
        
        for i, item in enumerate(grocery_list, 1):
            food_name = item.get('food_name', 'Unknown')
            quantity = item.get('quantity_grams', 0)
            macros = item.get('macros_per_item', {})
            
            content += f"{i}. {food_name}\n"
            content += f"   Quantity: {quantity}g\n"
            
            if macros:
                protein = macros.get('protein_grams', 0)
                carbs = macros.get('carbs_grams', 0)
                fat = macros.get('fat_grams', 0)
                energy = macros.get('energy_kcal', 0)
                
                content += f"   Macros: Protein: {protein:.1f}g, Carbs: {carbs:.1f}g, Fat: {fat:.1f}g, Energy: {energy:.0f} kcal\n"
            
            content += "\n"
        
        # Total macros
        if total_macros:
            content += "\n" + "=" * 60 + "\n"
            content += "TOTAL MACROS PURCHASED\n"
            content += "-" * 60 + "\n\n"
            content += f"Protein: {total_macros.get('protein_grams', 0):.1f}g\n"
            content += f"Carbs: {total_macros.get('carbs_grams', 0):.1f}g\n"
            content += f"Fat: {total_macros.get('fat_grams', 0):.1f}g\n"
            content += f"Energy: {total_macros.get('energy_kcal', 0):.0f} kcal\n"
        
        # Macro coverage
        if macro_coverage:
            content += "\n" + "=" * 60 + "\n"
            content += "MACRO COVERAGE\n"
            content += "-" * 60 + "\n\n"
            content += f"Protein: {macro_coverage.get('protein_percentage', 0):.1f}%\n"
            content += f"Carbs: {macro_coverage.get('carbs_percentage', 0):.1f}%\n"
            content += f"Fat: {macro_coverage.get('fat_percentage', 0):.1f}%\n"
            content += f"Energy: {macro_coverage.get('energy_percentage', 0):.1f}%\n"
        
        # Generate default filename
        username = self.current_profile.get('username', 'grocery_list')
        date_str = datetime.now().strftime('%Y%m%d')
        default_filename = f"{username}_weekly_grocery_list_{date_str}.txt"
        
        # Open file save dialog
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=default_filename,
            title="Save Grocery List As"
        )
        
        if file_path:
            try:
                # Write content to file
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                messagebox.showinfo("Export Successful", f"Grocery list exported successfully to:\n{file_path}")
                self.log_terminal(f"✓ Grocery list exported to: {file_path}", '#4ec9b0')
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export grocery list:\n{str(e)}")
                self.log_terminal(f"✗ Export error: {str(e)}", '#f48771')
    
    def clear_placeholder(self, entry, placeholder_text):
        """Clear placeholder text when user clicks"""
        if entry.get() == placeholder_text:
            entry.delete(0, tk.END)
            entry.config(fg='#000')
    
    def restore_placeholder(self, entry, placeholder_text, var):
        """Restore placeholder if field is empty"""
        if not entry.get() or entry.get().strip() == '':
            entry.insert(0, placeholder_text)
            entry.config(fg='#999')
            var.set('')
        else:
            entry.config(fg='#000')
    
    def show_input_form(self):
        """Reset and show username screen"""
        # Hide output frame
        self.output_frame.pack_forget()
        # Show input frame
        self.input_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Reset form variables
        self.username_var.set('')
        if hasattr(self, 'name_var'):
            self.name_var.set('')
        if hasattr(self, 'weight_var'):
            self.weight_var.set('')
        if hasattr(self, 'height_var'):
            self.height_var.set('')
        if hasattr(self, 'age_var'):
            self.age_var.set('')
        if hasattr(self, 'gender_var'):
            self.gender_var.set('M')
        if hasattr(self, 'activity_var'):
            self.activity_var.set('Moderately Active')
        if hasattr(self, 'goal_var'):
            self.goal_var.set('Muscle Gain (Bulk)')
        
        # Show username screen
        self.show_username_screen()


def main():
    root = tk.Tk()
    app = MealPlannerGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()

