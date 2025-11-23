#!/bin/bash
set -e # Exit immediately if a command exits with a non-zero status

echo "----------------------------------------------------------------"
echo "   LATERAL NATIVE - macOS BUILDER"
echo "----------------------------------------------------------------"

# Determine Python command
if command -v python3 &> /dev/null; then
    PYTHON_CMD=python3
elif command -v python &> /dev/null; then
    PYTHON_CMD=python
else
    echo "Error: Python 3 is not installed or not found in PATH."
    exit 1
fi

echo "Using Python: $($PYTHON_CMD --version)"

# Create Virtual Environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment (.venv)..."
    $PYTHON_CMD -m venv .venv
fi

# Activate Virtual Environment
source .venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install Dependencies
echo "Installing dependencies from requirements.txt..."
pip install -r requirements.txt

# Ensure PyInstaller is installed
echo "Ensuring PyInstaller is installed..."
pip install pyinstaller

# Clean previous builds
echo "Cleaning previous builds..."
rm -rf build dist

# Run PyInstaller
echo "Running PyInstaller..."
pyinstaller Lateral.spec --clean --noconfirm

echo "----------------------------------------------------------------"
echo "✅ Build complete!"
echo "   Application location: dist/Lateral.app"
echo "   To run: open dist/Lateral.app"
echo "----------------------------------------------------------------"
