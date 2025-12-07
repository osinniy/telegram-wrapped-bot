#!/bin/bash
# Quick setup script for Telegram Wrapped Bot

echo "🎉 Telegram Wrapped Bot Setup"
echo "=============================="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version
echo "✓ Python version checked (ensure it is 3.10+)"

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt
if [ $? -eq 0 ]; then
    echo "✓ Dependencies installed"
else
    echo "❌ Failed to install dependencies"
    exit 1
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo "Creating .env file..."
    cp .env.example .env
    echo "✓ Created .env file"
    echo ""
    echo "⚠️  Please edit .env and add your TELEGRAM_BOT_TOKEN"
else
    echo ""
    echo "✓ .env file already exists"
fi

# Create data directory
mkdir -p data
echo "✓ Created data directory"

echo ""
echo "=============================="
echo "Setup complete! Next steps:"
echo ""
echo "1. Edit .env and add your bot token from @BotFather"
echo "2. Export your Telegram chat as JSON and place it in the data/ directory"
echo "3. Run: python process_data.py data/your_export.json"
echo "4. Run: python -m src.bot"
echo ""
echo "See README.md for detailed instructions!"
