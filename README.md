# DevSight AI Code Review System

DevSight is an autonomous AI-powered code review and security audit platform that integrates with GitHub to analyze Pull Requests and repositories.

## Features

- **Autonomous Analysis**: Automatically detects bugs, security vulnerabilities, and performance anti-patterns
- **LangChain ReAct Agent**: Uses Groq LLaMA-3.3-70B for intelligent tool selection and reasoning
- **Multi-Channel Delivery**: Reports delivered via GitHub comments, Slack, Email, and Google Sheets
- **Real-Time Processing**: Webhook-driven PR analysis with sub-30 second completion for typical PRs
- **Historical Tracking**: MongoDB-backed report storage for trend analysis

## Architecture

```
DevSight/
├── ai_engine/          # FastAPI backend with LangChain ReAct Agent
├── dashboard/          # Next.js frontend for manual PR submission
├── n8n_workflows/      # N8N workflow automation configurations
├── scripts/            # Database initialization and utility scripts
└── tests/              # Test suite
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- GitHub Personal Access Token
- Groq API Key
- Tavily API Key

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd devsight
```

2. Copy environment variables template:
```bash
cp .env.example .env
```

3. Edit `.env` and add your API keys:
```bash
# Required API keys
GITHUB_TOKEN=your_github_token_here
GROQ_API_KEY=your_groq_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

4. Start all services with Docker Compose:
```bash
docker-compose up -d
```

5. Verify all services are running:
```bash
docker-compose ps
```

### Access Points

- **AI Engine API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Dashboard**: http://localhost:3000
- **N8N Workflows**: http://localhost:5678 (admin/admin)

## Development Setup

### AI Engine (Python)

1. Create virtual environment:
```bash
cd ai_engine
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run locally:
```bash
uvicorn main:app --reload
```

### Dashboard (Next.js)

1. Install dependencies:
```bash
cd dashboard
npm install
```

2. Run development server:
```bash
npm run dev
```

## Configuration

All configuration is managed through environment variables. See `.env.example` for all available options.

### Required Environment Variables

- `GITHUB_TOKEN`: GitHub Personal Access Token with `repo` and `pull_request` scopes
- `GROQ_API_KEY`: Groq API key for LLaMA-3.3-70B access
- `TAVILY_API_KEY`: Tavily API key for CVE lookup

### Optional Integration Variables

- `SLACK_WEBHOOK_URL`: Slack webhook for notifications
- `SENDGRID_API_KEY`: SendGrid API key for email notifications
- `GOOGLE_SHEETS_ID`: Google Sheets ID for report logging

## API Endpoints

- `POST /analyze-pr`: Trigger PR analysis
- `GET /job-status/{job_id}`: Check analysis job status
- `POST /scan-repository`: Trigger full repository scan
- `GET /report/{report_id}`: Retrieve analysis report
- `GET /health`: Health check endpoint

## Testing

Run the test suite:
```bash
pytest tests/
```

## License

MIT License
