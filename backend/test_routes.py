from fastapi import FastAPI, APIRouter
from fastapi.middleware.cors import CORSMiddleware

# Create test app
app = FastAPI(title="Test API")

# Add CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Test router
router = APIRouter(prefix="/api", tags=["test"])

@router.get("/test")
def test_endpoint():
    return {"message": "Backend is working!", "status": "success"}

@router.get("/assistants/")
def test_assistants():
    return {"assistants": [], "message": "Assistants endpoint working"}

@router.post("/assistants/")
def test_create_assistant():
    return {"message": "Create assistant endpoint working", "id": 1}

app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

