# DevSight AI Code Review - Project Explanation

## 1. What Problem Are We Solving?
In modern software development, code reviews are often a massive bottleneck. Senior engineers spend hours analyzing pull requests for common anti-patterns, security flaws (like hardcoded secrets or XSS vulnerabilities), complex spaghetti code, and vulnerable dependencies. 

**DevSight** is designed to solve this by providing an **Autonomous AI Code Reviewer**. By submitting a GitHub Pull Request URL to DevSight, our system automatically fetches the code, statically analyzes it for security vulnerabilities and complexity, queries external databases for CVEs, and generates a comprehensive, structured code review report using a Large Language Model (LLM)—all before a human engineer even looks at it.

## 2. Core Features and What They Do

### 🎯 Dashboard & Job Tracking
* **Feature:** A sleek, dark-themed Next.js frontend where users can submit PR URLs.
* **What it does:** Provides an intuitive UI that sends a request to the backend, receives a `job_id`, and then dynamically polls the backend (via Redis) to show real-time progress (0-100%) as the AI agent analyzes the PR.

### 🧠 ReAct AI Agent (LangChain + Groq)
* **Feature:** The brain of the application, powered by `llama-3.1-8b-instant` via the Groq API.
* **What it does:** Uses a ReAct (Reasoning and Acting) orchestration loop. Instead of just "reading" code, the agent autonomously decides which tools to use, executes them, observes the results, and synthesizes a final structured JSON report. 

### 🛠️ Specialized Analysis Tools
* **GitHub PR Fetcher:** Connects to the GitHub API to extract diffs and file contents from the target PR.
* **Security Scanner:** Uses regex heuristics to detect OWASP Top 10 vulnerabilities (SQL injection, XSS, hardcoded secrets).
* **Complexity Analyzer:** Parses Abstract Syntax Trees (AST) across multiple languages (Python, TS, Java, Go, etc.) to calculate cyclomatic complexity and nesting depth.
* **CVE Lookup (Tavily):** Searches the web dynamically via Tavily to map dependencies to known Common Vulnerabilities and Exposures.

### 🚦 Background Worker & Queuing (Redis)
* **Feature:** An asynchronous job queue powered by Redis.
* **What it does:** Prevents the FastAPI server from timing out during long PR analyses. Jobs are pushed to Redis and picked up by a daemonized background worker thread that processes them independently.

### 💾 Persistent Storage (MongoDB)
* **Feature:** Document database storage.
* **What it does:** Saves the final structured JSON reports (containing scores, bugs, security findings, and recommendations) for historical auditing and review.

### 🚀 Notification Webhooks (n8n Integration)
* **Feature:** Automated alert routing.
* **What it does:** Upon job completion or failure, the system dispatches JSON payloads to an n8n webhook, which routes the alerts to Slack, SendGrid (Email), or Google Sheets.

---

## 3. How to Navigate the Project Architecture

The project is split into containerized microservices managed by `docker-compose.yml`.

### `/dashboard` (The Frontend)
* Built with Next.js (App Router), React, and Tailwind CSS.
* **`app/page.tsx`**: The main submission form.
* **`app/api/`**: Next.js API routes that proxy requests to the Python backend to avoid CORS issues.
* **`app/report/[id]`**: Dynamic route that fetches and displays the final MongoDB report.

### `/ai_engine` (The Backend)
* Built with Python, FastAPI, LangChain, and Motor (Async MongoDB).
* **`main.py`**: The FastAPI entry point. Starts the server and boots up the `BackgroundWorker` daemon thread.
* **`api/routes.py`**: Defines the endpoints (`/api/analyze-pr`, `/api/job-status/{job_id}`).
* **`worker.py`**: Contains the loop that pulls `job_id`s from Redis, runs the `CodeReviewAgent`, and saves to Mongo.
* **`agent/react_agent.py`**: Sets up the LangChain ReAct agent and Groq LLM.
* **`tools/`**: Contains the implementations for `GitHubTool`, `SecurityScanner`, `ComplexityAnalyzer`, and `CVELookupTool`.
* **`services/`**: Infrastructure wrappers (`job_queue.py` for Redis, `storage.py` for MongoDB, `notifications.py` for webhooks).

---

## 4. Common Interview Questions & Answers

### Q: Why did you choose a ReAct agent instead of just sending the code directly to an LLM?
**A:** Sending raw code directly to an LLM suffers from context window limitations and hallucinations. By using a ReAct (Reasoning + Acting) agent, the LLM is given *tools*. It can fetch only the necessary code snippets, run deterministic security scanners, and lookup CVEs dynamically. This ensures the output is grounded in actual tool data, making the review far more accurate and scalable.

### Q: How do you handle long-running API requests when analyzing massive Pull Requests?
**A:** We implemented an asynchronous queuing architecture. When the user submits a PR via FastAPI, we instantly generate a UUID (`job_id`), push the task to a Redis queue, and return a `202 Accepted` response. A background daemon thread pops jobs off the queue and processes them. The frontend simply polls a `/api/job-status` endpoint to get real-time updates.

### Q: How did you design the database layer to handle unstructured AI outputs?
**A:** We chose MongoDB because the output of the AI agent is highly nested JSON (arrays of security findings, complexity metrics, etc.). While MongoDB is schemaless, we enforced data integrity by using a `$jsonSchema` validator at the database level. This ensures that even if the LLM hallucinates a malformed structure, the database rejects it, preserving our data quality.

### Q: What were some major challenges you faced and how did you resolve them?
**A:** 
1. **Network Routing in Docker:** Our Next.js container couldn't reach the Python container using `localhost` because `localhost` inside a container routes to itself. We resolved this by injecting environment variables (`API_URL`) to use the Docker bridge network alias (`http://ai_engine:8000`).
2. **Library Abstraction Leaks:** We used LangChain, which relies on Pydantic v1. When we tried to build custom tools using standard Python object-oriented patterns (like `self._variable = x`), Pydantic threw strict validation errors crashing our worker thread. We solved this by using native Python reflection (`object.__setattr__`) to bypass the overly strict validations and successfully inject API keys.
3. **Database Exhaustion:** Next.js Hot Module Replacement (HMR) spawned new MongoDB connection pools on every code save during development. We solved this by implementing a global caching singleton for `MongoClient`.

### Q: How did you optimize the LLM interactions for speed and cost?
**A:** We utilize the Groq API running `llama-3.1-8b-instant`. Groq's LPU (Language Processing Unit) architecture allows for blistering fast token generation. Furthermore, we use smaller deterministic tools (like AST parsing for complexity and Regex for basic security scanning) *before* asking the LLM to synthesize the data, which dramatically reduces the amount of expensive prompt tokens required.

### Q: How is the application secured?
**A:** Environment variables (`.env`) are used to store all sensitive tokens (GitHub, Groq, Tavily, MongoDB URI). These are never checked into version control. Additionally, Next.js API routes act as a secure proxy layer so the frontend never directly exposes the backend's internal IPs or ports to the public internet.
