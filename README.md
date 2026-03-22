# AI-First CRM HCP Module - Log Interaction Screen

End-to-end implementation of the Round 1 technical task:
- React + Redux frontend for dual interaction capture (`Form + AI Chat`)
- FastAPI backend with SQL persistence
- LangGraph-powered agent workflow with Groq model support (`gemma2-9b-it`)
- API-first integration for `log`, `edit`, `history`, and `follow-up` flows

## 1. Assignment Coverage

This repository covers the technical requirements from Task 1:
- Log Interaction Screen with two input modes:
  - Structured form
  - Conversational chat interface
- Frontend: React + Redux
- Backend: Python + FastAPI
- Agent framework: LangGraph
- LLM integration: Groq (with fallback behavior when key is unavailable)
- Database: SQL via SQLAlchemy (SQLite by default, Postgres/MySQL supported via `DATABASE_URL`)

## 2. Product UX

### Main Screen
- Sticky navbar: AI CRM brand + dashboard context
- Split layout:
  - Left (`~60%`): `Log Interaction` form
  - Right (`~40%`): `AI Assistant` chat
- Mobile-first responsive behavior:
  - Chat appears first
  - Form below

### Form Features
- Basic Info (HCP, interaction type, date/time)
- Interaction Details (notes, topics)
- Materials & Samples (dynamic chips)
- Sentiment selector (Positive/Neutral/Negative)
- Outcome + Follow-up
- Submit and update flow
- Recent interactions panel with click-to-edit

### Chat Features
- User/AI bubble UI
- Agent routing to LangGraph tools
- Auto-fill form from AI-extracted suggestion
- Works with both "new interaction" and "edit existing interaction" context

## 3. LangGraph Agent Design

The LangGraph workflow is implemented in `backend/app/agent/graph.py`:

`classify_intent -> execute_tool -> build_response`

Role of the agent:
- Understand user intent from natural language
- Choose the right CRM operation
- Execute business tool against DB
- Return user-facing response + optional structured suggestion for form autofill

### 5 Implemented Tools

1. `log_interaction`
- Captures structured HCP interaction data and saves to DB.
- Supports extraction from natural language (date/time/type/sentiment/entities).

2. `edit_interaction`
- Updates any existing interaction by ID.
- Used for correction workflows and post-call updates.

3. `get_recent_interactions`
- Retrieves latest interactions for quick review.

4. `summarize_hcp_history`
- Gives HCP-wise history summary and sentiment trend snapshot.

5. `suggest_followup`
- Generates a next-step plan based on interaction context or message intent.

## 4. Project Structure

```text
Ai first/
├── frontend/                     # React + Redux client
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── redux/
│   │   ├── services/
│   │   └── styles/
│   └── ...
├── backend/                      # FastAPI + LangGraph + SQLAlchemy
│   ├── app/
│   │   ├── agent/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   └── services/
│   ├── requirements.txt
│   └── .env.example
└── README.md
```

## 5. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Environment Variables (`backend/.env`)

```env
APP_ENV=development
APP_PORT=8000
DATABASE_URL=sqlite:///./ai_crm.db
GROQ_API_KEY=your_groq_key_here
GROQ_MODEL=gemma2-9b-it
ALLOW_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

`DATABASE_URL` can be switched to:
- Postgres: `postgresql+psycopg2://user:pass@localhost:5432/dbname`
- MySQL: `mysql+pymysql://user:pass@localhost:3306/dbname`

## 6. Frontend Setup

```bash
cd frontend
npm install
npm start
```

Optional:
```env
REACT_APP_API_URL=http://localhost:8000
```

## 7. API Endpoints

### Interaction APIs
- `GET /interactions?limit=50`
- `POST /interactions`
- `GET /interactions/{interaction_id}`
- `PUT /interactions/{interaction_id}`

### Agent API
- `POST /agent/chat`
  - Input:
    - `message: string`
    - `interaction_id?: number`
  - Output:
    - `message`
    - `tool_used`
    - `suggestion` (for form autofill)
    - `interaction` (when created/edited)

## 8. Suggested Demo Script (for 10-15 min video)

1. Open UI and explain split interface.
2. Log interaction via form and submit.
3. Edit the same interaction from "Recent Interactions."
4. Use chat to create a new interaction (`log_interaction` tool).
5. Ask chat to update sentiment (`edit_interaction` tool).
6. Ask for latest history (`get_recent_interactions` tool).
7. Ask for HCP summary (`summarize_hcp_history` tool).
8. Ask for follow-up recommendation (`suggest_followup` tool).
9. Explain LangGraph node flow and how tools are called.

## 9. Notes

- If `GROQ_API_KEY` is not set, the agent uses deterministic heuristic routing so the app remains testable.
- For production/demo parity, use Groq key and verify responses with `gemma2-9b-it`.
