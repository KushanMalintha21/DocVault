import os

# Must be set before the app is imported. Tests never need a real database for these checks.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
os.environ.setdefault("ENVIRONMENT", "test")
