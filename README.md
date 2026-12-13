# LinkedIn Post Generator — React + FastAPI + LangGraph

## Project structure

- `backend/graph.py` — Gemini writer, Tavily tool calling, Groq reviewer, iterative LangGraph.
- `backend/main.py` — FastAPI API with an SSE streaming endpoint.
- `frontend/` — React + Vite UI.

## 1. Backend setup (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Add your real Google, Groq, and Tavily keys to `backend/.env`.

Start the API:

```powershell
uvicorn main:app --reload
```

API runs at http://localhost:8000. Swagger docs: http://localhost:8000/docs.

## 2. Frontend setup (new terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Notes

- Never commit `.env`; add it to `.gitignore`.
- The browser talks only to FastAPI. API keys stay on the backend.
- The UI uses `/api/generate/stream` to receive LangGraph state updates.
- The graph increments the attempt count only after a final draft is extracted.
- Tool responses return to the writer before draft extraction.
- Word count and hashtag checks are deterministic reviewer guardrails.
- Change `GEMINI_MODEL` and `GROQ_MODEL` in `.env` if you want to select other provider-supported models.
