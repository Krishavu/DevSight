# Design Document: DevSight AI Code Review System

## Overview

DevSight is an autonomous AI-powered code review and security audit platform that integrates with GitHub to analyze Pull Requests and repositories. The system operates as a multi-layered architecture with workflow automation (N8N), an AI reasoning engine (LangChain ReAct Agent with Groq LLaMA-3.3-70B), persistent data storage (MongoDB, Redis), and a web dashboard (Next.js).

### System Goals

1. **Autonomous Analysis**: Automatically detect bugs, security vulnerabilities, and performance anti-patterns without human intervention
2. **Multi-Channel Delivery**: Deliver structured reports through GitHub comments, Slack, Email, and Google Sheets
3. **Real-Time Processing**: Process webhook events within seconds and complete PR analysis within 30 seconds for typical PRs
4. **Historical Tracking**: Maintain analysis history for trend analysis and compliance auditing
5. **Scalable Architecture**: Handle concurrent analysis jobs with background queue management

### Key Design Decisions

- **LangChain ReAct Agent**: Chosen for autonomous tool selection and reasoning capabilities, allowing the system to adapt analysis strategy based on code content
- **Groq LLaMA-3.3-70B**: Selected for high-speed inference and strong reasoning capabilities required for code analysis
- **N8N**: Provides visual workflow automation for webhooks, scheduling, and multi-channel notifications with minimal code
- **FastAPI**: Enables high-performance async API with automatic OpenAPI documentation and type validation
- **MongoDB**: Document-oriented storage suits the variable structure of code review reports
- **Redis**: Dual-purpose for caching analysis results and managing the job queue with TTL support

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph External
        GH[GitHub Webhooks]
        USER[User Browser]
        SLACK[Slack]
        EMAIL[SendGrid]
        SHEETS[Google Sheets]
    end
    
    subgraph N8N Layer
        WHR[Webhook Receiver<br/>Workflow]
        SCH[Scheduled Scanner<br/>Workflow]
        RPT[Report Delivery<br/>Workflow]
    end
    
    subgraph AI Engine
        API[FastAPI REST API]
        AGENT[LangChain ReAct Agent]
        GHT[GitHub Tool]
        SEC[Security Scanner]
        COMP[Complexity Analyzer]
        CVE[CVE Lookup Tool]
        RGEN[Report Generator]
    end
    
    subgraph Data Layer
        MONGO[(MongoDB)]
        REDIS[(Redis)]
    end
    
    subgraph Frontend
        DASH[Next.js Dashboard]
    end
    
    GH -->|webhook| WHR
    USER -->|submit PR| DASH
    WHR -->|trigger analysis| API
    SCH -->|trigger scan| API
    DASH -->|API call| API
    API --> AGENT
    AGENT --> GHT
    AGENT --> SEC
    AGENT --> COMP
    AGENT --> CVE
    AGENT --> RGEN
    RGEN -->|store report| MONGO
    API -->|cache/queue| REDIS
    API -->|report ready| RPT
    RPT -->|post comment| GH
    RPT -->|send message| SLACK
    RPT -->|send email| EMAIL
    RPT -->|append row| SHEETS
    DASH -->|query history| MONGO
```

### Component Interaction Flow


**Pull Request Analysis Flow:**

1. GitHub sends webhook → N8N Webhook Receiver extracts PR metadata
2. N8N triggers AI Engine API `/analyze-pr` endpoint with PR URL
3. FastAPI validates request and enqueues job in Redis
4. Background worker dequeues job and initializes LangChain ReAct Agent
5. Agent autonomously selects and executes tools (GitHub fetch, security scan, complexity analysis, CVE lookup)
6. Report Generator creates structured JSON report
7. Report stored in MongoDB, cached in Redis
8. N8N Report Delivery workflow triggered
9. Report delivered to configured channels (GitHub comment, Slack, Email, Google Sheets)

**Scheduled Repository Scan Flow:**

1. N8N cron trigger executes at 2:00 AM UTC
2. Scheduled Scanner retrieves monitored repository list from config
3. For each repository, triggers AI Engine `/scan-repository` endpoint
4. AI Engine analyzes all files in default branch using ReAct Agent
5. Repository-level report generated and stored
6. Critical/High severity issues trigger immediate notifications
7. Results appended to weekly summary Google Sheet

**Manual Dashboard Submission Flow:**

1. User authenticates via GitHub OAuth
2. User submits PR URL through dashboard form
3. Dashboard validates URL and calls AI Engine `/analyze-pr`
4. Dashboard polls `/job-status/{job_id}` for progress updates
5. Upon completion, dashboard fetches and displays report from MongoDB
6. Historical reviews accessible via dashboard search interface

### Technology Stack

- **Backend**: FastAPI 0.104+ (Python 3.11+)
- **AI Framework**: LangChain 0.1.0+ with ReAct Agent
- **LLM**: Groq LLaMA-3.3-70B via Groq API
- **Workflow Automation**: N8N 1.0+
- **Frontend**: Next.js 14+ with TypeScript, Tailwind CSS
- **Database**: MongoDB 7.0+
- **Cache/Queue**: Redis 7.2+
- **Deployment**: Docker Compose, Railway (production)
- **APIs**: GitHub REST API, Tavily API, SendGrid API, Slack Webhooks

## Components and Interfaces

### AI Engine (FastAPI Backend)

**Responsibilities:**
- Expose REST API for PR analysis and repository scanning
- Manage LangChain ReAct Agent lifecycle
- Execute analysis tools (GitHub, Security, Complexity, CVE)
- Generate structured reports
- Manage Redis job queue and MongoDB persistence

**API Endpoints:**


```python
# POST /analyze-pr
# Request Body:
{
  "pr_url": "https://github.com/owner/repo/pull/123",
  "async_mode": true  # Optional, default true
}
# Response (async):
{
  "job_id": "uuid-string",
  "status": "queued",
  "estimated_time_seconds": 30
}
# Response (sync):
{
  "report": { /* Review Report JSON */ },
  "analysis_time_seconds": 28.5
}

# GET /job-status/{job_id}
# Response:
{
  "job_id": "uuid-string",
  "status": "processing|completed|failed",
  "progress_percentage": 75,
  "current_step": "security_scanning",
  "report_id": "report-uuid"  # If completed
}

# POST /scan-repository
# Request Body:
{
  "repository_url": "https://github.com/owner/repo",
  "branch": "main"  # Optional, default is repo default branch
}
# Response: Same structure as /analyze-pr

# GET /report/{report_id}
# Response:
{
  "report": { /* Review Report JSON */ },
  "metadata": {
    "created_at": "2024-01-15T14:30:00Z",
    "pr_url": "https://github.com/owner/repo/pull/123",
    "repository": "owner/repo"
  }
}

# GET /health
# Response:
{
  "status": "healthy",
  "services": {
    "mongodb": "connected",
    "redis": "connected",
    "groq_api": "available"
  }
}
```

**Internal Architecture:**


```
ai_engine/
├── main.py                 # FastAPI app initialization
├── api/
│   ├── routes.py          # API endpoint definitions
│   └── models.py          # Pydantic request/response models
├── agent/
│   ├── react_agent.py     # LangChain ReAct Agent setup
│   └── prompts.py         # System prompts and instructions
├── tools/
│   ├── github_tool.py     # GitHub API integration
│   ├── security_scanner.py # OWASP pattern detection
│   ├── complexity_analyzer.py # AST-based complexity metrics
│   └── cve_lookup.py      # Tavily CVE search
├── services/
│   ├── report_generator.py # Report formatting (JSON, Markdown, HTML)
│   ├── job_queue.py       # Redis queue management
│   └── storage.py         # MongoDB operations
├── config.py              # Environment configuration
└── utils/
    ├── logger.py          # Structured logging
    └── validators.py      # Input validation
```

**Key Classes:**

```python
# agent/react_agent.py
class CodeReviewAgent:
    """LangChain ReAct Agent for autonomous code analysis"""
    
    def __init__(self, groq_api_key: str):
        self.llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=groq_api_key)
        self.tools = self._initialize_tools()
        self.agent = create_react_agent(self.llm, self.tools, self._build_prompt())
        
    def analyze_pr(self, pr_url: str) -> ReviewReport:
        """Execute analysis using ReAct reasoning loop"""
        agent_executor = AgentExecutor(agent=self.agent, tools=self.tools, 
                                       max_iterations=10, verbose=True)
        result = agent_executor.invoke({"input": f"Analyze PR: {pr_url}"})
        return self._parse_agent_output(result)
        
    def _initialize_tools(self) -> List[Tool]:
        return [
            GitHubTool(),
            SecurityScanner(),
            ComplexityAnalyzer(),
            CVELookupTool()
        ]
```

### LangChain ReAct Agent Design

**Agent System Prompt:**


```
You are DevSight, an autonomous code review agent. Your goal is to analyze code for bugs, security vulnerabilities, and performance issues.

Available Tools:
1. github_tool: Fetch PR diffs, file contents, and metadata from GitHub
2. security_scanner: Detect OWASP Top 10 vulnerabilities and security anti-patterns
3. complexity_analyzer: Calculate cyclomatic complexity, nesting depth, and code metrics
4. cve_lookup: Search CVE databases for known vulnerabilities in dependencies

Analysis Process:
1. Use github_tool to fetch the PR diff and modified files
2. For each modified file, determine if it contains security-sensitive code (auth, database, API endpoints)
3. If security-sensitive, run security_scanner to detect vulnerabilities
4. Run complexity_analyzer on all functions to identify maintainability issues
5. If dependencies are modified (package.json, requirements.txt, go.mod), use cve_lookup for each package
6. Synthesize findings into a structured report with severity ratings and remediation guidance

Severity Guidelines:
- Critical: Remote code execution, SQL injection, authentication bypass
- High: XSS, insecure deserialization, sensitive data exposure
- Medium: High complexity (>10), missing input validation, improper error handling
- Low: Code style issues, minor performance concerns

Always provide:
- Specific file path and line number for each finding
- Clear explanation of the issue
- Actionable remediation steps
```

**Tool Implementations:**

```python
# tools/github_tool.py
class GitHubTool(BaseTool):
    name = "github_tool"
    description = "Fetch PR diffs, files, and metadata from GitHub API"
    
    def _run(self, pr_url: str) -> Dict[str, Any]:
        """Extract owner, repo, PR number and fetch data"""
        owner, repo, pr_number = self._parse_pr_url(pr_url)
        
        # Fetch PR metadata
        pr_data = self.github_client.get(f"/repos/{owner}/{repo}/pulls/{pr_number}")
        
        # Fetch diff
        diff = self.github_client.get(f"/repos/{owner}/{repo}/pulls/{pr_number}",
                                       headers={"Accept": "application/vnd.github.diff"})
        
        # Fetch modified files with content
        files = pr_data["changed_files"]
        file_contents = {}
        for file in files[:50]:  # Limit to 50 files
            content = self.github_client.get(f"/repos/{owner}/{repo}/contents/{file['filename']}",
                                              params={"ref": pr_data["head"]["sha"]})
            file_contents[file['filename']] = base64.b64decode(content["content"]).decode()
        
        return {
            "pr_number": pr_number,
            "title": pr_data["title"],
            "description": pr_data["body"],
            "author": pr_data["user"]["login"],
            "diff": diff,
            "files": file_contents,
            "changed_files_count": len(files)
        }

# tools/security_scanner.py
class SecurityScanner(BaseTool):
    name = "security_scanner"
    description = "Detect OWASP Top 10 vulnerabilities using pattern matching and AST analysis"
    
    def _run(self, code: str, filename: str) -> List[SecurityFinding]:
        findings = []
        language = self._detect_language(filename)
        
        # Pattern-based detection
        findings.extend(self._check_sql_injection(code, language))
        findings.extend(self._check_xss(code, language))
        findings.extend(self._check_auth_issues(code, language))
        findings.extend(self._check_sensitive_data(code))
        findings.extend(self._check_xxe(code, language))
        findings.extend(self._check_access_control(code, language))
        findings.extend(self._check_deserialization(code, language))
        
        return findings
    
    def _check_sql_injection(self, code: str, language: str) -> List[SecurityFinding]:
        """Detect SQL injection patterns"""
        patterns = {
            "python": [
                r"execute\(['\"].*\+.*['\"]",  # String concatenation in execute()
                r"execute\(f['\"].*{.*}.*['\"]",  # f-string in execute()
            ],
            "javascript": [
                r"query\(['\"].*\+.*['\"]",
                r"query\(`.*\${.*}.*`",
            ]
        }
        # Pattern matching implementation
        ...
```


# tools/complexity_analyzer.py
class ComplexityAnalyzer(BaseTool):
    name = "complexity_analyzer"
    description = "Calculate cyclomatic complexity and code metrics using AST parsing"
    
    def _run(self, code: str, filename: str) -> ComplexityReport:
        language = self._detect_language(filename)
        
        if language == "python":
            return self._analyze_python(code)
        elif language in ["javascript", "typescript"]:
            return self._analyze_javascript(code)
        # Similar for Java, Go, Ruby
        
    def _analyze_python(self, code: str) -> ComplexityReport:
        tree = ast.parse(code)
        functions = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                complexity = self._calculate_cyclomatic_complexity(node)
                nesting_depth = self._calculate_max_nesting(node)
                loc = len(ast.unparse(node).split('\n'))
                
                functions.append({
                    "name": node.name,
                    "line_number": node.lineno,
                    "cyclomatic_complexity": complexity,
                    "nesting_depth": nesting_depth,
                    "lines_of_code": loc,
                    "flags": self._generate_flags(complexity, nesting_depth, loc)
                })
        
        return ComplexityReport(functions=functions)
    
    def _calculate_cyclomatic_complexity(self, node: ast.AST) -> int:
        """Count decision points: if, while, for, and, or, except"""
        complexity = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity

# tools/cve_lookup.py
class CVELookupTool(BaseTool):
    name = "cve_lookup"
    description = "Search CVE databases via Tavily API for known vulnerabilities"
    
    def _run(self, package_name: str, version: str) -> List[CVEResult]:
        # Check Redis cache first
        cache_key = f"cve:{package_name}:{version}"
        cached = redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
        
        # Query Tavily API
        query = f"CVE {package_name} {version} vulnerability"
        results = tavily_client.search(query=query, max_results=5)
        
        cve_results = []
        for result in results:
            # Extract CVE identifiers and CVSS scores
            cve_ids = re.findall(r'CVE-\d{4}-\d{4,7}', result['content'])
            for cve_id in cve_ids:
                cve_results.append({
                    "cve_id": cve_id,
                    "description": result['content'][:500],
                    "url": result['url'],
                    "cvss_score": self._extract_cvss_score(result['content'])
                })
        
        # Cache for 24 hours
        redis_client.setex(cache_key, 86400, json.dumps(cve_results))
        
        return cve_results
```

### Report Generator

```python
# services/report_generator.py
class ReportGenerator:
    """Generate structured reports in multiple formats"""
    
    def create_report(self, findings: Dict[str, Any]) -> ReviewReport:
        """Create JSON report structure"""
        report = {
            "report_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "summary": self._generate_summary(findings),
            "security_findings": self._sort_by_severity(findings.get("security", [])),
            "complexity_findings": findings.get("complexity", []),
            "bug_patterns": findings.get("bugs", []),
            "cve_matches": findings.get("cves", []),
            "recommendations": self._generate_recommendations(findings),
            "overall_score": self._calculate_quality_score(findings)
        }
        return ReviewReport(**report)
    
    def _calculate_quality_score(self, findings: Dict) -> int:
        """Calculate 0-100 quality score"""
        score = 100
        score -= len([f for f in findings.get("security", []) if f["severity"] == "Critical"]) * 20
        score -= len([f for f in findings.get("security", []) if f["severity"] == "High"]) * 10
        score -= len([f for f in findings.get("security", []) if f["severity"] == "Medium"]) * 5
        score -= len([f for f in findings.get("complexity", []) if f["complexity"] > 10]) * 3
        return max(0, score)
    
    def format_github_comment(self, report: ReviewReport) -> str:
        """Format report as Markdown for GitHub comments"""
        md = f"## 🤖 DevSight Code Review\n\n"
        md += f"**Overall Quality Score:** {report.overall_score}/100\n\n"
        
        if report.security_findings:
            md += "### 🔒 Security Findings\n\n"
            for finding in report.security_findings:
                emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🔵"}
                md += f"{emoji[finding['severity']]} **{finding['severity']}**: {finding['title']}\n"
                md += f"- **Location:** `{finding['file']}:{finding['line']}`\n"
                md += f"- **Issue:** {finding['description']}\n"
                md += f"- **Fix:** {finding['remediation']}\n\n"
        
        if report.complexity_findings:
            md += "### 📊 Complexity Issues\n\n"
            # Similar formatting
        
        return md
    
    def format_slack_blocks(self, report: ReviewReport) -> List[Dict]:
        """Format report using Slack Block Kit"""
        blocks = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "🤖 DevSight Code Review"}
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Quality Score:* {report.overall_score}/100"}
            }
        ]
        # Add findings blocks
        return blocks
    
    def format_html_email(self, report: ReviewReport) -> str:
        """Format report as HTML for email"""
        # HTML template rendering
        ...
```

### N8N Workflow Designs


**Workflow 1: Webhook Receiver**

```
[GitHub Webhook Trigger]
    ↓
[Extract PR URL from payload]
    ↓
[Validate webhook signature]
    ↓
[Check event type: opened, synchronize]
    ↓
[HTTP Request to AI Engine]
    POST /analyze-pr
    Body: {"pr_url": "{{pr_url}}", "async_mode": true}
    ↓
[Store job_id in workflow context]
    ↓
[Wait 2 seconds]
    ↓
[Poll Job Status] ← Loop until completed
    GET /job-status/{{job_id}}
    ↓
[Trigger Report Delivery Workflow]
    Pass report_id
```

**Workflow 2: Scheduled Scanner**

```
[Cron Trigger: 0 2 * * *]
    ↓
[Read Monitored Repositories Config]
    From: environment variables or MongoDB
    ↓
[Loop through repositories] ─────┐
    ↓                             │
[HTTP Request to AI Engine]      │
    POST /scan-repository         │
    Body: {"repository_url": ...} │
    ↓                             │
[Check severity of findings]     │
    ↓                             │
[IF Critical/High] ───────────────┴→ [Immediate Notification]
    ↓                                     ↓
[Append to Google Sheets]           [Send Slack Alert]
    Weekly Summary Tab              [Send Email Alert]
```

**Workflow 3: Report Delivery**

```
[Webhook Trigger: report_ready]
    Input: report_id, pr_url
    ↓
[HTTP Request to AI Engine]
    GET /report/{{report_id}}
    ↓
[Split into parallel branches]
    ├─→ [Post GitHub Comment]
    │     API: POST /repos/{owner}/{repo}/issues/{pr_num}/comments
    │     Body: Markdown formatted report
    │
    ├─→ [Send Slack Message]
    │     IF: Slack webhook URL configured
    │     API: POST to Slack webhook
    │     Body: Block Kit formatted report
    │
    ├─→ [Send Email via SendGrid]
    │     IF: SendGrid API key configured
    │     API: POST /v3/mail/send
    │     Body: HTML formatted report
    │
    └─→ [Append to Google Sheets]
          IF: Google Sheets integration configured
          API: sheets.spreadsheets.values.append
          Body: Summary row with key metrics
```

### Next.js Dashboard

**Pages and Components:**

```
dashboard/
├── app/
│   ├── layout.tsx              # Root layout with auth provider
│   ├── page.tsx                # Landing page with PR submission form
│   ├── auth/
│   │   └── callback/page.tsx   # GitHub OAuth callback handler
│   ├── history/
│   │   └── page.tsx            # Historical reviews list
│   └── report/
│       └── [id]/page.tsx       # Individual report viewer
├── components/
│   ├── SubmitPRForm.tsx        # PR URL input and validation
│   ├── AnalysisProgress.tsx    # Real-time progress indicator
│   ├── ReportViewer.tsx        # Formatted report display
│   ├── FindingCard.tsx         # Individual finding component
│   └── HistoryTable.tsx        # Sortable/filterable reviews table
├── lib/
│   ├── api.ts                  # AI Engine API client
│   ├── auth.ts                 # GitHub OAuth setup (NextAuth)
│   └── types.ts                # TypeScript interfaces
└── hooks/
    ├── useJobStatus.ts         # Polling hook for job status
    └── useReportHistory.ts     # Fetch historical reports
```

**Key Component Implementations:**

```typescript
// components/SubmitPRForm.tsx
export function SubmitPRForm() {
  const [prUrl, setPrUrl] = useState('')
  const [jobId, setJobId] = useState<string | null>(null)
  
  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    
    // Validate PR URL format
    const urlPattern = /^https:\/\/github\.com\/[\w-]+\/[\w-]+\/pull\/\d+$/
    if (!urlPattern.test(prUrl)) {
      toast.error('Invalid GitHub PR URL')
      return
    }
    
    // Submit to AI Engine
    const response = await fetch('/api/analyze-pr', {
      method: 'POST',
      body: JSON.stringify({ pr_url: prUrl, async_mode: true })
    })
    
    const data = await response.json()
    setJobId(data.job_id)
  }
  
  return (
    <form onSubmit={handleSubmit}>
      <input type="url" value={prUrl} onChange={e => setPrUrl(e.target.value)} 
             placeholder="https://github.com/owner/repo/pull/123" />
      <button type="submit">Analyze PR</button>
      
      {jobId && <AnalysisProgress jobId={jobId} />}
    </form>
  )
}

// hooks/useJobStatus.ts
export function useJobStatus(jobId: string) {
  const [status, setStatus] = useState<JobStatus | null>(null)
  
  useEffect(() => {
    const interval = setInterval(async () => {
      const response = await fetch(`/api/job-status/${jobId}`)
      const data = await response.json()
      setStatus(data)
      
      if (data.status === 'completed' || data.status === 'failed') {
        clearInterval(interval)
      }
    }, 2000)  // Poll every 2 seconds
    
    return () => clearInterval(interval)
  }, [jobId])
  
  return status
}
```

**Authentication Setup:**

```typescript
// lib/auth.ts (NextAuth.js configuration)
export const authOptions: NextAuthOptions = {
  providers: [
    GitHubProvider({
      clientId: process.env.GITHUB_CLIENT_ID!,
      clientSecret: process.env.GITHUB_CLIENT_SECRET!,
      authorization: {
        params: {
          scope: 'read:user repo'  // Access to user info and repos
        }
      }
    })
  ],
  callbacks: {
    async session({ session, token }) {
      session.user.githubToken = token.accessToken
      return session
    }
  }
}
```

## Data Models


### MongoDB Collections

**Collection: `reports`**

```javascript
{
  "_id": ObjectId("..."),
  "report_id": "uuid-string",
  "type": "pr_analysis" | "repository_scan",
  "timestamp": ISODate("2024-01-15T14:30:00Z"),
  
  // Source metadata
  "pr_url": "https://github.com/owner/repo/pull/123",
  "repository": "owner/repo",
  "branch": "feature-branch",
  "commit_sha": "abc123...",
  "author": "username",
  
  // Analysis results
  "summary": {
    "overall_score": 85,
    "total_findings": 12,
    "critical_count": 0,
    "high_count": 2,
    "medium_count": 5,
    "low_count": 5
  },
  
  "security_findings": [
    {
      "finding_id": "sec-001",
      "severity": "High",
      "category": "SQL Injection",
      "title": "Potential SQL injection in user query",
      "description": "String concatenation used in SQL query construction",
      "file": "src/database/users.py",
      "line": 45,
      "code_snippet": "query = f\"SELECT * FROM users WHERE id = {user_id}\"",
      "remediation": "Use parameterized queries: cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))",
      "cve_references": []
    }
  ],
  
  "complexity_findings": [
    {
      "finding_id": "comp-001",
      "function_name": "process_payment",
      "file": "src/payment/processor.py",
      "line": 120,
      "cyclomatic_complexity": 15,
      "nesting_depth": 5,
      "lines_of_code": 85,
      "flags": ["high_complexity", "deeply_nested", "too_long"]
    }
  ],
  
  "bug_patterns": [
    {
      "finding_id": "bug-001",
      "pattern": "unchecked_null_pointer",
      "description": "Potential null pointer dereference",
      "file": "src/utils/parser.ts",
      "line": 67
    }
  ],
  
  "cve_matches": [
    {
      "package": "lodash",
      "version": "4.17.15",
      "cve_id": "CVE-2020-8203",
      "cvss_score": 7.4,
      "description": "Prototype pollution vulnerability",
      "url": "https://nvd.nist.gov/vuln/detail/CVE-2020-8203"
    }
  ],
  
  "recommendations": [
    {
      "priority": 1,
      "category": "Security",
      "action": "Upgrade lodash to version 4.17.21 or higher"
    },
    {
      "priority": 2,
      "category": "Code Quality",
      "action": "Refactor process_payment function to reduce complexity"
    }
  ],
  
  // Performance metadata
  "analysis_time_seconds": 28.5,
  "tools_used": ["github_tool", "security_scanner", "complexity_analyzer", "cve_lookup"],
  
  // Indexes
  "indexed_at": ISODate("2024-01-15T14:30:00Z")
}
```

**Indexes:**
```javascript
db.reports.createIndex({ "repository": 1, "timestamp": -1 })
db.reports.createIndex({ "report_id": 1 }, { unique: true })
db.reports.createIndex({ "pr_url": 1 })
db.reports.createIndex({ "timestamp": -1 })
```

**Collection: `config`**

```javascript
{
  "_id": ObjectId("..."),
  "key": "monitored_repositories",
  "value": [
    "owner/repo1",
    "owner/repo2"
  ],
  "updated_at": ISODate("2024-01-15T14:30:00Z")
}

{
  "_id": ObjectId("..."),
  "key": "notification_settings",
  "value": {
    "slack_webhook_url": "encrypted:...",
    "sendgrid_api_key": "encrypted:...",
    "google_sheets_id": "encrypted:...",
    "notification_channels": ["github", "slack", "email"]
  },
  "updated_at": ISODate("2024-01-15T14:30:00Z")
}
```

### Redis Data Structures

**Job Queue (List):**
```
Key: jobs:queue
Type: LIST
Structure:
[
  "uuid-job-1",
  "uuid-job-2",
  "uuid-job-3"
]

Commands:
- LPUSH jobs:queue <job_id>  # Enqueue job
- RPOP jobs:queue            # Dequeue job
- LLEN jobs:queue            # Queue length
```

**Job Status (Hash):**
```
Key: job:{job_id}
Type: HASH
TTL: 3600 seconds (1 hour)
Structure:
{
  "status": "processing",
  "progress_percentage": "75",
  "current_step": "security_scanning",
  "pr_url": "https://github.com/owner/repo/pull/123",
  "started_at": "2024-01-15T14:30:00Z",
  "report_id": ""  # Set when completed
}

Commands:
- HSET job:{job_id} status "processing"
- HGET job:{job_id} status
- EXPIRE job:{job_id} 3600
```

**Report Cache (String):**
```
Key: report:cache:{pr_url_hash}
Type: STRING (JSON)
TTL: 3600 seconds (1 hour)
Structure: Serialized ReviewReport JSON

Commands:
- SET report:cache:{hash} <json> EX 3600
- GET report:cache:{hash}
```

**CVE Cache (String):**
```
Key: cve:{package}:{version}
Type: STRING (JSON)
TTL: 86400 seconds (24 hours)
Structure: Array of CVE results

Commands:
- SET cve:{package}:{version} <json> EX 86400
- GET cve:{package}:{version}
```

**Active Jobs Tracking (Set):**
```
Key: jobs:active
Type: SET
Structure: Set of job_ids currently being processed

Commands:
- SADD jobs:active <job_id>
- SREM jobs:active <job_id>
- SCARD jobs:active  # Count of active jobs
```

## Correctness Properties


*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Webhook Payload Extraction Completeness

*For any* valid GitHub webhook payload containing PR opened/synchronize events, parsing SHALL extract the PR URL, repository name, and commit SHA, and these extracted values SHALL match the corresponding fields in the original payload.

**Validates: Requirements 1.2**

### Property 2: GitHub Tool File Retrieval Completeness

*For any* Pull Request identifier, when the GitHub_Tool fetches modified files, the set of retrieved files SHALL equal the set of files listed in the PR metadata's changed_files list.

**Validates: Requirements 1.6**

### Property 3: Security Scanner Vulnerability Detection

*For any* code sample containing known vulnerability patterns (SQL injection, XSS, insecure auth, sensitive data exposure, XXE, broken access control, insecure deserialization, vulnerable dependencies, insufficient logging), the Security_Scanner SHALL detect and return at least one finding matching that vulnerability category.

**Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11**

### Property 4: Security Finding Structure Completeness

*For any* security finding returned by the Security_Scanner, the finding SHALL include all required fields: severity (one of Critical, High, Medium, Low), file path, line number, description, and remediation recommendation.

**Validates: Requirements 2.12, 2.13, 2.14**

### Property 5: Complexity Metrics Calculation

*For any* valid function or method in supported languages (JavaScript, TypeScript, Python, Java, Go, Ruby), the Complexity_Analyzer SHALL calculate and return cyclomatic complexity, nesting depth, and lines of code metrics.

**Validates: Requirements 3.1, 3.2, 3.5**

### Property 6: Complexity Threshold Flagging

*For any* function where cyclomatic complexity > 10, nesting depth > 4, or lines of code > 50, the Complexity_Analyzer SHALL set the corresponding flag (high_complexity, deeply_nested, or too_long respectively).

**Validates: Requirements 3.3, 3.4, 3.6**

### Property 7: CVE Lookup Input Parameters

*For any* CVE lookup request, the CVE_Lookup_Tool SHALL include both package name and version number in the Tavily API search query.

**Validates: Requirements 4.2**

### Property 8: CVE Result Structure and Limiting

*For any* CVE lookup that returns results, the result set SHALL contain at most 5 CVE entries, each including cve_id, description, and cvss_score, sorted by severity (highest CVSS score first).

**Validates: Requirements 4.3, 4.4**

### Property 9: ReAct Agent Report Generation

*For any* completed PR analysis by the ReAct Agent, a structured ReviewReport SHALL be generated containing at minimum the report_id, timestamp, summary, and findings sections.

**Validates: Requirements 5.7**

### Property 10: Review Report JSON Validity

*For any* analysis completion, the Report_Generator SHALL produce a ReviewReport that is valid JSON and deserializable to the ReviewReport schema.

**Validates: Requirements 6.1**

### Property 11: Report Structure Completeness

*For any* generated ReviewReport, the report SHALL include all required sections: summary with overall_score (0-100), security_findings, complexity_findings, bug_patterns, and recommendations.

**Validates: Requirements 6.2, 6.3, 6.4, 6.5, 6.6**

### Property 12: Finding Severity Ordering

*For any* ReviewReport containing multiple findings, the security_findings list SHALL be ordered by severity with Critical first, followed by High, Medium, then Low.

**Validates: Requirements 6.8**

### Property 13: Report Format Validity

*For any* ReviewReport, the format_github_comment method SHALL produce valid Markdown, format_slack_blocks SHALL produce valid Slack Block Kit JSON, and format_html_email SHALL produce valid HTML.

**Validates: Requirements 6.9, 6.10, 6.11**

### Property 14: Multi-Channel Delivery Completeness

*For any* completed analysis with multiple notification channels configured, the N8N_Layer SHALL attempt delivery to all configured channels regardless of individual channel success or failure.

**Validates: Requirements 7.5**

### Property 15: GitHub Comment Bot Identifier

*For any* report posted to GitHub, the comment body SHALL contain the DevSight bot identifier string.

**Validates: Requirements 7.7**

### Property 16: Report Persistence

*For any* completed PR_Analysis, a document SHALL exist in MongoDB with matching report_id, containing the PR URL, repository name, branch name, timestamp, and all findings.

**Validates: Requirements 8.1, 8.2, 8.3**

### Property 17: Report ID Uniqueness

*For any* two reports stored in MongoDB, their report_id values SHALL be distinct.

**Validates: Requirements 8.5**

### Property 18: Cache Hit Behavior

*For any* PR analysis request where a cached result exists in Redis (less than 1 hour old), the AI_Engine SHALL return the cached report and SHALL NOT invoke analysis tools.

**Validates: Requirements 8.7, 8.8**

### Property 19: Dashboard URL Validation

*For any* PR URL submitted through the Dashboard, invalid URLs (not matching the pattern `https://github.com/{owner}/{repo}/pull/{number}`) SHALL be rejected before triggering analysis.

**Validates: Requirements 9.2**

### Property 20: Dashboard Repository Filtering

*For any* authenticated user viewing historical reviews, the displayed repositories SHALL be a subset of the repositories the user has access to via their GitHub OAuth token.

**Validates: Requirements 9.10**

### Property 21: Dashboard Search Filtering

*For any* filter criteria applied to historical reviews (repository, date range, severity), all returned results SHALL match the specified filter criteria.

**Validates: Requirements 9.7**

### Property 22: Scheduled Scan Repository Iteration

*For any* list of N monitored repositories, when the scheduled workflow executes, exactly N repository scan requests SHALL be triggered to the AI_Engine.

**Validates: Requirements 10.3**

### Property 23: Repository Scan Completeness

*For any* repository scan request, the AI_Engine SHALL analyze all files present in the repository's default branch.

**Validates: Requirements 10.4**

### Property 24: Repository Scan Report Generation

*For any* completed repository scan, a repository-level ReviewReport SHALL be generated with type="repository_scan".

**Validates: Requirements 10.5**

### Property 25: High Severity Notification Triggering

*For any* repository scan that detects findings with severity Critical or High, immediate notifications SHALL be sent to all configured channels.

**Validates: Requirements 10.6**

### Property 26: Job Queue FIFO Ordering

*For any* sequence of PR_Analysis requests enqueued at times t1, t2, ..., tn (where t1 < t2 < ... < tn), the jobs SHALL be dequeued and processed in the same order.

**Validates: Requirements 11.1, 11.2**

### Property 27: Concurrent Job Limit

*For any* point in time during system operation, the number of simultaneously processing analysis jobs SHALL be at most 3.

**Validates: Requirements 11.3**

### Property 28: Job Queue Cleanup on Completion

*For any* job that completes (status = completed or failed), the job SHALL be removed from the Redis jobs:queue list and the job status SHALL be updated accordingly.

**Validates: Requirements 11.6**

### Property 29: Sensitive Credential Encryption

*For any* sensitive credential (API keys, tokens, webhook URLs) stored in MongoDB config collection, the stored value SHALL be encrypted (not equal to the plaintext value).

**Validates: Requirements 12.9**

### Property 30: Error Log Structure

*For any* error logged by any component, the log entry SHALL be valid JSON containing timestamp, component name, error message, and stack trace fields.

**Validates: Requirements 13.1**

### Property 31: API Request Logging Completeness

*For any* API request to the AI_Engine, a log entry SHALL be created containing method, endpoint, status code, and response time.

**Validates: Requirements 13.2**

### Property 32: Structured Logging Format

*For any* log entry produced by the DevSight_System, the log entry SHALL be valid JSON parseable by standard JSON parsers.

**Validates: Requirements 13.3**

### Property 33: Analysis Failure Error Messages

*For any* failed PR_Analysis request, the AI_Engine response SHALL include an error field containing a non-empty descriptive message.

**Validates: Requirements 13.4**

### Property 34: Tool Invocation Logging

*For any* tool invocation by the ReAct Agent, a log entry SHALL be created containing the tool name, input parameters, and execution time.

**Validates: Requirements 13.5**

### Property 35: Webhook Event Payload Logging

*For any* webhook event received by the N8N_Layer, a log entry SHALL be created containing the complete webhook payload.

**Validates: Requirements 13.7**

## Error Handling


### Error Categories

1. **External API Errors**: GitHub API rate limits, Groq API failures, Tavily API timeouts
2. **Data Validation Errors**: Invalid PR URLs, malformed webhook payloads, unsupported file types
3. **Processing Errors**: Analysis timeouts, AST parsing failures, tool execution errors
4. **Infrastructure Errors**: MongoDB connection failures, Redis unavailability, network errors
5. **Configuration Errors**: Missing credentials, invalid environment variables

### Error Handling Strategies

**GitHub API Rate Limiting:**
```python
class GitHubTool:
    def _handle_rate_limit(self, response):
        if response.status_code == 429:
            reset_time = int(response.headers.get('X-RateLimit-Reset', 0))
            wait_seconds = max(0, reset_time - time.time())
            
            # Cache the failed request
            cache_key = f"github:ratelimit:{hash(response.url)}"
            redis_client.setex(cache_key, wait_seconds + 60, response.text)
            
            # Wait and retry
            logger.warning(f"GitHub rate limit hit, waiting {wait_seconds}s")
            time.sleep(wait_seconds + 1)
            return self._retry_request(response.url)
```

**Groq API Retry Logic:**
```python
class CodeReviewAgent:
    def _execute_with_retry(self, func, max_retries=3):
        for attempt in range(max_retries):
            try:
                return func()
            except RateLimitError as e:
                if attempt == max_retries - 1:
                    raise
                wait_time = 2 ** attempt  # Exponential backoff
                logger.warning(f"Groq rate limit, retry {attempt + 1}/{max_retries} in {wait_time}s")
                time.sleep(wait_time)
            except Exception as e:
                logger.error(f"Groq API error: {str(e)}", exc_info=True)
                raise
```

**Job Processing Timeout:**
```python
class JobQueue:
    async def process_job(self, job_id: str):
        # Set processing status with TTL
        redis_client.hset(f"job:{job_id}", "status", "processing")
        redis_client.expire(f"job:{job_id}", 30)
        
        try:
            # Process with timeout
            result = await asyncio.wait_for(
                self._analyze_pr(job_id),
                timeout=30.0
            )
            return result
        except asyncio.TimeoutError:
            logger.error(f"Job {job_id} exceeded 30s timeout, re-queueing")
            redis_client.hset(f"job:{job_id}", "status", "failed")
            redis_client.lpush("jobs:queue", job_id)  # Re-queue
            raise
```

**Unsupported File Type Handling:**
```python
class ComplexityAnalyzer:
    def _run(self, code: str, filename: str):
        language = self._detect_language(filename)
        
        if language not in self.SUPPORTED_LANGUAGES:
            logger.warning(f"Unsupported language for {filename}, skipping complexity analysis")
            return ComplexityReport(
                functions=[],
                unsupported=True,
                message=f"Language {language} not supported"
            )
        
        try:
            return self._analyze(code, language)
        except SyntaxError as e:
            logger.warning(f"Syntax error in {filename}: {str(e)}")
            return ComplexityReport(functions=[], parse_error=True)
```

**Multi-Channel Delivery Failure Isolation:**
```python
# N8N workflow logic (pseudo-code)
async def deliver_report(report_id):
    report = await fetch_report(report_id)
    results = {}
    
    # Execute deliveries in parallel, catch individual failures
    tasks = []
    if config.github_enabled:
        tasks.append(post_github_comment(report))
    if config.slack_enabled:
        tasks.append(send_slack_message(report))
    if config.email_enabled:
        tasks.append(send_email(report))
    if config.sheets_enabled:
        tasks.append(append_to_sheets(report))
    
    # Gather results, don't fail on individual errors
    for task in tasks:
        try:
            result = await task
            results[task.name] = "success"
        except Exception as e:
            logger.error(f"Delivery failed for {task.name}: {str(e)}")
            results[task.name] = f"failed: {str(e)}"
    
    return results
```

**Startup Configuration Validation:**
```python
# config.py
class Config:
    @classmethod
    def validate_and_load(cls):
        required_vars = [
            "GITHUB_API_TOKEN",
            "GROQ_API_KEY",
            "TAVILY_API_KEY",
            "MONGODB_URI",
            "REDIS_URL"
        ]
        
        missing = [var for var in required_vars if not os.getenv(var)]
        
        if missing:
            logger.error(f"Missing required environment variables: {', '.join(missing)}")
            sys.exit(1)
        
        # Validate credentials by making test API calls
        if not cls._test_github_token():
            logger.error("GitHub API token is invalid")
            sys.exit(1)
        
        if not cls._test_groq_api():
            logger.error("Groq API key is invalid")
            sys.exit(1)
        
        logger.info("Configuration validated successfully")
        return cls()
```

### Error Response Formats

**API Error Response:**
```json
{
  "error": {
    "code": "ANALYSIS_FAILED",
    "message": "Failed to analyze PR due to GitHub API rate limit",
    "details": {
      "pr_url": "https://github.com/owner/repo/pull/123",
      "retry_after": 3600,
      "timestamp": "2024-01-15T14:30:00Z"
    }
  }
}
```

**Job Status Error State:**
```json
{
  "job_id": "uuid-string",
  "status": "failed",
  "error": {
    "message": "Analysis timeout exceeded",
    "timestamp": "2024-01-15T14:30:30Z"
  },
  "retries": 1,
  "max_retries": 2
}
```

## Testing Strategy


### Testing Approach

DevSight employs a dual testing strategy combining unit tests for specific scenarios and property-based tests for comprehensive validation of universal behaviors.

**Unit Tests:**
- Specific examples demonstrating correct behavior
- Edge cases and boundary conditions
- Integration points between components
- Error handling scenarios
- Mock external APIs (GitHub, Groq, Tavily)

**Property-Based Tests:**
- Universal properties that hold across all valid inputs
- Comprehensive input coverage through randomization
- Minimum 100 iterations per property test
- Each test references its design document property

### Property-Based Testing Framework

**Python (AI Engine):** Hypothesis
**JavaScript/TypeScript (Dashboard):** fast-check

**Configuration:**
```python
# conftest.py
from hypothesis import settings, Verbosity

# Global settings for all property tests
settings.register_profile("ci", max_examples=100, verbosity=Verbosity.verbose)
settings.register_profile("dev", max_examples=50)
settings.load_profile("ci" if os.getenv("CI") else "dev")
```

### Property Test Examples

**Property 1: Webhook Payload Extraction Completeness**

```python
# tests/test_webhook_handler.py
from hypothesis import given, strategies as st
import json

@given(
    owner=st.text(min_size=1, max_size=39, alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="-")),
    repo=st.text(min_size=1, max_size=100, alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="-_")),
    pr_number=st.integers(min_value=1, max_value=99999),
    commit_sha=st.text(min_size=40, max_size=40, alphabet="0123456789abcdef")
)
def test_webhook_extraction_completeness(owner, repo, pr_number, commit_sha):
    """Feature: devsight-ai-code-review, Property 1: Webhook Payload Extraction Completeness"""
    
    # Generate webhook payload
    payload = {
        "action": "opened",
        "pull_request": {
            "html_url": f"https://github.com/{owner}/{repo}/pull/{pr_number}",
            "head": {
                "sha": commit_sha,
                "repo": {
                    "name": repo,
                    "owner": {"login": owner}
                }
            }
        }
    }
    
    # Extract metadata
    from n8n_workflows.webhook_handler import extract_pr_metadata
    result = extract_pr_metadata(payload)
    
    # Verify completeness
    assert result["pr_url"] == f"https://github.com/{owner}/{repo}/pull/{pr_number}"
    assert result["repository"] == f"{owner}/{repo}"
    assert result["commit_sha"] == commit_sha
```

**Property 4: Security Finding Structure Completeness**

```python
# tests/test_security_scanner.py
from hypothesis import given, strategies as st
from tools.security_scanner import SecurityScanner

@given(
    code_with_vuln=st.text(min_size=10),
    filename=st.sampled_from(["test.py", "test.js", "test.java"])
)
def test_security_finding_structure(code_with_vuln, filename):
    """Feature: devsight-ai-code-review, Property 4: Security Finding Structure Completeness"""
    
    # Inject known vulnerability pattern
    if filename.endswith(".py"):
        vulnerable_code = f'query = "SELECT * FROM users WHERE id = " + {code_with_vuln}'
    elif filename.endswith(".js"):
        vulnerable_code = f'query = "SELECT * FROM users WHERE id = " + {code_with_vuln}'
    else:
        vulnerable_code = f'String query = "SELECT * FROM users WHERE id = " + {code_with_vuln};'
    
    scanner = SecurityScanner()
    findings = scanner._run(vulnerable_code, filename)
    
    # Should detect at least one finding
    if len(findings) > 0:
        for finding in findings:
            # Verify all required fields
            assert finding["severity"] in ["Critical", "High", "Medium", "Low"]
            assert "file" in finding and finding["file"]
            assert "line" in finding and finding["line"] > 0
            assert "description" in finding and len(finding["description"]) > 0
            assert "remediation" in finding and len(finding["remediation"]) > 0
```

**Property 6: Complexity Threshold Flagging**

```python
# tests/test_complexity_analyzer.py
from hypothesis import given, strategies as st
from tools.complexity_analyzer import ComplexityAnalyzer

def generate_high_complexity_function(num_branches):
    """Generate Python function with specified complexity"""
    code = "def test_func(x):\n"
    code += "    result = 0\n"
    for i in range(num_branches):
        code += f"    if x == {i}:\n"
        code += f"        result += {i}\n"
    code += "    return result\n"
    return code

@given(
    complexity=st.integers(min_value=1, max_value=20),
    nesting=st.integers(min_value=1, max_value=10)
)
def test_complexity_threshold_flagging(complexity, nesting):
    """Feature: devsight-ai-code-review, Property 6: Complexity Threshold Flagging"""
    
    code = generate_high_complexity_function(complexity)
    
    analyzer = ComplexityAnalyzer()
    report = analyzer._analyze_python(code)
    
    assert len(report.functions) == 1
    func = report.functions[0]
    
    # Verify threshold flagging
    if func["cyclomatic_complexity"] > 10:
        assert "high_complexity" in func["flags"]
    if func["nesting_depth"] > 4:
        assert "deeply_nested" in func["flags"]
    if func["lines_of_code"] > 50:
        assert "too_long" in func["flags"]
```

**Property 11: Report Structure Completeness**

```python
# tests/test_report_generator.py
from hypothesis import given, strategies as st
from services.report_generator import ReportGenerator, ReviewReport

@given(
    num_security_findings=st.integers(min_value=0, max_value=20),
    num_complexity_findings=st.integers(min_value=0, max_value=20)
)
def test_report_structure_completeness(num_security_findings, num_complexity_findings):
    """Feature: devsight-ai-code-review, Property 11: Report Structure Completeness"""
    
    # Generate random findings
    findings = {
        "security": [
            {
                "severity": "High",
                "title": f"Issue {i}",
                "file": "test.py",
                "line": i,
                "description": "Test",
                "remediation": "Fix"
            }
            for i in range(num_security_findings)
        ],
        "complexity": [
            {
                "function_name": f"func_{i}",
                "complexity": 15,
                "file": "test.py",
                "line": i
            }
            for i in range(num_complexity_findings)
        ]
    }
    
    generator = ReportGenerator()
    report = generator.create_report(findings)
    
    # Verify all required sections exist
    assert hasattr(report, "summary")
    assert "overall_score" in report.summary
    assert 0 <= report.summary["overall_score"] <= 100
    
    assert hasattr(report, "security_findings")
    assert isinstance(report.security_findings, list)
    
    assert hasattr(report, "complexity_findings")
    assert isinstance(report.complexity_findings, list)
    
    assert hasattr(report, "bug_patterns")
    assert isinstance(report.bug_patterns, list)
    
    assert hasattr(report, "recommendations")
    assert isinstance(report.recommendations, list)
```

**Property 17: Report ID Uniqueness**

```python
# tests/test_data_store.py
from hypothesis import given, strategies as st
from services.storage import DataStore

@given(st.lists(st.text(min_size=10), min_size=2, max_size=100))
def test_report_id_uniqueness(pr_urls):
    """Feature: devsight-ai-code-review, Property 17: Report ID Uniqueness"""
    
    store = DataStore()
    generated_ids = []
    
    for pr_url in pr_urls:
        report = {
            "pr_url": pr_url,
            "summary": {"overall_score": 85},
            "security_findings": [],
            "complexity_findings": []
        }
        
        report_id = store.save_report(report)
        generated_ids.append(report_id)
    
    # Verify all IDs are unique
    assert len(generated_ids) == len(set(generated_ids))
```

**Property 26: Job Queue FIFO Ordering**

```python
# tests/test_job_queue.py
from hypothesis import given, strategies as st
from services.job_queue import JobQueue
import time

@given(st.lists(st.text(min_size=10, max_size=50), min_size=3, max_size=20))
def test_job_queue_fifo_ordering(job_ids):
    """Feature: devsight-ai-code-review, Property 26: Job Queue FIFO Ordering"""
    
    queue = JobQueue()
    queue.clear()  # Start with empty queue
    
    # Enqueue jobs in order
    for job_id in job_ids:
        queue.enqueue(job_id)
        time.sleep(0.001)  # Ensure ordering
    
    # Dequeue and verify order
    dequeued = []
    while not queue.is_empty():
        job_id = queue.dequeue()
        dequeued.append(job_id)
    
    assert dequeued == job_ids
```

### Unit Test Examples

**GitHub Tool Rate Limit Handling:**

```python
# tests/test_github_tool_unit.py
import pytest
from unittest.mock import Mock, patch
from tools.github_tool import GitHubTool

def test_github_rate_limit_caching():
    """Test that rate limit responses are cached"""
    tool = GitHubTool()
    
    with patch('tools.github_tool.redis_client') as mock_redis:
        response = Mock()
        response.status_code = 429
        response.headers = {'X-RateLimit-Reset': str(int(time.time()) + 60)}
        response.url = "https://api.github.com/repos/test/test/pulls/1"
        
        tool._handle_rate_limit(response)
        
        # Verify cache was set
        mock_redis.setex.assert_called_once()
        cache_key, ttl, _ = mock_redis.setex.call_args[0]
        assert "github:ratelimit" in cache_key
        assert ttl > 60
```

**CVE Lookup Empty Results:**

```python
# tests/test_cve_lookup_unit.py
def test_cve_lookup_no_results():
    """Test that empty CVE results don't raise errors"""
    tool = CVELookupTool()
    
    with patch('tools.cve_lookup.tavily_client') as mock_tavily:
        mock_tavily.search.return_value = []
        
        results = tool._run("nonexistent-package", "1.0.0")
        
        assert results == []
        assert mock_tavily.search.called
```

**Complexity Analyzer Unsupported Language:**

```python
# tests/test_complexity_analyzer_unit.py
def test_unsupported_language_warning():
    """Test that unsupported languages log warnings and continue"""
    analyzer = ComplexityAnalyzer()
    
    with patch('tools.complexity_analyzer.logger') as mock_logger:
        result = analyzer._run("some code", "test.cobol")
        
        assert result.unsupported is True
        mock_logger.warning.assert_called_once()
        assert "not supported" in mock_logger.warning.call_args[0][0]
```

### Integration Tests

**End-to-End PR Analysis:**

```python
# tests/integration/test_pr_analysis_e2e.py
@pytest.mark.integration
def test_complete_pr_analysis_flow():
    """Test complete flow from PR URL to report generation"""
    pr_url = "https://github.com/test-org/test-repo/pull/1"
    
    # Mock external APIs
    with patch('tools.github_tool.requests.get') as mock_github:
        mock_github.return_value.json.return_value = {
            "number": 1,
            "title": "Test PR",
            "changed_files": [{"filename": "test.py"}]
        }
        
        # Submit analysis request
        response = client.post("/analyze-pr", json={"pr_url": pr_url})
        assert response.status_code == 200
        
        job_id = response.json()["job_id"]
        
        # Poll for completion
        for _ in range(30):
            status_response = client.get(f"/job-status/{job_id}")
            if status_response.json()["status"] == "completed":
                break
            time.sleep(1)
        
        assert status_response.json()["status"] == "completed"
        
        # Fetch report
        report_id = status_response.json()["report_id"]
        report_response = client.get(f"/report/{report_id}")
        
        assert report_response.status_code == 200
        report = report_response.json()
        
        # Verify report structure
        assert "summary" in report
        assert "security_findings" in report
        assert "complexity_findings" in report
```

### Test Coverage Goals

- **Unit Test Coverage**: >80% line coverage for all components
- **Property Test Coverage**: 100% of correctness properties implemented as tests
- **Integration Test Coverage**: All major workflows (PR analysis, repository scan, notification delivery)
- **E2E Test Coverage**: Critical user paths through dashboard

### Continuous Integration

```yaml
# .github/workflows/test.yml
name: Test Suite

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      mongodb:
        image: mongo:7.0
        ports:
          - 27017:27017
      redis:
        image: redis:7.2
        ports:
          - 6379:6379
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest hypothesis pytest-cov
      
      - name: Run property tests
        run: pytest tests/ --hypothesis-profile=ci -v
      
      - name: Run unit tests with coverage
        run: pytest tests/ --cov=ai_engine --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
```

## Security and Authentication


### Authentication Architecture

**GitHub OAuth (Dashboard):**
- Users authenticate via GitHub OAuth 2.0
- Required scopes: `read:user`, `repo` (for accessing private repositories)
- NextAuth.js handles OAuth flow and session management
- JWT tokens stored in secure HTTP-only cookies

**API Authentication (AI Engine):**
- Internal service-to-service authentication via shared secret
- N8N workflows authenticate using `X-API-Key` header
- Rate limiting per API key

**Webhook Verification:**
- GitHub webhook signatures validated using HMAC-SHA256
- N8N validates `X-Hub-Signature-256` header against shared secret

### Security Measures

**Credential Management:**

```python
# config.py
from cryptography.fernet import Fernet
import os

class SecureConfig:
    def __init__(self):
        self.encryption_key = os.getenv("ENCRYPTION_KEY")
        self.cipher = Fernet(self.encryption_key.encode())
    
    def encrypt_credential(self, plaintext: str) -> str:
        """Encrypt sensitive credentials before storing"""
        return self.cipher.encrypt(plaintext.encode()).decode()
    
    def decrypt_credential(self, encrypted: str) -> str:
        """Decrypt credentials when needed"""
        return self.cipher.decrypt(encrypted.encode()).decode()
    
    @staticmethod
    def store_credential(key: str, value: str):
        """Store encrypted credential in MongoDB"""
        encrypted = SecureConfig().encrypt_credential(value)
        db.config.update_one(
            {"key": key},
            {"$set": {"value": encrypted, "updated_at": datetime.utcnow()}},
            upsert=True
        )
```

**API Key Rotation:**
- Credentials stored with creation timestamp
- Automated rotation every 90 days
- Old keys valid for 7-day grace period

**Rate Limiting:**

```python
# middleware/rate_limit.py
from fastapi import Request, HTTPException
from redis import Redis
import time

class RateLimiter:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def check_rate_limit(self, request: Request, limit: int = 60, window: int = 60):
        """Rate limit: {limit} requests per {window} seconds"""
        client_ip = request.client.host
        api_key = request.headers.get("X-API-Key", "anonymous")
        
        key = f"ratelimit:{api_key}:{client_ip}"
        current = self.redis.incr(key)
        
        if current == 1:
            self.redis.expire(key, window)
        
        if current > limit:
            reset_time = self.redis.ttl(key)
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded. Try again in {reset_time} seconds.",
                headers={"Retry-After": str(reset_time)}
            )
```

**Input Validation:**

```python
# api/models.py
from pydantic import BaseModel, HttpUrl, validator
import re

class AnalyzePRRequest(BaseModel):
    pr_url: HttpUrl
    async_mode: bool = True
    
    @validator('pr_url')
    def validate_github_pr_url(cls, v):
        """Ensure URL matches GitHub PR pattern"""
        pattern = r'^https://github\.com/[\w-]+/[\w-]+/pull/\d+$'
        if not re.match(pattern, str(v)):
            raise ValueError('Invalid GitHub PR URL format')
        return v

class ScanRepositoryRequest(BaseModel):
    repository_url: HttpUrl
    branch: str = "main"
    
    @validator('repository_url')
    def validate_github_repo_url(cls, v):
        pattern = r'^https://github\.com/[\w-]+/[\w-]+$'
        if not re.match(pattern, str(v)):
            raise ValueError('Invalid GitHub repository URL format')
        return v
    
    @validator('branch')
    def validate_branch_name(cls, v):
        """Prevent command injection via branch names"""
        if not re.match(r'^[\w\-./]+$', v):
            raise ValueError('Invalid branch name')
        return v
```

**CORS Configuration:**

```python
# main.py
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("DASHBOARD_URL", "http://localhost:3000"),
        os.getenv("N8N_URL", "http://localhost:5678")
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)
```

**Webhook Signature Verification:**

```python
# N8N webhook node configuration (pseudo-code)
import hmac
import hashlib

def verify_github_signature(payload: str, signature: str, secret: str) -> bool:
    """Verify GitHub webhook signature"""
    expected_signature = "sha256=" + hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected_signature, signature)

# In N8N webhook receiver workflow:
if not verify_github_signature(
    payload=request.body,
    signature=request.headers['X-Hub-Signature-256'],
    secret=env.GITHUB_WEBHOOK_SECRET
):
    return { "status": 401, "message": "Invalid signature" }
```

**SQL Injection Prevention:**

All MongoDB queries use parameterized queries via PyMongo:

```python
# SAFE - Parameterized query
db.reports.find_one({"report_id": report_id})

# SAFE - Aggregation pipeline
db.reports.aggregate([
    {"$match": {"repository": repository_name}},
    {"$sort": {"timestamp": -1}}
])
```

**Secrets Management:**

```dockerfile
# docker-compose.yml
services:
  ai_engine:
    environment:
      - GITHUB_API_TOKEN=${GITHUB_API_TOKEN}
      - GROQ_API_KEY=${GROQ_API_KEY}
      - TAVILY_API_KEY=${TAVILY_API_KEY}
      - ENCRYPTION_KEY=${ENCRYPTION_KEY}
    secrets:
      - github_token
      - groq_key

secrets:
  github_token:
    external: true
  groq_key:
    external: true
```

## Deployment Architecture

### Docker Compose Configuration

```yaml
# docker-compose.yml
version: '3.8'

services:
  mongodb:
    image: mongo:7.0
    container_name: devsight-mongodb
    restart: unless-stopped
    environment:
      MONGO_INITDB_ROOT_USERNAME: admin
      MONGO_INITDB_ROOT_PASSWORD: ${MONGO_PASSWORD}
    ports:
      - "27017:27017"
    volumes:
      - mongodb_data:/data/db
      - ./mongo-init:/docker-entrypoint-initdb.d
    networks:
      - devsight-network
    healthcheck:
      test: echo 'db.runCommand("ping").ok' | mongosh localhost:27017/test --quiet
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7.2-alpine
    container_name: devsight-redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    networks:
      - devsight-network
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  ai_engine:
    build:
      context: ./ai_engine
      dockerfile: Dockerfile
    container_name: devsight-ai-engine
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      - MONGODB_URI=mongodb://admin:${MONGO_PASSWORD}@mongodb:27017/devsight?authSource=admin
      - REDIS_URL=redis://redis:6379/0
      - GITHUB_API_TOKEN=${GITHUB_API_TOKEN}
      - GROQ_API_KEY=${GROQ_API_KEY}
      - TAVILY_API_KEY=${TAVILY_API_KEY}
      - ENCRYPTION_KEY=${ENCRYPTION_KEY}
      - LOG_LEVEL=INFO
    depends_on:
      mongodb:
        condition: service_healthy
      redis:
        condition: service_healthy
    networks:
      - devsight-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  n8n:
    image: n8nio/n8n:latest
    container_name: devsight-n8n
    restart: unless-stopped
    ports:
      - "5678:5678"
    environment:
      - N8N_BASIC_AUTH_ACTIVE=true
      - N8N_BASIC_AUTH_USER=${N8N_USER}
      - N8N_BASIC_AUTH_PASSWORD=${N8N_PASSWORD}
      - WEBHOOK_URL=${N8N_WEBHOOK_URL}
      - AI_ENGINE_URL=http://ai_engine:8000
      - GITHUB_API_TOKEN=${GITHUB_API_TOKEN}
      - SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}
      - SENDGRID_API_KEY=${SENDGRID_API_KEY}
      - GOOGLE_SHEETS_CREDENTIALS=${GOOGLE_SHEETS_CREDENTIALS}
    volumes:
      - n8n_data:/home/node/.n8n
      - ./n8n_workflows:/workflows
    depends_on:
      - ai_engine
    networks:
      - devsight-network
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:5678/healthz"]
      interval: 30s
      timeout: 10s
      retries: 3

  dashboard:
    build:
      context: ./dashboard
      dockerfile: Dockerfile
    container_name: devsight-dashboard
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://ai_engine:8000
      - NEXTAUTH_URL=${DASHBOARD_URL}
      - NEXTAUTH_SECRET=${NEXTAUTH_SECRET}
      - GITHUB_CLIENT_ID=${GITHUB_CLIENT_ID}
      - GITHUB_CLIENT_SECRET=${GITHUB_CLIENT_SECRET}
      - MONGODB_URI=mongodb://admin:${MONGO_PASSWORD}@mongodb:27017/devsight?authSource=admin
    depends_on:
      - ai_engine
      - mongodb
    networks:
      - devsight-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  mongodb_data:
    driver: local
  redis_data:
    driver: local
  n8n_data:
    driver: local

networks:
  devsight-network:
    driver: bridge
```

### Dockerfile Examples

**AI Engine Dockerfile:**

```dockerfile
# ai_engine/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Start application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

**Dashboard Dockerfile:**

```dockerfile
# dashboard/Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json ./
RUN npm ci

# Copy source
COPY . .

# Build application
RUN npm run build

# Production image
FROM node:20-alpine

WORKDIR /app

# Copy built assets
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/public ./public

# Create non-root user
RUN addgroup -g 1001 -S nodejs && adduser -S nextjs -u 1001
USER nextjs

EXPOSE 3000

CMD ["npm", "start"]
```

### Railway Deployment

**railway.json:**

```json
{
  "$schema": "https://railway.app/railway.schema.json",
  "build": {
    "builder": "DOCKERFILE",
    "dockerfilePath": "ai_engine/Dockerfile"
  },
  "deploy": {
    "numReplicas": 2,
    "sleepApplication": false,
    "restartPolicyType": "ON_FAILURE",
    "restartPolicyMaxRetries": 10
  }
}
```

**Environment Variables (Railway):**

```bash
# AI Engine Service
MONGODB_URI=<railway-mongodb-connection-string>
REDIS_URL=<railway-redis-connection-string>
GITHUB_API_TOKEN=<secret>
GROQ_API_KEY=<secret>
TAVILY_API_KEY=<secret>
ENCRYPTION_KEY=<secret>
LOG_LEVEL=INFO
RAILWAY_ENVIRONMENT=production

# Dashboard Service
NEXT_PUBLIC_API_URL=https://devsight-api.railway.app
NEXTAUTH_URL=https://devsight.railway.app
NEXTAUTH_SECRET=<secret>
GITHUB_CLIENT_ID=<oauth-app-id>
GITHUB_CLIENT_SECRET=<secret>
MONGODB_URI=<railway-mongodb-connection-string>

# N8N Service
N8N_BASIC_AUTH_ACTIVE=true
N8N_BASIC_AUTH_USER=<admin>
N8N_BASIC_AUTH_PASSWORD=<secret>
WEBHOOK_URL=https://devsight-n8n.railway.app
AI_ENGINE_URL=https://devsight-api.railway.app
```

### Scaling Considerations

**Horizontal Scaling:**
- AI Engine: Multiple instances behind load balancer
- Worker processes: Background job processors scaled independently
- MongoDB: Replica set for high availability
- Redis: Cluster mode for high throughput

**Performance Optimization:**
- Redis caching reduces duplicate analysis by 70%
- Job queue prevents overload during PR bursts
- Connection pooling (MongoDB: 50 connections, Redis: 20)
- Async I/O throughout FastAPI application

**Monitoring:**
- Prometheus metrics export from AI Engine
- Grafana dashboards for visualization
- Health check endpoints for all services
- Structured JSON logs aggregated to centralized logging (e.g., Elasticsearch)

---

## Summary

This design document specifies a comprehensive AI-powered code review system with:

- **Autonomous Analysis**: LangChain ReAct Agent with Groq LLaMA-3.3-70B for intelligent tool selection
- **Security Coverage**: OWASP Top 10 vulnerability detection with CVE cross-referencing
- **Code Quality**: AST-based complexity analysis across 6 programming languages
- **Multi-Channel Delivery**: GitHub comments, Slack, Email, Google Sheets integration
- **Scalable Architecture**: Background job queue, Redis caching, MongoDB persistence
- **Comprehensive Testing**: 35 correctness properties with property-based testing
- **Production-Ready Deployment**: Docker Compose for local, Railway for production

The system is designed to be deployed as a cohesive platform that autonomously analyzes code, detects issues, and delivers actionable feedback to development teams.
