import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("MONGODB_DATABASE", "expense_manager_test")
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "test-only-jwt-secret-key-with-at-least-32-characters-1234",
)
os.environ.setdefault("INITIAL_ADMIN_EMAIL", "ritesh.work.1510@gmail.com")
os.environ.setdefault("INITIAL_ADMIN_ENABLED", "true")
