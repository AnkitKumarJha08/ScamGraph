# ScamGraph — AI-Assisted Cyber Fraud Intelligence & Investigation Platform

A full-stack cyber fraud intelligence and investigation platform built as an MCA Capstone Project (Part 1 Prototype). ScamGraph brings together suspicious URL, domain, and phone lookups, historical fraud records with source provenance, a curated official contact directory, explainable risk scoring, Neo4j + NetworkX graph correlation, moderated community reporting, and case management with SHA-256 evidence integrity and PDF exports.

> **Important Disclaimer:** Verification scores, historical matches, and graph relationships are decision-support indicators—not proof of safety, ownership, or legal wrongdoing. Absence of a match in configured sources does not guarantee an indicator is safe.

---

## Key Features

- **Public TrustCheck Lookup (No Login Required):** Canonical URL, domain, and E.164 phone normalization with SSRF protection, explainable rule-based risk bands, source provenance, and uncertainty caveats.
- **Curated Official Contact Directory:** Verified public customer-care numbers and domains (e.g., National Cyber Crime Helpline 1930, SBI, HDFC, ICICI) with caller-ID spoofing warnings.
- **Live External Threat Intelligence:** Integrations for VirusTotal, IPQualityScore, and Veriphone.
- **Verified Accounts & RBAC:** Email OTP (Resend), SMS OTP (SmsHorizon), JWT authentication, and admin role-based access control.
- **Historical Intelligence Ingestion Pipeline:** Repeatable, idempotent import jobs (`fixture` synthetic demo feed and `urlhaus` public feed) with job metrics and deduplication.
- **Graph Intelligence (Neo4j + NetworkX):** Provenance-labeled node/edge exploration (`Indicator`, `HistoricalRecord`, `DataSource`, `Case`) with degree-centrality analytics and automatic SQLAlchemy + NetworkX fallback.
- **Community Reporting, Moderation & Audit Logging:** User report submissions, admin moderation workflow, and persistent administrative audit events.
- **Case Management & Evidence Integrity:** Investigation cases, validated evidence uploads (extension + 10 MB limit), SHA-256 hashing, and downloadable ReportLab PDF case summaries.
- **Baseline ML Evaluation:** Reproducible Scikit-learn (TF-IDF + Logistic Regression) baseline script generating saved model artifacts and Precision/Recall/F1/Confusion Matrix metrics.

---

## Tech Stack

- **Frontend:** React, Vite
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, ReportLab
- **Databases:** SQLite (default local) / PostgreSQL 16, Neo4j 5 + NetworkX
- **ML & Testing:** Scikit-learn, Joblib, Pytest, HTTPX
- **Containerization:** Docker Compose (PostgreSQL + Neo4j)

---

## Requirements

- Python 3.10+
- Node.js 20+ and npm
- Docker Desktop (optional, for local PostgreSQL and Neo4j)

---

## 1. Optional: Start PostgreSQL & Neo4j via Docker

From the project root (`ScamGraph/`):

```bash
docker compose up -d