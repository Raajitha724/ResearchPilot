# ResearchPilot — Intelligent Academic Research Assistant with Supervisor Agent Architecture

ResearchPilot is a full-stack, agentic AI academic research workspace built with **React + Vite**, **FastAPI + SQLAlchemy + SQLite3**, **Groq LLM API**, **arXiv & Semantic Scholar APIs**, and **PyMuPDF / python-docx / ReportLab**.

At the heart of the system is a **Supervisor Agent** that decomposes research queries into an execution plan, delegates work across six specialized AI agents (running independent stages in parallel), maintains shared research state, logs execution progress & retries, and validates completeness.

---

## Key Features

- **Supervisor Agent Orchestrator**: 8-step planned execution with parallelized summarization, gap identification, and citation formatting; live status polling (`pending`, `running`, `completed`, `failed`) and retry support.
- **Literature Discovery Agent**: Real-time searches against **arXiv** and **Semantic Scholar**, query expansion, deduplication, relevance scoring, and paper saving.
- **Paper Summarization Agent**: Structured 8-section summaries (`Research Objective`, `Problem Statement`, `Methodology`, `Dataset`, `Algorithms`, `Key Findings`, `Results`, `Limitations`, `Conclusion`) with hierarchical chunking for long PDFs.
- **Research Gap Identification Agent**: Cross-paper comparison of methodologies and limitations to surface *potential* research gaps, supporting papers, future directions, and research questions.
- **Methodology Recommendation Agent**: Recommends qualitative/quantitative/mixed-method designs, datasets, models, tools, evaluation metrics, expected challenges, and research topic ideas.
- **Citation Management Agent**: Deterministic + audited formatting for **IEEE**, **APA**, **MLA**, and **BibTeX**, missing field detection, and consistency verification against generated reports.
- **Report Generation Agent**: Synthesizes a 13-section academic report with inline editing, single-section AI regeneration, and **PDF (ReportLab)** / **DOCX (python-docx)** export.
- **PDF Upload & Grounded Chatbot**: PyMuPDF extraction + BM25/TF-IDF chunk retrieval for page-cited document Q&A.
- **Research Paper Comparison**: Side-by-side 8-parameter comparison table across selected papers.
- **Authentication & Data Isolation**: JWT authentication, `bcrypt` password hashing, and strict user ownership checks across all projects, documents, and reports.

---

## Project Folder Structure

```text
ResearchPilot/
├── backend/
│   ├── api/
│   │   └── index.py                  # Vercel Python serverless entrypoint
│   ├── app/
│   │   ├── agents/
│   │   │   ├── supervisor_agent.py   # Central orchestrator
│   │   │   ├── literature_agent.py   # arXiv + Semantic Scholar discovery
│   │   │   ├── summarization_agent.py# Hierarchical PDF & paper summarization
│   │   │   ├── research_gap_agent.py # Cross-paper gap analysis
│   │   │   ├── methodology_agent.py  # Methodology & topic recommendations
│   │   │   ├── citation_agent.py     # IEEE, APA, MLA, BibTeX & audit
│   │   │   └── report_agent.py       # 13-section report & section regen
│   │   ├── api/routes/               # FastAPI routers (auth, projects, research, etc.)
│   │   ├── core/                     # Config & JWT/bcrypt security
│   │   ├── database/                 # SQLAlchemy engine & init_db()
│   │   ├── models/                   # SQLite/SQLAlchemy ORM models
│   │   ├── schemas/                  # Pydantic v2 request/response schemas
│   │   ├── services/                 # Groq client, Research APIs, PyMuPDF, Export
│   │   └── main.py                   # FastAPI app setup & CORS
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/               # Logo, StatusBadge, ErrorBanner, ProjectSelector
│   │   ├── hooks/                    # useAuth, useActiveProject
│   │   ├── layouts/                  # Responsive SidebarLayout
│   │   ├── pages/                    # All 16+ application pages
│   │   ├── services/                 # Axios API client
│   │   ├── styles/                   # CSS3 design system (light & dark mode)
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
├── README.md
└── vercel.json
```

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and configure:

| Variable | Description | Default / Example |
|---|---|---|
| `GROQ_API_KEY` | **Required** for AI agents & chat | `gsk_...` |
| `GROQ_MODEL` | Primary Groq LLM model | `llama-3.3-70b-versatile` |
| `GROQ_FAST_MODEL` | Fast Groq model for JSON repair | `llama-3.1-8b-instant` |
| `SECRET_KEY` | Secret key for JWT signing | Strong 64-char random hex string |
| `DATABASE_URL` | SQLAlchemy DB URI | `sqlite:///./researchpilot.db` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `SEMANTIC_SCHOLAR_API_KEY` | Optional higher rate limits | *(optional)* |

---

## Local Setup & Run Instructions

### 1. Backend Setup (FastAPI + SQLite3)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit backend\.env and set GROQ_API_KEY and SECRET_KEY
```

**Initialize the SQLite database** (also runs automatically on FastAPI startup):
```powershell
python -c "from app.database.session import init_db; init_db()"
```

**Start the backend server:**
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## API Endpoints Overview

- **Auth**: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `PUT /api/auth/me`
- **Projects**: `POST /api/projects`, `GET /api/projects`, `GET /api/projects/{id}`, `PUT /api/projects/{id}`, `DELETE /api/projects/{id}`, `GET /api/projects/dashboard/stats`
- **Supervisor Research**: `POST /api/research/start`, `GET /api/research/{session_id}`, `GET /api/research/{session_id}/status`, `POST /api/research/{session_id}/retry`, `GET /api/research/project/{project_id}`
- **Literature**: `POST /api/literature/search`, `GET /api/literature/{project_id}`, `PATCH /api/literature/{paper_id}/save`
- **Summarization & PDFs**: `POST /api/summarization/upload`, `GET /api/summarization/documents/{project_id}`, `POST /api/summarization/summarize`, `GET /api/summarization/project/{project_id}`
- **Gaps**: `POST /api/gaps/analyze`, `GET /api/gaps/{project_id}`
- **Methodology & Topics**: `POST /api/methodology/recommend`, `GET /api/methodology/{project_id}`, `POST /api/methodology/topics/recommend`, `GET /api/methodology/topics/{project_id}`
- **Chat**: `POST /api/chat/ask`, `GET /api/chat/{project_id}`, `DELETE /api/chat/{project_id}`
- **Comparison**: `POST /api/papers/compare`
- **Citations**: `POST /api/citations/generate`, `GET /api/citations/{project_id}`
- **Reports**: `POST /api/reports/generate`, `GET /api/reports/{project_id}`, `PUT /api/reports/{report_id}`, `POST /api/reports/{report_id}/regenerate-section`, `GET /api/reports/download/{report_id}?format=pdf|docx`

---

## GitHub Upload Instructions

```bash
git init
git add .
git commit -m "Initial commit: ResearchPilot full-stack multi-agent academic assistant"
git branch -M main
git remote add origin https://github.com/<your-username>/ResearchPilot.git
git push -u origin main
```
Ensure `.env` is never committed (`.gitignore` already excludes `.env`, `*.db`, `.venv/`, `node_modules/`, and `uploads/`).

---

## Production Deployment (Backend: Render + Frontend: Vercel)

### 1. Backend on Render (FastAPI + Managed PostgreSQL + Persistent Storage)

A [`render.yaml`](./render.yaml) blueprint is included at the repository root.

1. Push the repository to GitHub (never commit `backend/.env` or `*.db`).
2. In the **Render Dashboard**, choose **New + -> Blueprint** (or **New + -> Web Service**):
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
   - **Health Check Path:** `/api/health`
3. Provision a **PostgreSQL** database (Render Managed PostgreSQL, Neon, or Supabase) and set `DATABASE_URL` (`postgres://` URLs are automatically normalized to `postgresql://` for SQLAlchemy).
4. Configure **Persistent PDF Storage** (choose one):
   - **Option A (Render Persistent Disk):** Attach a Render Disk mounted at `/var/data/uploads`, set `STORAGE_BACKEND=local` and `UPLOAD_DIR=/var/data/uploads`.
   - **Option B (Cloudflare R2 / AWS S3 - works on Render Free Tier):** Set `STORAGE_BACKEND=s3`, `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_REGION`.
5. Set Environment Variables in Render:
   - `APP_ENV=production`
   - `DEBUG=false`
   - `SECRET_KEY` *(strong random secret)*
   - `GROQ_API_KEY` *(your private Groq API key)*
   - `GROQ_MODEL=openai/gpt-oss-120b`
   - `GROQ_FAST_MODEL=openai/gpt-oss-20b`
   - `GROQ_TPM_LIMIT=8000`
   - `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`

### 2. Frontend on Vercel (React + Vite)

1. In the **Vercel Dashboard**, import the same GitHub repository:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
2. Set the Environment Variable in Vercel:
   - `VITE_API_URL=https://<your-render-backend>.onrender.com`
3. Deploy, then copy your live Vercel URL (`https://...vercel.app`) into `CORS_ORIGINS` on Render.
