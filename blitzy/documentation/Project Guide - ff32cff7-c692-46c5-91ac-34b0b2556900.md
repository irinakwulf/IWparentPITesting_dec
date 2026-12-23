# 1. Executive Summary

## 1.1 Project Overview

Shop Demo is a small FastAPI application — eight operations over seven HTTP paths, three SQLite tables, PBKDF2 password hashing, one browser page and a three-test suite — whose repository-root `README.md` is its only documentation. This release set that file to exactly the 16-byte text `NEW PRODUCT TEST`, replacing the single line it held before, and changed nothing else: no source module, test, dependency manifest, container file, template or static asset is touched. It is verified at byte level, confined to one path in one commit, and the application around it still passes its tests, serves every route and runs as a container.

## 1.2 Completion Status

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'pie1': '#5B39F3', 'pie2': '#FFFFFF', 'pieStrokeColor': '#B23AF2', 'pieOuterStrokeColor': '#B23AF2'}}}%%
pie title Project Completion — 88% Complete
    "Completed Work (7h)" : 7
    "Remaining Work (1h)" : 1
```

7.0 of 8.0 hours are complete and 1.0 remains — **88% complete** (7.0 ÷ 8.0 × 100). The only outstanding task is review and merge of the commit.

| Metric | Hours |
|---|---|
| Total Hours | 8.0 |
| Completed Hours (Baseline: Human with agentic-assist) | 7.0 |
| Remaining Hours | 1.0 |

## 1.3 Key Accomplishments

- `README.md` holds exactly the 16 bytes `NEW PRODUCT TEST`: no heading marker, no retained text, no trailing newline, no byte-order mark.
- The previous line `# PIT_7651` appears nowhere in the tree.
- One commit (`a26f3e7`), one path, 1 insertion, 1 deletion, mode `100644` preserved.
- All eleven other tracked files are byte-identical to the commit before it.
- The eight acceptance checks each produce their prescribed output.
- The suite passes: `tests/test_api.py` (2 tests) and `tests/test_e2e.py` (1 test).
- All seven HTTP paths and the browser flow work against a live server.
- The container image builds from a clean export and serves the application.

## 1.4 Critical Unresolved Issues

**0 of 2** of the request's own requirements remain open: the content reads `NEW PRODUCT TEST`, and nothing else changes. Four items remain open around release and hygiene; only the first blocks release.

| Issue | Impact | Owner | ETA |
|---|---|---|---|
| The change is committed but not yet reviewed and merged into the target branch | The change is not on the released branch | Repository maintainer | 1h |
| No automated gate references `README.md`, so nothing catches a future regression of its bytes | A later edit could change the file unnoticed | Maintainer / platform | Separate change |
| No `.gitignore` exists, so `.venv/`, `shop.db`, `__pycache__/` and `.pytest_cache/` surface untracked in any built checkout | Working-tree noise; the whole-tree confinement checks print those paths | Maintainer | Separate change |
| `README.md` states a product name the application does not use (`Shop Demo`, `app.py:12`, `templates/index.html:2-3`) and documents no installation, run or API information | Readers cannot learn how to run the application from the repository | Product lead | Separate decision |

## 1.5 Access Issues

Building, testing, running and containerising all work here, and no credential, secret or environment variable is needed: the code reads none.

| System/Resource | Type of Access | Issue Description | Resolution Status | Owner |
|---|---|---|---|---|
| Container registry | Image publishing | None configured; images are built and run locally only | Not required for this change | Maintainer |
| Deployment target | Runtime hosting | No environment, host or orchestration definition exists in the repository | Not required for this change | Maintainer |
| Third-party API, secret, environment variable | Credential | None used: the application reads no environment variable and calls no external service | Resolved — nothing required | n/a |

## 1.6 Recommended Next Steps

1. **[High]** Review and merge commit `a26f3e7`, then re-confirm the four content properties on the merged tree.
2. **[Medium]** Adopt a `.gitignore` for per-clone artefacts in a separate change.
3. **[Medium]** Add a CI job running the three tests and the byte check.
4. **[Medium]** Decide what the documentation should say next; it names a product the application does not.
5. **[Low]** Build the image from a clean export, since no `.dockerignore` exists.

# 2. Project Hours Breakdown

## 2.1 Completed Work Detail

| Component | Hours | Description |
|---|---|---|
| Requirement analysis and change scoping | 1.5 | Inventory of the repository's 12 tracked files; three independent searches establishing that no module, template, script, test, manifest or container instruction reads `README.md`; the seven write decisions settled (update not create, whole-content replacement, plain text, no terminator, UTF-8 without a byte-order mark, one truncating write, no other path); the eleven untouched files enumerated; the eight acceptance commands designed. |
| Content replacement and commit | 0.5 | One truncating write of the 16 bytes with no terminating newline, no markdown marker and no byte-order mark, committed as `a26f3e7` touching `README.md` alone. The hour is set by the byte-exactness constraints, which make an ordinary edit a checked one. |
| Acceptance verification of content and confinement | 1.5 | The eight acceptance checks executed and compared with their prescribed output: byte equality against the literal, size, terminator state, encoding, one-path diff, hunk shape, and the post-commit equivalents for the checks that compare the working tree with `HEAD`. |
| Independent review, documentation and test verification | 3.5 | Byte, encoding, placeholder, secret-pattern, comment and documentation-claim passes over the deliverable; blob identity for all eleven untouched files across base, commit, index and working tree; adversarial variants proving the byte check discriminates (newline-terminated, byte-order-marked, heading-marked, title-cased at equal length, truncated by one byte, empty); the three-test suite executed with its pass and fail counts recorded. |
| **Total** | **7.0** | |

## 2.2 Remaining Work Detail

| Category | Hours | Priority |
|---|---|---|
| Release — human review and merge of commit `a26f3e7` into the target branch, with re-verification of the four content properties on the merged tree | 1.0 | High |
| **Total** | **1.0** | |

No requirement of the specification is outstanding: the content, the confinement, the commit shape and every acceptance check are complete and verified. The repository-hygiene follow-ups named in Section 1.4 — a `.gitignore`, a regression gate, the documentation decision, dependency scanning and the container-export habit — are separate changes outside this release, so they carry no hours in the total above.

# 3. Test Results

Everything below was executed against the delivered tree on this host: the application's own suite, and the command-level checks that settle the delivered file's content and the shape of the change. Counts are of tests and checks that ran, with the outcome observed.

| Area / Category | Framework | Tests | Passed | Failed | Coverage | What This Proves |
|---|---|---|---|---|---|---|
| `README.md` content and change confinement | Shell and git (`printf`/`cmp`, `wc`, `od`, `file`, `git diff`, `git status`, `git diff-tree`, `git show`) | 8 | 8 | 0 | Not instrumented | The file holds exactly the 16 required bytes with no terminator, no byte-order mark and no heading marker, and the commit names `README.md` and no other path |
| `tests/test_api.py` | pytest 8.3.4 with the FastAPI `TestClient` | 2 | 2 | 0 | Not instrumented | `GET /health` returns exactly `{"status":"ok"}`, and a product price of `-1` is rejected with 422 |
| `tests/test_e2e.py` | pytest 8.3.4 with the FastAPI `TestClient` | 1 | 1 | 0 | Not instrumented | Registration, login, product creation, order placement and order read-back complete in one journey, with the order total computed as 99.98 for two units at 49.99 |

Suite totals as observed: 3 collected, 3 passed, 0 failed in 1.37 s. The only diagnostic is a `DeprecationWarning` from the installed Starlette test client about an `anyio` alias, which is a library-internal notice and touches no assertion. No coverage figure exists for any module, because no coverage tooling is installed or configured.

**Not Covered**

- **The delivered file has no test of its own.** Nothing in `tests/` reads, references or asserts anything about `README.md`, so the suite cannot detect a change to its bytes; its correctness rests entirely on the eight command-level checks above.
- **No coverage measurement anywhere.** No coverage tooling is installed, no pytest configuration file exists, and no coverage number is produced by any command.
- **Order-creation error paths are untested by the suite.** `POST /orders` for an unknown user or product (404) and `GET /orders/{id}` for a missing order were exercised only against a live server, not in `tests/`.
- **Concurrency, load and performance are untested.** Nothing measures behaviour beyond a single sequential client.
- **No security, dependency-audit, lint or type-check tooling exists in the repository**, so nothing of that kind was run. The seven pinned dependencies have never been scanned, and the file's own safety rests on it being 16 bytes of plain text that no code reads.
- **The database schema has no migration path.** It is created at import (`app.py:11`), so a schema change would be untested and unversioned.

A reviewer signing this release should know that the change itself is safe to merge on the evidence above, and that what is missing is protection against the file changing later, not evidence about the file today.

# 4. Runtime Validation & UI Verification

The application was started from the repository root with `uvicorn app:app` on this host, every route was driven with `curl`, and the landing page was driven in a headless browser: page load, a click on the products button, and a reload. The container image was built from a clean export of the commit and run.

- ✅ **Startup** — uvicorn completes startup and `GET /health` returns 200 `{"status":"ok"}`.
- ✅ **Landing page** — `GET /` returns 200 and serves `templates/index.html`; `GET /static/app.js` returns 200.
- ✅ **Products in the browser** — clicking "Load products" replaces the placeholder with the product array rendered as indented JSON in `#output`, and no JavaScript exception is raised.
- ✅ **Registration and login** — `POST /users` returns 201, a repeat of the same email returns 409; `POST /login` returns 200 with the right password and 401 with a wrong one.
- ✅ **Product creation and validation** — `POST /products` returns 201 for a valid product, and 422 for a negative price.
- ✅ **Order placement and read-back** — `POST /orders` returns 201 with a total of 99.98 for two units at 49.99, `GET /orders/1` returns 200, `GET /orders/999` returns 404.
- ✅ **Container** — the image builds from a clean export of the commit; the running container serves `/`, `/health` and `/products` with 200 and holds `README.md` at 16 bytes.
- ✅ **Delivered file in place** — the byte equality, size, terminator and encoding checks pass against the working tree and the container image alike.
- ⚠ **Favicon** — `GET /favicon.ico` returns 404 and logs one console error, because `templates/index.html` declares no icon link and `app.py` has no such route. Cosmetic, pre-existing, and outside this change.

**Never exercised at runtime:** any deployment environment or network exposure; HTTPS termination; a protected route, because the application has no authentication middleware and `POST /login` issues no token; a database migration, because the schema is created at import; and failure modes such as a corrupted or locked store.

The file this release changed has no runtime surface of its own: no module, template, script, test, manifest or container instruction reads `README.md`, so no runtime observation can distinguish the repository before the change from the repository after it. What the runs above establish is that the application around the change is fully operational, and that the new bytes travel intact into the built image.

# 5. Compliance & Quality Review

## 5.1 Compliance Matrix

| # | Deliverable | Benchmark Applied | Status |
|---|---|---|---|
| 1 | `README.md` content reads exactly `NEW PRODUCT TEST` | Exactness of delivered text against the required literal | ✅ Pass |
| 2 | Encoding and terminator state: UTF-8, printable ASCII, no byte-order mark, no trailing newline | Byte-level integrity of a delivered file | ✅ Pass |
| 3 | Change confined to one path in one commit | Minimal-change discipline; no collateral edit | ✅ Pass |
| 4 | Eleven other tracked files byte-identical to the previous commit | No-regression discipline, proven by blob identity | ✅ Pass |
| 5 | No new file, no `.gitignore`, no manifest regeneration, no reformatting sweep | Scope discipline | ✅ Pass |
| 6 | Eight acceptance checks each produce their prescribed output | Reproducible, documented acceptance evidence | ✅ Pass |
| 7 | Seven dependency pins unchanged; no package added or upgraded | Dependency integrity | ✅ Pass |
| 8 | Single-purpose commit whose message describes only the content change | Commit hygiene and reviewability | ✅ Pass |
| 9 | Existing test suite still passes | Regression safety for the surrounding application | ✅ Pass (3 of 3) |
| 10 | All seven HTTP paths and the browser flow still work | Runtime integrity of the application | ✅ Pass |
| 11 | Container image builds from a clean export and serves the application | Deployability | ✅ Pass |
| 12 | Automated quality gates and dependency/secret scanning | Enterprise delivery baseline | ⚠ Gap — none configured in the repository |

## 5.2 AAP & Rule Divergences and Gaps

No departure from the request or the specification produced a defect: every requirement was delivered as written, in the way it was specified. No user-specified rules were provided for this project, so enterprise-standard practice is the only standing benchmark, and where it was not met the specification's own constraints are the reason. The six items below are those settled decisions and their consequences; none of them requires work to complete this release, which is why the remaining work in Section 2.2 is the single release task.

| What the AAP/Rule Required | What Was Delivered Instead | Why It Diverged | Impact | Remediation |
|---|---|---|---|---|
| Verify the change by its file content and one-path diff, with no runtime or module-test gate (0.2.2, 0.9.2) | Byte-level acceptance: the eight content and diff checks were run; the suite was not used as acceptance evidence | The specification scheduled no suite run because nothing in the tree reads the file and importing `app` creates an untracked store; a run would only reproduce the baseline | None to correctness; the suite result is recorded in Section 3 (3 of 3 pass) | None needed |
| Keep the change to `README.md` alone, adding no tooling or configuration (C1, D7) | No linter or formatter was introduced or run on the delivered file | The repository configures and declares none, and adding one would put a second path in the diff | The file carries no style gate, which matters little for one line of plain text | Sanctioned; run a linter only if a gate is adopted in a separate change |
| Keep the change to `README.md` alone; a `.gitignore` entry is explicitly out of scope (C1, D7, 0.8.2) | No `.gitignore` exists, so `.venv/`, `shop.db`, `__pycache__/` and `.pytest_cache/` surface as untracked once anything has been built or tested | Adding one would have touched a second path, which the request forbade | The whole-tree forms of the confinement checks print those artefacts, so the README-scoped forms are the operative check in a built checkout | Sanctioned; adopt a `.gitignore` in a separate change (Section 1.4) |
| The content reads `NEW PRODUCT TEST` byte for byte as supplied (R1, 0.1.2) | The file now names a product the application does not call itself (`Shop Demo`, `app.py:12`, `templates/index.html:2-3`) | The requirement fixed the exact 16 bytes and nothing else | The repository's only documentation neither matches the application's name nor explains how to run it | Sanctioned; a documentation decision outside this change |
| No terminating newline: the file ends at the final `T`, 16 bytes (D4) | The file has no line terminator, so the `file` command prints "ASCII text, with no line terminators" and git shows `\ No newline at end of file` on both sides of the diff | The requirement fixed the byte count at 16 and preserved the terminator state of the previous content | Some editors, POSIX text tools and markdown renderers warn or mishandle such a file | Sanctioned; changing it would break the requirement |
| Enterprise-standard practice for a release includes an automated gate (0.10 — no user rules exist) | No CI, build, lint, type-check, coverage or security configuration exists in the repository, before or after the change | "No other change to the code" excluded adding one, and there was no existing pipeline to extend | The delivered content has no regression protection, and the seven pinned dependencies are never scanned | Sanctioned; adopt a CI job in a separate change (Section 1.4) |

Three of these need a human decision, and each is small enough to settle on its own.

**Repository hygiene — no `.gitignore`.** The repository tracks 12 files and ignores nothing, so the moment anyone builds the project, `.venv/`, `shop.db`, `__pycache__/` and `.pytest_cache/` appear as untracked and every whole-tree view of the working state shows them. That is why the confinement evidence rests on the README-scoped forms of the two tree-wide checks and on the commit-to-commit diff (`git diff --name-status b0296e3..HEAD` names `README.md` alone). Nothing about the delivered change is at risk; what a maintainer has to decide is whether the project should keep living without an ignore file. The evidence to open is `git status --porcelain` in any checkout that has been built, next to the tracked inventory of 12 files.

**Documentation scope — the file names a product the application does not.** `README.md` now reads `NEW PRODUCT TEST` while the application titles itself `Shop Demo` in `app.py:12` and `templates/index.html:2-3`, and it says nothing about installing, running, configuring or calling the service. That is exactly what the requirement asked for and is not a defect in the delivered text, but whoever owns the product inherits a repository whose only documentation cannot be used to understand it. The decision is theirs: leave it as the mandated marker, or commission a separate documentation change. The evidence to open is `README.md` beside `app.py:12` and `templates/index.html:2-3`.

**Delivery safety net — no automated gate of any kind.** The repository holds no CI definition, build system, lint configuration, type-check configuration, pytest configuration, coverage setup or dependency scanner; the enumeration of tracked paths returns none of them. Correctness of the delivered content therefore rests on the eight acceptance commands, which a human must remember to run. Two follow-ups would close the gap: a CI job that executes the three tests and the `README.md` byte comparison, and a dependency scan over the seven pins in `requirements.txt`. Neither belongs in a change whose stated scope is one documentation file, so both are separate work for a maintainer to schedule.

# 6. Risk Assessment

These are the ways this release could still cause trouble after merge, not a record of anything already handled.

| Risk | Category | Severity | Probability | Mitigation | Status |
|---|---|---|---|---|---|
| The delivered `README.md` content can change unnoticed: no test, gate or pipeline job references the file | Technical | Medium | Medium | Add a byte comparison against the literal to a CI job | Open |
| Build artefacts (`.venv/`, `shop.db`, `__pycache__/`, `.pytest_cache/`) surface as untracked in every built checkout, and the whole-tree confinement checks print them | Operational | Low | High | Adopt a `.gitignore` in a separate change; use the README-scoped check forms meanwhile | Open |
| A vulnerable dependency would go unnoticed: seven pins are declared and nothing audits them | Security | Medium | Low | Add a dependency and secret scanning job | Open |
| The service authenticates nothing: `POST /login` issues no token and every route in `app.py:16-64` is open | Security | Medium | Medium if the service is exposed | Treat the application as a local demo; add an authentication layer before any network exposure | Accepted — pre-existing, untouched by this change |
| The store is a single SQLite file at the working directory (`database.py:4`) with no migrations, so data location depends on where the process starts and schema changes need manual handling | Operational | Low | Medium | Start the service from the repository root; treat the store as demo data | Accepted — pre-existing design |
| The image is built from a checkout rather than a clean export, and there is no `.dockerignore`, so `.venv/` would be copied into the layer | Integration | Low | Medium | Build from `git archive HEAD` or add a `.dockerignore` in a separate change | Open |
| The file has no terminating newline, so tools that concatenate or assume POSIX text may mis-handle it | Technical | Low | Low | Leave as delivered; any change requires a change to the requirement | Accepted |
| Nothing monitors the application: no logging configuration, health alerting or backup path exists beyond the `/health` route | Operational | Low | Medium | Add monitoring only if the service leaves local use | Accepted |

Two of the Open rows deserve action before the next release: the delivered content has no protection against a later edit, and the container build depends on whoever runs it remembering to export the commit first. Both are closed by the follow-ups in Section 1.4, and neither affects the correctness of what is on the branch today.

# 7. Visual Project Status

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'pie1': '#5B39F3', 'pie2': '#FFFFFF', 'pieStrokeColor': '#B23AF2', 'pieOuterStrokeColor': '#B23AF2'}}}%%
pie title Project Hours Breakdown
    "Completed Work (7h)" : 7
    "Remaining Work (1h)" : 1
```

Completed work is 7.0 of 8.0 hours (88%); the remaining 1.0 hour sits in a single High-priority category — review and merge of the commit. Nothing is outstanding against the delivered content itself.

| Remaining Category | Hours | Priority |
|---|---|---|
| Release — human review and merge, with re-verification of the four content properties on the merged tree | 1.0 | High |
| **Total** | **1.0** | |

| Requirement Status | Count |
|---|---|
| Delivered and verified | 20 |
| Partially delivered | 0 |
| Not started | 0 |

# 8. Summary & Recommendations

The repository's only documentation file now reads exactly `NEW PRODUCT TEST` — 16 bytes, one unterminated line, no markdown marker, no byte-order mark, and the previous `# PIT_7651` retained nowhere. That content was delivered in one commit (`a26f3e7`) that names `README.md` and no other path, with 1 insertion and 1 deletion, and all eleven other tracked files are byte-identical to the commit before it. Every acceptance check specified for the change produces its prescribed output, and the file's bytes are identical in the working tree, in the commit and inside the built container image. **Scoped completion is 88% (7.0 of 8.0 hours).**

What was exercised to prove the repository still works: the three-test suite passes (2 in `tests/test_api.py`, 1 in `tests/test_e2e.py`, 0 failures), all seven HTTP paths respond as designed against a live server, the landing page renders and its products button loads the product JSON in a browser with no JavaScript exception, and the container image builds from a clean export and serves the application. The one runtime blemish is `GET /favicon.ico` returning 404 with a matching console error, because `templates/index.html` declares no icon — cosmetic, pre-existing and outside this change.

What remains is deliberately small and entirely outside the delivered file: review and merge the commit (1 hour, the only item counted in the remaining total), and, as separate changes, give the repository a `.gitignore`, a CI job that runs the tests and the README byte check, and a decision about what its documentation should say next. The application's pre-existing gaps are unchanged by this release and worth stating plainly: no route is protected, no dependency is scanned, the store is a single SQLite file with no migrations, and nothing monitors the service.

Critical path to production: merge `a26f3e7` to the target branch and re-confirm the four content properties there. That is the whole of it — the change adds no code, no dependency and no configuration, so there is nothing to deploy beyond the commit itself.

Production readiness: **ready to merge, with follow-ups outstanding.** The delivered content is exact, verified and confined; the application around it is intact and exercised; and no risk introduced by this release is unresolved. The repository's lack of automated gates is a standing property that predates it and that this change was explicitly forbidden to address.

# 9. Development Guide

Every command below was run on this host against this repository; the outputs quoted are the ones observed.

### System Prerequisites

- **CPython 3.12** — verified with 3.12.16. The container image pins `python:3.12-slim`.
- **pip** — bundled with the virtual environment.
- **git 2.56.1** — to read the history and to export a clean tree for the container build.
- **Docker Engine 29.10.1** — optional, only for the container path.
- **Nothing else.** No database server, broker, secret, credential or environment variable is required: the application reads no environment variable and calls no external service.

If the host's default `python3` is 3.13 it is externally managed (PEP 668) and will refuse a project install; use `python3.12` for the virtual environment.

### Environment Setup

Run from the repository root:

```bash
cd /path/to/repository
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The install resolves the seven exact pins in `requirements.txt`: `fastapi==0.115.12`, `uvicorn[standard]==0.34.0`, `sqlalchemy==2.0.38`, `pydantic[email]==2.10.6`, `jinja2==3.1.5`, `pytest==8.3.4`, `httpx==0.28.1`.

Never commit `.venv/`, `shop.db`, `__pycache__/` or `.pytest_cache/`. The repository has no `.gitignore`, so these appear as untracked as soon as you build or test, and that is expected.

### Application Startup

Start from the repository root — `static/`, `templates/` and `./shop.db` all resolve relative to the working directory.

```bash
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 18000
```

```text
INFO:     Started server process [12345]
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:18000 (Press CTRL+C to quit)
```

Any free port works; `18000` is used here for the local run, while the container listens on `8000` as declared by the `Dockerfile`. Stop the server with `Ctrl+C`. Startup also creates `./shop.db` and its three tables, because the schema is created when `app` is imported (`app.py:11`).

### Verification Steps

```bash
curl -fsS http://127.0.0.1:18000/health      # {"status":"ok"}
curl -fsS http://127.0.0.1:18000/products    # [] on a fresh store
```

Run the test suite from the repository root:

```bash
.venv/bin/python -m pytest -q
```

```text
...                                                                      [100%]
3 passed, 1 warning in 1.37s
```

That is 2 tests in `tests/test_api.py` and 1 in `tests/test_e2e.py`. The single warning is a `DeprecationWarning` from the installed Starlette test client and is unrelated to the tests.

Confirm the documentation bytes:

```bash
printf 'NEW PRODUCT TEST' | cmp - README.md && echo MATCH   # MATCH
wc -c < README.md                                           # 16
tail -c 1 README.md | od -c                                 # 0000000   T / 0000001
git diff-tree --no-commit-id --name-only -r HEAD             # README.md
git show --stat HEAD                                         # 1 file changed, 1 insertion(+), 1 deletion(-)
```

### Example Usage

With the server running, a full purchase journey, with the responses observed:

```bash
curl -s -X POST http://127.0.0.1:18000/users -H 'Content-Type: application/json' \
  -d '{"name":"Probe User","email":"probe@example.com","password":"StrongPass123"}'
# {"id":1,"name":"Probe User","email":"probe@example.com"}

curl -s -X POST http://127.0.0.1:18000/login -H 'Content-Type: application/json' \
  -d '{"name":"Probe User","email":"probe@example.com","password":"StrongPass123"}'
# {"message":"Login successful","user_id":1}

curl -s -X POST http://127.0.0.1:18000/products -H 'Content-Type: application/json' \
  -d '{"name":"Probe Keyboard","price":49.99,"stock":10}'
# {"price":49.99,"stock":10,"id":1,"name":"Probe Keyboard"}

curl -s -X POST http://127.0.0.1:18000/orders -H 'Content-Type: application/json' \
  -d '{"user_id":1,"product_id":1,"quantity":2}'
# {"product_id":1,"total":99.98,"user_id":1,"quantity":2,"id":1}

curl -s http://127.0.0.1:18000/orders/1
```

Error responses behave as designed: a duplicate email returns 409, a wrong password 401, a negative product price 422, and an unknown order id 404.

In a browser, open `http://127.0.0.1:18000/` and click **Load products**; the page fills its output panel with the product list returned by `GET /products`.

### Container Path

```bash
mkdir -p ../shop-clean
git archive HEAD | tar -x -C ../shop-clean
cd ../shop-clean
docker build -t shop-demo:local .
docker run --rm -p 8000:8000 shop-demo:local
```

```bash
curl -fsS http://127.0.0.1:8000/health    # {"status":"ok"}
```

Export the commit rather than building from a working checkout: there is no `.dockerignore` and `Dockerfile:5` runs `COPY . .`, so a checkout holding `.venv/` would be copied into the image. The build, the container's `/`, `/health` and `/products` responses, and the 16-byte `README.md` inside the image were all verified.

### Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `RuntimeError: Directory 'static' does not exist`, or a template not found | The process was started from a directory other than the repository root | `cd` to the repository root before starting uvicorn |
| `error: externally-managed-environment` from pip | Installing into the system Python 3.13 | Create the virtual environment with `python3.12 -m venv .venv` and install there |
| `git status` lists `.venv/`, `shop.db`, `__pycache__/`, `.pytest_cache/` | No `.gitignore` exists, by design of this change | Leave them untracked; never stage them |
| Data from an earlier run appears in `GET /products` | The store is a single file at `./shop.db` | `rm -f shop.db` while the server is stopped for a clean store |
| A repeated end-to-end run | `tests/test_e2e.py` generates a unique email per run | Reruns pass; delete `shop.db` if you want a pristine file |
| `GET /favicon.ico` returns 404 and logs a console error | `templates/index.html` declares no icon link | Expected; cosmetic |
| The image unexpectedly contains `.venv/` | Building from a working checkout with no `.dockerignore` | Build from `git archive HEAD` as shown above |
| `cmp: EOF on '-' after byte 16` when checking the diff's `+` line | The diff line carries git's own newline | Compare the file itself, not the diff line |

# 10. Appendices

## A. Command Reference

| Purpose | Command (from the repository root) |
|---|---|
| Create the environment | `python3.12 -m venv .venv` |
| Install dependencies | `.venv/bin/python -m pip install -r requirements.txt` |
| Run the test suite | `.venv/bin/python -m pytest -q` |
| Run one test module | `.venv/bin/python -m pytest -q tests/test_api.py` |
| Start the application | `.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 18000` |
| Health check | `curl -fsS http://127.0.0.1:18000/health` |
| Verify the documentation bytes | `printf 'NEW PRODUCT TEST' \| cmp - README.md` |
| File size and line count | `wc -lc README.md` (expect `0 16`) |
| Confirm the change's path | `git diff --name-status b0296e3..HEAD` |
| Inspect the committed hunk | `git diff b0296e3..HEAD` |
| Build and run the image | `git archive HEAD \| tar -x -C ../shop-clean && cd ../shop-clean && docker build -t shop-demo:local . && docker run --rm -p 8000:8000 shop-demo:local` |

## B. Port Reference

| Port | Where it applies | Notes |
|---|---|---|
| 8000 | Container | `EXPOSE 8000` and `CMD uvicorn … --port 8000` in `Dockerfile` |
| 18000 | Local development | Any free port works; the application source hardcodes none |
| 8000 → 8000 | Container publish | `docker run -p 8000:8000` |

## C. Key File Locations

| Path | Role |
|---|---|
| `README.md` | The repository's only documentation file; 16 bytes, `NEW PRODUCT TEST`, no terminator |
| `app.py` | FastAPI application: 8 operations over 7 paths, schema creation at import, `/static` mount, Jinja2 template directory |
| `database.py` | SQLAlchemy engine for `sqlite:///./shop.db`, session factory, `get_db` dependency |
| `models.py` | Three tables: `users`, `products`, `orders` |
| `schemas.py` | Pydantic request models and their field constraints |
| `security.py` | PBKDF2-HMAC-SHA256 password hashing and constant-time verification |
| `tests/test_api.py` | Health-body and product-validation tests |
| `tests/test_e2e.py` | Registration → login → product → order → read-back journey |
| `templates/index.html` | The single page served at `/` |
| `static/app.js` | Click handler that fetches `/products` into the output panel |
| `Dockerfile` | Python 3.12 slim image, dependency install, `COPY . .`, uvicorn on 8000 |
| `requirements.txt` | Seven exact dependency pins |
| `shop.db` | SQLite store, created at first import; not tracked |

## D. Technology Versions

| Component | Version |
|---|---|
| Python | 3.12.16 (image base `python:3.12-slim`) |
| FastAPI | 0.115.12 |
| uvicorn (standard) | 0.34.0 |
| SQLAlchemy | 2.0.38 |
| Pydantic | 2.10.6 |
| Jinja2 | 3.1.5 |
| pytest | 8.3.4 |
| httpx | 0.28.1 |
| git | 2.56.1 |
| Docker Engine | 29.10.1 |

## E. Environment Variable Reference

The application reads no environment variable and calls no external service: `os.environ` and `getenv` appear nowhere in the source, and the only `os` use is `os.urandom` for password salts in `security.py:4`. No variable, secret or credential needs to be set to build, test, run or containerise the project. Database location is fixed in `database.py:4` as `sqlite:///./shop.db`, relative to the working directory.

## F. Developer Tools Guide

| Task | Tool | Note |
|---|---|---|
| Read one route's behaviour | `curl` against the running server, or FastAPI's generated schema at `/openapi.json` | The OpenAPI document names the service "Shop Demo API" v1.0.0 |
| Exercise the UI | Any browser at `/`, then click **Load products** | One console error appears from the missing favicon |
| Inspect the store | `sqlite3 shop.db '.tables'` | Three tables; rows accumulate across runs |
| Check what the change touched | `git diff --stat b0296e3..HEAD` | One file, one insertion, one deletion |
| Confirm byte identity of the other files | `git diff --name-only b0296e3..HEAD -- <path>` | Empty for all eleven untouched paths |

No linter, formatter, type checker or coverage tool is configured or installed; adding one would have put a second path in this change's diff.

## G. Glossary

| Term | Meaning here |
|---|---|
| Acceptance checks | The eight shell and git commands whose prescribed output proves the delivered content and its confinement |
| Blob identity | Equality of git object hashes for a path between two commits, which proves a file's bytes did not change |
| Confinement | The property that the commit names `README.md` and no other path |
| Literal | The exact 16-byte text `NEW PRODUCT TEST`, with no terminator and no surrounding markup |
| Seeded store | `./shop.db`, created at import and populated by the end-to-end test's user, product and order |
