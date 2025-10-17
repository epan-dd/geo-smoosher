#!/bin/bash
# Geo Smoosher - Mac Launcher

# Get the directory where this script is located
cd "$(dirname "$0")"

echo "🗜️  Geo Smoosher - Starting..."
echo ""

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed!"
    echo "Please install Python 3 from https://www.python.org/downloads/"
    echo ""
    read -p "Press Enter to exit..."
    exit 1
fi

# Check if dependencies are installed
if ! python3 -c "import flask" 2>/dev/null; then
    echo "📦 Installing dependencies (one-time setup)..."
    echo "This may take a few minutes..."
    echo ""
    pip3 install -r requirements.txt
    echo ""
fi

# Start the server
echo "🚀 Starting Geo Smoosher..."
echo "🌐 Browser will open automatically"
echo ""
echo "💡 To stop: Close this window or press Ctrl+C"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

python3 app.py
