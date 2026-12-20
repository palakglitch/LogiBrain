import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# In real deployment set LOGIBRAIN_SECRET as an environment variable.
SECRET_KEY = os.environ.get("LOGIBRAIN_SECRET", "dev-only-change-me")
DATABASE = os.path.join(BASE_DIR, "logibrain.db")

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
