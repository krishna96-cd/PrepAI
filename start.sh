#!/bin/bash

# Start script for Interview Prep App
# This script starts both backend and frontend servers

echo "🚀 Starting Interview Prep App..."

# Check if we're in the right directory
if [ ! -d "backend" ] || [ ! -d "frontend" ]; then
    echo "❌ Please run this script from the project root directory!"
    exit 1
fi

# Function to cleanup background processes
cleanup() {
    echo "🛑 Stopping servers..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Start backend
echo "📡 Starting backend server..."
cd backend
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found! Please run setup.py first."
    exit 1
fi

# Activate virtual environment and start backend
if [ -d "venv" ]; then
    source venv/bin/activate
    python main.py &
    BACKEND_PID=$!
else
    echo "⚠️  Virtual environment not found! Please run setup.py first."
    exit 1
fi

cd ..

# Start frontend
echo "🎨 Starting frontend server..."
cd frontend
if [ ! -d "node_modules" ]; then
    echo "⚠️  Node modules not found! Please run setup.py first."
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

npm start &
FRONTEND_PID=$!

cd ..

echo "✅ Both servers are starting..."
echo "📡 Backend: http://localhost:8000"
echo "🎨 Frontend: http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for processes
wait



