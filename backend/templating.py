from pathlib import Path

from fastapi.templating import Jinja2Templates


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
TEMPLATES = Jinja2Templates(directory=str(FRONTEND_ROOT / "templates"))
