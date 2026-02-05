@echo off
echo 🚀 Starting Interview Prep App...

REM Check if we're in the right directory
if not exist "backend" (
    echo ❌ Please run this script from the project root directory!
    pause
    exit /b 1
)

if not exist "frontend" (
    echo ❌ Please run this script from the project root directory!
    pause
    exit /b 1
)

REM Start backend
echo 📡 Starting backend server...
cd backend
if not exist ".env" (
    echo ⚠️  .env file not found! Please run setup.py first.
    pause
    exit /b 1
)

if not exist "venv" (
    echo ⚠️  Virtual environment not found! Please run setup.py first.
    pause
    exit /b 1
)

start "Backend Server" cmd /k "venv\Scripts\activate && python main.py"

cd ..

REM Start frontend
echo 🎨 Starting frontend server...
cd frontend
if not exist "node_modules" (
    echo ⚠️  Node modules not found! Please run setup.py first.
    pause
    exit /b 1
)

start "Frontend Server" cmd /k "npm start"

cd ..

echo ✅ Both servers are starting...
echo 📡 Backend: http://localhost:8000
echo 🎨 Frontend: http://localhost:3000
echo.
echo Press any key to exit...
pause > nul



