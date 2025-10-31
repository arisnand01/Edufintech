
# EduFintech - Minimal Monorepo

This is a minimal, runnable prototype of the **EduFintech** project.  
Contains a simple frontend (static HTML/CSS/JS) and a Flask backend with JWT authentication and basic modules for income/expense records.

**Not production-ready** — intended as a starting point:
- Frontend: `frontend/`
- Backend: `backend/`
- Database: configured for Postgres via `docker-compose.yml` (but defaults to SQLite for local dev)
- Dockerfile + docker-compose included
- GitHub Actions workflow included

## Quick start (local dev)

1. Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=app.py
export FLASK_ENV=development
export SECRET_KEY=replace_this_secret
flask run
```

2. Frontend
Open `frontend/index.html` in your browser. For full features, run backend and adjust `API_BASE` in `frontend/js/app.js` to `http://localhost:5000/api`.

## Included features
- Register / Login (JWT)
- Simple endpoints for income & expense records
- File upload endpoint
- Dashboard summary endpoint
- Dockerfile + docker-compose for Postgres
- GitHub Actions workflow skeleton

