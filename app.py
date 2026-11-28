"""Vercel's supported Python entrypoint. Streamlit remains available in web/."""
from backend.server import create_app

app = create_app()
