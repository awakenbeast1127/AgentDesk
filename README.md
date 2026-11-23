# AgentDesk — Python-based MCP AI Agent

AgentDesk is a developer-focused, Cursor-inspired AI agent host application. Its primary purpose is to act as an **MCP Host** and **MCP Client interface**, enabling LLMs (powered by Google Gemini via the official `google-genai` SDK) to dynamically discover, inspect, and invoke tools across multiple local and remote MCP servers (including Pipedream Connect), while maintaining strict human-in-the-loop safeguards for sensitive operations.

---

## Architecture Overview

- **Backend**: Python 3.14+, FastAPI, `aiosqlite` (async SQLite), official Model Context Protocol Python SDK (`mcp`), and `google-genai`.
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Lucide icons.
- **Communication**: REST API for resource management and WebSockets for real-time streaming, interactive approvals, and agent execution updates.
- **Security**: Strictly isolated server-side credentials; secrets are never transmitted to the frontend or exposed in logs.

---

## Getting Started

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Environment Setup
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Edit `.env` and set your credentials:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash

# Pipedream Connect (Phase 3)
PIPEDREAM_CLIENT_ID=
PIPEDREAM_CLIENT_SECRET=
PIPEDREAM_PROJECT_ID=
```

### 3. Backend Setup
Install backend dependencies:
```bash
pip install -r backend/requirements.txt
```

Run backend server:
```bash
python backend/run.py
```
Backend API will be running at `http://127.0.0.1:8000`. API docs available at `http://127.0.0.1:8000/docs`.

### 4. Frontend Setup
In a new terminal:
```bash
cd frontend
npm install
npm run dev
```
Open your browser at `http://localhost:5173`.

### 5. Running Automated Tests
```bash
pytest backend/tests -v
```

---

## Phased Development Roadmap

- [x] **Phase 1**: Working frontend, backend, modular LLM provider layer, and real-time streaming Gemini chat with SQLite persistence.
- [ ] **Phase 2**: MCP Client Manager supporting stdio and Streamable HTTP transports with a standalone test MCP server.
- [ ] **Phase 3**: Pipedream remote MCP integration with official OAuth Connect authentication.
- [ ] **Phase 4**: Full agent tool-calling loop, human-in-the-loop approval interception, and activity audit logging.
