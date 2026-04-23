## AI Summary + Sentiment + Emoji Highlights

Paste up to ~2 pages of text. The app returns:

- **4-line summary**
- **Sentiment**: positive/neutral/negative
- **Highlighted evidence sentences with emojis** (plus a short reason per highlight)

### Stack

- **Backend**: Python + FastAPI
- **DB**: Postgres (request/result cache)
- **Frontend**: React + TypeScript (Vite)

### Quickstart (Docker)

1) Create your env file:

```bash
cp .env.example .env
```

2) Set `OPENAI_API_KEY` in `.env`.

3) Start everything:

```bash
docker compose up --build
```

Open:

- **Frontend**: `http://localhost:5173`
- **Backend**: `http://localhost:8000/docs`

### Quickstart (No Docker)

If you don’t have Docker available, you can still run this with SQLite for local dev:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export OPENAI_API_KEY="..."   # or set the AZURE_OPENAI_* vars below instead
export DATABASE_URL="sqlite+aiosqlite:///./local.db"
uvicorn app.main:app --reload
```

#### Azure OpenAI local run

```bash
export DATABASE_URL="sqlite+aiosqlite:///./local.db"
export AZURE_OPENAI_ENDPOINT="https://<your-resource>.openai.azure.com"
export AZURE_OPENAI_API_KEY="..."
export AZURE_OPENAI_DEPLOYMENT="gpt-4o-mini"   # your Azure deployment name
export AZURE_OPENAI_API_VERSION="2024-02-15-preview"
uvicorn app.main:app --reload
```

Then in a second terminal:

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

### Notes

- **Caching**: results are cached in Postgres by SHA-256 of normalized input (cost-optimized).
- **Rate limiting**: per-IP limit on the API endpoint.
- **Security**: basic security headers + CORS restricted to the frontend origin.
