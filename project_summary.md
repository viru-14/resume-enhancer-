# NxtWave Resume Enhancer — Production Roadmap (v1)

> Usage: give Claude Code this **Project Summary** first, then one milestone at a time, in order. Every milestone is self-contained, ends in a runnable/testable state, and never requires rework by a later milestone.

---

## PROJECT SUMMARY (paste this with every milestone)

**What this is:** A website where students improve resumes for placements. A student uploads a resume (PDF only) or has the AI build one from their verified portfolio, optionally sets a target (JD / role / company), and receives: an overall score, per-section scores, and individually accept/reject-able suggestions (resume edits, project swaps, course actions). The site also hosts **master storage** — the student's verified portfolio (projects, certificates, experience) guarded by a binary admission gate.

**Stack:** Django + Django REST Framework (backend), React (frontend), PostgreSQL (jsonb for documents, relational for everything else), Celery + Redis (async pipeline jobs), Anthropic API (all LLM calls through one shared service layer).

**Non-negotiable architecture principles (every milestone obeys these):**
1. **One canonical spine.** Everything reads/writes a single structured `ResumeDoc` JSON object. No layer ever operates on raw PDF text or free text. Every item has an `id`; every portfolio-sourced item has a `source_id` pointing into master storage.
2. **Content ≠ presentation.** The LLM only ever writes content into the object. Fixed templates render it. This makes output ATS-safe by construction.
3. **Deterministic wherever a number is shown.** ATS score and composite score are pure code. LLM only for judgment (match rubric, coherence) and phrasing (bullets).
4. **Storage is the source of truth.** Resume claims beyond what storage holds are flagged, never trusted. The AI can never invent a project/experience — it selects from ID'd, already-admitted candidates.
5. **Binary admission gate.** Nothing enters master storage without passing accept/reject with specific, fixable reasons. Downstream treats every stored item as trusted — no confidence tiers anywhere.
6. **Fixed pipeline, not an agent.** ingest → assemble context → evaluate (ATS + match) → composite score → suggest → generate → render. A state machine with independently testable steps.
7. **Multiple templates (3–4) as views.** `ResumeDoc` stores the superset of student data. A template = section view + slot bounds (min/max items, min/max bullets) + layout. Switching templates never loses data. Summary, projects, skills, education always exist; experience and certifications are variable.
8. **PDF-only input and output.** Reject all other uploads. Output PDFs must embed real clickable hyperlinks.
9. **Scalable by construction:** every module behind a service interface, prompts in a versioned registry, weights/bounds/rubrics in config or DB rows — never hardcoded in logic. v2 features (attestation, more templates, more item types) must slot in without refactors.

**Decisions locked (defaults — flip only if the owner says so):**
- Template selection: system recommends, student can override.
- Upload path includes a parse-confirmation step (student confirms parsed structure before evaluation).
- Experience items: admitted with lighter checks, stored with `evidence_type: "self_declared"`; attestation is v2.

---

## MILESTONE 0 — Foundation & Project Skeleton

> **Status: ✅ BUILT (2026-07-08).** Every file, every setting, and every decision (with the alternatives considered) is documented in [`docs/MILESTONE_0.md`](docs/MILESTONE_0.md). Quick start lives in [`README.md`](README.md).

**Why first:** every later milestone assumes this scaffolding; getting auth, config, async, and CI right now prevents rework everywhere.

**Build:**
- Monorepo: `backend/` (Django project, apps created empty now: `accounts`, `spine`, `storage`, `ingestion`, `context`, `evaluation`, `suggestions`, `generation`, `rendering`, `pipeline`, `ai`), `frontend/` (React + Vite + TypeScript + React Router + a query lib like TanStack Query).
- PostgreSQL wired; Celery + Redis wired with one demo task; settings split (base/dev/prod) via environment variables; secrets never in code.
- Auth: student accounts (email + password for v1), DRF token/JWT auth, login/register/logout endpoints + React pages. All API routes under `/api/v1/` (versioned from day one for v2).
- Global API error envelope: every error returns `{ code, message, details }` — consistent shape all future milestones reuse.
- Basic CI: lint (ruff/eslint), format, run tests on push. A seed/dev fixtures command.
- Frontend shell: authenticated layout, nav placeholders for Dashboard / My Portfolio / Resume Runs.

**Cases:** unauthenticated access → 401 with envelope; duplicate registration; password rules; CORS between React dev server and Django.

**Done when:** register → login → see empty dashboard; a Celery demo task round-trips; CI green.

---

## MILESTONE 1 — Data Spine: ResumeDoc Schema, Template Registry, Versioning

**Why now:** the object every other milestone reads/writes. Frozen here so nothing gets redesigned.

**Build:**
- `ResumeDoc` JSON Schema (formal, versioned, `schema_version` field inside the doc): `meta` (student_id, version, created_from upload|build, target_ref, template_id), `contact` (name, email, phone, links[]), `summary`, `sections[]` — experience, projects, skills (groups), education, certifications. Every item: `id` (uuid), optional `source_id`. Every bullet: `id`, `text`, optional `source_id`.
- Django models: `ResumeDocument` (student FK, jsonb doc, version int, parent_version FK, template FK, created_from, timestamps). Versions are append-only rows — never mutate a saved version.
- **Template registry as DB rows, not code:** `Template` (name, sections_included[], per-section bounds `{min_items, max_items, min_bullets, max_bullets}`, layout_key, recommendation_rules). Seed 3–4: (a) experience-led, (b) projects-heavy / no-experience (more project slots), (c) balanced with certifications, (d) fresher-minimal. Bounds live in the row → tuning bounds or adding template #5 is a data change, not a code change.
- Validation service: `validate_resume_doc(doc)` → schema validity; `validate_against_template(doc, template)` → bounds compliance, returns machine-readable violations (`section, rule, expected, actual`). Both pure functions, heavily unit-tested — generation (M8) re-prompts off these violation objects.
- Template recommender: pure function over profile shape (has experience? project count? certs?) → ranked templates + reasons. Tie-break rule: experience present → experience-led wins; student can override later.

**Cases:** data with no slot in any template (publications/awards) → fixed v1 taxonomy documented in the schema, anything outside is out of scope; two templates fit → tie-break + override; no template's minimums satisfiable → returns a distinct `PORTFOLIO_INSUFFICIENT` result (consumed by the portfolio guard in M4); template switch on same doc → re-validate against new bounds, report violations, never drop data; unknown `schema_version` → explicit migration path stub.

**Done when:** seed templates exist; validation functions pass a test matrix (valid doc, out-of-bounds doc, missing section, template switch); recommender ranks correctly for 4 canned profiles.

---

## MILESTONE 2 — Shared AI Service Layer

**Why now:** five later milestones make LLM calls. One hardened client now = no divergent ad-hoc calls later. This is the milestone that most protects future ones.

**Build (app `ai`):**
- `AIClient` service: single entry point for all LLM calls. Features: model-tier routing (`cheap` for parsing/coherence, `strong` for match/generation — mapped to model names in settings), forced-JSON mode with **response schema validation + automatic retry (bounded, e.g. 2 retries) on malformed output**, timeouts, exponential backoff on transient errors, per-call token/cost logging to a `LLMCallLog` table (student, purpose, model, tokens, latency, outcome).
- **Prompt registry:** prompts stored as versioned records (name, version, template text, model tier, response schema ref). Calls reference `prompt_name@version`. Changing a prompt = new version row → every past run stays reproducible.
- **Prompt-cache discipline:** client structured so large static blocks (rubric, course catalog, company context) are placed in the cacheable prefix and variable input (this resume, this target) comes last. This is the main per-call cost lever at student scale.
- Embedding helper (for M7 course pre-filter) behind the same service.
- A `FakeAIClient` for tests: deterministic canned responses so every later milestone's tests run without network.

**Cases:** provider down/timeout → typed exception the pipeline maps to a graceful user-facing state (never a raw 500); output fails schema after retries → typed failure, logged; runaway cost → per-student daily call/token budget enforced here centrally; prompt version referenced but missing → hard startup check.

**Done when:** a demo structured call round-trips; malformed-output retry proven via fake; cost log rows written; budget kicks in; all later milestones import only `AIClient`, never the SDK directly.

---

## MILESTONE 3 — Master Storage + Admission Gate

**Why now:** the trusted raw material. Build path (M4), reconciliation (M6), and swaps (M7) all need admitted items to exist.

**Build (app `storage`):**
- Models: `PortfolioItem` (student FK, type project|certificate|experience, status draft|under_review|accepted|rejected, payload jsonb, evidence_type, gate_result jsonb, timestamps). Type-specific payloads validated per type.
- Project submission: name, tech stacks[], GitHub URL, description (the words the AI will see — code is never read).
- **Gate pipeline — deterministic first, LLM second:**
  1. URL reachable? public? not empty? → reject with exact fix ("repo is private — make it public").
  2. Fork check: forked with no original commits by the student → reject/route to review.
  3. Manifest discovery: requirements.txt / package.json / go.mod / pom.xml etc. Monorepo rule: scan top level + one directory depth; multiple manifests → union of dependencies.
  4. **Stack check with the verifiability split:** maintain a mapping of claimed-tech → manifest evidence (React→`react`, Postgres→`pg`/`psycopg2`…) and a list of *non-manifest-verifiable* tech (databases as services, Docker, AWS, languages themselves). Verify only the verifiable set against the manifest union. Missing verifiable tech → reject naming exactly which ("you claimed Postgres; no postgres driver in dependencies"). Non-verifiable tech → pass through, never a rejection reason. **Both mappings are DB/config data, not code — extending them is a data change.**
  5. Cheap repo signals recorded (languages breakdown, commit count/recency) into `gate_result` for audit.
  6. LLM coherence check (cheap tier, via `AIClient`, prompt in registry): *given the student's description, the repo's language breakdown, dependency list, and file tree, do these tell one consistent story? Output accept/reject + the specific mismatch in one sentence.* Judges coherence, not "is this real."
- Gate returns `{ decision, reasons[] }`; every reason names the mismatch + the fix. Vague reasons are a bug.
- Certificates: credential URL/ID; deterministic check = URL reachable + issuer-domain sanity; unverifiable → route to review, not silent accept.
- Experience: lighter checks (fields complete, dates sane, description coherent via cheap LLM call), admitted as `evidence_type: "self_declared"`.
- **Release valve:** `under_review` status + admin review queue (Django admin is fine for v1) + student "add more evidence" note field. No manifest at all (static site, notebook) → routes here, never silent hard-reject.
- Edit an accepted item → re-runs the gate. Duplicate repo URL per student → dedupe reject. Repeated failures (e.g. 3+) → UI shows guidance link, no infinite loop.
- Rate-limit GitHub API calls; cache repo metadata briefly.
- **Frontend:** My Portfolio page — list with status chips, add/edit forms per type, rejection reasons displayed as a fix-it checklist, resubmit button.

**Cases covered:** private/404/empty repo; fork; no manifest; monorepo; partial stack match (claimed 3, manifest has 2 → name the missing one); non-verifiable stack (no false rejects); description contradicts repo; dead credential URL; duplicate; edit-triggers-regate; GitHub API down → submission parks as `under_review` with "verification pending", never lost.

**Done when:** a real repo passes end-to-end; each rejection case produces its specific reason; review queue works; portfolio UI complete.

---

## MILESTONE 4 — Ingestion (Both Entry Paths)

**Why now:** turns any entry into the spine. Needs M1 (schema) + M3 (build path pulls from storage).

**Build (app `ingestion`):**
- **Upload path:** accept PDF only — validate magic bytes, not extension; reject non-PDF/corrupt/password-protected with envelope errors. Size cap. PyMuPDF text extraction; if text layer absent/near-empty → Tesseract OCR fallback + set `flags.scanned=true` (ATS will penalize; UI tells the student "scanned PDF — links won't be clickable").
- Parse-quality signal: heuristics (extraction coverage, section-heading detection rate, ordering sanity) → `high|medium|low`.
- Mapping call (cheap tier, prompt registry): *given raw extracted resume text, map it into this exact ResumeDoc JSON schema; do not invent content; leave unknown fields null; preserve original wording of bullets.* Schema-validated via `AIClient`.
- **Parse-confirmation step:** UI renders the parsed structure as an editable review (sections, items, bullets). Low/medium quality → confirmation mandatory before pipeline continues; high → shown but skippable. Student corrections mutate the doc pre-evaluation. This is the safeguard against multi-column/table scramble and wrong-section drops.
- Non-English detection → v1 scope: reject cleanly with message (documented as v2 candidate).
- **Build path:** no parsing. Assemble `ResumeDoc` skeleton directly from accepted storage items + student profile. **Portfolio guard:** run template-minimums check (M1's `PORTFOLIO_INSUFFICIENT`); if no template satisfiable → block with a concrete list ("add at least 1 more project or 1 experience"), link to Portfolio, retry path.
- Both paths end identically: a persisted `ResumeDocument` v1 + quality flags.
- **Frontend:** entry screen ("Upload resume" / "Build for me"), upload with progress, confirmation/review screen, portfolio-guard screen.

**Cases:** non-PDF → immediate reject; encrypted/corrupt → reject with reason; scanned → OCR + flag + student notice; scrambled layout → low quality → mandatory confirm; empty/near-empty PDF → reject "no readable content"; parser drops a section → confirm screen catches it; guard triggers with exact gaps; upload of a resume containing items not in storage → allowed here, handled in M6 reconciliation (ingestion never blocks on truth).

**Done when:** clean PDF → confirmed doc; scanned PDF → flagged doc; garbage file → clean reject; sparse portfolio → guard message; build path → valid doc from storage items.

---

## MILESTONE 5 — Context Assembly

**Why now:** evaluation/suggestions/generation all read one `ContextBundle`; building it once decouples them from data sources.

**Build (app `context`):**
- **Target resolver** → one normalized `TargetProfile` (jsonb): kind `jd|role|company|none`, jd_text, role, company, extracted requirements. JD sanity check (cheap heuristic + optional cheap LLM classification: *is this text a job description? extract required skills, seniority, whether experience is explicitly required*) — garbage/too-short JD → fall back to role if present, else `none`, and tell the student what happened.
- Role path: preset list + free-text "other". Company path: normalize name; **hiring-intelligence fetcher** (interface + stub adapter for the external API in v1) fires only when company known; result cached in a `CompanyIntel` table keyed by normalized company, TTL. No data / API down → proceed without it, flag `intel_available=false`, never block.
- Assessment scores: adapter interface to NxtWave (stub/fixture in v1); missing scores → bundle carries `assessments=null` (M6/M7 renormalize).
- Course catalog: model + sync stub; full list with completion status; embeddings precomputed on sync via `AIClient` (consumed by M7).
- `ContextBundle` assembled per run and **snapshotted** (jsonb on the run record): target + intel + assessments + accepted storage items + course list. Snapshot = reproducibility + concurrency safety (student edits storage mid-run → run keeps its snapshot).
- **Frontend:** target selection screen (paste JD / pick role / type company / none), with fallback messaging.

**Cases:** garbage JD → detected fallback; company unknown to intel → graceful degrade; ambiguous company → best-effort normalize (v1), log for review; assessments missing → null-safe; embeddings failed for some courses → those courses still selectable via keyword fallback (M7); target demands skill absent from catalog → flows through as gap, not an error.

**Done when:** all four target kinds produce a valid snapshotted bundle; intel cache hit/miss works; degraded modes proven by tests.

---

## MILESTONE 6 — Evaluation (ATS Engine + Match Engine + Reconciliation)

**Why now:** its output shape feeds scoring, suggestions, and generation. Heaviest design milestone.

**Build (app `evaluation`):**
- **ATS engine — pure code, no LLM.** Weighted pass/fail checklist: text extractable (uses M4 flags — scanned fails this), single column, standard headings, parseable contact, consistent date formats, no tables/graphics, length sane, links well-formed. Each check: `{id, passed, weight, detail}`. Weights in config/DB. Output: ATS score + per-check results. Deterministic: same doc → same score, asserted in tests.
- **Reconciliation sub-step (before the match call) — resume vs storage truth:**
  - Match resume items ↔ storage items: by `source_id` when present, else name similarity.
  - Resume item with no storage counterpart → mark `unverified`, flag "add this to your portfolio to have it count" (routes to M3 gate).
  - Matched pair → **essence comparison:** tech-stack set diff in code (resume claims React+Node+Postgres, storage has React+Node → flag Postgres as unsupported); description essence via one cheap LLM call (prompt: *do these two descriptions describe the same project with the same core stack and purpose? Not word-matching — essence. Output same|different + the discrepancy*). Storage is truth: resume claims beyond storage → flagged with fix "align resume to verified truth, or update storage and re-gate."
  - Output: per-item verification status consumed by match, scoring, and suggestions.
- **Match engine — ONE strong-tier LLM call,** low temperature, forced JSON (prompt registry). Inputs: ResumeDoc + TargetProfile + reconciliation statuses + assessments + (intel if present), with rubric in the cacheable prefix. The rubric = anchored criteria per section (what a 3/10 vs 8/10 project concretely looks like; how to judge experience relevance vs a JD; skills evidence). Output per section: `{score_0_10, evidence: exact line judged, gap, fix}` + top-level warnings. **Contract enforced in code:** any section score without an evidence line → output rejected, re-called (via `AIClient` retry); still failing → typed failure.
  - Rule in rubric: unverified items earn reduced credit and their gaps say why.
  - Rule: **never fabricate.** JD requires experience + resume has none → experience scored low, explicit top-level warning "this JD expects experience you don't have", fix = surface relevant project work from storage and reframe — never invent.
- Persist `EvaluationResult` (run FK, ats jsonb, reconciliation jsonb, match jsonb, prompt versions used).
- **Frontend:** results screen v1 — ATS checklist with pass/fail detail, per-section match cards (score, evidence, gap, fix), verification flags on items, top-level warnings.

**Cases:** no experience section + JD requires it → low score + warning + honest fix (no fabrication); resume item not in storage → unverified + add-to-portfolio flag; item in both but stacks/description diverge → specific unsupported-claim flags; storage has strong items resume omits → recorded as `opportunities[]` (consumed by M7, not a penalty); LLM returns score sans evidence → auto re-call; malformed JSON → `AIClient` retry then graceful failure state; scanned resume → ATS reflects it with the explanation; strong assessment skill absent from resume → gap emitted.

**Done when:** ATS deterministic on a golden set; reconciliation matrix (verified / unverified / mismatched stack / different-story description) all produce correct flags; match call returns schema-valid output with evidence on 10+ varied fixtures; no-experience-vs-JD case behaves exactly as specified.

---

## MILESTONE 7 — Scoring + Suggestions

**Why now:** both are direct consumers of M6's output; scoring is small, suggestions build on the same data — one milestone.

**Build (apps `evaluation` [scoring] + `suggestions`):**
- **Composite scoring — pure code.** Inputs: ATS score, per-section match scores, assessment scores. Weight vectors per target kind stored as DB/config rows (`jd` weights match highest; `none` weights ATS/fundamentals higher) + a default vector. Missing input (no assessments / no target) → **renormalize remaining weights**, never divide-by-zero. Unverified items already reflected via M6. Output: overall + per-engine (ATS/match/skills) + per-section numbers, with a breakdown object the UI can explain ("why this score").
- **Suggestions:** assembled `SuggestionSet`, every item individually accept/reject-able, typed:
  - `edit` — straight from match gaps/fixes (bullet rewrites, alignment fixes, unverified-claim fixes).
  - `swap` — ID-constrained selection call (strong tier, prompt registry): *given the target, the current projects in the resume, and this list of ID'd accepted portfolio projects, choose which resume project (by id) to replace with which portfolio project (by id), justify against the target; if no candidate beats what's present, return no-swap.* Model can only reference given ids — validated in code; unknown id → reject + re-call. Swap = replace, respects template slot bounds by construction.
  - `course_action` — embedding pre-filter of the catalog against gaps (keyword fallback if embeddings missing) → shortlist → cheap LLM call maps each gap to a course to **complete** (if incomplete) or **revise** (if completed), by course id. No covering course → honest `no_course_available` suggestion text.
  - `portfolio_action` — "no relevant project exists for this JD" → suggest building/adding one (+ its course action), not a fake swap; "add unverified item to portfolio" flows from M6.
- Dedupe: multiple gaps → same course → one suggestion listing the gaps it covers. Conflicts: two suggestions targeting the same slot/bullet → marked mutually exclusive; UI enforces pick-one.
- Experience gap that can't be honestly filled → reframe/guidance suggestion only; fabrication structurally impossible (nothing to select from).
- **Frontend:** score dashboard (overall + breakdown + per-section) and suggestions list grouped by type with accept/reject toggles, conflict handling, and a running "accepted changes" tray.

**Cases:** no storage project beats current → explicit no-swap (no churn); zero relevant storage projects → portfolio_action path; gap with no course → honest message; same course for 3 gaps → dedupe; conflicting suggestions → mutually exclusive; empty/near-empty resume → floor score + guidance message, no crash; every target kind has a weight vector + default fallback proven in tests.

**Done when:** composite reproducible and renormalization tested; swap selector never emits an unknown id (validated); dedupe/conflicts proven; UI supports partial acceptance.

---

## MILESTONE 8 — Generation

**Why now:** consumes accepted suggestions (M7) and validation bounds (M1); precedes rendering.

**Build (app `generation`):**
- One mechanism, two modes:
  - **Build:** select accepted storage items to fill the chosen template's slots (template = recommended by M1's recommender, student may override) + phrasing call (strong tier, prompt registry): *phrase resume bullets for these portfolio items, grounded ONLY in the provided item payloads; N–M bullets per item per bounds; concise, action-led, no invented facts, no technologies beyond the item's stack.*
  - **Edit:** apply accepted suggestions as mutations to the current doc (swap by id, bullet rewrite by id, section fixes) → new version.
- **Grounding enforcement in code, not just prompt:** generated content is checked against source payloads — any technology/claim in a bullet not present in its `source_id` item → violation → re-prompt with the violation named; bounded retries → graceful failure.
- Bounds enforcement: run M1's `validate_against_template` on the produced doc; violations → re-prompt with machine-readable violations; retry cap → fail gracefully with a clear student message.
- **Template integrity on edits:** accepted edits push a section below the current template's minimum (e.g. swap-out drops experience count) → auto re-run recommender, propose template switch, warn student — never render a broken doc.
- Every generation → new `ResumeDocument` version row (append-only, parent link) → diffable.
- **Frontend:** template picker (recommendation + reasons + override), generate action, per-section diff view vs prior version (added/removed/changed bullets and items).

**Cases:** out-of-bounds output → re-prompt loop with cap; phrasing invents a claim → grounding check blocks + re-prompt; edits break template minimums → re-recommend + warn; build path where only projects-heavy template is satisfiable → auto-select it; even that unsatisfiable → portfolio guard (M4) re-surfaces; student overrides to a template their data can't fill → validation message before generation, not after.

**Done when:** build produces a bounds-valid, fully grounded doc from fixtures; edit applies a mixed accept-set correctly; diff view accurate; every failure path ends in a student-readable state.

---

## MILESTONE 9 — Rendering

**Why now:** last transformation; needs stable generated docs.

**Build (app `rendering`):**
- Renderer service: `ResumeDoc + template layout_key → PDF`. Fixed HTML templates per registry layout (single-column, standard headings, no tables/columns/graphics) → headless Chromium (Playwright) to PDF. Each of the 3–4 layouts hand-verified ATS-safe once, then locked.
- **Clickable hyperlinks embedded in the output PDF** (the same reason input is PDF-only) — verified by an automated test that extracts link annotations from the produced PDF.
- Sanitization: unicode/emoji/special chars normalized; long tokens (URLs) wrapped safely.
- Overflow guard: bounds prevent overflow by construction, but the renderer still measures page count and flags >1 page when the template says 1 (belt and braces).
- Round-trip test: rendered PDF fed back through M4's extractor must parse cleanly → proves ATS-clean by construction and guards template regressions in CI.
- Preview endpoint (PDF inline) + download; render results cached per (doc version, template).
- **Frontend:** preview pane, download button, template switch → instant re-render (same doc, zero data loss).

**Cases:** emoji/special chars → sanitized; template switch → re-render no loss; renderer crash/timeout → retry once → graceful error, doc version never lost; link extraction test failing → CI blocks.

**Done when:** all templates render golden fixtures pixel-stable; links clickable (test-verified); round-trip parse passes; switch works.

---

## MILESTONE 10 — Pipeline Orchestration + Terminal Actions

**Why now:** all stations exist; wire them into the reproducible state machine and finish the loop.

**Build (app `pipeline`):**
- `Run` model: student FK, resume version FK, context snapshot FK, state machine field (`created → ingested → confirmed → context_ready → evaluated → scored → suggested → generating → rendered → saved` + terminal `failed(step, reason)`), timestamps per transition, prompt versions used.
- Steps as Celery tasks with per-step timeout, bounded retry, and idempotency (re-running a step never duplicates rows). External dependency down (LLM / GitHub / renderer) → step-specific fallback already defined in its milestone; the run parks in a resumable failed state with a student-readable message — **no silent dead-ends**.
- **Save is terminal.** After save, exactly two actions: **Re-evaluate** (new run on the saved version + same target → before/after delta shown prominently; if the score dropped, say so honestly) and **Start over** (fresh run, clean state, no leaked prior target).
- Concurrency: context snapshot (M5) already isolates mid-run storage edits; one active run per student enforced.
- Guardrails: per-student daily run cap + the M2 token budget; admin dashboard (Django admin) over runs, failures, costs.
- Progress API (poll or SSE) → frontend shows live step progress.
- **Frontend:** run timeline/progress UI, failure states with retry, save flow, re-evaluate with before/after delta view, start-over.

**Cases:** LLM outage mid-run → parked resumable run + message; student edits portfolio mid-run → snapshot isolation holds; re-evaluate after accepting few suggestions → honest delta (down is shown as down); double-submit → single active run; step retried → idempotent.

**Done when:** full happy path upload→save→re-evaluate and build→save both green end-to-end; every induced failure (kill LLM, kill renderer) parks resumably with a clear message.

---

## MILESTONE 11 — Production Hardening & Launch Readiness

**Why last:** cross-cutting polish once behavior is complete. (Testing was never deferred — each milestone shipped its own tests; this is the system-level layer.)

**Build:**
- End-to-end test suite over golden fixtures: 6–8 full student journeys (clean upload / scanned / no-experience-vs-JD / sparse portfolio / build path / heavy suggestions) asserted against expected states.
- Observability: structured logging with run ids, Sentry (or similar) error tracking, metrics (runs/day, step latency, LLM cost per run, gate accept/reject rates).
- Security pass: rate limiting on all endpoints, upload scanning limits, permission audit (a student can only ever touch their own rows — asserted by tests), secrets audit, dependency audit.
- Performance: DB indexes (jsonb GIN where queried), pagination, renderer pool sizing, prompt-cache hit-rate check.
- Deployment: Dockerized backend/frontend/worker, migrations strategy, environment docs, backup policy for Postgres, staging environment.
- Ops docs + **v2 backlog written down explicitly:** experience attestation, private-repo OAuth, non-English resumes, more templates, publications/awards taxonomy, real hiring-intel + NxtWave adapters replacing stubs.

**Done when:** staging deploy of the full journey; load-tested at expected student scale; on-call runbook exists; v2 backlog documented.

---

## LLM CALL INVENTORY (all via M2's AIClient, all prompts in the registry)

| # | Purpose | Tier | Milestone |
|---|---------|------|-----------|
| 1 | Raw text → ResumeDoc mapping | cheap | M4 |
| 2 | Gate coherence check (description vs repo signals) | cheap | M3 |
| 3 | JD classification/extraction | cheap | M5 |
| 4 | Reconciliation essence comparison | cheap | M6 |
| 5 | Match rubric evaluation (score+evidence+gap+fix) | strong | M6 |
| 6 | Swap selection (ID-constrained) | strong | M7 |
| 7 | Course-action mapping (ID-constrained, post-embedding-filter) | cheap | M7 |
| 8 | Bullet phrasing / build generation (grounded) | strong | M8 |

Deterministic (never LLM): ATS score, composite score, stack-vs-manifest check, bounds validation, grounding check, template recommendation, dedupe/conflict logic.
