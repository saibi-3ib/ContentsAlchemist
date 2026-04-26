# CLAUDE.md - Project Context & AI Agent Guidelines

## 1. Project Overview
**ContentsAlchemist (CA)** is an in-development BOT operations platform that semi-automates SNS (social network) content workflows: aggregation, generation, scheduled distribution, and follower management. Target SNS are text-centric — primarily **X (Twitter) and note** at this stage.

The product is intended to be sold as a **multi-tenant SaaS** with subscription-based access. Each customer (tenant) operates one or more BOT identities; humans approve and tweak AI-generated content before publication.

**Current state:** development, not yet in production. PoC complete for the core loop (X post collection → aggregation → OpenAI analysis → post draft generation). Currently building out the distribution platform, analytics reporting, and BOT management UI.

## 2. Current Architecture (Snapshot)

- **Backend framework:** Flask 3.0 (Python)
- **ORM / Migrations:** SQLAlchemy 2.0 + Alembic
- **Database:** PostgreSQL (`psycopg2-binary`)
- **Auth:** Flask-Login (session-based, single-user for now; multi-tenant planned)
- **Security middleware:** Flask-Talisman (security headers), Flask-Limiter (rate limiting), Flask-WTF (CSRF), Flask-Session (server-side sessions)
- **LLM:** OpenAI Python SDK (`openai==1.35.13`) — provider switch under consideration
- **X integration:** `requests-oauthlib` for OAuth 1.0a; `tweepy` is in requirements but commented out
- **Run target:** `gunicorn` + `Procfile` (Heroku-flavored, but final deploy target undetermined)
- **Front-end:** Server-rendered Jinja2 templates with vanilla JS / static assets

## 3. Implementation Status

### 3.1 Completed (PoC)
- X post collection via API
- Aggregation / weighting (`calculate_weights.py`)
- OpenAI-driven post analysis and draft generation
- Test data fixtures (`generate_test_data.py`)
- Single-user login flow
- Initial DB schema (see `models.py` and `alembic/versions/`)

### 3.2 In Progress
- Content distribution platform (scheduling + publishing)
- Analytics dashboard (engagement metrics, A/B comparisons)
- BOT management UI (multiple BOT identities per user)

### 3.3 Not Yet Started
- Multi-tenancy (currently single-user only; data model has no `tenant_id`)
- Subscription / billing
- Production deployment
- Monitoring & alerting

## 4. Key Engineering Decisions & Roadmap

These are documented as "decisions pending or recently made". Do not implement without explicit user approval.

### 4.1 LLM Provider Abstraction (Short-term, recommended)
The project may switch from OpenAI to Gemini, Grok, or Claude. Implementation guideline:

- All LLM calls must go through a single internal interface (e.g., `app/services/llm.py:LLMClient`).
- Recommended implementation: use [`litellm`](https://github.com/BerriAI/litellm) — a unified client that supports OpenAI / Anthropic / Google / xAI with the same call signature. Provider switch becomes a single config / env var change.
- If `litellm` is unsuitable, write a thin in-house wrapper with the same shape: `LLMClient.complete(messages, model, temperature, ...) -> str`.

### 4.2 `run.py` Decomposition (Short-term)
`run.py` is currently ~30 KB — too large for healthy maintenance. The project already uses `app/blueprints/`. Move remaining handlers / setup logic into appropriate blueprints, leaving `run.py` as a thin entry point (Flask app factory + WSGI export).

### 4.3 Multi-tenancy Foundation (Mid-term, before public release)
Required well before opening subscriptions:

- Add `tenant_id UUID NOT NULL` to every domain table via Alembic migrations.
- Bind `current_user` to a tenant (user-tenant join table, or single tenant per user for v1).
- Apply Postgres **Row-Level Security (RLS)** with policies keyed on `tenant_id` for defense-in-depth.
- Refactor queries to filter by tenant context (FastAPI's dependency-injection pattern can be mimicked in Flask via app-context globals).

### 4.4 BOT Scheduler (Mid-term)
Needed once distribution moves beyond manual triggering. Options:

- **APScheduler** (in-process, lightweight) — recommended for the next phase. Easy to embed in the Flask app.
- **Celery + Redis** — for higher scale. Migrate when single-process scheduling becomes a bottleneck.
- **AWS EventBridge + Lambda** — viable if going serverless.

### 4.5 Production Deployment Target (Pre-prod)
The user has experience with AWS Bitnami from the Derma Consul backend. Reasonable options:

- **AWS Elastic Beanstalk** (Flask-friendly, managed) — recommended starting point.
- **AWS ECS Fargate** — better isolation if you outgrow EB.
- **AWS Lambda Container Image** — serverless route, requires gunicorn → Mangum/AWS adapter.

DB on **Amazon RDS for PostgreSQL** in all cases.

### 4.6 Subscription / Billing (Pre-revenue)
- Plan: **Stripe Billing** with Stripe Customer Portal.
- Implement after multi-tenancy and core platform are stable.

### 4.7 Observability (Pre-prod)
- CloudWatch (logs / metrics)
- Sentry (errors)
- Structured logging (`structlog`) with correlation IDs

## 5. Human-in-the-Loop Workflow (CRITICAL)

The product's value proposition rests on a strict approval model. **No autonomous publishing.**

```
[Collect]   → X / note posts ingested
[Aggregate] → weighted scoring (calculate_weights.py logic)
[Generate]  → LLM produces post draft(s)
[Approve]   → HUMAN reviews each draft on the dashboard:
                - approve as-is, OR
                - edit the text, OR
                - reject and regenerate
[Schedule]  → human sets publish time (or accepts proposed time)
[Publish]   → BOT posts at scheduled time via X API v2
```

- **Every** outbound post requires explicit human approval. There is no "set-and-forget auto post" mode.
- Edits made by the human after approval and before publish must be auditable (store both original LLM output and final published text).
- Failed publishes (rate limit, auth error, X API outage) must surface in the UI and not silently retry indefinitely.

## 6. Directory Structure

```
.
├── run.py                 # Main entry point (target for decomposition; see §4.2)
├── app/                   # Flask application
│   ├── blueprints/        # Modular route groups (continue migrating here)
│   ├── templates/
│   └── ...
├── models.py              # SQLAlchemy models (consider moving into app/)
├── utils_db.py            # DB helpers
├── calculate_weights.py   # Aggregation / scoring logic
├── generate_test_data.py  # Fixture generator
├── alembic/               # DB migrations
├── alembic.ini
├── static/                # CSS / JS / vendor assets
├── templates/             # Top-level templates (likely to merge with app/templates/)
├── flask_session/         # Server-side session storage (gitignored content)
├── logs/
├── tmp/
├── docs/                  # Design docs, ADRs
├── docs/ai_contexts/      # Session logs (created by /eod)
├── requirements.txt
├── Procfile
└── startup.sh
```

The flat structure (some files at repo root, some in `app/`) is a known cleanup target. When refactoring, move root-level Python files into `app/` modules with clear responsibility (`app/services/`, `app/scoring/`, etc.) — but only do this with user approval and as a focused PR.

## 7. Forbidden / Sensitive Areas

Claude Code MUST NOT:
- Read or write `.env`, `cookies.txt`, or any file containing API keys / OAuth tokens.
- Commit any test data containing real X usernames, real user content, or PII.
- **Modify, rebase, or delete existing alembic migration files.** Always add a NEW migration.
- Modify `flask_session/`, `logs/`, `tmp/`, or `__pycache__/` (these are runtime artifacts).
- Bypass the human-approval gate in §5. Even in "test mode", outbound API posts to X / note must require explicit approval.
- Disable or weaken Flask-Talisman, Flask-Limiter, or CSRF (Flask-WTF) without explicit user approval.

Sensitive behaviors that require explicit approval before implementation:
- Changes to the LLM provider abstraction interface.
- Schema changes that affect existing tables (column drops, type changes, index removals).
- Any change to the X API auth flow.

## 8. Branch & PR Workflow (MANDATORY)

These rules apply to ALL changes initiated by Claude Code, **even single-line edits**. There are no "too small to bother" exceptions.

### 8.1 Branch Strategy
- `main` is protected. Direct commits or pushes to `main` are FORBIDDEN.
- All Claude Code work must happen on a feature branch named `feat/claude/<topic>`.
  - Examples: `feat/claude/llm-abstraction`, `feat/claude/decompose-run-py`, `feat/claude/add-tenant-id`
- `<topic>` must reflect the current task, not a leftover topic from an earlier branch.
- At the start of every session, run `git status` and `git branch --show-current`.
  - If on `main`: create a new branch immediately, before any edit.
  - If on an existing `feat/claude/*` branch:
    - If that branch already has an open or merged PR → **create a new branch** for the current task.
    - If the existing branch's topic clearly differs from the new task → **create a new branch**.
    - If continuing the exact same topic with no PR yet → stay on the current branch.
  - When in doubt, prefer a new branch. Small, focused PRs are easier to review than mixed-topic ones.

### 8.2 Commit / Push / PR Flow (MANDATORY — Execute, do not just propose)

When the user-requested work is functionally complete (the change does what the user asked), Claude Code MUST execute the following steps **itself**, without waiting for further instruction:

1. Review the changes:
   ```
   git status
   git diff --stat
   git diff
   ```
2. Stage the relevant files explicitly (avoid `git add -A` to prevent accidental inclusion):
   ```
   git add <file1> <file2> ...
   ```
3. Commit with a Conventional Commits message (see §10.1):
   ```
   git commit -m "<type>: <short imperative description>"
   ```
4. Push the feature branch:
   ```
   git push -u origin feat/claude/<topic>
   ```
5. Create the Pull Request via GitHub CLI:
   ```
   gh pr create --base main --head feat/claude/<topic> --title "<title>" --body "<body>"
   ```
6. Display the resulting PR URL in chat for the user to review.

**Important:** "propose" in this section means "execute the commands yourself and report the result", not "show the user the commands and wait". The user reviews and merges the PR via the GitHub UI. Claude MUST NOT merge.

For multi-stage tasks where intermediate commits make sense, ask the user "ここまでで一旦コミットしますか？" before each commit, but still execute the full push/PR flow when the unit is complete.

If any step fails (e.g., `gh pr create` returns an authentication or merge-conflict error), surface the error verbatim and ask the user how to proceed before retrying.

## 9. Pre-production Safety Rules

CA is not yet in production, but is approaching it. Treat the codebase as if it will go live soon:

- **Auth & session handling:** never bypass Flask-Login decorators on protected routes.
- **Rate limiting:** never remove or relax Flask-Limiter rules without approval.
- **API quotas:** the X API has hard rate limits. Code that calls X APIs must respect retry-with-backoff and surface 429 errors clearly.
- **Migrations:** every schema change ships as a separate Alembic migration. Migrations must be **forward-only safe** (no destructive `op.drop_column` of in-use columns without a deprecation step).
- **Test data:** use synthetic data only (Faker / generated fixtures). No real X account content in committed fixtures.

## 10. Commit & Coding Conventions

### 10.1 Commits
- Follow Conventional Commits prefixes: `feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`, `perf:`, `style:`
- Subject in English (under 72 chars). Body may be Japanese.
- One logical unit per commit.

### 10.2 Python Style
- Format: `black` (line length 100)
- Lint: `ruff`
- Type hints required on public function signatures and on all Pydantic-style data classes.
- Pydantic v2 is preferred for request/response schemas (`pydantic==2.12.x` is in requirements).
- Async I/O uses `httpx.AsyncClient` (already in requirements). New blocking outbound calls should not use `requests` for new code; prefer `httpx` even when running synchronously (`httpx.Client`) for consistency.

### 10.3 Logging
- Use `structlog` in new code (add to requirements when first used). `print()` is forbidden in production code paths.
- Do not log API tokens, OAuth secrets, or full LLM prompts (some contain user content). Mask sensitive fields.

### 10.4 SQLAlchemy / Alembic
- Models inherit from a shared `Base`. New tables must include `created_at`, `updated_at` (UTC, server-default `now()`).
- Alembic migrations: one file per logical change. Never edit a previously merged migration; add a new one.

## 11. Forbidden Operations

Claude Code MUST NOT:
- Read or write `.env`, `cookies.txt`, `*.key`, `*.pem`, or any file containing credentials.
- Commit real X / note user data, real user PII, or real API tokens. Use synthetic data via `generate_test_data.py`.
- Push to or modify the `main` branch directly.
- Modify, rebase, or delete existing alembic migration files.
- Disable or weaken Flask-Talisman headers, Flask-Limiter rate limits, or CSRF.
- Bypass the human-approval gate (§5) for outbound posts.
- Run destructive database operations against any environment without explicit approval.

## 12. Session Startup Checklist

At the start of every session in this repository, Claude Code must:

1. Run:
   ```
   git status
   git branch --show-current
   ```
2. If the current branch is `main`, create a new feature branch (`feat/claude/<topic>`) before any edit.
3. Skim the most recent files in `docs/ai_contexts/` (if present) for context from prior sessions.
4. Confirm the user's stated task is consistent with §8〜§11. If a conflict exists, surface it BEFORE acting.

## 13. Inheriting Context from Prior LLM Sessions

This project's earlier development was assisted by other LLMs (notably Gemini and OpenAI in different roles), under context-window constraints. Some descriptions in this CLAUDE.md may be **incomplete or inconsistent** with the current code.

- §1〜§7 of this file is a **starting hypothesis**, not ground truth. The actual source code (`run.py`, `app/`, `models.py`, `alembic/versions/`) is authoritative.
- At session start, after `git status`, skim the most recently modified files in `app/` and the latest `docs/ai_contexts/session_*.md` to ground yourself in the current state.
- When you find a clear discrepancy between this CLAUDE.md and the code (e.g., a function name that no longer exists, a directory that has moved, an architectural claim contradicted by implementation), **propose a CLAUDE.md update** as part of your next commit on the current feature branch. Do not silently work around inconsistencies.
- The `session-archivist` subagent log written by `/eod` is the canonical record going forward. CLAUDE.md should be kept in sync with it.

## 14. End-of-Session Behavior

When the user shows signs of wrapping up the day's session (e.g., says "終わります", "今日はここまで", "good night", "thanks, that's all", or signs off after substantive work without invoking `/eod`), Claude Code should proactively offer:

> 今日のセッションログを `/eod` で記録しますか？

- If the user agrees, invoke `/eod`.
- If the user declines or stays silent, do not push further within the same session.
- Skip this prompt entirely when the session was trivial (no commits, no edits, just a quick Q&A).

This is a courtesy reminder, not enforcement. The user retains final authority over whether to log.
