<p align="center">
  <img src="apps/web/public/site/brand/vaqard-horizontal.svg" alt="Vaqard" width="260">
</p>

<p align="center">
  <b>The encrypted HR document vault with proof.</b><br>
  Every offer letter, payslip and scan is encrypted before it touches the disk, searchable even inside scanned pages,
  opened only by the roles allowed to see it, and recorded in an audit log nobody can quietly edit.
</p>

<p align="center">
  <a href="https://vaqard.vaquah.in">Website</a> ·
  <a href="docs/SECURITY_NOTE.md">Security</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/API.md">API</a> ·
  <a href="docs/runbooks/deploy.md">Deploy</a> ·
  <a href="docs/README.md">All docs</a>
</p>

<p align="center">
  <a href="https://github.com/Hetav-spam/vaqard/actions/workflows/ci.yml"><img src="https://github.com/Hetav-spam/vaqard/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/encryption-AES--256--GCM-203864" alt="AES-256-GCM">
  <img src="https://img.shields.io/badge/key%20wrap-ML--KEM--768%20%2B%20X25519-1564C0" alt="ML-KEM-768 + X25519">
  <img src="https://img.shields.io/badge/audit-SHA3--256%20%2B%20ML--DSA--65-132549" alt="SHA3-256 + ML-DSA-65">
</p>

---

## Why Vaqard

HR teams keep the most sensitive files a company has: identity proofs, salaries, appraisals and exit letters. They
usually sit in shared drives where anyone with the link can open them and nobody can say who did. Vaqard gives each
company its own vault on its own server, with encryption, role-based access and a tamper-evident log that the company
can verify itself.

## Features

| | |
|---|---|
| **Encrypted storage** | AES-256-GCM with a fresh key per file, encrypted in memory. The plain file never touches the disk. |
| **Post-quantum key wrap** | Each file key is sealed with hybrid ML-KEM-768 + X25519 under a master key kept in a Docker secret, never in the code or the database. |
| **Your key, only yours** | One master key per install, made on the company's server. Right after setup the first admin downloads it once as a Recovery Kit sealed with a passphrase they choose (Argon2id + AES-256-GCM; optionally split into Shamir shares, `split_recovery`) and types back its last 8 characters; it is never shown again. Harkeswanen keeps no copy. |
| **Search inside scans** | Tesseract OCR reads scans and phone photos at upload; SQLite FTS5 search with highlighted snippets, filtered by role inside the query. |
| **Automatic document types** | Keyword rules first, an AI model (Gemini or Ollama) as fallback; HR can correct any type and the change is logged. |
| **Your roles, your rules** | Each company defines its role ladder and a 12-permission matrix; actions can need approval from someone ranked higher; employees upload only against an HR request. No built-in admin. One server-side gate checks every request. |
| **Watermark on every copy** | Always on: every view and download (PDF, image, Word, text) carries who and when; a file that can't be stamped is refused. `leak_tracer` adds a per-copy trace code. |
| **Tamper-evident audit log** | Append-only, SHA3-256 hash-chained, with ML-DSA-65 signed checkpoints. Verify the whole chain in one click. |
| **Email sign-in codes** | After the password, a one-time code is emailed on sign-up and on each new browser. On by itself once SMTP is set (Resend's free tier works). |
| **Native apps** | Android, iPhone/iPad (Capacitor) and Windows, macOS, Linux (Tauri) with screenshot protection where the platform allows it; companies can open documents only in the apps (`screen_protect`). |
| **Insider alerts and breach kit** | Decoy files and audit-log rules raise alerts (`insider_alerts`); a 72-hour kit drafts the DPDP Board and CERT-In notices from the log (`breach_kit`). |
| **Guide and vault health** | Role tours, a setup checklist and a vault-health score, all computed by the server from the audit log. |
| **Extras, switched on per company** | Two-person deletion, retention with crypto-shredding, Aadhaar/PAN masking in the index, "who opened my files" for employees, live security proofs. |

## Security at a glance

| Layer | What Vaqard uses | Where |
|---|---|---|
| File contents | AES-256-GCM, 256-bit key and 96-bit nonce per file | `apps/api/vaqard/crypto.py` |
| File keys | ML-KEM-768 + X25519 hybrid wrap (Python `cryptography`) | `apps/api/vaqard/crypto.py` |
| Master key | 32-byte secret file mounted read-only, outside the image and the database; fingerprint bound at first start; handed to the owner once as a Recovery Kit | `docker-compose.yml`, `secrets/`, `main.py` |
| Abuse limits | Per-IP and per-user rate limits, upload cap before reading, setup code (12+ characters) | `apps/api/vaqard/ratelimit.py` |
| Passwords and sessions | Argon2id, lockout after 5 failures, sessions revoked on password or role change | `apps/api/vaqard/auth.py` |
| Audit log | SHA3-256 hash chain, database triggers block UPDATE and DELETE, ML-DSA-65 signed checkpoints | `apps/api/vaqard/audit.py` |

Read the full model and its limits in [docs/SECURITY_NOTE.md](docs/SECURITY_NOTE.md). To report a vulnerability, see
[Security disclosure](https://vaqard.vaquah.in/security-disclosure).

## Architecture

```mermaid
flowchart LR
  subgraph Client["People"]
    E([Employee]):::person
    H([HR]):::person
    AD([Top role]):::person
  end
  subgraph Server["One server per company (Docker)"]
    C["Caddy<br>HTTPS, Lets Encrypt"]
    subgraph App["vaqard container (read-only)"]
      W[React web app<br>+ public website]
      A[FastAPI API<br>one role gate]
      O[OCR<br>Tesseract + PyMuPDF]
      CL[Type detection<br>rules, then AI]
      S[Search<br>FTS5 or RAG]
      AU[Audit log<br>SHA3-256 chain]
    end
    V[(Vault<br>ciphertext only)]
    D[(SQLite<br>metadata, FTS5, audit)]
    K[[Master key<br>Docker secret, read-only]]
    R[(Redis cache<br>private network, sealed values)]
  end
  G[Gemini / Ollama<br>optional, guarded]
  KIT[/Recovery Kit<br>with the company owner/]

  E & H & AD -->|HTTPS| C --> W
  W -->|JSON + token| A
  A --> O & CL & S & AU
  A -->|AES-256-GCM| V
  A --> D
  K -.->|unwraps file keys| A
  CL -.->|masked text| G
  S -.->|masked, scoped| G
  S -.-> R
  K -.->|downloaded once at setup| KIT
  classDef person fill:#1564C0,color:#fff,stroke:#0E4F9C
```

One install per company: one container image (API plus the built web app), one data volume and one master key.
Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How it works, in diagrams

### Who sees what (role-based access)
Each company defines its own role ladder (a fresh install starts Employee < Clerk < HR < Head of department, with the
first person's title on top) and ticks permissions per role. Every list, search result and file link goes through the
same rule, decided on the server for each request.

```mermaid
flowchart LR
  subgraph Ladder["Role ladder (company-defined, lowest to highest)"]
    EMP[Employee<br>scope: own]
    CLK[Clerk<br>scope: department<br>read, no view]
    HR[HR<br>scope: department]
    TOP[Top role, e.g. Director<br>scope: all, every permission]
  end
  EMP -->|sees| OWN[Only their own documents]
  CLK -->|lists| LIST[Department list, no snippets,<br>opening refused]
  HR -->|sees| DEPT[Every document in their department]
  TOP -->|sees| ALL[All documents<br>+ audit log, people, roles]
  OWN & LIST & DEPT & ALL --> GATE{{"require(permission) + visible_clause()<br>one rule for list, search and open"}}
  GATE -->|needs approval?| APR[Approval from someone ranked higher<br>one ticket = one action]
```

### Uploading a document
The file is read, typed and encrypted in memory; only ciphertext ever touches the disk.

```mermaid
flowchart TD
  U([Someone with doc.upload, or an employee<br>answering an HR upload request]) --> P{Allowed to upload<br>for this employee?}
  P -- no --> X[403 + audit row: denied]
  P -- yes --> SN[Check real file type]
  SN --> OCR[Extract text in memory<br>PDF text or Tesseract OCR for scans]
  OCR --> M[Mask Aadhaar / PAN<br>in the search index]
  M --> T{Type rules match?}
  T -- yes --> TY[Type from keyword rules]
  T -- no --> AI[Ask AI with masked text] --> TY
  TY --> ENC[Fresh 256-bit key per file<br>AES-256-GCM encrypt]
  ENC --> WR[Wrap file key with<br>ML-KEM-768 + X25519]
  WR --> ST[(Vault: ciphertext<br>SQLite: wrapped key, metadata, index)]
  ST --> AL[Audit row: upload]
```

### Opening a file: allowed or denied
One request, one audit row: who, which file, when, and the outcome.

```mermaid
sequenceDiagram
  autonumber
  actor User
  participant Web as Web app
  participant API as FastAPI role gate
  participant DB as SQLite
  participant Vault
  participant Audit as Audit log
  User->>Web: Open a file link
  Web->>API: GET /api/documents/id/view (token)
  API->>DB: Re-read role, check scope for this file
  alt File is inside the user's scope
    API->>Vault: Read ciphertext
    API->>API: Unwrap key, decrypt in memory, check GCM tag
    API->>Audit: view, allowed
    API-->>Web: 200 + file
    Web-->>User: Shows the document
  else Someone else's file
    API->>Audit: view_denied, denied: outside role scope
    API-->>Web: 403
    Web-->>User: Access refused screen
  else Unknown or forged link
    API->>Audit: view_denied, denied: no such document
    API-->>Web: 404
    Web-->>User: No such document
  end
```

### Searching: full-text or RAG, always role-filtered
Under normal load the built-in index answers; under high load (or when an admin sets it) RAG answers, with a short cache.

```mermaid
flowchart TD
  Q([User searches]) --> F[Role filter first:<br>only files this user may open]
  F --> L{Server load high<br>or admin set Always RAG?}
  L -- no --> FTS[SQLite FTS5 + bm25<br>highlighted snippets]
  L -- yes --> C{In cache for this<br>exact scope?}
  C -- yes --> HIT[Cached result]
  C -- no --> RAG[Haystack: Gemini embeddings + BM25<br>on allowed files only]
  RAG --> GU[LLM guard: mask IDs, strip injection,<br>cap context, check answer]
  GU --> ANS[Results + one-line AI answer]
  FTS & HIT & ANS --> RE[Re-check every hit against the role gate]
  RE --> AR[Audit row: search, scope, result count, path]
  AR --> OUT([Results shown])
```

### Tamper-evident audit log
Each row stores the hash of the row before it, so changing or deleting any row breaks the chain; checkpoints are signed.

```mermaid
flowchart LR
  R1["Row 1: login<br>hash h1"] --> R2["Row 2: upload<br>prev h1, hash h2"] --> R3["Row 3: view, allowed<br>prev h2, hash h3"] --> R4["Row 4: view_denied<br>prev h3, hash h4"]
  R4 --> CP{{"Checkpoint<br>ML-DSA-65 signature over h4"}}
  DBT[Database triggers<br>block UPDATE and DELETE] -.-> R1 & R2 & R3 & R4
  VER[Verify chain<br>recompute every SHA3-256 link] -.-> CP
```

### Two-person deletion
No single admin can destroy a document; the file key is shredded only after a second admin approves.

```mermaid
stateDiagram-v2
  [*] --> Stored
  Stored --> Pending: Admin A requests delete, with reason
  Pending --> Stored: Admin B rejects
  Pending --> Pending: Admin A tries to approve own request, refused 409
  Pending --> Shredded: Admin B approves
  Shredded --> [*]
  note right of Shredded
    Ciphertext and wrapped key are destroyed.
    Audit rows stay: request, approve, purge.
  end note
```

### Class diagram

The main backend classes, their key fields and methods, and how they use or contain each other (wiring as done in `main.py`).

```mermaid
classDiagram
    class Settings {
        +Path data_dir
        +Path master_key_file
        +frozenset features
        +int jwt_ttl_minutes
        +db_path() Path
        +on(feature) bool
    }
    class Database {
        +Connection conn
        +RLock lock
        +tx() Connection
        +one(sql, params) Row
        +all(sql, params) list
    }
    class KeyRing {
        +bytes jwt_secret
        +wrap(dek, doc_id) WrappedKey
        +unwrap(wk, doc_id) bytes
        +sign(message) bytes
        +verify(signature, message) bool
    }
    class WrappedKey {
        +bytes eph_pub
        +bytes kem_ct
        +bytes nonce
        +bytes wrapped
        +to_bytes() bytes
    }
    class AuditLog {
        +Database db
        +KeyRing keys
        +record(username, role, action, doc_id, doc_name, detail) int
        +list(limit, offset, action, outcome) tuple
        +verify() dict
        +seal() dict
    }
    class User {
        +str username
        +str role
        +str department
        +str employee_id
        +str search_scope
        +frozenset permissions
        +can(permission) bool
    }
    class Classification {
        +str doc_type
        +str source
        +float confidence
        +list matched
    }
    class Stored {
        +str doc_id
        +Classification classification
        +dict masked
    }
    class RagSearch {
        +Database db
        +RagConfig cfg
        +LlmGuard guard
        +LoadMeter meter
        +TTLCache cache
        +search(user, q) dict
        +index_doc(doc_id) int
        +should_use() tuple
    }
    class LoadMeter {
        +track(kind)
        +snapshot() dict
        +high(cfg) tuple
    }
    class TTLCache {
        +str backend
        +get(key) dict
        +set(key, value, ttl)
    }
    class LlmGuard {
        +record
        +int max_chunks
        +int max_chars
        +embed(texts, task, actor, role, purpose) list
        +prepare(chunks, allowed, rep) list
        +check_answer(answer, sent, outside, rep) str
        +answer(query, chunks, allowed, outside) str
    }

    Settings ..> Database : db_path
    Settings ..> KeyRing : master_key_file
    KeyRing ..> WrappedKey : wraps per-file key
    AuditLog --> Database : appends rows
    AuditLog --> KeyRing : signs checkpoints
    Stored *-- Classification
    RagSearch --> Database : rag_chunks
    RagSearch *-- LlmGuard : guard
    RagSearch *-- LoadMeter : meter
    RagSearch *-- TTLCache : cache
    RagSearch ..> User : scopes search
    LlmGuard ..> AuditLog : record callback
```

### Object diagram

A snapshot during the demo: who holds which role, which documents each user may open, and the audit entries written when HR opened a file and an employee was refused.

```mermaid
classDiagram
    class employee["employee : Role"] {
        name = employee
        search_scope = own
    }
    class hr["hr : Role"] {
        name = hr
        search_scope = dept
    }
    class riya["emp.riya : User"] {
        role = employee
        search_scope = own
        department = Operations
        employee_id = EMP0142
    }
    class hrops["hr.ops : User"] {
        role = hr
        search_scope = dept
        department = Operations
        employee_id = EMP0301
    }
    class offer["offer : Document"] {
        filename = offer_EMP0142.scan.pdf
        doc_type = Offer letter
        department = Operations
        owner_employee_id = EMP0142
        is_scan = true
    }
    class appraisal["appraisal : Document"] {
        filename = appraisal_EMP0118_2026.scan.pdf
        department = Operations
        owner_employee_id = EMP0118
    }
    class entry1["entry1 : AuditEntry"] {
        username = hr.ops
        action = view
        doc_name = offer_EMP0142.scan.pdf
        detail = allowed
    }
    class entry2["entry2 : AuditEntry"] {
        username = emp.riya
        action = view_denied
        doc_name = appraisal_EMP0118_2026.scan.pdf
        detail = "denied: outside role scope"
    }

    riya --> employee : has role
    hrops --> hr : has role
    riya ..> offer : can open (own)
    riya ..> appraisal : refused (403)
    hrops ..> offer : can open (dept)
    hrops ..> appraisal : can open (dept)
    entry1 --> offer : about
    entry2 --> appraisal : about
```

### Data model (ER)

The SQLite tables created in `db.py` (plus `rag_chunks` from `rag.py`), their key columns, and how they reference each other; dashed lines are logical links with no SQL foreign key.

```mermaid
erDiagram
    roles {
        text name PK
        text search_scope "own, dept or all"
        text permissions "JSON array"
    }
    employees {
        text employee_id PK
        text name
        text department
    }
    users {
        text username PK
        text name
        text password_hash
        text role FK
        text department
        text employee_id FK
    }
    doc_types {
        text name PK
        text keywords "JSON array"
    }
    documents {
        text id PK
        text filename
        text doc_type FK
        text department
        text owner_employee_id FK
        int is_scan
        blob wrapped_key "ML-KEM-768 plus X25519"
        text cipher_sha3
        text uploaded_by
        text created_at
    }
    docs_fts {
        text doc_id FK
        text filename
        text content "FTS5 index"
    }
    rag_chunks {
        text doc_id PK
        int chunk_no PK
        text content
        blob embedding
    }
    delete_requests {
        int id PK
        text doc_id FK
        text requested_by
        text reason
        text status "pending, approved or rejected"
        text decided_by
    }
    audit_log {
        int id PK
        text ts
        text username
        text role
        text action
        text doc_id FK
        text detail
        text prev_hash
        text hash "SHA3-256 chain"
    }
    audit_checkpoints {
        int id PK
        int upto_id FK
        text chain_hash
        blob signature "ML-DSA-65"
    }
    login_challenges {
        text id PK
        text username FK
        text code_hash
        text expires_at
    }
    trusted_devices {
        text username PK
        text device_hash PK
        int token_version
    }
    app_settings {
        text key PK
        text value
    }

    roles ||--o{ users : "granted to"
    employees |o--o| users : "logs in as"
    employees ||--o{ documents : owns
    doc_types ||..o{ documents : classifies
    documents ||..|| docs_fts : "indexed in"
    documents ||..o{ rag_chunks : "chunked into"
    documents ||..o{ delete_requests : "subject of"
    documents |o..o{ audit_log : about
    audit_log ||..o{ audit_checkpoints : "sealed by"
    users ||..o{ login_challenges : "signs in via"
    users ||..o{ trusted_devices : trusts
```

## Quick start

Requires Docker.

```bash
git clone https://github.com/Hetav-spam/vaqard.git && cd vaqard
cp .env.example .env            # set VAQARD_SEED_DEMO=1 for the fictional sample vault
docker compose up --build
```

Open **http://localhost:8080**.

- **Production** (`VAQARD_SEED_DEMO=0`, the default): put a `VAQARD_SETUP_CODE` of 12+ characters in `.env` first. The first visit shows a setup screen (it asks for that code) that creates your company and
  its first person, at the top of your role ladder. There are no default accounts.
- **Demo** (`VAQARD_SEED_DEMO=1`): 10 fictional documents (4 scanned) for *Orion BPO Services (fictional)* and demo users
  (one-click sign-in on the login page; the shared password, `VAQARD_DEMO_PASSWORD`, is never sent to the browser):

| User | Role | Sees |
|---|---|---|
| `emp.riya`, `emp.arjun` | Employee | their own documents |
| `hr.ops`, `hr.fin` | HR | their department's documents |
| `admin`, `admin2` | Admin | everything, plus the audit log |

The first start creates `secrets/master_key` (git-ignored) and binds the vault to it. Right after setup the first admin
downloads it once as a Recovery Kit sealed with a passphrase they choose (restore with `scripts/open_kit.py`). **Keep it offline, and the passphrase separately.** Without it the vault cannot be opened, and nobody else has a copy.

> **Caution:** `docker compose down -v` deletes the data volume (every document and the audit log). The key stays.

## Configuration

All settings are environment variables, read from `.env` by Docker Compose.

| Variable | Default | Purpose |
|---|---|---|
| `VAQARD_SEED_DEMO` | `0` | `1` seeds the fictional demo company on first start |
| `VAQARD_FEATURES` | *(empty)* | Comma list or `all`: `retention`, `two_person_delete`, `types_ui`, `proofs_page`, `access_view`, `id_masking`, `guide`, `site`, `email_otp`, `rag_search`, `insider_alerts`, `breach_kit`, `leak_tracer`, `split_recovery`, `screen_protect`, `analytics`, `experiments`, `contact_sales`, `support`, `email_invites`, `error_reports`, `data_requests` (`all` skips the ones that need settings). `watermark` and `roles_ui` are still accepted; both are now always on |
| `VAQARD_*` | | Any setting can be given as `VAQARD_<NAME>`; it wins over `KAVACH_<NAME>` |
| `VAQARD_AI_PROVIDER` | `ollama` | `gemini`, `ollama` or `none` for the type-detection fallback |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | | Google AI Studio key and model |
| `VAQARD_RAG_MIN_SIMILARITY` | `0.72` | RAG: cosine a file needs to be listed without a word match (word matches always count) |
| `GEMINI_EMBED_MODEL`, `VAQARD_RAG_MODE`, `VAQARD_RAG_OCR_BUSY`, `VAQARD_RAG_SEARCH_BUSY`, `VAQARD_RAG_CACHE_TTL` | `gemini-embedding-001`, `auto`, `2`, `8`, `300` | Load-aware RAG search (`rag_search`): high load = uploads in OCR or concurrent searches at or above the threshold |
| `VAQARD_ALERT_BULK_COUNT`/`_MINUTES`, `VAQARD_ALERT_DENIED_COUNT`/`_MINUTES`, `VAQARD_ALERT_SWEEP_COUNT`/`_MINUTES`/`_TYPES`, `VAQARD_ALERT_OFFICE_HOURS`, `VAQARD_ALERT_WORKDAYS`, `VAQARD_ALERT_TZ` | `20`/`10`, `5`/`10`, `5`/`60`/pay types, `08:00-20:00`, `0,1,2,3,4,5` (Mon-Sat), `Asia/Kolkata` | Insider alert rules (`insider_alerts`) |
| `VAQARD_REDIS_URL`, `VAQARD_REDIS_PASSWORD_FILE` | `redis://redis:6379/0`, `/run/secrets/redis_password` | The install's own Redis for the RAG cache (private network; keygen makes the password) |
| `VAQARD_RATE_LIMITS`, `VAQARD_TRUST_PROXY`, `VAQARD_MAX_UPLOAD_MB` | `1`, `0`, `20` | Rate limits on; take the client IP from Caddy's header (set to `1` by the production compose file); upload cap |
| `VAQARD_LLM_MAX_CHUNKS`, `VAQARD_LLM_MAX_CHARS` | `5`, `6000` | LLM guard: most excerpts and characters sent to Gemini per answer |
| `OLLAMA_URL`, `OLLAMA_API_KEY`, `OLLAMA_MODEL` | `https://ollama.com` | Ollama Cloud, or a local Ollama |
| `VAQARD_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_FROM`, `_TLS` | port `587`, `starttls` | Mail server; with host and sender set, email sign-in codes switch on (`VAQARD_EMAIL_OTP=0` opts out) |
| `VAQARD_PUBLIC_URL`, `VAQARD_SUPPORT_EMAIL`, `VAQARD_SALES_EMAIL`, `VAQARD_SENTRY_DSN` | | Links in emails; inboxes for `support` and `contact_sales`; GlitchTip DSN for `error_reports` |
| `VAQARD_ADMIN_2FA` | `1` (`0` in demo installs) | Admins must set up an authenticator app (TOTP) before anything else |
| `VAQARD_SETUP_CODE` | *(empty)* | Required: first-run setup is refused without this code (12+ characters); there is no public sign-up |
| `VAQARD_PORT` | `8080` | Port on the host |

With `site` on, the public website is served at `/` and the dashboard moves to `/app`. Without a reachable AI model,
the keyword rules still detect every sample type.

## Deployment

A public install runs the same Compose file behind Caddy, which gets and renews the HTTPS certificate itself:

```bash
docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d --build
```

Step-by-step for a free Oracle Cloud server and a Hostinger DNS record: [docs/runbooks/deploy.md](docs/runbooks/deploy.md).

Paying companies get their server from the **control plane** ([control-plane/](control-plane/README.md)): Razorpay
checkout first, then one Oracle server per company with a cell agent, office-hours scale-to-zero, renewals and nightly
encrypted backups. It never holds documents, OCR text or keys. Runbook: [docs/runbooks/control-plane.md](docs/runbooks/control-plane.md).

## Development

```bash
# API (Python 3.12+, Tesseract: brew install tesseract / apt install tesseract-ocr)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

cd apps/api && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
python scripts/init_secrets.py && uvicorn vaqard.asgi:app --reload --port 8000

# Web (Node 22+, pnpm), from the repo root in another terminal
pnpm install && pnpm dev:web     # http://localhost:5173, proxies /api to :8000

# Everything CI runs
pnpm turbo run lint typecheck test build
```

### Repository layout

```
apps/api/      FastAPI service: crypto, vault, OCR, classification, search, auth, audit, progress; tests/
apps/web/      React + Vite dashboard (src/) and the pre-rendered public website (src/site/)
apps/mobile/   Capacitor shells for Android, iPhone and iPad; apps/desktop/: Tauri for Windows, macOS, Linux
control-plane/ Harkeswanen's sign-up, billing, provisioning, wake gate, lifecycle and staff console (own CI)
deploy/        Caddy and the production Compose override, Oracle Cloud cloud-init
docs/          All project docs, indexed in docs/README.md (plan, ADRs, security, compliance, runbooks)
```

## Testing

CI runs API tests, web lint, typecheck, tests and build, a Docker build with a first-run smoke test, CodeQL, dependency
audits and a secret scan on every pull request.

`apps/api/tests/test_proofs.py` turns the security claims into tests: the stored file is unreadable, tampering is
detected, OCR finds a phrase in each scan, out-of-role access returns 403 and is never listed, every action is audited,
and UPDATE and DELETE on the audit log are blocked while the chain still verifies.

## Roadmap

Planned work is in [docs/FUTURE_UPDATES.md](docs/FUTURE_UPDATES.md); what must happen before the first paying company
is in [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) (accounts, legal review, Razorpay and Oracle set-up, store listings).

## Company

Vaqard is a product of **Harkeswanen**. It started as an entry to IMS Hackathon 2026 (Nucleii & PMO track, problem
NUC-09) and is now developed as a commercial product.

## License

Proprietary. Copyright © 2026 Harkeswanen. All rights reserved. Built on open-source dependencies; sample data is
fictional.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:28 IST · Point repo URLs at Hetav-spam/vaqard after the repo rename
- 2026-12-07 03:08 IST · Docs: follow-up for PRs 28, 30 and 31 (control plane, passphrase kit)
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-07 02:43 IST · Website, README diagrams and graphify brought up to date with the commercial release
- 2026-12-07 02:36 IST · No secrets on screen or in logs
- 2026-12-06 23:41 IST · Docs: sync with merged PRs 22-26, cross-links, Razorpay replaces BillDesk
- 2026-12-06 22:52 IST · Admin pages for alerts, breach kit, leak tracer and split recovery; docs and checklists
- 2026-12-06 22:52 IST · Native apps with screenshot protection (feature #11)
- 2026-12-06 22:46 IST · Vaqard: accept VAQARD_* settings, domain vaqard.vaquah.in, docs renamed
- 2026-12-06 21:14 IST · Search: scope RAG cache per install and user, add relevance and out-of-scope guards
- 2026-12-06 21:10 IST · Rebrand: Kavach is a product of Harkeswanen
- 2026-12-05 14:54 IST · README: architecture, flow, sequence, state, class, object and ER diagrams
- 2026-12-05 12:48 IST · Load-aware search: Haystack RAG + Upstash cache under high load, LLM guard harness (#18)
- 2026-12-05 07:18 IST · Email sign-in codes, website polish, installable app (#15)
- 2026-12-05 05:52 IST · Deploy kit for kavach.vaquah.in; setup code; prices hidden; new README (#14)
- 2026-12-05 02:28 IST · AI provider switch: Gemini for the product, Ollama kept for the finale
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
- 2026-12-05 01:14 IST · Initial commit
<!-- /doc-log:end -->
