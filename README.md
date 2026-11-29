# Autonomous SWE Agent

Autonomous SWE Agent turns a natural-language software brief into a packaged project. A React dashboard streams progress from a FastAPI service. LangGraph coordinates five Groq-powered roles, runs the generated verification command, and gives a bounded opportunity to repair failures before making a ZIP archive available.

## Multi-agent architecture

```text
Prompt → Architect → Coder (one planned file per pass) → Verifier
                                                        │       │
                                       failed & retries left  passed / limit reached
                                                        ↓       ↓
                                                      Fixer → Verifier → Packager → ZIP
```

- **Architect** turns the brief into a dependency-ordered file blueprint, stack, API contracts, and verification command.
- **Coder** generates each file using the blueprint, API contracts, and summaries of files already written.
- **Verifier** runs the selected allowlisted build or test command and records its output.
- **Fixer** inspects the failure and project context, then replaces one file. The retry counter bounds this loop.
- **Packager** produces a deterministic ZIP and removes the temporary job workspace.

The graph is `Architect → Coder* → Verifier`. A failed verification routes through `Fixer → Verifier` while retries remain. Passing verification or reaching the configured retry limit routes to Packager.

## Repository tree

```text
autonomous-swe-agent/
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── state.py
│   │   ├── tools.py
│   │   ├── agents.py
│   │   └── graph.py
│   ├── outputs/                 # Generated ZIPs (created at runtime)
│   └── tests/
│       └── test_graph_mocked.py
└── frontend/
    ├── package.json
    ├── index.html
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src/
        ├── main.jsx
        ├── index.css
        ├── App.jsx
        └── api.js
```

## Requirements

- Python 3.10 or newer
- Node.js 18 or newer and npm
- A Groq API key for live generation

## Run the backend

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `backend/.env`. `GROQ_MODEL` and `FRONTEND_ORIGIN` can also be adjusted there. Then start the API:

```powershell
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; health is checked at `/api/health`. Generated archives are saved under `backend/outputs/`.

## Run the frontend

In another terminal from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` calls to the backend on port 8000.

## Tests and production build

```powershell
cd backend
python -m compileall app
pytest -q
cd ..\frontend
npm run build
```

The graph tests mock the LLM and verification results, so they do not need a Groq key or network access.

## Safety and operational notes

Generated paths are resolved within the per-job workspace. Verification accepts only `python`, `pytest`, `npm`, `npx`, and `node` command prefixes and runs without a shell; a disallowed command falls back to Python compile checking. Verification has a timeout and bounded output. ZIP creation omits common caches, virtual environments, build outputs, and `.env`. The API limits prompt length and retry count. For deployment, place the API behind appropriate authentication, rate limits, and isolated worker/container execution because generated code and build commands are untrusted workload.
