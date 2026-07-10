# Railway Deployment Guide

This guide explains how to deploy the DevSight monorepo to [Railway](https://railway.app) as separate microservices.

## Architecture

DevSight consists of three core components that need to be deployed:
1. **AI Engine** (FastAPI / Python)
2. **Dashboard** (Next.js / Node)
3. **N8N** (Workflow Automation)

Plus two backing databases:
- **MongoDB**
- **Redis**

## Deployment Steps

1. Create a new Project in Railway.
2. Provision **MongoDB** and **Redis** from the Railway plugin marketplace.
3. Link your DevSight GitHub repository to the Railway project.

### 1. Deploying the AI Engine

1. Create a new service from the GitHub repository.
2. In the service settings, set the **Root Directory** to `/ai_engine`.
3. Railway will automatically detect the `ai_engine/railway.json` and `Dockerfile` to build the Python service.
4. Set the following environment variables:
   - `MONGODB_URI`: Use the connection string provided by the Railway MongoDB plugin.
   - `MONGODB_DATABASE`: `devsight`
   - `REDIS_HOST`, `REDIS_PORT`: Use the credentials from the Railway Redis plugin.
   - `GITHUB_TOKEN`: Your GitHub PAT.
   - `GROQ_API_KEY`: Your Groq API key.
   - `TAVILY_API_KEY`: Your Tavily API key.
   - `CORS_ORIGINS`: `["https://your-dashboard-url.up.railway.app"]`
   - `ENCRYPTION_KEY`: A secure 32-byte base64 encoded string.
5. Generate a Public Domain for the AI Engine service in the Railway networking tab.

### 2. Deploying the Dashboard

1. Create a second service from the *same* GitHub repository.
2. Set the **Root Directory** to `/dashboard`.
3. Railway will detect `dashboard/railway.json` and use the multi-stage Next.js Dockerfile.
4. Set the following environment variables:
   - `NEXT_PUBLIC_API_URL`: The public domain URL generated for the AI Engine.
   - `MONGODB_URI`: The connection string provided by the Railway MongoDB plugin.
   - `MONGODB_DATABASE`: `devsight`
   - `NEXTAUTH_URL`: The public domain URL for this Dashboard service.
   - `NEXTAUTH_SECRET`: A secure random string for signing session cookies.
   - `GITHUB_CLIENT_ID`: Your GitHub OAuth App Client ID.
   - `GITHUB_CLIENT_SECRET`: Your GitHub OAuth App Client Secret.
5. Generate a Public Domain for the Dashboard service.

### 3. Deploying N8N

1. Create a third service from the *same* GitHub repository.
2. Since N8N is an external image (`n8nio/n8n:latest`), you can either deploy it via a custom Dockerfile that extends the base image, or directly deploy the Docker image from Docker Hub in Railway.
3. Set the environment variables as specified in the `docker-compose.yml`:
   - `N8N_BASIC_AUTH_ACTIVE=true`
   - `N8N_BASIC_AUTH_USER` / `N8N_BASIC_AUTH_PASSWORD`
   - `WEBHOOK_URL`

## Restart Policy

The `railway.json` configurations are set to maintain `2` replicas for high availability and use an `ON_FAILURE` restart policy with 5 maximum retries to ensure robustness against transient errors.
