#!/bin/bash
# Research Plus setup script for Linux/macOS
set -e

echo "========================================================="
echo "   Research Plus - Environment Setup Script"
echo "========================================================="

# Check if python3 is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 command could not be found. Please install Python 3.10+."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment in .venv..."
    python3 -m venv .venv
else
    echo "Virtual environment (.venv) already exists."
fi

# Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip and install requirements
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create local settings file if not exists
if [ ! -f "config/settings.yaml" ]; then
    echo "Creating local configuration file: config/settings.yaml"
    cp config/settings.yaml.example config/settings.yaml
    echo "-> Remember to customize config/settings.yaml with your own keys/folders!"
else
    echo "config/settings.yaml already exists. Keeping your existing configuration."
fi

# Create output and cache directories if not exist
mkdir -p output cache

echo "========================================================="
echo "Setup complete! To run the application:"
echo "  1. Activate virtual environment: source .venv/bin/activate"
echo "  2. Run the research agent:      python -m src.main --topic 'Your Query'"
echo "  3. Run the tests:               python -m pytest"
echo "========================================================="
