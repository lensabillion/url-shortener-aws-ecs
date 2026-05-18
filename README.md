# URL Shortener on AWS ECS

A containerised URL shortener deployed on AWS ECS with an ALB, EFS shared storage, and a Next.js frontend.

## Architecture

<!-- Replace with your architecture diagram -->
![Architecture](docs/architecture.png)

## Tech Stack

| Layer | Technology |
|---|---|
| Infrastructure | AWS CDK (Python) |
| Backend API | FastAPI + Uvicorn (Docker) |
| Storage | Amazon EFS (shared across tasks) |
| Compute | ECS on EC2 (Auto Scaling Group) |
| Load Balancer | Application Load Balancer |
| Monitoring | ECS one-off task + Amazon SES |
| Frontend | Next.js 16 + Tailwind CSS |

## Project Structure

```
.
├── app.py                  # CDK entry point
├── requirements.txt        # CDK + Python deps
├── cdk.json
├── lab1/
│   └── main_stack.py       # Full CDK stack definition
├── assets/
│   ├── api_server/         # FastAPI URL shortener container
│   │   ├── main.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── monitoring/         # One-off monitoring task container
│       ├── main.py
│       ├── Dockerfile
│       └── requirements.txt
└── frontend/               # Next.js frontend
    ├── app/
    │   ├── page.tsx        # Single-page UI
    │   └── layout.tsx
    └── ...
```

## Prerequisites

- Python 3.9+
- Node.js 18+
- AWS CLI configured (`aws configure`)
- AWS CDK CLI (`npm install -g aws-cdk`)
- Docker (for building container images)

## Deployment

### 1. Install Python dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Bootstrap CDK (first time only)

```bash
cdk bootstrap
```

### 3. Deploy the stack

```bash
cdk deploy --parameters SysAdminAddress=your@email.com
```

CDK will build and push both Docker images to ECR, then provision the full stack. The ALB DNS name is printed at the end of the deploy.

### 4. Destroy the stack

```bash
cdk destroy
```

## Frontend

```bash
cd frontend
cp .env.local.example .env.local
# Edit .env.local and set NEXT_PUBLIC_API_URL to the ALB DNS from the deploy output
npm install
npm run dev        # http://localhost:3000
```

For production, build and serve statically:

```bash
npm run build
npm start
```

## API Reference

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/shorten` | Shorten a URL — body: `{"url": "https://..."}` |
| `GET` | `/expand/{short_id}` | Expand a short code to the original URL |
| `DELETE` | `/delete/{short_id}` | Delete a short URL |
| `POST` | `/monitor` | Trigger the monitoring ECS task |

## Environment Variables

### API Server

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8080` | Port the server listens on |
| `FILE_PATH` | `urls.json` | Path to the JSON storage file (mounted via EFS) |
| `SHORT_CODE_LENGTH` | `6` | Length of generated short codes |
| `CLUSTER_NAME` | — | ECS cluster name (injected by CDK) |
| `MONITORING_TASK_DEF_ARN` | — | ARN of the monitoring task definition (injected by CDK) |

### Frontend

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_API_URL` | Base URL of the deployed API (e.g. ALB DNS or custom domain) |
