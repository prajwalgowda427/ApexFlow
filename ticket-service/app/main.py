from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
from app.database import engine, Base
from app.routes import tickets, comments

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Ticket Service", version="1.0.0")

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

app.include_router(tickets.router, prefix="/tickets")
app.include_router(comments.router, prefix="/comments")

@app.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "ticket", "status": "ok"}