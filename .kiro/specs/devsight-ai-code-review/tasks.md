# Implementation Plan: DevSight AI Code Review System

## Overview

This implementation plan breaks down the DevSight AI Code Review system into discrete coding tasks organized by component. The system consists of an AI Engine (FastAPI backend with LangChain ReAct Agent), N8N workflow automation, a Next.js dashboard, and supporting infrastructure (MongoDB, Redis). Tasks are structured to build incrementally, with early integration and validation checkpoints.

## Tasks

- [x] 1. Project Setup and Infrastructure
  - Create project directory structure with ai_engine/, dashboard/, n8n_workflows/, and tests/ directories
  - Set up Python virtual environment and install core dependencies (FastAPI, LangChain, PyMongo, Redis)
  - Create docker-compose.yml for local development with MongoDB, Redis, N8N, AI Engine, and Dashboard services
  - Set up environment variable configuration using .env file and config.py module
  - Initialize MongoDB with required indexes for reports collection
  - _Requirements: 12.1, 12.2, 12.3, 12.4, 14.1, 14.2, 14.3_

- [x] 2. AI Engine Core API Structure
  - [x] 2.1 Create FastAPI application with health check endpoint
    - Implement main.py with FastAPI app initialization
    - Add /health endpoint returning MongoDB, Redis, and Groq API connectivity status
    - Configure CORS middleware for Dashboard and N8N origins
    - Add structured JSON logging setup
    - _Requirements: 14.4, 14.9, 12.7, 13.3_

  - [x] 2.2 Define Pydantic models for API requests and responses
    - Create api/models.py with AnalyzePRRequest, ScanRepositoryRequest models
    - Add PR URL and repository URL validators with regex pattern matching
    - Define JobStatusResponse, ReviewReport, and ErrorResponse models
    - _Requirements: 9.2, 12.12_

  - [x] 2.3 Implement API routes structure
    - Create api/routes.py with endpoint stubs for /analyze-pr, /scan-repository, /job-status/{job_id}, /report/{report_id}
    - Add request validation and error handling middleware
    - Implement rate limiting middleware using Redis
    - _Requirements: 1.3, 9.3, 13.4_


- [ ] 3. Data Layer Implementation
  - [x] 3.1 Implement MongoDB storage service
    - Create services/storage.py with DataStore class
    - Implement save_report() method with unique report_id generation
    - Implement get_report() method with report_id lookup
    - Add query methods for repository and date range filtering
    - Create MongoDB indexes for repository, timestamp, report_id, and pr_url fields
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

  - [x] 3.2 Write property test for report ID uniqueness
    - **Property 17: Report ID Uniqueness**
    - **Validates: Requirements 8.5**

  - [x] 3.3 Implement Redis cache and queue service
    - Create services/job_queue.py with JobQueue class
    - Implement enqueue(), dequeue(), and get_job_status() methods
    - Add job status tracking with hash structures and TTL management
    - Implement report caching with 1-hour TTL
    - Implement CVE result caching with 24-hour TTL
    - _Requirements: 11.1, 11.2, 11.4, 11.6, 8.7, 8.8, 4.5_

  - [ ] 3.4 Write property test for job queue FIFO ordering
    - **Property 26: Job Queue FIFO Ordering**
    - **Validates: Requirements 11.1, 11.2**

  - [ ] 3.5 Implement credential encryption service
    - Create config.py with SecureConfig class using Fernet encryption
    - Add encrypt_credential() and decrypt_credential() methods
    - Implement store_credential() for MongoDB storage
    - _Requirements: 12.9_

  - [ ]* 3.6 Write property test for sensitive credential encryption
    - **Property 29: Sensitive Credential Encryption**
    - **Validates: Requirements 12.9**

- [ ] 4. Checkpoint - Data layer validation
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. GitHub Tool Implementation
  - [ ] 5.1 Create GitHub API client tool
    - Create tools/github_tool.py with GitHubTool class inheriting from LangChain BaseTool
    - Implement _parse_pr_url() to extract owner, repo, PR number from URLs
    - Implement _run() method to fetch PR metadata, diff, and modified files via GitHub API
    - Add GitHub token authentication using environment variable
    - Limit file retrieval to 50 files maximum
    - _Requirements: 1.4, 1.5, 1.6_

  - [ ] 5.2 Implement GitHub API rate limit handling
    - Add _handle_rate_limit() method detecting 429 status codes
    - Implement Redis caching of rate-limited responses
    - Add exponential backoff retry logic with X-RateLimit-Reset header parsing
    - _Requirements: 1.7, 13.6_

  - [ ]* 5.3 Write property test for file retrieval completeness
    - **Property 2: GitHub Tool File Retrieval Completeness**
    - **Validates: Requirements 1.6**

  - [ ]* 5.4 Write unit test for rate limit caching
    - Test that 429 responses are cached in Redis with proper TTL
    - _Requirements: 1.7_


- [ ] 6. Security Scanner Tool Implementation
  - [ ] 6.1 Create security scanner tool structure
    - Create tools/security_scanner.py with SecurityScanner class inheriting from BaseTool
    - Implement _detect_language() method using file extension mapping
    - Define vulnerability pattern dictionaries for each supported language (Python, JavaScript, Java)
    - _Requirements: 2.1_

  - [ ] 6.2 Implement SQL injection detection
    - Add _check_sql_injection() method with regex patterns for string concatenation in SQL queries
    - Support detection in Python (execute/executemany), JavaScript (query/raw), and Java (executeQuery)
    - Return SecurityFinding objects with severity, file, line, description, and remediation
    - _Requirements: 2.2, 2.12, 2.13, 2.14_

  - [ ] 6.3 Implement XSS and authentication vulnerability detection
    - Add _check_xss() method detecting innerHTML, dangerouslySetInnerHTML, and unescaped template variables
    - Add _check_auth_issues() method detecting hardcoded passwords, weak JWT secrets, missing authentication
    - _Requirements: 2.3, 2.4_

  - [ ] 6.4 Implement additional OWASP vulnerability patterns
    - Add _check_sensitive_data() for exposed API keys, credentials in code
    - Add _check_xxe() for unsafe XML parsing
    - Add _check_access_control() for missing authorization checks
    - Add _check_deserialization() for pickle, eval, unsafe deserialization patterns
    - Add _check_vulnerable_dependencies() placeholder (will integrate with CVE lookup)
    - Add _check_insufficient_logging() for missing error logging
    - _Requirements: 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11_

  - [ ] 6.5 Implement _run() method orchestrating all checks
    - Call all vulnerability check methods on input code
    - Aggregate findings and assign severity ratings
    - Return list of SecurityFinding dictionaries
    - _Requirements: 2.1_

  - [ ]* 6.6 Write property test for vulnerability detection
    - **Property 3: Security Scanner Vulnerability Detection**
    - **Validates: Requirements 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11**

  - [ ]* 6.7 Write property test for finding structure completeness
    - **Property 4: Security Finding Structure Completeness**
    - **Validates: Requirements 2.12, 2.13, 2.14**

- [ ] 7. Complexity Analyzer Tool Implementation
  - [ ] 7.1 Create Python complexity analyzer
    - Create tools/complexity_analyzer.py with ComplexityAnalyzer class inheriting from BaseTool
    - Implement _analyze_python() using ast module
    - Add _calculate_cyclomatic_complexity() counting if, while, for, and, or, except nodes
    - Add _calculate_max_nesting() measuring maximum nesting depth
    - Calculate lines of code per function
    - _Requirements: 3.1, 3.2, 3.5, 3.7_

  - [ ] 7.2 Implement complexity threshold flagging
    - Add _generate_flags() method checking complexity > 10, nesting > 4, LOC > 50
    - Set flags: high_complexity, deeply_nested, too_long based on thresholds
    - _Requirements: 3.3, 3.4, 3.6_

  - [ ] 7.3 Add JavaScript/TypeScript complexity analysis
    - Install and integrate esprima or acorn for JavaScript AST parsing
    - Implement _analyze_javascript() with similar complexity calculations
    - _Requirements: 3.7_

  - [ ] 7.4 Handle unsupported languages gracefully
    - Return ComplexityReport with unsupported=True for unknown file types
    - Log warning message without raising exceptions
    - _Requirements: 3.8_

  - [ ]* 7.5 Write property test for complexity metrics calculation
    - **Property 5: Complexity Metrics Calculation**
    - **Validates: Requirements 3.1, 3.2, 3.5**

  - [ ]* 7.6 Write property test for complexity threshold flagging
    - **Property 6: Complexity Threshold Flagging**
    - **Validates: Requirements 3.3, 3.4, 3.6**

  - [ ]* 7.7 Write unit test for unsupported language warning
    - Test that .cobol or other unsupported files log warnings and return unsupported=True
    - _Requirements: 3.8_


- [ ] 8. CVE Lookup Tool Implementation
  - [ ] 8.1 Create CVE lookup tool with Tavily integration
    - Create tools/cve_lookup.py with CVELookupTool class inheriting from BaseTool
    - Implement _run() method accepting package_name and version parameters
    - Build Tavily search query including package name and version
    - Parse Tavily results to extract CVE IDs, descriptions, CVSS scores, and URLs
    - _Requirements: 4.1, 4.2, 4.3_

  - [ ] 8.2 Implement CVE result caching and limiting
    - Check Redis cache before querying Tavily API
    - Limit results to top 5 by CVSS score
    - Cache results in Redis with 24-hour TTL
    - Return empty list without error when no CVEs found
    - _Requirements: 4.3, 4.4, 4.5, 4.6_

  - [ ]* 8.3 Write property test for CVE lookup input parameters
    - **Property 7: CVE Lookup Input Parameters**
    - **Validates: Requirements 4.2**

  - [ ]* 8.4 Write property test for CVE result structure
    - **Property 8: CVE Result Structure and Limiting**
    - **Validates: Requirements 4.3, 4.4**

  - [ ]* 8.5 Write unit test for no CVE results scenario
    - Test that empty Tavily results return empty list without exceptions
    - _Requirements: 4.6_

- [ ] 9. Checkpoint - Tool implementations complete
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 10. LangChain ReAct Agent Implementation
  - [ ] 10.1 Create ReAct agent with Groq LLM
    - Create agent/react_agent.py with CodeReviewAgent class
    - Initialize ChatGroq with llama-3.3-70b-versatile model using Groq API key
    - Create agent/prompts.py with system prompt for autonomous code review
    - Implement _initialize_tools() returning list of all four tools
    - Use create_react_agent() from LangChain to build agent with tools and prompt
    - _Requirements: 5.1, 5.2, 5.3_

  - [ ] 10.2 Implement PR analysis execution
    - Implement analyze_pr() method creating AgentExecutor with max_iterations=10
    - Execute agent with input prompt: "Analyze PR: {pr_url}"
    - Implement _parse_agent_output() to extract structured findings from agent result
    - Add timeout handling for 30-second limit
    - _Requirements: 5.4, 5.5, 5.6, 5.8_

  - [ ] 10.3 Implement Groq API retry logic
    - Add _execute_with_retry() wrapper with exponential backoff (max 3 retries)
    - Catch RateLimitError and implement 2^attempt wait time
    - Log all retry attempts with structured logging
    - _Requirements: 13.6_

  - [ ] 10.4 Add tool invocation logging
    - Log each tool call with tool name, input parameters, and execution time
    - Use structured JSON logging format
    - _Requirements: 13.5_

  - [ ]* 10.5 Write property test for ReAct agent report generation
    - **Property 9: ReAct Agent Report Generation**
    - **Validates: Requirements 5.7**


- [ ] 11. Report Generator Implementation
  - [ ] 11.1 Create report generator service
    - Create services/report_generator.py with ReportGenerator class
    - Implement create_report() accepting findings dictionary
    - Generate report_id using UUID, add timestamp
    - Implement _generate_summary() with finding counts by severity
    - Implement _calculate_quality_score() (100 - penalties for findings)
    - Sort security_findings by severity (Critical, High, Medium, Low)
    - Generate recommendations list from findings
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.8_

  - [ ] 11.2 Implement multi-format report generation
    - Implement format_github_comment() producing Markdown with emojis and code blocks
    - Implement format_slack_blocks() producing Slack Block Kit JSON
    - Implement format_html_email() producing HTML email template
    - Add DevSight bot identifier to GitHub comments
    - _Requirements: 6.9, 6.10, 6.11, 7.7_

  - [ ]* 11.3 Write property test for review report JSON validity
    - **Property 10: Review Report JSON Validity**
    - **Validates: Requirements 6.1**

  - [ ]* 11.4 Write property test for report structure completeness
    - **Property 11: Report Structure Completeness**
    - **Validates: Requirements 6.2, 6.3, 6.4, 6.5, 6.6**

  - [ ]* 11.5 Write property test for finding severity ordering
    - **Property 12: Finding Severity Ordering**
    - **Validates: Requirements 6.8**

  - [ ]* 11.6 Write property test for report format validity
    - **Property 13: Report Format Validity**
    - **Validates: Requirements 6.9, 6.10, 6.11**

- [ ] 12. Background Job Processing Implementation
  - [ ] 12.1 Create background worker for job queue
    - Create worker.py with background job processor
    - Implement process_queue() polling Redis jobs:queue using RPOP
    - Add concurrent worker limit of 3 using Redis jobs:active set
    - Implement job status updates (queued → processing → completed/failed)
    - Add 30-second timeout per job with automatic re-queueing on timeout
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6_

  - [ ] 12.2 Integrate agent analysis with job queue
    - Modify /analyze-pr endpoint to enqueue jobs when async_mode=True
    - Call CodeReviewAgent.analyze_pr() from background worker
    - Store completed reports in MongoDB and cache in Redis
    - Update job status with report_id on completion
    - _Requirements: 11.6, 8.1_

  - [ ] 12.3 Implement cache hit behavior
    - Check Redis report cache before enqueuing analysis job
    - Return cached report if found (TTL < 1 hour)
    - Skip tool invocations when serving cached results
    - _Requirements: 8.7, 8.8_

  - [ ]* 12.4 Write property test for cache hit behavior
    - **Property 18: Cache Hit Behavior**
    - **Validates: Requirements 8.7, 8.8**

  - [ ]* 12.5 Write property test for concurrent job limit
    - **Property 27: Concurrent Job Limit**
    - **Validates: Requirements 11.3**

  - [ ]* 12.6 Write property test for job queue cleanup
    - **Property 28: Job Queue Cleanup on Completion**
    - **Validates: Requirements 11.6**

- [ ] 13. Checkpoint - Core AI Engine complete
  - Ensure all tests pass, ask the user if questions arise.


- [ ] 14. API Endpoints Implementation
  - [ ] 14.1 Complete /analyze-pr endpoint
    - Validate PR URL format using Pydantic validator
    - Check cache for existing report (if not async)
    - Enqueue job in Redis if async_mode=True
    - Return job_id and estimated time for async requests
    - Execute analysis synchronously and return report if async_mode=False
    - _Requirements: 9.2, 9.3, 1.3_

  - [ ] 14.2 Complete /job-status/{job_id} endpoint
    - Retrieve job status from Redis hash
    - Return status, progress_percentage, current_step, and report_id (if completed)
    - _Requirements: 9.4_

  - [ ] 14.3 Complete /scan-repository endpoint
    - Validate repository URL format
    - Fetch all files from default branch using GitHub API
    - Trigger full repository analysis via ReAct agent
    - Store repository-level report with type="repository_scan"
    - _Requirements: 10.3, 10.4, 10.5_

  - [ ] 14.4 Complete /report/{report_id} endpoint
    - Query MongoDB for report by report_id
    - Return report with metadata (created_at, pr_url, repository)
    - Return 404 if report not found
    - _Requirements: 9.8_

  - [ ]* 14.5 Write property test for report persistence
    - **Property 16: Report Persistence**
    - **Validates: Requirements 8.1, 8.2, 8.3**

  - [ ]* 14.6 Write property test for repository scan completeness
    - **Property 23: Repository Scan Completeness**
    - **Validates: Requirements 10.4**

  - [ ]* 14.7 Write property test for repository scan report generation
    - **Property 24: Repository Scan Report Generation**
    - **Validates: Requirements 10.5**

- [ ] 15. Error Handling and Logging Implementation
  - [ ] 15.1 Implement structured logging
    - Create utils/logger.py with JSON logging configuration
    - Add timestamp, component name, log level, message, and stack trace fields
    - Configure log retention for 30 days
    - _Requirements: 13.1, 13.3, 13.8_

  - [ ] 15.2 Add API request logging middleware
    - Create middleware logging all requests with method, endpoint, status code, response time
    - Use structured JSON format
    - _Requirements: 13.2_

  - [ ] 15.3 Implement error response formatting
    - Create standardized error response format with error code, message, details, timestamp
    - Return descriptive error messages for failed analyses
    - _Requirements: 13.4_

  - [ ]* 15.4 Write property test for error log structure
    - **Property 30: Error Log Structure**
    - **Validates: Requirements 13.1**

  - [ ]* 15.5 Write property test for API request logging completeness
    - **Property 31: API Request Logging Completeness**
    - **Validates: Requirements 13.2**

  - [ ]* 15.6 Write property test for structured logging format
    - **Property 32: Structured Logging Format**
    - **Validates: Requirements 13.3**

  - [ ]* 15.7 Write property test for analysis failure error messages
    - **Property 33: Analysis Failure Error Messages**
    - **Validates: Requirements 13.4**


- [ ] 16. N8N Workflow: Webhook Receiver
  - [ ] 16.1 Create GitHub webhook receiver workflow
    - Create n8n_workflows/webhook_receiver.json
    - Add Webhook Trigger node listening for GitHub PR events (opened, synchronize)
    - Add Function node to validate webhook signature using HMAC-SHA256
    - Add Function node to extract pr_url, repository, and commit_sha from payload
    - Add HTTP Request node to POST /analyze-pr to AI Engine
    - Add Wait node (2 seconds) followed by polling loop for /job-status
    - Add Webhook node to trigger Report Delivery workflow when completed
    - _Requirements: 1.1, 1.2, 1.3_

  - [ ]* 16.2 Write property test for webhook payload extraction
    - **Property 1: Webhook Payload Extraction Completeness**
    - **Validates: Requirements 1.2**

  - [ ]* 16.3 Write unit test for webhook signature verification
    - Test valid and invalid HMAC-SHA256 signatures

- [ ] 17. N8N Workflow: Scheduled Scanner
  - [ ] 17.1 Create scheduled repository scanner workflow
    - Create n8n_workflows/scheduled_scanner.json
    - Add Cron Trigger node scheduled for 2:00 AM UTC daily
    - Add Function node reading monitored repositories from environment or MongoDB
    - Add Loop node iterating through repositories
    - Add HTTP Request node to POST /scan-repository for each repository
    - Add Switch node checking finding severity (Critical/High triggers immediate notification)
    - Add HTTP Request node to append results to Google Sheets weekly summary
    - Add retry logic: up to 2 retries with 5-minute delays on failure
    - _Requirements: 10.1, 10.2, 10.3, 10.6, 10.7, 10.8_

  - [ ]* 17.2 Write property test for repository iteration
    - **Property 22: Scheduled Scan Repository Iteration**
    - **Validates: Requirements 10.3**

  - [ ]* 17.3 Write property test for high severity notification triggering
    - **Property 25: High Severity Notification Triggering**
    - **Validates: Requirements 10.6**

- [ ] 18. N8N Workflow: Report Delivery
  - [ ] 18.1 Create multi-channel report delivery workflow
    - Create n8n_workflows/report_delivery.json
    - Add Webhook Trigger accepting report_id and pr_url
    - Add HTTP Request node to GET /report/{report_id} from AI Engine
    - Add parallel branches for each notification channel (GitHub, Slack, Email, Google Sheets)
    - Add GitHub API node posting comment with Markdown formatted report
    - Add Slack Webhook node sending Block Kit formatted report (if configured)
    - Add SendGrid Email node sending HTML formatted report (if configured)
    - Add Google Sheets Append node adding summary row (if configured)
    - Implement error isolation: catch individual channel failures without blocking others
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

  - [ ]* 18.2 Write property test for multi-channel delivery completeness
    - **Property 14: Multi-Channel Delivery Completeness**
    - **Validates: Requirements 7.5**

  - [ ]* 18.3 Write property test for GitHub comment bot identifier
    - **Property 15: GitHub Comment Bot Identifier**
    - **Validates: Requirements 7.7**

- [ ] 19. Checkpoint - N8N workflows complete
  - Ensure all tests pass, ask the user if questions arise.


- [ ] 20. Dashboard: Authentication Setup
  - [ ] 20.1 Initialize Next.js 14 project with TypeScript and Tailwind CSS
    - Create dashboard/ directory with Next.js app directory structure
    - Install dependencies: next, react, next-auth, tailwindcss, mongodb client
    - Configure Tailwind CSS in tailwind.config.js
    - _Requirements: 9.9_

  - [ ] 20.2 Configure GitHub OAuth with NextAuth
    - Create lib/auth.ts with NextAuth configuration
    - Add GitHubProvider with client ID and secret from environment
    - Request scopes: read:user, repo
    - Implement session callback storing GitHub access token
    - Create app/api/auth/[...nextauth]/route.ts
    - _Requirements: 9.9, 12.12_

  - [ ] 20.3 Create authentication provider and layout
    - Create app/layout.tsx with SessionProvider wrapper
    - Add authentication check and redirect logic for protected routes
    - _Requirements: 9.9_

- [ ] 21. Dashboard: PR Submission Interface
  - [ ] 21.1 Create PR submission form component
    - Create components/SubmitPRForm.tsx with controlled input for PR URL
    - Add URL format validation using regex pattern
    - Implement handleSubmit calling /api/analyze-pr endpoint
    - Display toast notifications for validation errors
    - Store job_id in component state on successful submission
    - _Requirements: 9.1, 9.2, 9.3_

  - [ ] 21.2 Create analysis progress component
    - Create components/AnalysisProgress.tsx displaying job status
    - Create hooks/useJobStatus.ts polling /job-status/{job_id} every 2 seconds
    - Display progress percentage, current step, and spinner
    - Stop polling when status is completed or failed
    - _Requirements: 9.4_

  - [ ] 21.3 Create report viewer component
    - Create components/ReportViewer.tsx displaying complete ReviewReport
    - Show overall quality score with visual indicator (color-coded)
    - Create components/FindingCard.tsx for individual findings
    - Implement expandable/collapsible sections for finding details
    - _Requirements: 9.5, 9.8_

  - [ ]* 21.4 Write property test for dashboard URL validation
    - **Property 19: Dashboard URL Validation**
    - **Validates: Requirements 9.2**

- [ ] 22. Dashboard: Historical Reviews Interface
  - [ ] 22.1 Create historical reviews list page
    - Create app/history/page.tsx with server-side data fetching from MongoDB
    - Display paginated list of reports with repository, date, and score
    - _Requirements: 9.6_

  - [ ] 22.2 Implement search and filter functionality
    - Create components/HistoryTable.tsx with sortable columns
    - Add filter controls for repository, date range, and severity
    - Implement hooks/useReportHistory.ts for filtered queries
    - _Requirements: 9.7_

  - [ ] 22.3 Implement repository access control
    - Filter displayed repositories using user's GitHub OAuth token
    - Query GitHub API for user's accessible repositories
    - Only show reports for authorized repositories
    - _Requirements: 9.10_

  - [ ] 22.4 Create individual report detail page
    - Create app/report/[id]/page.tsx fetching report by report_id
    - Display full report with all findings and recommendations
    - _Requirements: 9.8_

  - [ ]* 22.5 Write property test for repository filtering
    - **Property 20: Dashboard Repository Filtering**
    - **Validates: Requirements 9.10**

  - [ ]* 22.6 Write property test for search filtering
    - **Property 21: Dashboard Search Filtering**
    - **Validates: Requirements 9.7**

- [ ] 23. Checkpoint - Dashboard complete
  - Ensure all tests pass, ask the user if questions arise.


- [ ] 24. Docker Configuration and Deployment
  - [ ] 24.1 Create AI Engine Dockerfile
    - Create ai_engine/Dockerfile using Python 3.11-slim base image
    - Install system dependencies (gcc, curl)
    - Copy requirements.txt and install Python dependencies
    - Create non-root user (appuser) and set ownership
    - Expose port 8000 and add health check
    - Set CMD to run uvicorn with 4 workers
    - _Requirements: 14.4_

  - [ ] 24.2 Create Dashboard Dockerfile
    - Create dashboard/Dockerfile using Node 20-alpine
    - Use multi-stage build (builder stage + production stage)
    - Copy built Next.js assets to production image
    - Create non-root user (nextjs)
    - Expose port 3000
    - _Requirements: 14.5_

  - [ ] 24.3 Complete docker-compose.yml configuration
    - Define services: mongodb, redis, ai_engine, n8n, dashboard
    - Configure health checks for all services
    - Define persistent volumes for mongodb_data, redis_data, n8n_data
    - Create shared devsight-network bridge network
    - Add service dependencies (depends_on with health conditions)
    - Configure environment variables for each service
    - _Requirements: 14.1, 14.2, 14.3, 14.6, 14.7, 14.8, 14.9_

  - [ ] 24.4 Create environment variable template
    - Create .env.example with all required environment variables
    - Document required API keys and tokens
    - Include MongoDB and Redis connection strings
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6, 12.7, 12.10_

  - [ ] 24.5 Create Railway deployment configuration
    - Create railway.json with Dockerfile build configuration
    - Configure deployment settings (2 replicas, restart policy)
    - Create separate Railway services for AI Engine, Dashboard, N8N
    - Document Railway environment variable setup
    - _Requirements: 14.10_

- [ ] 25. Integration Testing
  - [ ]* 25.1 Write end-to-end PR analysis integration test
    - Mock GitHub API responses with test PR data
    - Submit PR analysis request and poll for completion
    - Verify report structure and MongoDB persistence
    - _Requirements: 5.8, 8.1_

  - [ ]* 25.2 Write multi-channel notification integration test
    - Mock Slack, SendGrid, and Google Sheets APIs
    - Trigger report delivery workflow
    - Verify all channels receive notifications
    - Test error isolation (one channel failure doesn't block others)
    - _Requirements: 7.5, 7.6_

  - [ ]* 25.3 Write scheduled scan integration test
    - Mock scheduled trigger and repository list
    - Execute scheduled scanner workflow
    - Verify repository-level reports generated
    - Test high-severity notification triggering
    - _Requirements: 10.1, 10.3, 10.6_

- [ ] 26. Final System Testing and Validation
  - [ ] 26.1 Startup validation and health checks
    - Implement startup credential validation in config.py
    - Test that system refuses to start with missing credentials
    - Verify all service health check endpoints return correct status
    - _Requirements: 12.7, 12.8, 14.9_

  - [ ] 26.2 Performance validation
    - Test PR analysis completes within 30 seconds for <500 LOC PRs
    - Test webhook processing latency < 1 second
    - Test report delivery within 5 seconds
    - Test concurrent job limit (max 3 simultaneous)
    - _Requirements: 5.8, 1.1, 7.1, 11.3_

  - [ ] 26.3 Security validation
    - Verify CORS configuration restricts origins
    - Test rate limiting enforcement (60 requests per 60 seconds)
    - Verify webhook signature validation rejects invalid signatures
    - Test that sensitive credentials are encrypted in MongoDB
    - _Requirements: 12.9_

  - [ ]* 26.4 Write property test for tool invocation logging
    - **Property 34: Tool Invocation Logging**
    - **Validates: Requirements 13.5**

  - [ ]* 26.5 Write property test for webhook event logging
    - **Property 35: Webhook Event Payload Logging**
    - **Validates: Requirements 13.7**

- [ ] 27. Final checkpoint - Complete system validation
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional testing tasks and can be skipped for faster MVP delivery
- All mandatory tasks involve writing, modifying, or testing code components
- Each task explicitly references requirement clause numbers for traceability
- Property tests validate universal correctness properties across all inputs
- Unit tests validate specific scenarios and edge cases
- Integration tests validate end-to-end workflows across components
- Checkpoints ensure incremental validation at natural break points

