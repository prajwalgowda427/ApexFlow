from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routes import auth, projects, tickets, users, comments, sprints

# Create all database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="ApexFlow API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/auth")
app.include_router(projects.router, prefix="/projects")
app.include_router(tickets.router, prefix="/tickets")
app.include_router(users.router, prefix="/users")
app.include_router(comments.router, prefix="/comments")
app.include_router(sprints.router, prefix="/sprints")


@app.get("/")
def root():
    return {"message": "ApexFlow API is running", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "healthy"}