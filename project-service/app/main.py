from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
from app.database import engine, Base
from app.routes import projects, sprints

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Project Service", version="1.0.0")

# CORS is only needed when the service is called directly (browser traffic goes
# through the gateway). A wildcard origin cannot be combined with credentials.
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials="*" not in _origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router, prefix="/projects")
app.include_router(sprints.router, prefix="/sprints")

@app.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "project", "status": "ok"}