# backend/api/main.py
import os, sys
from fastapi import FastAPI
from typing import Dict, Any
from fastapi.middleware.cors import CORSMiddleware

# Ensure we can import from backend/services
API_DIR = os.path.dirname(os.path.abspath(__file__))          # .../backend/api
BACKEND_DIR = os.path.dirname(API_DIR)                        # .../backend
if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from api.routers.chat import router as chat_router
from api.routers.employees import router as employees_router

app = FastAPI(title="HR Resource Query API", version="1.0.0")

# CORS (relax for dev; tighten in prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],            # change to your frontend URL in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "message": "HR Bot API is running",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "chat": {
                "POST": "/chat"
            },
            "employees": {
                "GET": [
                    "/employees",
                    "/employees/{employee_id}"
                ]
            }
        }
    }

@app.get("/health")
def health():
    return {"status": "ok"}

# Routers
app.include_router(chat_router, prefix="/chat", tags=["chat"])
app.include_router(employees_router, prefix="/employees", tags=["employees"])
