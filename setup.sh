#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Setup script for local development
# Run this once after cloning the repo.
# ─────────────────────────────────────────────────────────────────────────────

set -e

echo ""
echo "═══════════════════════════════════════════════════"
echo "  ResearchOS — Competitor Analysis Platform Setup"
echo "═══════════════════════════════════════════════════"
echo ""

# ── 1. Start infrastructure ────────────────────────────────────────────────

echo "▶ Starting Postgres and Redis..."
docker-compose up -d postgres redis
echo "  Waiting for services to be healthy..."
sleep 5
echo "  ✓ Services ready"

# ── 2. Backend setup ───────────────────────────────────────────────────────

echo ""
echo "▶ Setting up Python backend..."
cd backend

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
  echo "  ✓ Virtual environment created"
fi

source .venv/bin/activate
pip install -q -r requirements.txt
echo "  ✓ Dependencies installed"

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "  ✓ .env created from .env.example"
  echo "  ⚠  Add your OPENAI_API_KEY or ANTHROPIC_API_KEY to backend/.env"
fi

echo "  Running database migrations..."
alembic upgrade head
echo "  ✓ Database migrated"

deactivate
cd ..

# ── 3. Frontend setup ──────────────────────────────────────────────────────

echo ""
echo "▶ Setting up Next.js frontend..."
cd frontend

if command -v npm &> /dev/null; then
  npm install --silent
  echo "  ✓ npm packages installed"
else
  echo "  ✗ npm not found — please install Node.js 18+"
  exit 1
fi

cd ..

# ── Done ───────────────────────────────────────────────────────────────────

echo ""
echo "═══════════════════════════════════════════════════"
echo "  ✓ Setup complete!"
echo "═══════════════════════════════════════════════════"
echo ""
echo "  Start the backend:"
echo "    cd backend && source .venv/bin/activate"
echo "    uvicorn app.main:app --reload --port 8000"
echo ""
echo "  Start the frontend (new terminal):"
echo "    cd frontend && npm run dev"
echo ""
echo "  Open: http://localhost:3000"
echo "  API docs: http://localhost:8000/docs"
echo ""
echo "  ⚠  Don't forget to set your LLM API key in backend/.env"
echo ""
