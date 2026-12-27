
from fastapi import FastAPI

from app.api.routes.auth_routes import router as auth_router
from app.api.routes.student_routes import router as student_router
from app.api.routes.admin_routes import router as admin_router
from app.api.routes.receptionist_routes import router as receptionist_router

app = FastAPI(
    title="AI Voice Receptionist API",
    description="Backend API for the AI-powered Voice Receptionist system.",
    version="2.0.0",
)


app.include_router(auth_router)
app.include_router(student_router)
app.include_router(admin_router)
app.include_router(receptionist_router)

@app.get("/")
def root():
    return {
        "message": "AI Voice Receptionist API is running",
        "version": "2.0.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "AI Voice Receptionist API",
    }
