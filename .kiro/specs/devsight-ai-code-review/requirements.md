# Requirements Document

## Introduction

DevSight is an autonomous AI-powered code review and security audit agent that integrates with GitHub to analyze Pull Requests and repositories. The system detects bugs, security vulnerabilities, and performance anti-patterns, then delivers structured review reports through multiple channels without human intervention.

## Glossary

- **DevSight_System**: The complete autonomous code review and security audit platform
- **AI_Engine**: The FastAPI backend service containing the LangChain ReAct Agent and analysis tools
- **N8N_Layer**: The workflow automation service handling webhooks, scheduling, and report delivery
- **GitHub_Tool**: Tool that fetches diffs, files, and PR metadata via GitHub API
- **Security_Scanner**: Tool that detects OWASP Top 10 vulnerability patterns in code
- **Complexity_Analyzer**: Tool that performs AST-based code complexity analysis
- **CVE_Lookup_Tool**: Tool that searches CVE databases via Tavily API for vulnerability information
- **Report_Generator**: Component that produces structured code review reports
- **Dashboard**: Next.js frontend for manual PR submission and historical review viewing
- **Data_Store**: MongoDB database storing reports and analysis history
- **Cache_Layer**: Redis for caching and job queue management
- **PR_Analysis**: Complete code review process from PR retrieval to report generation
- **Review_Report**: Structured document containing findings, severity ratings, and recommendations
- **Webhook_Handler**: N8N component that receives GitHub webhook events
- **Notification_Delivery**: Process of sending reports via GitHub comments, Slack, Email, or Google Sheets

## Requirements

### Requirement 1: GitHub Pull Request Integration

**User Story:** As a development team, I want DevSight to automatically analyze Pull Requests when opened or updated, so that code quality issues are identified before merging.

#### Acceptance Criteria

1. WHEN a GitHub Pull Request is opened or updated, THE Webhook_Handler SHALL receive the webhook event within 1 second
2. WHEN a webhook event is received, THE N8N_Layer SHALL extract the PR URL, repository name, and commit SHA
3. WHEN PR metadata is extracted, THE N8N_Layer SHALL trigger the AI_Engine analysis within 2 seconds
4. THE GitHub_Tool SHALL authenticate using a GitHub API token
5. WHEN the GitHub_Tool receives a PR identifier, THE GitHub_Tool SHALL fetch the complete diff within 5 seconds
6. WHEN fetching PR files, THE GitHub_Tool SHALL retrieve all modified files with full content
7. IF the GitHub API returns a rate limit error, THEN THE GitHub_Tool SHALL cache the response and retry after the rate limit window

### Requirement 2: Security Vulnerability Detection

**User Story:** As a security engineer, I want DevSight to detect OWASP Top 10 vulnerabilities in code, so that security issues are caught before production deployment.

#### Acceptance Criteria

1. THE Security_Scanner SHALL detect at least 10 distinct OWASP Top 10 vulnerability patterns
2. WHEN analyzing code, THE Security_Scanner SHALL identify SQL injection patterns
3. WHEN analyzing code, THE Security_Scanner SHALL identify Cross-Site Scripting (XSS) patterns
4. WHEN analyzing code, THE Security_Scanner SHALL identify insecure authentication patterns
5. WHEN analyzing code, THE Security_Scanner SHALL identify sensitive data exposure patterns
6. WHEN analyzing code, THE Security_Scanner SHALL identify XML external entity (XXE) patterns
7. WHEN analyzing code, THE Security_Scanner SHALL identify broken access control patterns
8. WHEN analyzing code, THE Security_Scanner SHALL identify security misconfiguration patterns
9. WHEN analyzing code, THE Security_Scanner SHALL identify insecure deserialization patterns
10. WHEN analyzing code, THE Security_Scanner SHALL identify vulnerable dependency usage patterns
11. WHEN analyzing code, THE Security_Scanner SHALL identify insufficient logging patterns
12. WHEN a vulnerability is detected, THE Security_Scanner SHALL assign a severity rating of Critical, High, Medium, or Low
13. WHEN a vulnerability is detected, THE Security_Scanner SHALL provide the file path and line number
14. WHEN a vulnerability is detected, THE Security_Scanner SHALL include a remediation recommendation

### Requirement 3: Code Complexity Analysis

**User Story:** As a software engineer, I want DevSight to measure code complexity, so that I can identify maintainability issues early.

#### Acceptance Criteria

1. WHEN analyzing a function or method, THE Complexity_Analyzer SHALL calculate cyclomatic complexity using AST parsing
2. WHEN analyzing a code block, THE Complexity_Analyzer SHALL measure nesting depth
3. WHEN cyclomatic complexity exceeds 10, THE Complexity_Analyzer SHALL flag the function as high complexity
4. WHEN nesting depth exceeds 4 levels, THE Complexity_Analyzer SHALL flag the code block as deeply nested
5. WHEN analyzing a file, THE Complexity_Analyzer SHALL calculate lines of code per function
6. WHEN a function exceeds 50 lines, THE Complexity_Analyzer SHALL flag it as potentially too long
7. THE Complexity_Analyzer SHALL support JavaScript, TypeScript, Python, Java, Go, and Ruby syntax
8. IF the Complexity_Analyzer encounters unsupported syntax, THEN THE Complexity_Analyzer SHALL log a warning and continue analysis

### Requirement 4: CVE Vulnerability Lookup

**User Story:** As a security analyst, I want DevSight to cross-reference detected vulnerabilities with CVE databases, so that I can understand known exploits.

#### Acceptance Criteria

1. WHEN a potential vulnerability is detected, THE CVE_Lookup_Tool SHALL search CVE databases via Tavily API
2. WHEN searching for CVEs, THE CVE_Lookup_Tool SHALL include the package name and version number
3. WHEN a matching CVE is found, THE CVE_Lookup_Tool SHALL retrieve the CVE identifier, description, and CVSS score
4. WHEN multiple CVEs match, THE CVE_Lookup_Tool SHALL return up to 5 highest severity results
5. WHEN the Tavily API request completes, THE CVE_Lookup_Tool SHALL cache results in Cache_Layer for 24 hours
6. IF no CVE is found, THEN THE CVE_Lookup_Tool SHALL return an empty result without error

### Requirement 5: LangChain ReAct Agent Orchestration

**User Story:** As a system architect, I want the AI agent to autonomously decide which tools to use, so that analysis adapts to different code patterns.

#### Acceptance Criteria

1. WHEN the AI_Engine receives a PR_Analysis request, THE AI_Engine SHALL initialize a LangChain ReAct Agent
2. THE AI_Engine SHALL provide the ReAct Agent with access to GitHub_Tool, Security_Scanner, Complexity_Analyzer, and CVE_Lookup_Tool
3. WHEN the ReAct Agent executes, THE AI_Engine SHALL use Groq LLaMA-3.3-70B as the reasoning model
4. WHEN analyzing code, THE ReAct Agent SHALL autonomously select which tools to invoke based on code content
5. WHEN the ReAct Agent selects a tool, THE AI_Engine SHALL execute the tool and return results to the agent
6. THE ReAct Agent SHALL iteratively use tools until a complete analysis is achieved
7. WHEN analysis is complete, THE ReAct Agent SHALL generate a structured Review_Report
8. THE AI_Engine SHALL complete the entire PR_Analysis within 30 seconds for PRs under 500 lines of code

### Requirement 6: Structured Report Generation

**User Story:** As a developer, I want to receive clear, structured review reports, so that I can quickly understand and address identified issues.

#### Acceptance Criteria

1. WHEN analysis completes, THE Report_Generator SHALL create a Review_Report in JSON format
2. THE Review_Report SHALL include a summary section with overall quality score from 0 to 100
3. THE Review_Report SHALL include a security findings section with all detected vulnerabilities
4. THE Review_Report SHALL include a complexity findings section with all complexity metrics
5. THE Review_Report SHALL include a bugs and anti-patterns section
6. THE Review_Report SHALL include a recommendations section with prioritized action items
7. FOR EACH finding, THE Report_Generator SHALL include severity, location, description, and remediation guidance
8. THE Report_Generator SHALL sort findings by severity with Critical issues first
9. WHEN generating reports, THE Report_Generator SHALL format GitHub comments using Markdown
10. WHEN generating reports for Slack, THE Report_Generator SHALL use Slack Block Kit formatting
11. WHEN generating reports for Email, THE Report_Generator SHALL create HTML-formatted content

### Requirement 7: Multi-Channel Notification Delivery

**User Story:** As a team lead, I want review reports delivered through multiple channels, so that team members receive notifications in their preferred tools.

#### Acceptance Criteria

1. WHEN a Review_Report is generated, THE N8N_Layer SHALL post the report as a GitHub PR comment within 5 seconds
2. WHERE Slack integration is configured, THE N8N_Layer SHALL send the report to the specified Slack channel
3. WHERE Email notification is configured, THE N8N_Layer SHALL send the report via SendGrid to configured recipients
4. WHERE Google Sheets integration is configured, THE N8N_Layer SHALL append a summary row to the specified sheet
5. THE N8N_Layer SHALL support simultaneous delivery to all configured channels
6. IF a notification delivery fails, THEN THE N8N_Layer SHALL log the error and continue with remaining channels
7. WHEN posting to GitHub, THE N8N_Layer SHALL include the DevSight bot identifier in the comment

### Requirement 8: Data Persistence and History

**User Story:** As a project manager, I want historical code review data stored, so that I can track code quality trends over time.

#### Acceptance Criteria

1. WHEN a PR_Analysis completes, THE Data_Store SHALL persist the Review_Report to MongoDB
2. THE Data_Store SHALL store the PR URL, repository name, branch name, and analysis timestamp
3. THE Data_Store SHALL store all findings with full details
4. THE Data_Store SHALL index reports by repository name and timestamp
5. WHEN storing a report, THE Data_Store SHALL assign a unique report identifier
6. THE Data_Store SHALL retain reports for at least 90 days
7. WHEN a duplicate PR analysis is requested, THE Cache_Layer SHALL check Redis for cached results from the last 1 hour
8. IF cached results exist, THEN THE AI_Engine SHALL return the cached report without re-analysis

### Requirement 9: Dashboard for Manual Submission and Review

**User Story:** As a developer, I want a web dashboard to manually submit PRs for analysis and view historical reviews, so that I can audit code outside of automatic workflows.

#### Acceptance Criteria

1. THE Dashboard SHALL provide a form to submit a GitHub PR URL for analysis
2. WHEN a user submits a PR URL, THE Dashboard SHALL validate the URL format
3. WHEN a valid PR URL is submitted, THE Dashboard SHALL trigger the AI_Engine via API call
4. THE Dashboard SHALL display a live status indicator showing analysis progress
5. WHEN analysis completes, THE Dashboard SHALL display the complete Review_Report
6. THE Dashboard SHALL provide a searchable list of all historical reviews
7. THE Dashboard SHALL allow filtering reviews by repository, date range, and severity
8. WHEN viewing a historical review, THE Dashboard SHALL display all findings with expandable details
9. THE Dashboard SHALL require authentication using GitHub OAuth
10. THE Dashboard SHALL display the user's authorized repositories only

### Requirement 10: Scheduled Repository Scanning

**User Story:** As a DevOps engineer, I want daily scheduled scans of entire repositories, so that security issues are detected even without new PRs.

#### Acceptance Criteria

1. THE N8N_Layer SHALL execute a scheduled workflow daily at 2:00 AM UTC
2. WHEN the scheduled workflow executes, THE N8N_Layer SHALL retrieve the list of monitored repositories from configuration
3. FOR EACH monitored repository, THE N8N_Layer SHALL trigger a full repository scan via AI_Engine
4. WHEN scanning a repository, THE AI_Engine SHALL analyze all files in the default branch
5. WHEN repository scanning completes, THE Report_Generator SHALL create a repository-level Review_Report
6. WHEN a repository scan detects Critical or High severity issues, THE N8N_Layer SHALL send immediate notifications
7. THE N8N_Layer SHALL append repository scan results to a weekly summary Google Sheet
8. IF a scheduled scan fails, THEN THE N8N_Layer SHALL retry up to 2 times with 5-minute delays

### Requirement 11: Background Job Queue Management

**User Story:** As a system administrator, I want analysis jobs queued and processed asynchronously, so that the system handles high load gracefully.

#### Acceptance Criteria

1. WHEN the AI_Engine receives multiple PR_Analysis requests, THE Cache_Layer SHALL enqueue jobs in Redis
2. THE AI_Engine SHALL process jobs from the Redis queue in FIFO order
3. THE AI_Engine SHALL process up to 3 concurrent analysis jobs
4. WHEN a job is dequeued, THE Cache_Layer SHALL set a processing status with 30-second TTL
5. IF a job processing exceeds 30 seconds, THEN THE Cache_Layer SHALL mark the job as failed and re-queue it
6. WHEN a job completes, THE Cache_Layer SHALL remove it from the queue and update status to completed
7. THE Dashboard SHALL query job status from Cache_Layer and display it to the user

### Requirement 12: Configuration and API Authentication

**User Story:** As a system operator, I want centralized configuration for API credentials, so that the system is secure and maintainable.

#### Acceptance Criteria

1. THE DevSight_System SHALL load configuration from environment variables
2. THE AI_Engine SHALL require a GitHub API token with repo and pull request scopes
3. THE AI_Engine SHALL require a Groq API key for LLM access
4. THE AI_Engine SHALL require a Tavily API key for CVE lookup
5. WHERE Slack integration is enabled, THE N8N_Layer SHALL require a Slack webhook URL
6. WHERE Email integration is enabled, THE N8N_Layer SHALL require a SendGrid API key
7. THE DevSight_System SHALL validate all required credentials at startup
8. IF required credentials are missing, THEN THE DevSight_System SHALL log an error and refuse to start
9. THE DevSight_System SHALL store sensitive credentials encrypted in MongoDB
10. THE Dashboard SHALL use environment variables for API endpoint URLs

### Requirement 13: Error Handling and Logging

**User Story:** As a site reliability engineer, I want comprehensive error logging, so that I can diagnose system failures quickly.

#### Acceptance Criteria

1. WHEN any component encounters an error, THE DevSight_System SHALL log the error with timestamp, component name, and stack trace
2. THE DevSight_System SHALL log all API requests with method, endpoint, status code, and response time
3. THE DevSight_System SHALL use structured JSON logging format
4. WHEN an analysis fails, THE AI_Engine SHALL return a descriptive error message to the user
5. THE AI_Engine SHALL log each tool invocation with input parameters and execution time
6. IF the Groq API rate limit is exceeded, THEN THE AI_Engine SHALL wait and retry up to 3 times
7. THE N8N_Layer SHALL log webhook events with full payload for debugging
8. THE DevSight_System SHALL configure log retention for 30 days

### Requirement 14: Docker Deployment and Orchestration

**User Story:** As a deployment engineer, I want all services containerized, so that the system deploys consistently across environments.

#### Acceptance Criteria

1. THE DevSight_System SHALL provide a Docker Compose configuration for local deployment
2. THE Docker Compose configuration SHALL define services for AI_Engine, N8N_Layer, MongoDB, Redis, and Dashboard
3. WHEN Docker Compose starts, THE DevSight_System SHALL initialize all services within 60 seconds
4. THE AI_Engine SHALL expose a REST API on port 8000
5. THE Dashboard SHALL expose HTTP on port 3000
6. THE N8N_Layer SHALL expose webhooks on port 5678
7. THE Docker Compose configuration SHALL define persistent volumes for MongoDB and Redis data
8. THE Docker Compose configuration SHALL define a shared network for inter-service communication
9. THE DevSight_System SHALL provide health check endpoints for all services
10. WHEN deploying to Railway, THE AI_Engine SHALL read configuration from Railway environment variables

