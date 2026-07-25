# DevSight AI Code Review - Troubleshooting & Error Log (Tasks 1 - 26)

This document serves as a comprehensive log of the major technical hurdles, bugs, and configuration issues encountered and resolved while building the DevSight project from Tasks 1 through 26.

## 1. The MongoDB IPv6 vs IPv4 Resolution Bug
**Symptoms:** After Next.js dashboard pages were implemented, the dashboard showed an empty history table, despite the Python backend successfully completing jobs and saving them to the database.
**Root Cause:** In Node.js version 17 and above, `localhost` resolves to the IPv6 address `::1` by default. Meanwhile, the Python FastAPI/Motor backend was saving reports to the IPv4 address `127.0.0.1`. The Next.js app was essentially looking into a 'ghost' database that had no collections, while the Python backend was writing to the real database.
**Resolution:** Replaced all instances of `localhost` in the Next.js `MONGODB_URI` connection strings to explicitly use `127.0.0.1`, forcing Node.js to connect to the correct IPv4 interface.

## 2. Next.js HMR Database Exhaustion
**Symptoms:** During Next.js development mode, the MongoDB database connection limits were quickly exhausted, throwing `MongoServerSelectionError` and timeout errors.
**Root Cause:** Next.js Hot Module Replacement (HMR) rebuilds the app files frequently. Because the `MongoClient` was being instantiated directly inside API routes, every code edit spawned a new connection pool without closing the previous one.
**Resolution:** Re-implemented the `global._mongoClientPromise` caching pattern in `lib/mongodb.ts`. This caches the active `MongoClient` instance on the global Node.js object, ensuring only one connection pool is maintained across HMR reloads.

## 3. Docker Standalone Network Isolation (500 Fetch Failed)
**Symptoms:** The Next.js dashboard crashed with a `500 Fetch failed` error when the user clicked the "Analyze PR" button. The Python container logs showed 0 incoming POST requests.
**Root Cause:** The Next.js API route was defaulting to `http://localhost:8000` to contact the Python backend. While this works on the host machine, inside the Docker container, `localhost` points back to the Next.js container itself, which had nothing listening on port 8000.
**Resolution:** Properly injected the `API_URL` environment variable via `docker-compose.yml` to point to the Docker DNS alias `http://ai_engine:8000`, allowing internal Docker network routing to succeed.

## 4. Pydantic v1 Private Attribute Assignment (Background Worker Crash)
**Symptoms:** The `BackgroundWorker` thread responsible for processing jobs was silently crashing immediately upon startup, leaving jobs perpetually in a "Queued (0%)" state in the UI.
**Root Cause:** LangChain's `BaseTool` inherits from Pydantic `BaseModel`. Because the environment was using Pydantic v1, manually defining `def __init__` in custom tools (`GitHubTool`, `CVELookupTool`) and attempting to assign private fields like `self._github_token = ...` triggered a strict `ValueError: object has no field`. The same issue occurred in `react_agent.py` when dynamically mocking `tool._run`.
**Resolution:** Bypassed the Pydantic v1 strict assignment validator by using native Python object setter methods: `object.__setattr__(self, "_github_token", ...)` during the `__init__` overrides.

## 5. LangChain React Agent Missing Variables
**Symptoms:** After fixing the Pydantic issues, the worker crashed immediately when instantiating the ReAct agent via LangChain's `create_react_agent` function.
**Root Cause:** The `REACT_AGENT_PROMPT` template was hardcoded with a list of tools but omitted the `{tool_names}` template variable. `create_react_agent` strictly requires this variable to exist in the prompt string.
**Resolution:** Updated `ai_engine/agent/prompts.py` to replace the hardcoded tool array with `[{tool_names}]`, allowing LangChain to dynamically inject the names of available tools.

## 6. MongoDB BSON Type Validation Error
**Symptoms:** The AI agent successfully executed the code review, generated the final JSON report, and attempted to save it, but the job crashed at the final stage with a PyMongo `WriteError: Document failed validation`.
**Root Cause:** The MongoDB collection had a strict `$jsonSchema` validation rule specifying that the `timestamp` field must be of BSON type `date`. The LLM generated the timestamp as an ISO-8601 string (e.g., `"2026-07-10T18:45:58"`), and PyMongo passed this string directly to MongoDB, violating the schema.
**Resolution:** Added interception logic in `ai_engine/services/storage.py` inside the `save_report` function to parse the string into a native Python `datetime` object (`datetime.fromisoformat()`) before executing `insert_one()`.

## 7. Testing Strategy for Notification Execution (Task 25)
**Problem:** Task 25 required verifying the payload generated for the n8n webhook notifications. Setting up a fully mocked local n8n instance via Docker Testcontainers strictly for payload validation introduced unnecessary bloat and test execution latency.
**Resolution:** Adopted a simulated, lightweight integration testing approach. We executed the JavaScript notification helpers natively via Node subprocesses during pytest execution. This allowed us to rigorously assert the correct shaping of Slack, Email, and Google Sheets routing payloads without the overhead of heavy third-party orchestration containers.
