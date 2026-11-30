# Project Architecture & Coding Standards

## Stack
- Backend: Python FastAPI in `/backend`, served at `http://localhost:8000`.
- Frontend: React + Vite + TypeScript in `/frontend`, served at `http://localhost:5173`.

## Frontend Conventions
- Keep API calls centralized in `frontend/src/api/` and use `import.meta.env.VITE_API_BASE_URL`.
- Match request and response payloads to the Pydantic schemas and API routes in `backend/`.
- Use functional components, React hooks, and explicit loading and error states for API calls.
- Never hardcode the backend URL inside UI components.
- Never commit `.env` files; document environment variables in `.env.example`.
