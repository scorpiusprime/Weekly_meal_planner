#!/bin/bash
# Script to create a macOS .app bundle for Meal Planner (Fixed Version)

APP_NAME="Meal Planner"
APP_DIR="${APP_NAME}.app"
CONTENTS_DIR="${APP_DIR}/Contents"
MACOS_DIR="${CONTENTS_DIR}/MacOS"
RESOURCES_DIR="${CONTENTS_DIR}/Resources"

# Remove old app if exists
if [ -d "${APP_DIR}" ]; then
    echo "Removing old ${APP_DIR}..."
    rm -rf "${APP_DIR}"
fi

# Create app bundle structure
mkdir -p "${MACOS_DIR}"
mkdir -p "${RESOURCES_DIR}"

# Create Info.plist
cat > "${CONTENTS_DIR}/Info.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>meal_planner</string>
    <key>CFBundleIdentifier</key>
    <string>com.mealplanner.app</string>
    <key>CFBundleName</key>
    <string>${APP_NAME}</string>
    <key>CFBundleVersion</key>
    <string>1.0</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>LSUIElement</key>
    <false/>
</dict>
</plist>
EOF

# Create launcher script (uses uv)
cat > "${MACOS_DIR}/meal_planner" << 'LAUNCHER_EOF'
#!/bin/bash
# Get the directory where the project files are located (project root)
# Script is at: frontend/Meal Planner.app/Contents/MacOS/meal_planner
# Need to go up 4 levels to reach project root
APP_DIR="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$APP_DIR"

# Add common uv installation paths to PATH
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/usr/local/bin:$PATH"

# Check if uv is available
if ! command -v uv &> /dev/null; then
    # Try to install uv automatically
    if [ -f "$HOME/.local/bin/uv" ]; then
        export PATH="$HOME/.local/bin:$PATH"
    else
        osascript << 'UV_ERROR'
        display dialog "uv not found! Installing uv now..." buttons {"OK"} default button "OK"
UV_ERROR
        curl -LsSf https://astral.sh/uv/install.sh | sh
        export PATH="$HOME/.local/bin:$PATH"
    fi
fi

# Check if meal_planner_gui.py exists
if [ ! -f "$APP_DIR/frontend/meal_planner_gui.py" ]; then
    osascript -e "display dialog \"Meal Planner files not found in:\\n$APP_DIR\\n\\nPlease make sure the app is in the correct location.\" buttons {\"OK\"} default button \"OK\" with icon stop"
    exit 1
fi

# Check if dependencies are installed
if ! uv pip list 2>/dev/null | grep -q requests; then
    # Try to install dependencies
    uv pip install requests numpy faiss-cpu sentence-transformers flask flask-cors pandas openpyxl tqdm 2>&1 || {
        osascript -e 'display dialog "Failed to install dependencies. Please run: ./install_dependencies.sh" buttons {"OK"} default button "OK" with icon stop'
        exit 1
    }
fi

# Run using uv
exec uv run "$APP_DIR/frontend/meal_planner_gui.py" 2>&1
LAUNCHER_EOF

chmod +x "${MACOS_DIR}/meal_planner"

echo "✅ Created ${APP_DIR}"
echo ""
echo "To use:"
echo "1. Double-click '${APP_DIR}' to launch"
echo "2. Or drag it to Applications folder"
echo ""
echo "To test if it works, run:"
echo "  open '${APP_DIR}'"
echo ""
echo "Or double-click it in Finder!"

