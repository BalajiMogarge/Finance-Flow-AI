# Finance Flow AI

Deterministic invoice ingestion, GSTIN checksum verification, and human-in-the-loop accounts payable reconciliation.

[![CI](https://github.com/BalajiMogarge/Finance-Flow-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/BalajiMogarge/Finance-Flow-AI/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?logo=fastapi&logoColor=white)
![Next.js 15](https://img.shields.io/badge/Next.js-15-000000?logo=next.js&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

---

## Overview

Finance Flow AI automates accounts payable (AP) invoice intake and compliance auditing without relying on probabilistic LLMs in the financial approval path. Optical and PDF extraction (`pypdf` and `RapidOCR`) are strictly confined to converting documents into raw text with per-line confidence scores. Every validation check, tax balance calculation, and approval decision is executed by deterministic rules and persisted to an append-only audit trail.

---

## Screenshots

| Audit Dashboard & Decision Distribution | Invoice Repository & Exception Queue |
| :---: | :---: |
| ![Dashboard](docs/images/dashboard.png) | ![Invoices Queue](docs/images/invoices.png) |

**Side-by-Side Invoice Verification & Human Review Workflow**

![Invoice Review](docs/images/invoice-review.png)

---

## Key Features

- **Zero LLM in Approval Path**: 100% deterministic field extraction, tax math, and policy evaluation.
- **Asynchronous Ingestion**: `POST /api/invoices` validates file magic bytes, detects SHA-256 duplicates, stores the document, returns `202 Accepted`, and runs extraction in the background while the UI polls for completion.
- **Dual-Engine Extraction**: Fast-path text extraction for digital PDFs via `pypdf`, with `RapidOCR` (ONNX Runtime CPU) fallback for scanned images and PDFs.
- **GSTIN Mod-36 Validation**: Verifies 15-character Indian GSTIN format, state code bounds, and the ISO/IEC 7064 (Luhn mod 36) check digit.
- **Arithmetic Reconciliation**: Enforces `Subtotal + Taxes == Total` within a `₹1.00` rounding tolerance across CGST, SGST, and IGST.
- **Human Exception Review**: Reviewers can override `PENDING REVIEW` or `REJECT` outcomes with a mandatory audit explanation.
- **Append-Only Audit Trail**: Every ingestion event, rule evaluation, and manual override is logged in `audit_logs`.
- **Multi-Tenant Isolation & 512 MB Footprint**: Queries are scoped by `organization_id` (cross-tenant access returns `404`), and the Dockerized backend runs comfortably within a 512 MB RAM container.

---

## Decision Matrix

| Decision | Risk | Trigger Conditions |
| :--- | :--- | :--- |
| **REJECT** | `HIGH` | Invalid GSTIN checksum/state code, missing invoice number, arithmetic mismatch `> ₹1.00`, validation errors, or OCR confidence `< 0.40`. |
| **PENDING REVIEW** | `MEDIUM` | OCR confidence in `[0.40, 0.85)`, missing optional metadata (`vendor` or `date`), or high-value policy flag (`total >= ₹2,00,000`). |
| **APPROVE** | `LOW` | All validation checks pass, no policy warnings, and OCR confidence `>= 0.85`. |

---

## Architecture

The Next.js frontend communicates via JWT-authenticated REST endpoints with the containerized FastAPI backend, which dispatches background extraction workers and stores metadata in PostgreSQL (Neon in production, SQLite locally) and binaries in private S3-compatible object storage (Supabase Storage in production, local disk locally).

```mermaid
flowchart LR
    UI["Next.js 15 Frontend (Vercel)"] -->|"REST + JWT"| API["FastAPI Backend (Render Docker)"]
    API -->|"202 Accepted + Worker"| OCR["pypdf / RapidOCR ONNX"]
    OCR --> Rules["Deterministic Rule Engine"]
    API -->|"Pooled / Direct"| DB[("PostgreSQL / SQLite")]
    API -->|"Presigned URLs"| S3[("Private S3 / Local Disk")]
```

For full details on database pooling, memory tuning, and crash recovery, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React 18, TypeScript, Tailwind CSS v4, Lucide Icons |
| **Backend** | Python 3.11, FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic Settings |
| **Extraction** | `pypdf`, `rapidocr_onnxruntime`, `onnxruntime`, `opencv-python-headless`, `Pillow` |
| **Security** | JWT (`pyjwt`), Argon2id (`argon2-cffi`), `slowapi` rate limiting, magic-byte validation |
| **Data & Storage** | PostgreSQL (`psycopg3` / Neon), SQLite (local), S3-compatible (`boto3` / Supabase) |
| **CI & Containers** | GitHub Actions, Docker, Docker Compose, `pytest`, `ruff`, ESLint |

---

## Quick Start

### Option A: Local Mode (SQLite + Local Disk)

Copy the environment templates first:
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```
For local development, set `ENVIRONMENT=development`, `STORAGE_BACKEND=local`, `DATABASE_URL=sqlite:///./finance_flow.db`, and a 32+ character `SECRET_KEY` in `backend/.env`, and set `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` in `frontend/.env.local`.

**1. Start the Backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**2. Start the Frontend**
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`, navigate to `/login`, and click **Register your organization** to create your first tenant account (or upload the sample fixtures from `samples/`). Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Option B: Docker Compose (Backend + PostgreSQL)

```bash
docker compose up --build
```

---

## Live Demo

- **Web App**: `<your-vercel-url>` *(placeholder — add your deployed Vercel URL)*

> **Note:** The backend runs on Render's free tier and spins down after inactivity; the initial request after idle may take ~45–60 seconds to wake up.

---

## Testing & Linting

**Backend (`backend/`)**
```bash
pytest tests -v
ruff check --config pyproject.toml app tests
```

**Frontend (`frontend/`)**
```bash
npm run lint
npm run build
```

---

## Documentation & License

- [API Reference](docs/API.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Deployment Runbook](docs/DEPLOYMENT.md)
- Licensed under the [MIT License](LICENSE).
