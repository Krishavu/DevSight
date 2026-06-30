#!/bin/bash

# DevSight Setup Script

echo "=== DevSight AI Code Review System Setup ==="
echo ""

# Check if Python 3.11+ is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "Found Python version: $PYTHON_VERSION"

# Create virtual environment for AI Engine
echo ""
echo "Creating Python virtual environment..."
cd ai_engine
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "✅ Python environment setup complete!"
echo ""

# Deactivate virtual environment
deactivate
cd ..

# Check if Docker is installed
echo "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo "⚠️  Warning: Docker is not installed"
    echo "   Please install Docker to run the full system"
else
    echo "✅ Docker is installed"
fi

# Check if .env file exists
echo ""
if [ ! -f .env ]; then
    echo "⚠️  .env file not found"
    echo "   Copying .env.example to .env..."
    cp .env.example .env
    echo "   ⚠️  Please edit .env and add your API keys before running!"
else
    echo "✅ .env file exists"
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Edit .env and add your API keys (GITHUB_TOKEN, GROQ_API_KEY, TAVILY_API_KEY)"
echo "2. Start services: docker-compose up -d"
echo "3. Check status: docker-compose ps"
echo "4. View logs: docker-compose logs -f"
echo ""
echo "Access points:"
echo "- AI Engine API: http://localhost:8000"
echo "- API Docs: http://localhost:8000/docs"
echo "- Dashboard: http://localhost:3000"
echo "- N8N: http://localhost:5678 (admin/admin)"
echo ""
