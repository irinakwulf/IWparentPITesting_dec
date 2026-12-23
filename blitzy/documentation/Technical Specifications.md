# Technical Specification

# 1. Introduction

## 1.1 Executive Summary

`PIT_7651` — self-titled "Shop Demo API" — is a single-service Python web application that implements a minimal commerce core: buyer registration with hashed credentials, a credential check at login, a product catalogue, and order placement whose total is computed on the server from the stored catalogue price. It is built with FastAPI 0.115.12 and SQLAlchemy 2.0.38 on top of a single SQLite database file, ships as a seven-instruction Docker image serving uvicorn on port 8000, and is accompanied by a static HTML page and one vanilla-JavaScript asset. The entire system is 11 tracked files totalling 188 lines (`git ls-files`; `wc -l` over `app.py`, `database.py`, `models.py`, `schemas.py`, `security.py`, `static/app.js`, `templates/index.html`, `tests/*.py`, `requirements.txt`, `Dockerfile`).

**The business problem it solves.** A storefront needs three guarantees before an order can be trusted: a buyer identity that cannot be duplicated, credentials that are never stored in the clear, and an order total that the client cannot set. All three are implemented in this repository. Email uniqueness is enforced at the database level (`models.py:8`, `unique=True`) and surfaced as HTTP 409 in `app.py:26-27`. Passwords are stored only as PBKDF2-HMAC-SHA256 digests with a 16-byte random salt and 120,000 iterations, formatted `salt$digest` (`security.py:3-6`). Order totals are computed from the catalogue row rather than the request body — `total=round(product.price * payload.quantity, 2)` at `app.py:55-56` — and the client cannot submit a price at all, because `OrderCreate` accepts only `user_id`, `product_id` and `quantity` (`schemas.py:13-16`).

**Stakeholders and users.**

| Stakeholder | How they touch the system | Evidence |
|---|---|---|
| Storefront buyer (browser) | Loads the landing page and clicks *Load products*; the page fetches the catalogue and prints it as JSON | `templates/index.html:4`, `static/app.js:1-9` |
| API integrator | Calls the 8 HTTP operations over JSON; may read the generated reference at `/docs`, `/redoc`, `/openapi.json` | `app.py:16-64`; runtime probe returned 200 for all three documentation paths |
| Platform operator | Builds and runs the container, watches the liveness route | `Dockerfile:1-7`, `app.py:20-22` |
| Developer / maintainer | Works in a flat, six-module codebase with no packages, no build system and no configuration layer | `app.py`, `database.py`, `models.py`, `schemas.py`, `security.py` |
| Validation engineer | Runs the three pytest tests, and reads the page text describing the app as a "Sample application for Proactive Insights Testing validation" | `tests/test_api.py`, `tests/test_e2e.py`, `templates/index.html:3` |
| Security reviewer | Audits the credential check and the unguarded order lookup | `app.py:32-37`, `app.py:60-64` |

**Expected impact and value.** The repository's value is as a compact, deterministic, testable reference implementation of the transaction invariants above — not as a revenue-bearing commerce platform. Determinism comes from exact `==` pins on all seven dependencies (`requirements.txt:1-7`), so an install reproduces byte-identical versions. Zero-setup operation comes from schema creation as an import side effect (`Base.metadata.create_all(bind=engine)`, `app.py:11`) against a file-relative SQLite URL (`database.py:4`). Verifiability comes from three in-process tests that pass against the pinned stack (`pytest`: "3 passed"). The repository states no pricing, revenue, market or adoption expectations anywhere, and its scope is explicitly demonstration-oriented — `app.py:12` labels the service `FastAPI(title="Shop Demo API", version="1.0.0")` while `README.md` carries only the heading `# PIT_7651`.

**At a glance.**

| Attribute | Value | Evidence |
|---|---|---|
| Identity | "Shop Demo API" v1.0.0; repository labelled `PIT_7651`; page title "Shop Demo" | `app.py:12`, `README.md`, `templates/index.html:2` |
| Stack | Python 3.12 slim base; FastAPI, SQLAlchemy 2.0, Pydantic 2, Jinja2, uvicorn | `Dockerfile:1`, `requirements.txt:1-7` |
| HTTP surface | 8 operations over 7 paths, all synchronous handlers | `app.py:16-64` |
| Persistence | One SQLite file `shop.db`, three tables, no migrations | `database.py:4`, `models.py:5-24` |
| Tests | 3 pytest tests, all passing | `tests/test_api.py`, `tests/test_e2e.py` |
| Packaging | 7-instruction Dockerfile, uvicorn on `0.0.0.0:8000` as root | `Dockerfile:1-7` |

The sections that follow describe the project context and its enterprise integration position (1.2.1), the components and core technical approach (1.2.2), the measurable objectives the code actually commits to (1.2.3), and the precise in-scope and out-of-scope boundary (1.3).

## 1.2 System Overview

This section describes why the system exists, what it is made of, and what counts as success in measurable terms.

### 1.2.1 Project Context

**Business context and market positioning.** The repository positions itself as a demonstration storefront back end rather than a commercial product. The API identity is `FastAPI(title="Shop Demo API", version="1.0.0")` (`app.py:12`), which is the title and version published in `/openapi.json`; the page rendered at `GET /` is titled "Shop Demo" (`templates/index.html:2`) and describes itself as a "Sample application for Proactive Insights Testing validation" (`templates/index.html:3`); the `README.md` contributes a single line, `# PIT_7651`, which matches the project identifier. These three labels are not reconciled anywhere in the repository, so the name "Shop Demo API", the version "1.0.0" and the identifier `PIT_7651` should all be treated as separate observed strings rather than one authoritative product name.

Positioning signals point the same way as the self-description:

| Signal | Observation | Evidence |
|---|---|---|
| Distribution terms | No `LICENSE` file anywhere in the repository | repository root listing (11 files) |
| Packaging | No `pyproject.toml` or `setup.py`, so the code is not an installable distribution and declares no package dependencies | repository root listing |
| Delivery mechanism | Docker only: `FROM python:3.12-slim` through `CMD ["uvicorn", "app:app", ...]` | `Dockerfile:1-7` |
| History | Two commits: the first adds only `README.md`, the second ("Add files via upload") adds all 11 remaining files in one batch | `git log`, `git show --stat` |
| Maturity controls | No CI workflow, no version tags, no issue or contribution templates | repository tree (no `.github`) |

**Current system limitations.** The repository is greenfield: it contains no migration scripts, no legacy fixtures, no compatibility shims and no reference to a predecessor system, so there is no replaced or upgraded system to describe. The limitations that matter are the ones this implementation carries relative to a production storefront, and each is observable in the code rather than inferred:

| Area | Observed behaviour | Evidence |
|---|---|---|
| Authentication and authorization | `POST /login` validates credentials and returns `{"message": "Login successful", "user_id": ...}` with no token, cookie or server-side session; `GET /orders/{order_id}` serves any order to any caller | `app.py:32-37`, `app.py:60-64`; runtime probe: unauthenticated order read returned 200 |
| Inventory | `stock` is stored and validated as `ge=0`, but never read, checked or decremented when an order is created | `models.py:16`, `schemas.py:11`, `app.py:49-58`; runtime probe: quantity 50 against a stock of 1 returned 201 with total 500.0 and stock unchanged |
| Transaction scope | Each write is exactly one `commit()`; there is no `rollback`, no exception middleware and no multi-statement transaction | `app.py:29`, `app.py:46`, `app.py:57` |
| Configuration | The database URL and the asset/template directories are hardcoded, and the `Dockerfile` sets no environment variables | `database.py:4`, `app.py:13-14`, `Dockerfile:1-7` |
| Monetary representation | `price` and `total` are SQLAlchemy `Float` and Pydantic `float` | `models.py:15`, `models.py:24`, `schemas.py:10` |
| Schema evolution | Schema is created by `create_all` at import time and there are no migrations | `app.py:11` |
| REST ergonomics | `POST /login` reuses `UserCreate` as its body model, so `name` is required at login even though it is not needed to authenticate | `app.py:33`, `schemas.py:3-6`; runtime probe: login without `name` returned 422 |

**Integration with the existing enterprise landscape.** The application is self-contained. It makes no outbound network calls, resolves no external identity provider, publishes no events and consumes no queue; the only client-side network interaction in the repository is the browser's same-origin `fetch("/products")` in `static/app.js:5`. Its complete integration surface is five internal seams:

| Integration point | Direction | Detail |
|---|---|---|
| SQLite database file | Outbound, in-process | `create_engine("sqlite:///./shop.db", connect_args={"check_same_thread": False})` — a file relative to the process working directory (`database.py:4`) |
| Container port | Inbound | `EXPOSE 8000` and `uvicorn app:app --host 0.0.0.0 --port 8000` (`Dockerfile:6-7`) |
| Static asset mount | Inbound | `app.mount("/static", StaticFiles(directory="static"), name="static")` (`app.py:13`), serving `static/app.js` |
| Template directory | Internal | `Jinja2Templates(directory="templates")` rendering `templates/index.html` (`app.py:14`, `app.py:18`) |
| Generated API documentation | Outbound to operators | `/openapi.json`, `/docs`, `/redoc` provided by FastAPI itself; the runtime probe returned 200 for all three and listed the 7 paths |

### 1.2.2 High-Level Description

**Primary system capabilities.** The application exposes 8 operations across 7 paths, all declared as module-level synchronous functions in `app.py`, and FastAPI therefore runs each in a worker thread. Every handler that touches data takes its session from `db: Session = Depends(get_db)`.

| Capability | Behaviour | Endpoint(s) | Evidence |
|---|---|---|---|
| Landing page | Renders the static `index.html` with only `{"request": request}` in the context | `GET /` | `app.py:16-18` |
| Liveness probe | Returns the constant body `{"status": "ok"}` with no dependencies | `GET /health` | `app.py:20-22` |
| Buyer registration | Rejects a duplicate email with 409 "Email already registered"; otherwise stores a PBKDF2 hash and returns only `id`, `name`, `email` — never the hash | `POST /users` (201) | `app.py:24-30` |
| Credential check | Looks the user up by email and verifies the hash; 401 "Invalid credentials" on either an unknown email or a failed verification | `POST /login` | `app.py:32-37` |
| Catalogue read | Returns every product ordered by `id`, with no pagination parameters | `GET /products` | `app.py:39-41` |
| Catalogue authoring | Inserts `Product(**payload.model_dump())` and returns the stored row | `POST /products` (201) | `app.py:43-47` |
| Order placement | Verifies the user and product exist (404s otherwise) and stores an order whose `total` is computed from the catalogue price | `POST /orders` (201) | `app.py:49-58` |
| Order retrieval | Returns the order, or 404 "Order not found"; no ownership check | `GET /orders/{order_id}` | `app.py:60-64` |

**Major system components.** The codebase is flat — six Python modules at the root, two asset folders and a test folder — and the import graph is a shallow fan-in to a single composition root.

| Component | Path | Responsibility |
|---|---|---|
| HTTP and composition root | `app.py` | Builds the `FastAPI` instance, mounts `/static`, loads Jinja2 templates, creates the schema at import, declares all 8 handlers |
| Persistence plumbing | `database.py` | Engine, `SessionLocal` factory with `autocommit=False, autoflush=False`, `Base`, and the `get_db()` generator that closes the session in `finally` |
| Domain model | `models.py` | Three declarative entities — `User`, `Product`, `Order` — with column-level constraints only, no `relationship()` declarations and no methods |
| Request contracts | `schemas.py` | `UserCreate`, `ProductCreate`, `OrderCreate` Pydantic v2 models carrying the length and range validation |
| Credential utility | `security.py` | `hash_password` and `verify_password` over PBKDF2-HMAC-SHA256 with `hmac.compare_digest` |
| Presentation layer | `templates/index.html`, `static/app.js` | A static HTML5 page and one classic browser script that fetches `/products` on click and writes the JSON into a `<pre>` via `textContent` |
| Test layer | `tests/test_api.py`, `tests/test_e2e.py` | Three pytest tests driving the app in-process through `TestClient(app)` |
| Build and runtime | `requirements.txt`, `Dockerfile` | Seven exact pins and a single-stage Python 3.12 image |

The dependency direction is strictly one-way: `security.py`, `schemas.py` and `database.py` import only third-party or standard-library modules; `models.py` imports `Base` from `database`; `app.py` imports from `database`, `models`, `schemas` and `security`; and the tests import nothing from the project except `from app import app` (`tests/test_api.py:2`, `tests/test_e2e.py:2`).

```mermaid
flowchart TB
    subgraph BrowserLayer
        IndexPage["index.html<br/>button#load, pre#output"]
        ScriptAsset["app.js<br/>click handler"]
    end
    subgraph ServiceLayer
        RouteTable["8 handlers in app.py<br/>synchronous def"]
        SchemaBootstrap["create_all at import<br/>app.py:11"]
        AssetMount["/static StaticFiles mount<br/>app.py:13"]
    end
    subgraph ContractLayer
        PydanticModels["UserCreate / ProductCreate /<br/>OrderCreate in schemas.py"]
    end
    subgraph DataLayer
        SessionDep["get_db() session per request<br/>database.py:8-13"]
        OrmEntities["User / Product / Order<br/>models.py"]
        SqliteFile[("shop.db<br/>SQLite")]
    end
    CryptoUtil["security.py<br/>PBKDF2-HMAC-SHA256"]
    OpenApiDocs["/openapi.json, /docs, /redoc"]

    IndexPage --> ScriptAsset
    RouteTable -->|serves GET /| IndexPage
    AssetMount -->|serves| ScriptAsset
    ScriptAsset -->|fetch GET /products| RouteTable
    RouteTable --> PydanticModels
    RouteTable --> SessionDep
    RouteTable --> CryptoUtil
    SessionDep --> OrmEntities
    OrmEntities --> SqliteFile
    SchemaBootstrap --> SqliteFile
    OpenApiDocs -.->|generated from| RouteTable
```

**Core technical approach.** Five decisions define the architecture:

1. **A single composition root with no layering framework.** `app.py` is both the module that configures the application and the module that holds every handler; there are no routers, dependency-injection containers, service classes or repositories. State that must exist once is created once at import: the schema (`app.py:11`), the app object with its title and version (`app.py:12`), the static mount (`app.py:13`) and the template environment (`app.py:14`).
2. **Request-scoped sessions with explicit commit.** `get_db()` yields a `SessionLocal()` and closes it in a `finally`, so both the success and the exception path release the connection (`database.py:8-13`). The factory disables autoflush and autocommit, so every write is an explicit `db.commit()` followed by `db.refresh(...)` to return database-generated values such as `id` (`app.py:29`, `app.py:46`, `app.py:57`).
3. **Validation at the boundary, untyped responses inside.** All input constraints live in Pydantic field definitions — e.g. `price: float = Field(gt=0)`, `quantity: int = Field(ge=1)`, `password: str = Field(min_length=8, max_length=128)` (`schemas.py:3-16`) — so an invalid payload is rejected with 422 before any handler body runs. Conversely, no handler declares a `response_model`, so responses are whatever the ORM object or dict serialises to.
4. **Server-side price authority.** The order handler loads the product row and multiplies its stored `price` by the requested `quantity`, rounding to two decimals, so the only client-controlled numeric input affecting money is an integer quantity bounded below by 1 (`app.py:52-56`).
5. **A no-build front end.** The browser asset is plain ES2017+ with no imports, bundles or framework; `templates/index.html` contains no Jinja2 expressions, so the template renders identically for every request and its only dynamic interface is the two DOM ids `load` and `output` that `static/app.js` binds to.

```mermaid
sequenceDiagram
    participant C as API client
    participant H as POST /orders (app.py)
    participant P as Pydantic OrderCreate
    participant D as SQLAlchemy Session
    participant S as SQLite shop.db

    C->>P: {user_id, product_id, quantity}
    alt quantity < 1 or missing field
        P-->>C: 422 validation error
    else payload valid
        P->>H: validated payload
        H->>D: query User by id
        D->>S: SELECT users
        H->>D: query Product by id
        D->>S: SELECT products
        alt user or product absent
            H-->>C: 404 "User not found" / "Product not found"
        else both present
            H->>H: total = round(product.price * quantity, 2)
            H->>D: add Order, commit, refresh
            D->>S: INSERT orders
            H-->>C: 201 order JSON
        end
    end
```

### 1.2.3 Success Criteria

The repository defines no written objectives document, and it contains no latency, throughput, availability or coverage target. What it does define is a set of machine-checked behavioural contracts: three pytest tests that assert exact responses, and a route table whose status codes and error strings are fixed literals. Those are the only measurable objectives the system genuinely commits to.

| Objective | Measurable contract | How it is verified |
|---|---|---|
| Service liveness | `GET /health` returns exactly `{"status": "ok"}` — exact-body equality, so any added or renamed key fails | `tests/test_api.py:6-7` |
| Boundary rejection before persistence | `POST /products` with `price: -1` returns 422 | `tests/test_api.py:9-11` |
| Buyer registration | `POST /users` returns 201 and an `id` usable downstream | `tests/test_e2e.py:9-11` |
| Credential verification | `POST /login` with the registered credentials returns 200 | `tests/test_e2e.py:12-13` |
| Catalogue authoring | `POST /products` returns 201 and the new product's `id` | `tests/test_e2e.py:14-15` |
| Server-side price arithmetic | An order of quantity 2 against a price of 49.99 stores and returns a total of exactly 99.98 | `tests/test_e2e.py:16-18` |
| Persistence round-trip | `GET /orders/{id}` returns 200 for the order just created | `tests/test_e2e.py:19` |
| API discoverability | `/openapi.json` reports title "Shop Demo API", version "1.0.0" and the 7 declared paths; `/docs` and `/redoc` return 200 | Runtime probe against `fastapi.testclient`; no automated test covers it |

Additional contracts are implemented but untested, and therefore are success criteria only in the sense of documented behaviour rather than gated ones: 409 "Email already registered" for a duplicate email (`app.py:26-27`), 401 "Invalid credentials" for an unknown email or wrong password (`app.py:35-36`), 404 "User not found" and "Product not found" for an order referencing missing rows (`app.py:53-54`), and 404 "Order not found" for an unknown order id (`app.py:63`). Each was confirmed with a runtime probe; none appears in `tests/`.

**Critical success factors.** The properties that must hold for the system to deliver its guarantees at all:

- **Deterministic install.** All seven dependencies are exact `==` pins with no markers, hashes or index overrides (`requirements.txt:1-7`); the Docker layer copies the manifest before the source so a source-only change does not re-resolve them (`Dockerfile:3-5`). A venv built from the manifest on Python 3.12 installs cleanly and the suite passes.
- **Zero-provisioning datastore.** The schema is created by `create_all` at import (`app.py:11`) against a working-directory-relative file (`database.py:4`), so the service starts on a bare filesystem — and, symmetrically, a schema change requires discarding `shop.db`.
- **One authoritative price.** The order total must continue to derive from the catalogue row, not the request body (`app.py:55-56`); `OrderCreate` deliberately has no `total` field (`schemas.py:13-16`).
- **Single composition root.** Because app state is built at import time in `app.py`, any refactor that moves engine or `Base` construction behind a factory changes when the schema is created and when `shop.db` appears.
- **Credential secrecy.** The stored artefact must remain a one-way PBKDF2 digest with a per-password salt, and the registration response must continue to expose only `id`, `name` and `email` (`app.py:30`, `security.py:3-6`).

**Key performance indicators.** None are defined by the repository. There is no metrics endpoint, no Prometheus, OpenTelemetry or Sentry integration, no logging statement in any module, no benchmark and no timeout, retry, cache or connection-pool setting — the only observability surface in the whole codebase is `GET /health` (`app.py:20-22`) and the assertion on its body in `tests/test_api.py:7`. Consequently, a team adopting this system must define its own latency, throughput, error-rate and coverage indicators; the repository offers no baseline for them. Two further measurement gaps are worth flagging: there is no CI workflow to run the tests automatically (the green suite observed here came from a manual `python -m pytest`), and the tests share the real `shop.db` with no fixtures, teardown or isolation (`tests/test_e2e.py:5`, `tests/test_e2e.py:8`), so the suite is repeatable only because the buyer email is randomised per run while product rows accumulate.

## 1.3 Scope

The boundary below is drawn from what the code implements and, symmetrically, from what a full-text search of every tracked file showed to be absent. It is a scope statement about this repository, not a product roadmap.

### 1.3.1 In-Scope

**Must-have capabilities.** These are the capabilities the repository actually provides; each is reachable over HTTP and present in `app.py`.

| Capability | Endpoint | Behaviour committed to |
|---|---|---|
| Buyer registration | `POST /users` → 201 | Unique email enforced (409 on duplicate); password stored only as a PBKDF2 digest; response limited to `id`, `name`, `email` |
| Credential verification | `POST /login` → 200 | 401 on unknown email or failed hash comparison; returns a success message and `user_id` |
| Catalogue authoring | `POST /products` → 201 | Name 2–120 chars, `price > 0`, `stock >= 0` validated before insert |
| Catalogue listing | `GET /products` → 200 | Every product, ordered by `id`, unpaginated |
| Order creation | `POST /orders` → 201 | Referential checks against user and product; `total` computed server-side and rounded to 2 decimals |
| Order retrieval | `GET /orders/{order_id}` → 200 | Order JSON, or 404 "Order not found" |
| Landing page | `GET /` → 200 HTML | Static page with a *Load products* button and an output region |
| Liveness | `GET /health` → 200 | Constant body `{"status": "ok"}` |

**Primary user workflows.** Two workflows are exercised by the code and by the test suite; both are in scope.

1. **Customer purchase journey** — the flow pinned by `tests/test_e2e.py:7-19`. A buyer posts `{name, email, password}` to `/users` and receives 201 with an `id`; posts the same email and password (plus `name`, because the login route reuses `UserCreate`) to `/login` and receives 200; the catalogue gains a product through `POST /products` with 201; `POST /orders` with `{user_id, product_id, quantity}` returns 201 and a total computed as `price × quantity` (asserted as exactly 99.98 for 49.99 × 2); `GET /orders/{id}` returns 200 confirming the row persisted.
2. **Catalogue browse in the browser** — the flow in `static/app.js:1-9`. The user opens `GET /`, the page shows the instructional placeholder `Click to load products.`, and clicking the button with id `load` sets the output to `Loading...`, fetches `/products` same-origin, and writes the response as two-space-indented JSON into `pre#output`; a non-2xx status or a parse failure replaces the output with `Unable to load products: <message>`. Rendered text goes through `textContent`, so catalogue data is never interpreted as markup.

A third, operational flow exists implicitly: an operator builds the image, runs the container on port 8000, and polls `GET /health` (`Dockerfile:6-7`, `app.py:20-22`).

**Essential integrations.** The system has no third-party service dependencies. The integrations in scope are the five internal seams: the SQLite file at `sqlite:///./shop.db` (`database.py:4`), the `/static` mount serving `static/app.js` (`app.py:13`), the Jinja2 template directory holding `templates/index.html` (`app.py:14`), the container's TCP port 8000 (`Dockerfile:6-7`), and the FastAPI-generated OpenAPI surface at `/openapi.json`, `/docs` and `/redoc`.

**Key technical requirements.** What an adopter must satisfy to run this code as written:

| Requirement | Constraint | Evidence |
|---|---|---|
| Python runtime | 3.12 (`python:3.12-slim`); the pinned wheels install and the suite passes on 3.12 | `Dockerfile:1`; manual verification in a 3.12 venv |
| Dependencies | Exactly the seven pinned packages; `pytest` and `httpx` are required only for the `TestClient`-based tests | `requirements.txt:1-7` |
| Datastore | A writable filesystem location for `shop.db` relative to the process working directory; no database server, no credentials | `database.py:4`, `app.py:11` |
| Concurrency model | Synchronous handlers executed in FastAPI's thread pool, with SQLite's cross-thread check disabled to allow the shared engine to be used from worker threads | `app.py:16-64`, `database.py:4` |
| Validation | Pydantic v2 (`pydantic[email]==2.10.6`) — `EmailStr` requires the `email` extra | `requirements.txt:4`, `schemas.py:5` |
| Front end | A browser capable of `fetch`, `async`/`await` and `JSON`; no build, bundler or transpiler step | `static/app.js:1-9`, `templates/index.html:4` |

**Implementation boundaries.**

| Boundary dimension | What is inside it | Evidence |
|---|---|---|
| System boundary | One process serving one HTTP API over one database file; no worker processes, schedulers, queues or sidecars | `app.py`, `database.py`, `Dockerfile:7` |
| User groups covered | Anonymous browsers reading the catalogue; self-registering buyers; any caller able to write to the catalogue — no privilege tier separates a buyer from a catalogue writer | `app.py:43-47`; no role or admin column in `models.py` |
| Geographic / market coverage | None declared: one implicit storefront, no locale, currency, tax or region handling anywhere | full-text search for locale/currency/tax terms returned nothing |
| Data domains included | Three: user identity (`users`), catalogue (`products`) and orders (`orders`) | `models.py:5-24` |

| Data domain | Table | Key fields | Notable constraints |
|---|---|---|---|
| User identity | `users` | `id`, `name`, `email`, `password_hash` | `email` unique and indexed; `password_hash` `String(256)`; no role, status or timestamp columns |
| Catalogue | `products` | `id`, `name`, `price`, `stock` | `price` and `stock` `nullable=False`, `stock` defaults to 0; no category, SKU, image or currency |
| Orders | `orders` | `id`, `user_id`, `product_id`, `quantity`, `total` | Both foreign keys `nullable=False`; no `relationship()` declarations, no status column, no timestamps |

### 1.3.2 Out-of-Scope

Everything listed here is excluded by observation: a repository-wide text search over all 11 tracked files found no code, configuration, dependency or documentation for it. Nothing in the repository is marked as deferred — there are no `TODO`, `FIXME`, "future", "roadmap" or "not implemented" markers — so these exclusions are absences, not scheduled work.

| Excluded capability | Evidence of absence | Consequence for readers |
|---|---|---|
| Authenticated sessions, tokens, cookies, authorization | `/login` returns only `{"message", "user_id"}`; no token, cookie, JWT, bearer or auth dependency appears in any file; `GET /orders/{id}` returned 200 to an unauthenticated probe | Identity is asserted by the caller supplying `user_id`; no caller is prevented from reading any order |
| Roles, administration, RBAC | Single `User` model with no role column and no privileged routes | Catalogue writes are as open as buyer registration |
| Inventory reservation, stock decrement, back-order logic | `stock` is only stored (`models.py:16`) and range-validated (`schemas.py:11`); an order for 50 units against stock 1 returned 201 and left stock at 1 | `stock` is descriptive metadata, not an enforcement mechanism |
| Payments, carts, checkout, shipping, refunds, tax | No occurrence of payment, cart, checkout, shipping, refund or tax terms in any tracked file | An order is a record of a price calculation, not a financial transaction |
| Pagination, filtering, sorting, search | `GET /products` returns `db.query(Product).order_by(Product.id).all()` with no `limit`/`offset`/`skip`/`page` parameter anywhere | Response size grows without bound with the catalogue |
| Response schemas and API versioning | No `response_model` on any handler; routes are unversioned | Response shapes are implicit in ORM serialisation; breaking changes have no parallel path |
| Cross-origin browser access | No `CORSMiddleware`; a probe `OPTIONS /products` with an `Origin` header returned 405 with no CORS headers | Only same-origin browser clients can call the API |
| Logging, metrics, tracing, alerting | No logging import or statement, no metrics/APM integration, no exception middleware or handler | Diagnosis relies on process output and the liveness route only |
| Configuration and secrets management | SQLite URL, static and template paths hardcoded; `Dockerfile` sets no `ENV`, no build args, no volume | One build per environment; secrets have no injection path |
| Database migrations and schema evolution | No Alembic, no migration directory; schema created by `create_all` at import (`app.py:11`) | Any schema change requires discarding or manually migrating `shop.db` |
| CI/CD, linting, formatting, typing, coverage gates | No `.github`, no `pyproject.toml`, no `pytest.ini`, no `conftest.py`, no linter or type-checker configuration | Quality gates are whatever a developer runs by hand |
| Operational hardening | `Dockerfile` has no `USER`, so the server runs as root; no `HEALTHCHECK`, no multi-stage build, no digest-pinned base image, no resource limits | Production hardening must be added by the operator |
| Test isolation and parallel execution | No fixtures or teardown; each test run writes rows into the real `shop.db`, with repeatability supplied only by a random email suffix (`tests/test_e2e.py:8`) | Parallel or repeated runs accumulate catalogue and order rows |
| Multi-tenancy, internationalisation, multi-currency, monetary precision | No tenant, locale or currency concept; money is `Float` end to end | Single implicit store with binary floating-point amounts |
| Distribution and licensing | No `LICENSE`, no `pyproject.toml`/`setup.py`, no package metadata | No declared redistribution terms; the code is not importable as an installed package |

**Future phase considerations.** The repository records no plan for any of the above: there is no roadmap document, no backlog, no issue templates and no annotated deferral in code or comments (no `.py` file contains a single comment). Any statement about later phases would be invention, so none is made here.

**Integration points not covered.** The following enterprise integrations are neither implemented nor referenced: external identity providers or SSO, a payment gateway, an ERP or upstream inventory system, a relational database server other than the local SQLite file, a message broker or event stream, a cache, object storage for product media, email or notification delivery, an analytics or telemetry pipeline, and CORS-enabled single-page clients hosted on other origins.

**Unsupported use cases.** Workloads the code as written cannot serve correctly:

- **Guarding an order by owner.** No mechanism associates a request with a buyer, so per-user order visibility cannot be enforced without changing the routes.
- **Preventing oversell.** Concurrent orders are never reconciled against `stock`, so inventory correctness under load is unsupported.
- **Exact monetary accounting.** `Float` prices and totals (`models.py:15`, `models.py:24`) cannot represent decimal currency amounts exactly.
- **High write concurrency.** A single SQLite file with `check_same_thread=False` on a shared engine (`database.py:4`) supports one writer at a time; there is no pooling, retry or queueing logic.
- **Schema evolution without data loss.** With no migrations and `create_all` at import, changing a model alters nothing in an existing `shop.db`.
- **Any richer storefront experience.** The only client-side behaviour is a single button that prints JSON (`static/app.js:1-9`, `templates/index.html:4`); there is no product detail page, cart, checkout form or account screen.

## 1.4 References

Every claim in this section rests on the following files, folders and direct observations of the checked-out repository.

**Root files**

- `README.md` — the repository's only prose document; its ten characters (`# PIT_7651`) supply the project identifier and establish that no usage, license or description text exists.
- `app.py` — the composition root and the entire HTTP surface: the 8 handlers over 7 paths (lines 16–64), the import-time `create_all` (line 11), the `FastAPI(title="Shop Demo API", version="1.0.0")` declaration (line 12), the `/static` mount and template environment (lines 13–14), and the server-side order-total calculation (lines 55–56).
- `database.py` — the engine at `sqlite:///./shop.db` with `check_same_thread=False` (line 4), the `sessionmaker` with `autocommit=False, autoflush=False` (line 5), `Base` (line 6) and the `get_db()` generator (lines 8–13).
- `models.py` — the `User`, `Product` and `Order` entities with their columns, the unique-indexed `email` (line 8), the `stock` column (line 16), the foreign keys (lines 21–22) and the absence of relationships.
- `schemas.py` — `UserCreate`, `ProductCreate` and `OrderCreate`, with every validation bound (`min_length`, `max_length`, `gt=0`, `ge=0`, `ge=1`) and the absence of a client-supplied order total.
- `security.py` — PBKDF2-HMAC-SHA256 password hashing with a 16-byte `os.urandom` salt and 120,000 iterations (lines 3–6) and constant-time verification via `hmac.compare_digest` (lines 8–14).
- `requirements.txt` — the seven exact `==` pins (fastapi 0.115.12, uvicorn[standard] 0.34.0, sqlalchemy 2.0.38, pydantic[email] 2.10.6, jinja2 3.1.5, pytest 8.3.4, httpx 0.28.1) that fix the stack and the runtime model.
- `Dockerfile` — the single-stage `python:3.12-slim` build, the manifest-before-source copy order (lines 3–5), `EXPOSE 8000` and the uvicorn `CMD` (lines 6–7), and the absent `USER`, `ENV` and `HEALTHCHECK` that bound the operational scope.

**Folders**

- `templates/` — contains only `templates/index.html`, the static HTML5 landing page whose title, descriptive paragraph ("Sample application for Proactive Insights Testing validation"), `#load` button and `#output` region define the presentation layer and its DOM contract.
- `static/` — contains only `static/app.js`, the nine-line browser script whose `fetch("/products")`, `textContent` rendering and single catch-all error path define the entire client-side behaviour.
- `tests/` — contains `tests/test_api.py` (exact-body health assertion, 422 validation assertion) and `tests/test_e2e.py` (the five-step customer purchase workflow asserting status codes and the 99.98 total); together they are the repository's full set of measurable objectives.

**Repository-level observations**

- `git log`, `git show --stat`, `git ls-files` — two commits (the first adding only `README.md`, the second adding all 11 remaining files), 11 tracked files, 188 total lines, and no tags or CI history.
- Repository-wide text searches over every tracked file — established the absences that define the out-of-scope boundary: no token, cookie, session, JWT, bearer, OAuth, CORS or middleware code; no payment, cart, checkout, shipping, refund or tax terms; no logging, metrics, tracing or rollback logic; no pagination parameters; no `async def`, `response_model` or `TODO`/`FIXME`/roadmap markers; no `pyproject.toml`, `setup.py`, `LICENSE`, `.github`, `conftest.py`, `pytest.ini` or migration directory.
- Runtime verification in a Python 3.12 virtual environment built from `requirements.txt` — the pinned stack installs, `pytest` reports "3 passed", and probes with `fastapi.testclient` confirmed: `GET /` returns the HTML page, `GET /static/app.js` is served, `/openapi.json` reports title "Shop Demo API" / version "1.0.0" over 7 paths, `/docs` and `/redoc` return 200, a duplicate email returns 409, login without `name` returns 422, a wrong password returns 401, an unauthenticated order read returns 200, an order for 50 units against stock 1 returns 201 with stock unchanged, and `OPTIONS /products` with an `Origin` header returns 405 with no CORS headers. Generated artefacts were removed so the working tree remained clean.

# 2. Product Requirements

## 2.1 Feature Catalog

The product divides into ten discrete features. Each one is traceable to an implemented surface in the repository — eight HTTP operations in `app.py`, two cryptographic functions in `security.py`, one browser script in `static/app.js`, and the persistence plumbing in `database.py`/`models.py`. No feature in this catalog is proposed or aspirational: the repository contains no `TODO`, `FIXME`, roadmap, or backlog marker of any kind, so the catalog is a complete inventory of what exists, and absences are recorded as constraints in section 2.4 and section 2.5.3 rather than as future features.

### 2.1.1 Feature Inventory and Conventions

**ID conventions.** Features are numbered `F-001` … `F-010` in product-workflow order — identity, catalogue, ordering, presentation, operations, platform. Requirements are numbered `F-<feature>-RQ-<sequence>` (for example `F-006-RQ-004`) so the owning feature is readable from the identifier alone. Every identifier in this section is stable and is used unchanged in the requirements tables (2.2) and the traceability matrix (2.5.1).

**Priority rubric.** Priority grades the consequence of the feature being absent or broken, not the size of its code.
- **Critical** — the product's core guarantee cannot hold without it: unique buyer identity (F-001), credential secrecy (F-002), server-authoritative order pricing (F-006), and durable persistence (F-010).
- **High** — required for the customer journey to complete end to end: login check (F-003), catalogue authoring and retrieval (F-004, F-005), order retrieval (F-007).
- **Medium** — supporting or operational: the static landing page and asset mount (F-008), the liveness route (F-009).
- **Low** — no feature qualifies; the repository declares no optional or experimental behaviour.

| Feature ID | Feature Name | Category | Priority |
|---|---|---|---|
| F-001 | Buyer Registration | Identity and Access | Critical |
| F-002 | Credential Protection | Security Infrastructure | Critical |
| F-003 | Login Credential Verification | Identity and Access | High |
| F-004 | Product Catalogue Authoring | Catalogue | High |
| F-005 | Product Catalogue Retrieval | Catalogue | High |
| F-006 | Order Placement | Ordering | Critical |
| F-007 | Order Retrieval | Ordering | High |
| F-008 | Landing Page and Static Asset Delivery | Presentation | Medium |
| F-009 | Service Liveness Probe | Operations | Medium |
| F-010 | Persistence Bootstrap and Session Management | Platform | Critical |

**Status derivation.** All ten features carry the status *Completed*, because each is implemented, reachable, and observed behaving as described — verified either by the passing suite (`tests/test_api.py`, `tests/test_e2e.py`, "3 passed") or by direct request probes against `TestClient(app)`. Only five of the ten are covered by an automated test; the gaps are identified per requirement in section 2.5.1.

| Feature ID | Status | Implemented Surface | Primary Evidence |
|---|---|---|---|
| F-001 | Completed | `POST /users` | `app.py:24-30`; `tests/test_e2e.py:9-11` |
| F-002 | Completed | `hash_password`, `verify_password` | `security.py:3-14`; digest format probed |
| F-003 | Completed | `POST /login` | `app.py:32-37`; `tests/test_e2e.py:12-13` |
| F-004 | Completed | `POST /products` | `app.py:43-47`; `tests/test_api.py:9-11` |
| F-005 | Completed | `GET /products`, `static/app.js` | `app.py:39-41`; `static/app.js:1-9` |
| F-006 | Completed | `POST /orders` | `app.py:49-58`; `tests/test_e2e.py:16-18` |
| F-007 | Completed | `GET /orders/{order_id}` | `app.py:60-64`; `tests/test_e2e.py:19` |
| F-008 | Completed | `GET /`, `/static` mount | `app.py:13-18`; `templates/index.html:1-5` |
| F-009 | Completed | `GET /health` | `app.py:20-22`; `tests/test_api.py:6-7` |
| F-010 | Completed | engine, `SessionLocal`, `Base`, `get_db` | `database.py:1-13`; `app.py:11` |

### 2.1.2 F-001 Buyer Registration

| Attribute | Value |
|---|---|
| Feature ID | F-001 |
| Feature Name | Buyer Registration |
| Category | Identity and Access |
| Priority | Critical |
| Status | Completed |
| Route | `POST /users` → 201 |

**Overview.** A caller submits a name, an email address, and a plaintext password; the service rejects a duplicate email, derives a salted PBKDF2 digest, inserts the row, and returns the new user's `id`, `name` and `email`. The handler is `create_user` (`app.py:24-30`) and the contract is `UserCreate` (`schemas.py:3-6`).

**Business Value.** The feature is the source of buyer identity for the whole system: every order row carries a `user_id` foreign key into `users` (`models.py:21`), so without a registration path no order can be placed. It simultaneously establishes the two identity invariants the product relies on — one account per email address, and no recoverable password material at rest.

**User Benefits.** A buyer creates an account with three fields and no confirmation step, receives their server-assigned identifier in the response, and can rely on repeated registration attempts being refused rather than silently creating a second account with the same address.

**Technical Context.** Uniqueness is enforced at the database level by `email = Column(String(160), unique=True, index=True, nullable=False)` (`models.py:8`), and the handler pre-checks the same condition to return a clean 409 instead of a database error (`app.py:26-27`). The digest comes from F-002 and the row is written through the F-010 session. The response is an explicitly built dictionary — `{"id", "name", "email"}` (`app.py:30`) — so `password_hash` cannot leak even though the handler declares no `response_model`.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-002 Credential Protection | `hash_password(payload.password)` at `app.py:28` |
| Prerequisite feature | F-010 Persistence Bootstrap | `get_db` session dependency, `users` table created by `create_all` |
| System dependency | `users` table with unique email index | `models.py:4-9`; index `ix_users_email` present in `shop.db` |
| External dependency | `pydantic[email]==2.10.6`, `fastapi==0.115.12` | `requirements.txt:1,4`; `EmailStr` requires the `email` extra |
| Integration requirement | JSON request/response over HTTP; 409 and 422 error literals | Probed: 201 `{"id","name","email"}`, 409 `"Email already registered"`, 422 on each field bound |

### 2.1.3 F-002 Credential Protection

| Attribute | Value |
|---|---|
| Feature ID | F-002 |
| Feature Name | Credential Protection |
| Category | Security Infrastructure |
| Priority | Critical |
| Status | Completed |
| Surface | `hash_password`, `verify_password` (`security.py:3-14`) — library functions, no route |

**Overview.** Two functions encapsulate every interaction with stored passwords: `hash_password` generates a 16-byte `os.urandom` salt, runs PBKDF2-HMAC-SHA256 for 120,000 iterations, and returns `salt_hex + "$" + digest_hex`; `verify_password` re-derives the digest from the stored salt and compares it with `hmac.compare_digest`, returning `False` on any malformed stored value.

**Business Value.** The feature keeps credentials out of the database in recoverable form. A probe of `shop.db` after registration showed `password_hash` values of the form `98bb6ab66a76d7f4b011…` with no plaintext anywhere, and `app.py:30` never returns the column.

**User Benefits.** Password reuse across sites cannot be exploited by whoever reads the database, and identical passwords chosen by two buyers produce different stored values because each hash draws a fresh salt (verified: two calls with `Password123` produced different digests).

**Technical Context.** Only the standard library is used — `hashlib`, `hmac`, `os` (`security.py:1`) — so no password-hashing package appears in `requirements.txt`. The observed artefact is 97 characters (32 hex salt, `$`, 64 hex digest), comfortably inside the `String(256)` column (`models.py:9`). Iterations are a hardcoded literal, not configuration.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | None | Imports only `hashlib`, `hmac`, `os` |
| System dependency | Standard-library algorithms PBKDF2-HMAC-SHA256 | `security.py:5`, `security.py:11` |
| External dependency | None | No third-party crypto package in `requirements.txt` |
| Integration requirement | Called by F-001 on write and F-003 on read; stored format must stay `salt$digest` | `app.py:28`, `app.py:35`; `stored.split("$", 1)` at `security.py:10` |

### 2.1.4 F-003 Login Credential Verification

| Attribute | Value |
|---|---|
| Feature ID | F-003 |
| Feature Name | Login Credential Verification |
| Category | Identity and Access |
| Priority | High |
| Status | Completed |
| Route | `POST /login` → 200 or 401 |

**Overview.** The handler looks the user up by email and verifies the supplied password against the stored digest. A single 401 with the body `{"detail": "Invalid credentials"}` covers both failure modes — unknown email and wrong password — and success returns `{"message": "Login successful", "user_id": <id>}` (`app.py:32-37`).

**Business Value.** The feature is the only credential check in the system and is what makes the stored digests useful: it proves the buyer knows the secret that produced the hash. It is a verification step, not an authentication mechanism — no token, cookie, or server-side session is created, so no subsequent request is attributable to the caller (section 1.3.2 records this as an absence).

**User Benefits.** A buyer confirms their credentials and receives their user identifier, which is exactly the value F-006 requires as `user_id`, so login can serve as the first step of a client-side purchase flow.

**Technical Context.** The route reuses `UserCreate` as its request body (`app.py:33`), so `name` is a required field even though the handler never reads it; a probe of `POST /login` without `name` returned 422 "Field required". The undifferentiated 401 avoids disclosing whether an email address is registered, and the check is delegated wholly to F-002.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-002 Credential Protection | `verify_password(payload.password, user.password_hash)` at `app.py:35` |
| Prerequisite feature | F-001 Buyer Registration | A digest must exist for the email being checked |
| System dependency | `users.email` unique index for the lookup | `models.py:8`; `filter(User.email == payload.email)` at `app.py:34` |
| External dependency | `pydantic[email]==2.10.6` via the shared `UserCreate` body model | `schemas.py:3-6`, `app.py:33` |
| Integration requirement | JSON body must carry `name`, `email`, `password`; 422 otherwise | Probe: login without `name` → 422 `missing` on `body.name` |

### 2.1.5 F-004 Product Catalogue Authoring

| Attribute | Value |
|---|---|
| Feature ID | F-004 |
| Feature Name | Product Catalogue Authoring |
| Category | Catalogue |
| Priority | High |
| Status | Completed |
| Route | `POST /products` → 201 |

**Overview.** A caller supplies `name`, `price` and `stock`; the handler constructs `Product(**payload.model_dump())`, commits, refreshes, and returns the stored row including the database-assigned `id` (`app.py:43-47`).

**Business Value.** Every order needs a priced product row, and this is the only way a product enters the catalogue. Because F-006 prices orders from the stored row, the values accepted here become the authoritative prices used in money calculations.

**User Benefits.** A catalogue operator adds an item in a single request and receives the created record — including the `id` that must be supplied to place an order — without a follow-up read.

**Technical Context.** Validation is entirely declarative in `ProductCreate`: `name` 2–120 characters, `price` strictly greater than 0, `stock` greater than or equal to 0 (`schemas.py:8-11`). `stock` is required in the request even though the column declares `default=0` (`models.py:16`); a probe omitting `stock` returned 422, so the model default never applies to API callers. No handler declares a `response_model`, so the response is the ORM object's own serialisation — observed key order `price, stock, id, name`.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-010 Persistence Bootstrap | `products` table and session dependency at `app.py:44` |
| System dependency | `products` table (`name`, `price`, `stock`) | `models.py:11-16` |
| External dependency | `pydantic==2.10.6` field constraints | `schemas.py:1-11` |
| Integration requirement | Consumed by F-005 (listing) and F-006 (price authority) | `app.py:41`, `app.py:52-56` |

### 2.1.6 F-005 Product Catalogue Retrieval

| Attribute | Value |
|---|---|
| Feature ID | F-005 |
| Feature Name | Product Catalogue Retrieval |
| Category | Catalogue |
| Priority | High |
| Status | Completed |
| Route | `GET /products` → 200; browser surface `static/app.js` |

**Overview.** The route returns `db.query(Product).order_by(Product.id).all()` — every product row as a JSON array, ordered by primary key, with no pagination (`app.py:39-41`). The same data is the sole payload of the browser interaction in `static/app.js:5`, which fetches `/products` and prints the response as two-space-indented JSON into `pre#output`.

**Business Value.** A read-only catalogue is what makes the storefront browsable: the landing page's only behaviour depends on this route, and it is the only feature a user can reach without writing data.

**User Benefits.** Clicking *Load products* replaces the placeholder text with the live catalogue in one action, with a `Loading...` state while the request is in flight and a readable `Unable to load products: <message>` message when anything fails. Rendering goes through `textContent` (`static/app.js:7-8`), so product data is never parsed as markup.

**Technical Context.** The route takes no query parameters, so response size grows linearly with the catalogue; probe on an empty catalogue returned `200 []`. The browser script throws on any non-2xx status (`static/app.js:6`) and funnels every failure — status, network, or JSON parse — into a single catch-all (`static/app.js:8`) that neither logs nor rethrows.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-004 Product Catalogue Authoring | Catalogue content originates there |
| Prerequisite feature | F-010 Persistence Bootstrap | Session dependency at `app.py:40` |
| System dependency | `products` table ordering by `id` | `models.py:13`; `order_by(Product.id)` at `app.py:41` |
| External dependency | Browser `fetch`, `async`/`await`, `JSON`; no build tooling | `static/app.js:1-9` |
| Integration requirement | DOM contract `#load` (trigger) and `#output` (sink) supplied by F-008 | `templates/index.html:4` |

### 2.1.7 F-006 Order Placement

| Attribute | Value |
|---|---|
| Feature ID | F-006 |
| Feature Name | Order Placement |
| Category | Ordering |
| Priority | Critical |
| Status | Completed |
| Route | `POST /orders` → 201 |

**Overview.** A caller supplies `user_id`, `product_id` and `quantity`. The handler confirms both referenced rows exist, computes `total = round(product.price * quantity, 2)` from the stored catalogue price, inserts the order, and returns it with its new `id` (`app.py:49-58`).

**Business Value.** This is the product's commercial transaction and its strongest integrity guarantee: the amount recorded is derived server-side from the catalogue, and the request has no field through which a caller could propose a price. A probe posting `{"…", "total": 0.01}` returned `"total": 49.99`, confirming the extra field is ignored.

**User Benefits.** A buyer gets a persisted order with a total they cannot alter client-side, and an order identifier that can be re-read later through F-007.

**Technical Context.** `OrderCreate` accepts exactly three fields — `user_id: int`, `product_id: int`, `quantity: int = Field(ge=1)` (`schemas.py:13-16`) — and the money arithmetic is `Float` (`models.py:15`, `models.py:24`), so totals are binary floating-point rounded to two decimals rather than exact decimal amounts. `stock` is neither checked nor decremented: a probe ordered 2 units of a product with `stock: 1`, received 201 with `total: 99.98`, and re-reading `/products` showed `stock` still 1.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-001 Buyer Registration | `user_id` must reference an existing row; 404 "User not found" otherwise |
| Prerequisite feature | F-004 Product Catalogue Authoring | `product_id` must exist and supplies the price; 404 "Product not found" otherwise |
| Prerequisite feature | F-010 Persistence Bootstrap | `orders` table and session dependency at `app.py:50` |
| System dependency | `orders` foreign keys to `users.id` and `products.id` | `models.py:21-22` |
| External dependency | `pydantic==2.10.6` integer constraint `ge=1` | `schemas.py:16` |
| Integration requirement | Returned `id` is the input to F-007; `total` asserted as exactly 99.98 | `tests/test_e2e.py:16-19` |

### 2.1.8 F-007 Order Retrieval

| Attribute | Value |
|---|---|
| Feature ID | F-007 |
| Feature Name | Order Retrieval |
| Category | Ordering |
| Priority | High |
| Status | Completed |
| Route | `GET /orders/{order_id}` → 200 or 404 |

**Overview.** The route looks up an order by primary key and returns the row, or raises 404 `"Order not found"` when no row matches (`app.py:60-64`).

**Business Value.** It closes the loop on F-006 by proving that an order persisted and can be read back — the assertion on `tests/test_e2e.py:19` is precisely this round trip, which is the only evidence in the repository that a write survives the request that created it.

**User Benefits.** A buyer can confirm a placed order later using the identifier they were given.

**Technical Context.** `order_id` is typed as `int` in the path signature, so FastAPI rejects a non-integer with 422 before the handler runs (probe: `/orders/abc` → 422 `int_parsing`). The lookup is not scoped to any caller: no credential, header, or owner check is involved, and an unauthenticated probe of an existing order returned 200.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | F-006 Order Placement | An order row must exist to be read |
| Prerequisite feature | F-010 Persistence Bootstrap | Session dependency at `app.py:61` |
| System dependency | `orders` primary key `id` | `models.py:20` |
| External dependency | None beyond FastAPI path-parameter coercion | `app.py:61` signature |
| Integration requirement | Returns the same JSON shape F-006 emits (probed key order `id, product_id, total, quantity, user_id`) | `tests/test_e2e.py:19` |

### 2.1.9 F-008 Landing Page and Static Asset Delivery

| Attribute | Value |
|---|---|
| Feature ID | F-008 |
| Feature Name | Landing Page and Static Asset Delivery |
| Category | Presentation |
| Priority | Medium |
| Status | Completed |
| Routes | `GET /` → 200 HTML; `/static/*` mount |

**Overview.** `GET /` renders `templates/index.html` through `Jinja2Templates` with only `{"request": request}` in the context (`app.py:14-18`), and `app.mount("/static", StaticFiles(directory="static"), name="static")` serves the browser asset at `/static/app.js` (`app.py:13`).

**Business Value.** It is the product's only human-facing surface: without the page and the mount there is no browser entry point, and F-005's client-side flow has nowhere to run.

**User Benefits.** A visitor opens the root URL and sees a titled page with one button; the layout is responsive by meta tag and needs no assets beyond a single script.

**Technical Context.** The template is five lines and contains no Jinja2 expressions, tags, or placeholders, so it renders identically for every request; its only dynamic obligations are the element ids `load` and `output`. The page loads no CSS, no CDN resource, and no module bundle, so there is no build step anywhere in the repository.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | None | Page is static |
| System dependency | `jinja2==3.1.5`, FastAPI `StaticFiles` | `requirements.txt:5`; `app.py:13-14` |
| External dependency | A browser supporting `fetch`, `async`/`await`, `JSON` | `static/app.js:1-9` |
| Integration requirement | Must emit `#load` and `#output` for F-005's script | `templates/index.html:4`, `static/app.js:1-2` |

### 2.1.10 F-009 Service Liveness Probe

| Attribute | Value |
|---|---|
| Feature ID | F-009 |
| Feature Name | Service Liveness Probe |
| Category | Operations |
| Priority | Medium |
| Status | Completed |
| Route | `GET /health` → 200 |

**Overview.** A dependency-free handler returns the constant body `{"status": "ok"}` (`app.py:20-22`), and `tests/test_api.py:6-7` asserts exact-body equality against it.

**Business Value.** It is the only operational signal the product exposes: there is no logging, metrics, or tracing anywhere in the fifteen source and test files, so an operator's sole means of confirming a running process is this route.

**User Benefits.** Indirect — it does not serve buyers — but it is what allows a deployment or orchestrator to distinguish a live service from a dead one.

**Technical Context.** The handler takes no dependency on `get_db`, so it stays green even when the database file is unwritable; the trade-off is that it reports process liveness only and says nothing about database reachability. Because the test asserts deep equality with the exact dictionary, any added, renamed, or removed key is a breaking change.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | None | No `Depends(get_db)` in the signature |
| System dependency | FastAPI routing only | `app.py:20-22` |
| External dependency | None | Constant literal body |
| Integration requirement | Exact contract `{"status": "ok"}`; used by container/operator probes on port 8000 | `tests/test_api.py:7`; `Dockerfile:6` |

### 2.1.11 F-010 Persistence Bootstrap and Session Management

| Attribute | Value |
|---|---|
| Feature ID | F-010 |
| Feature Name | Persistence Bootstrap and Session Management |
| Category | Platform |
| Priority | Critical |
| Status | Completed |
| Surface | `database.py:1-13`; `app.py:11`; `models.py:1-24` |

**Overview.** Three module-level singletons are created at import — the engine at `sqlite:///./shop.db` with `check_same_thread=False`, the `SessionLocal` factory with `autocommit=False` and `autoflush=False`, and the declarative `Base` — and `Base.metadata.create_all(bind=engine)` runs as an import side effect of `app.py` (`app.py:11`). `get_db()` yields one session per request and closes it in a `finally` (`database.py:8-13`).

**Business Value.** It is what makes the service zero-provisioning: a fresh checkout or container starts against a writable filesystem with no database server, credentials, or migration step. Every other feature's durability depends on it.

**User Benefits.** Not directly visible to a buyer, but it is why the first request against an empty environment succeeds instead of failing for want of a schema.

**Technical Context.** The database path is relative to the process working directory, so the data file's location follows however uvicorn is launched rather than a configured value. Commit semantics are explicit: each write is one `db.commit()` followed by `db.refresh(...)` to pick up the database-assigned `id` (`app.py:29`, `app.py:46`, `app.py:57`). There are no migrations, so a model change alters nothing in an existing `shop.db`; `check_same_thread=False` exists because FastAPI runs the synchronous handlers in a worker thread pool.

| Dependency Type | Dependency | Basis in repository |
|---|---|---|
| Prerequisite feature | None | Lowest layer; imports only SQLAlchemy |
| System dependency | `sqlalchemy==2.0.38`; a writable working directory for `shop.db` | `requirements.txt:3`; `database.py:4` |
| External dependency | SQLite (bundled with Python 3.12) | `database.py:4` |
| Integration requirement | Every data-bearing feature depends on `Depends(get_db)` and on `create_all` having created its table at import | `app.py:25,33,40,44,50,61`; `app.py:11` |


## 2.2 Functional Requirements Table

Each requirement below is testable against the running application and is stated at the precision the code actually commits to. Three conventions apply throughout:

- **Acceptance criteria are observable.** Every criterion names a request and the exact observable result — status code, body key, stored value — and cites where the repository itself asserts it, where such an assertion exists. Criteria that begin "probe:" were confirmed against `TestClient(app)` on the pinned stack but are **not** covered by an automated test; section 2.5.1 records that coverage gap per requirement.
- **Performance criteria state work performed, not a target.** The repository defines no latency, throughput, or availability target, no benchmark, and no timeout. Each cell therefore records the operations a request performs and, where relevant, the fact that no bound exists.
- **Priorities grade product criticality** using Must-Have / Should-Have / Could-Have. Two requirements (`F-003-RQ-003`, `F-007-RQ-004`) document present behaviour that clients must accommodate rather than a product goal; they are marked Could-Have and cross-referenced to the security analysis in 2.4.4.

### 2.2.1 Identity and Access Requirements (F-001, F-002, F-003)

**F-001 Buyer Registration**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-001-RQ-001 | Persist a new buyer from a validated `{name, email, password}` body and return the server-assigned identifier. | `POST /users` with a fresh email returns 201 whose body has exactly the keys `id`, `name`, `email`; `id` is an integer and a `users` row exists for the email. Asserted at `tests/test_e2e.py:9-11`. | Must-Have |
| F-001-RQ-002 | Refuse a second account for an email already registered. | Second `POST /users` with the same email returns 409 with body `{"detail": "Email already registered"}`; the `users` row count is unchanged. Probe confirmed. | Must-Have |
| F-001-RQ-003 | Never store or emit recoverable password material. | The 201 body contains no `password` or `password_hash` key; the stored `users.password_hash` matches `^[0-9a-f]{32}\$[0-9a-f]{64}$` and never equals the submitted password. Probe of `shop.db` confirmed. | Must-Have |
| F-001-RQ-004 | Reject out-of-contract registration payloads before any write. | `name` of 1 or 81 characters, `password` of 7 or 129 characters, `email` without `@`, and any missing field each return 422 with the `detail` array; no `users` row is created. Probe confirmed each case. | Should-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-001-RQ-001 | Low | JSON body: `name` string 2–80, `email` `EmailStr`, `password` string 8–128 (`schemas.py:4-6`) | 201 with `{"id": int, "name": str, "email": str}` built explicitly at `app.py:30` |
| F-001-RQ-002 | Low | Same body, `email` already present in `users` | 409 `{"detail": "Email already registered"}` (`app.py:27`) |
| F-001-RQ-003 | Medium | The plaintext `password` field, consumed and discarded | 201 body limited to `id`, `name`, `email`; stored value is the `salt$digest` string |
| F-001-RQ-004 | Low | Any structurally invalid body | 422 with FastAPI's `detail` array of `{type, loc, msg, input, ctx}` objects |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-001-RQ-001 | One indexed `SELECT` on `users.email`, one PBKDF2 derivation of 120,000 iterations, one `INSERT`, one `refresh`; no target defined | New `users` row; `email` `String(160)` unique and indexed; `password_hash` `String(256)` |
| F-001-RQ-002 | One indexed `SELECT`; no write, no hashing on the duplicate path | No data change; relies on index `ix_users_email` |
| F-001-RQ-003 | Hashing dominates the request cost at 120,000 PBKDF2-HMAC-SHA256 iterations; not benchmarked in the repository | 97-character digest, well inside the 256-character column (`models.py:9`) |
| F-001-RQ-004 | Validation completes before the handler body runs, so an invalid request costs no database round trip | Nothing persisted |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-001-RQ-001 | One account per email address; `name` is display data only; the client cannot set `id` | No authentication required to register; no compliance regime is declared anywhere in the repository |
| F-001-RQ-002 | Uniqueness is case-sensitive: probes registering `c-…@example.com` then `C-…@EXAMPLE.COM` both returned 201, so case variants create distinct accounts | The 409 discloses that an email is registered — an enumeration trade-off accepted by the implementation |
| F-001-RQ-003 | Password is accepted only to derive a digest; nothing reversible is retained | Salted one-way PBKDF2-HMAC-SHA256 (F-002); response projection excludes the credential column |
| F-001-RQ-004 | Bounds mirror the columns: `users.name` is `String(80)`, the password ceiling is 128, and the floor of 8 is the only password-strength policy present | Rejecting short passwords at the boundary is the whole of the password policy; no character-class or breach-list check exists |

**F-002 Credential Protection**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-002-RQ-001 | Derive a salted PBKDF2-HMAC-SHA256 digest for every stored password. | `hash_password("Password123")` returns a 97-character string `[0-9a-f]{32}$[0-9a-f]{64}`; two calls with the same input differ in both salt and digest. Probe confirmed. | Must-Have |
| F-002-RQ-002 | Verify a candidate password against a stored digest in constant time and fail closed. | `verify_password` returns `True` for the matching password, `False` for a wrong one, and `False` — never an exception — for malformed stored values such as `"nodollar"` or `"zz$yy"`. Probe confirmed all four cases. | Must-Have |
| F-002-RQ-003 | Keep the stored format self-describing enough to verify without external state. | The digest is recoverable from the stored string alone: `stored.split("$", 1)` yields salt and digest (`security.py:10`), and verification succeeds after a process restart against a previously written row. | Should-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-002-RQ-001 | Medium | `password: str` plaintext | `str` of form `salt_hex + "$" + digest_hex` |
| F-002-RQ-002 | Low | `password: str`, `stored: str` | `bool`; `False` on `ValueError`/`TypeError` (`security.py:13-14`) |
| F-002-RQ-003 | Low | The stored string as persisted | Success or failure of verification; no side effects |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-002-RQ-001 | 120,000 iterations of PBKDF2-HMAC-SHA256 plus a 16-byte `os.urandom` read per call; the work factor is a hardcoded literal, not configuration | 16-byte salt and 32-byte digest rendered as 32 + 64 hex characters |
| F-002-RQ-002 | One PBKDF2 derivation per verification, matching the registration cost | Reads only the stored string; no database access inside the function |
| F-002-RQ-003 | No additional cost | Requires the salt to remain valid hex, since `bytes.fromhex(salt)` (`security.py:11`) raises on corruption and is caught as failure |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-002-RQ-001 | Identical passwords must not produce identical stored values — fresh salt per call | Standard library only (`hashlib`, `hmac`, `os`); no pepper, no keyed HMAC, no algorithm identifier in the stored string, so the work factor cannot be raised without invalidating existing digests |
| F-002-RQ-002 | Comparison must not short-circuit on content | `hmac.compare_digest` (`security.py:12`) gives timing-independent comparison; fail-closed handling prevents a corrupted row from authenticating anyone |
| F-002-RQ-003 | The separator must appear exactly once; the digest is treated as opaque | Tampering with the stored string yields `False`, not an error path that could be probed |

**F-003 Login Credential Verification**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-003-RQ-001 | Verify a buyer's credentials and return their identifier. | `POST /login` with the credentials used at registration returns 200 and body `{"message": "Login successful", "user_id": <id>}` where `user_id` equals the registration `id`. Asserted at `tests/test_e2e.py:12-13`. | Must-Have |
| F-003-RQ-002 | Return one indistinguishable failure response for both authentication failures. | A wrong password and an unregistered email both return 401 with body `{"detail": "Invalid credentials"}` — identical status and text. Probe confirmed both. | Must-Have |
| F-003-RQ-003 | Require the registration body shape on the login route. | `POST /login` without `name` returns 422 `missing` on `body.name`; with `name` present the request proceeds to credential evaluation. Probe confirmed. | Could-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-003-RQ-001 | Low | JSON body modelled by `UserCreate`: `name`, `email`, `password` (`app.py:33`) | 200 `{"message": "Login successful", "user_id": int}` (`app.py:37`) |
| F-003-RQ-002 | Low | Any email/password pair that does not match | 401 `{"detail": "Invalid credentials"}` (`app.py:36`) |
| F-003-RQ-003 | Low | Body without `name` | 422 with `detail[0].loc == ["body","name"]` |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-003-RQ-001 | One indexed email lookup plus one PBKDF2 derivation; no target defined | Reads `users.id`, `users.password_hash`; writes nothing |
| F-003-RQ-002 | For an unknown email the handler short-circuits before hashing (`app.py:35`), so that path costs strictly less work than a wrong-password attempt | No data change |
| F-003-RQ-003 | No additional cost; `name` is validated and then ignored | `name` is not read by the handler |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-003-RQ-001 | The returned `user_id` is the value F-006 requires as `user_id` | No token, cookie, or server-side session is created, so no later request is attributable to the caller (see 1.3.2) |
| F-003-RQ-002 | Both failure modes must remain indistinguishable in status and body | Uniform text avoids email enumeration in the response, but the short-circuit makes unknown-email responses cheaper in principle — a timing difference that no test measures |
| F-003-RQ-003 | Clients must send `name` even though login does not need it; the cause is reuse of `UserCreate` as the login body model | No security effect; recorded in 2.4.5 as a maintenance obligation if the contract is ever split |


### 2.2.2 Catalogue Requirements (F-004, F-005)

**F-004 Product Catalogue Authoring**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-004-RQ-001 | Create a catalogue product from `{name, price, stock}` and return the stored row. | `POST /products` with `{"name": "Keyboard", "price": 49.99, "stock": 1}` returns 201 whose body carries an integer `id` plus `name`, `price`, `stock`; the row then appears in `GET /products`. Asserted at `tests/test_e2e.py:14-15`. | Must-Have |
| F-004-RQ-002 | Admit only strictly positive prices. | `price: -1` and `price: 0` each return 422 with `type` `greater_than` and `ctx.gt == 0`; `price: 0.01` is accepted with 201. Probe confirmed all three. Asserted for `-1` at `tests/test_api.py:9-11`. | Must-Have |
| F-004-RQ-003 | Require a non-negative integer `stock` in every request. | `stock: -1` returns 422 `greater_than_equal`; omitting `stock` entirely returns 422 `missing`; `stock: 0` returns 201. Probe confirmed all three. | Should-Have |
| F-004-RQ-004 | Bound the product name length. | A 1-character and a 121-character name each return 422; 2 and 120 characters are accepted with 201. Probe confirmed. | Should-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-004-RQ-001 | Low | `ProductCreate`: `name` 2–120, `price` `gt=0`, `stock` `ge=0` (`schemas.py:8-11`), spread into the model by `Product(**payload.model_dump())` (`app.py:45`) | 201 with the ORM row's own serialisation — observed key order `price, stock, id, name`; no `response_model` is declared |
| F-004-RQ-002 | Low | `price` as JSON number or numeric string (the string `"9.99"` was coerced to `9.99` and accepted) | 201 with the stored `price` verbatim — `19.999` was accepted and stored as `19.999`, with no two-decimal quantisation |
| F-004-RQ-003 | Low | `stock` integer; string numerics are coerced | 201 echoing `stock`; `stock: 0` is valid and distinct from "absent" |
| F-004-RQ-004 | Low | `name` string | 201 echoing `name` |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-004-RQ-001 | One `INSERT`, one `commit`, one `refresh`; no read of the catalogue first; no target defined | New `products` row; `name` `String(120)`, `price` `Float`, `stock` `Integer` all `NOT NULL` |
| F-004-RQ-002 | Rejection happens at validation, before any database access | No row written on rejection |
| F-004-RQ-003 | No additional cost | `products.stock` declares `default=0` (`models.py:16`) but that default is never applied through the API, because `ProductCreate` requires the field |
| F-004-RQ-004 | No additional cost | `name` fits the 120-character column by construction |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-004-RQ-001 | Every field is mandatory; the client cannot set `id` | No authentication, role, or ownership check guards the route (`app.py:43-47`), so any reachable caller may write the catalogue — recorded as a gap in 2.4.4 |
| F-004-RQ-002 | Zero and negative prices are invalid because F-006 multiplies this value into every order total | Price is unbounded above; no currency, tax, or precision field exists |
| F-004-RQ-003 | `stock` must be explicitly supplied even though the schema default suggests otherwise | `stock` is descriptive only; nothing enforces or decrements it (see 2.4.1) |
| F-004-RQ-004 | Name is a display string with no uniqueness expectation — duplicate names are permitted | No sanitisation is applied at write time; the browser renders values through `textContent`, so stored names are inert when displayed |


### 2.2.3 Product Catalogue Retrieval Requirements (F-005)

The catalogue domain splits across two headings because authoring and retrieval carry different guarantees: 2.2.2 specifies F-004 (writes), and this heading specifies F-005 (reads), the half of the catalogue domain that the browser flow in `static/app.js` consumes.

**F-005 Product Catalogue Retrieval**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-005-RQ-001 | Return the entire catalogue as a JSON array ordered by product `id`. | `GET /products` returns 200; on an empty database the body is `[]`; with populated rows the array is in ascending `id` order (`order_by(Product.id)`, `app.py:41`). Probe confirmed `[]` and ordered results. | Must-Have |
| F-005-RQ-002 | Project every stored product field. | Each array element is a JSON object with keys `id`, `name`, `price`, `stock`; no element omits a field or adds one. Probe confirmed the four-key shape. | Must-Have |
| F-005-RQ-003 | Accept no pagination, filtering, or sorting input. | `GET /products?limit=1` returns all rows rather than one (probe returned all 5 rows); no query parameter is declared on the route. | Should-Have |
| F-005-RQ-004 | Render the catalogue in the browser behind a click. | Clicking `#load` sets `#output` text to `Loading...`, issues same-origin `GET /products`, and replaces the text with `JSON.stringify(payload, null, 2)` (`static/app.js:3-7`). | Should-Have |
| F-005-RQ-005 | Report failures as inert text instead of throwing into the page. | A non-2xx status throws `HTTP <status>` (`static/app.js:6`) and any rejection — status, network, or JSON parse — sets `#output` to `Unable to load products: <message>` via `textContent` (`static/app.js:8`). | Should-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-005-RQ-001 | Low | None; no query parameters, no path parameters, no body | 200 with a JSON array of product objects, possibly empty |
| F-005-RQ-002 | Low | None | Per row: `id` int, `name` string, `price` number, `stock` int — the ORM serialisation, since no `response_model` is declared |
| F-005-RQ-003 | Low | Query string is accepted and ignored | 200 with the full collection regardless of parameters |
| F-005-RQ-004 | Low | A click on the element with id `load` | DOM mutation of `pre#output`; no network parameters, headers, credentials, or timeout |
| F-005-RQ-005 | Low | Any rejected `fetch`, non-2xx status, or unparseable body | `#output.textContent` set to the error sentence; the exception is neither logged nor rethrown |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-005-RQ-001 | One unbounded `SELECT * FROM products ORDER BY id`; response size grows linearly with the catalogue; no limit, cache, or target defined | Reads `products`; no index beyond the primary key is needed for the ordering |
| F-005-RQ-002 | No additional cost | Full row projection, including `stock`, even though the page only displays the JSON |
| F-005-RQ-003 | Whole collection on every call — the cost of a large catalogue is paid per request | No server-side data reduction |
| F-005-RQ-004 | One browser request per click; no caching, retry, abort signal, or debounce | Client state is limited to the two DOM nodes |
| F-005-RQ-005 | Failure path performs no retry | No error state is persisted; the message replaces the previous output |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-005-RQ-001 | The catalogue is public and read-only; ordering by `id` is the only deterministic ordering guaranteed | The route requires no credentials |
| F-005-RQ-002 | `stock` is exposed as stored, including `0`, with no availability interpretation | No field is masked or filtered |
| F-005-RQ-003 | Clients must not depend on `limit`/`skip`; none exists | Unbounded reads are the documented behaviour, not an oversight to assume away |
| F-005-RQ-004 | The page must supply `#load` and `#output` (F-008) or the script fails at bind time | Rendering uses `textContent` only, so catalogue values can never be parsed as markup — no XSS sink exists on this path |
| F-005-RQ-005 | The message is user-facing text, not a machine contract | Error text interpolates `error.message`, which for HTTP failures is a status number only; no server body is surfaced |



### 2.2.4 Ordering Requirements (F-006, F-007)

**F-006 Order Placement**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-006-RQ-001 | Record an order for a buyer and a product with a server-computed total. | `POST /orders` with `{user_id, product_id, quantity}` for existing rows returns 201 with keys `id`, `user_id`, `product_id`, `quantity`, `total` (`app.py:55-58`). Asserted at `tests/test_e2e.py:16-17`. | Must-Have |
| F-006-RQ-002 | Refuse an order whose buyer does not exist. | An unknown `user_id` returns 404 with `{"detail": "User not found"}` and writes no `orders` row. Probe confirmed. | Must-Have |
| F-006-RQ-003 | Refuse an order whose product does not exist. | An unknown `product_id` returns 404 with `{"detail": "Product not found"}` and writes no `orders` row. Probe confirmed. | Must-Have |
| F-006-RQ-004 | Compute the total exclusively from the stored catalogue price, rounded to two decimals. | An order of `quantity: 2` against `price: 49.99` returns `total: 99.98` — asserted numerically at `tests/test_e2e.py:18`. A request carrying an extra `"total": 0.01` still yields `49.99` for quantity 1, and `19.999` priced at quantity 3 yields `60.0`. Probes confirmed. | Must-Have |
| F-006-RQ-005 | Accept only a positive integer quantity. | `quantity: 0` returns 422 `greater_than_equal` with `ctx.ge == 1`; `quantity: 1.5` returns 422 `int_from_float`; the numeric string `"2"` is coerced and accepted with 201. Probes confirmed. | Must-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-006-RQ-001 | Medium | `OrderCreate`: `user_id` int, `product_id` int, `quantity` int `ge=1` (`schemas.py:13-16`); numeric strings are coerced for `user_id` and `quantity` | 201 with the persisted order; observed key order `id, product_id, total, quantity, user_id` |
| F-006-RQ-002 | Low | `user_id` with no matching `users` row | 404 `{"detail": "User not found"}` (`app.py:53`) |
| F-006-RQ-003 | Low | `product_id` with no matching `products` row | 404 `{"detail": "Product not found"}` (`app.py:54`) |
| F-006-RQ-004 | Medium | The catalogue row's `price` and the request's `quantity`; any client-supplied `total` is ignored because it is not an `OrderCreate` field | 201 with `total = round(product.price * quantity, 2)` (`app.py:56`) |
| F-006-RQ-005 | Low | `quantity` integer (or numeric string) | 422 with `detail[0].loc == ["body","quantity"]` on violation |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-006-RQ-001 | One `SELECT` for the user, one for the product, one `INSERT`, one `commit`, one `refresh`; no target defined | New `orders` row: `user_id`, `product_id`, `quantity`, `total`, all `NOT NULL` |
| F-006-RQ-002 | Short-circuits after the user lookup — the product lookup still runs first, since both queries precede the checks (`app.py:51-54`) | No write on failure; no transaction spans the two reads |
| F-006-RQ-003 | Same two lookups as the success path, then rejection | No write on failure |
| F-006-RQ-004 | Arithmetic is in-process binary floating point; no database computation and no currency rounding rules beyond `round(…, 2)` | `total` stored as `Float` (`models.py:24`) |
| F-006-RQ-005 | Rejection occurs at validation, before the handler runs | No write on rejection |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-006-RQ-001 | An order is a price record, not a financial transaction: no payment, cart, shipping, tax, or status field exists | The buyer is asserted by the request's `user_id`; no credential is presented, so an order can be created on behalf of any user id (`app.py:49-58`) |
| F-006-RQ-002 | Referential integrity is checked in application code before the insert | The `orders.user_id` foreign key (`models.py:21`) is the only database-level backstop |
| F-006-RQ-003 | Product must exist because the price comes from its row | `orders.product_id` foreign key (`models.py:22`) |
| F-006-RQ-004 | Client-supplied prices are structurally impossible: `OrderCreate` has no `total` field, and an extra field is silently ignored rather than rejected | Eliminates price tampering — the product's strongest integrity control; but `Float` storage makes exact decimal totals unrepresentable for values that are not binary-exact (`19.999 × 3 → 60.0` shows the rounding boundary) |
| F-006-RQ-005 | Quantity is a whole number of units, at least one | No upper bound: an order for any quantity is accepted regardless of `stock` (probe: 2 units against `stock: 1` succeeded and left `stock` at 1) |

**F-007 Order Retrieval**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-007-RQ-001 | Read back a single order by its identifier. | `GET /orders/{id}` for an existing order returns 200 with the same body shape F-006 produced. Asserted at `tests/test_e2e.py:19`. | Must-Have |
| F-007-RQ-002 | Report an unknown order identifier as absent. | `GET /orders/99999` and `GET /orders/0` both return 404 with `{"detail": "Order not found"}`. Probes confirmed. | Must-Have |
| F-007-RQ-003 | Reject a non-integer identifier at the boundary. | `GET /orders/abc` returns 422 with `type` `int_parsing` on `["path","order_id"]` before the handler runs. Probe confirmed. | Should-Have |
| F-007-RQ-004 | Serve any order to any caller. | An unauthenticated request carrying no headers for an existing order returns 200 with its full body; no ownership comparison exists in `app.py:60-64`. Probe confirmed. | Could-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-007-RQ-001 | Low | Path parameter `order_id: int` | 200 with `id`, `user_id`, `product_id`, `quantity`, `total` |
| F-007-RQ-002 | Low | Integer path parameter with no matching row | 404 `{"detail": "Order not found"}` (`app.py:63`) |
| F-007-RQ-003 | Low | Non-numeric path segment | 422 with FastAPI's path-coercion detail |
| F-007-RQ-004 | Low | Path parameter plus any (or no) caller identity | 200 identical to F-007-RQ-001 for any caller |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-007-RQ-001 | One primary-key lookup; no target defined | Reads `orders` only; the response resolves no related user or product data, since no `relationship()` exists |
| F-007-RQ-002 | One primary-key lookup returning nothing | No data change |
| F-007-RQ-003 | Rejected before any database access | No data change |
| F-007-RQ-004 | Same cost as F-007-RQ-001 — there is no authorization step to perform | No data change |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-007-RQ-001 | The order body is complete enough for a client to reconcile against F-006 without further calls | Order data is readable by anyone who can guess an integer id; see 2.4.4 |
| F-007-RQ-002 | Absent and never-created identifiers are reported identically | The 404 text distinguishes "order" from the user/product 404s, disclosing only that an order id is unused |
| F-007-RQ-003 | Identifier must be an integer; no string or UUID identifiers exist | Path coercion prevents malformed input from reaching the query |
| F-007-RQ-004 | Multi-user scoping is not part of the current contract, so clients cannot assume it | This is the repository's principal authorization gap: order contents (buyer id, product id, quantity, total) are readable across users |



### 2.2.5 Presentation and Operations Requirements (F-008, F-009)

**F-008 Landing Page and Static Asset Delivery**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-008-RQ-001 | Serve the landing page at the application root. | `GET /` returns 200 with `Content-Type` HTML and a body whose `<title>` is `Shop Demo` and whose heading is `<h1>Shop Demo</h1>` (`templates/index.html:2-3`). Probe confirmed. | Must-Have |
| F-008-RQ-002 | Serve the browser script from the `/static` mount. | `GET /static/app.js` returns 200 with the exact contents of `static/app.js`; the mount is declared as `app.mount("/static", StaticFiles(directory="static"), name="static")` (`app.py:13`). Probe confirmed. | Should-Have |
| F-008-RQ-003 | Publish the DOM contract the script binds to. | The rendered page contains an element with id `load` (the trigger) and an element with id `output` (the sink) — `templates/index.html:4`; removing either breaks F-005's browser flow. | Must-Have |
| F-008-RQ-004 | Render identically for every request. | The template contains no Jinja2 expressions, tags, or placeholders, and the handler supplies only `{"request": request}` (`app.py:14-18`); repeated requests return the same bytes. | Could-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-008-RQ-001 | Low | None | 200 HTML from `TemplateResponse("index.html", {"request": request})` |
| F-008-RQ-002 | Low | Static path segment under `/static` | 200 with the file's contents; a missing asset would be a 404 from `StaticFiles` |
| F-008-RQ-003 | Low | None | Markup containing `button#load` and `pre#output` with the placeholder text `Click to load products.` |
| F-008-RQ-004 | Low | None | Byte-identical HTML per request |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-008-RQ-001 | Template lookup and render per request; no template caching configuration, no target defined | Reads `templates/index.html` from the working directory |
| F-008-RQ-002 | One static file read per request; no cache headers configured by the repository | Reads `static/app.js` |
| F-008-RQ-003 | No additional cost | Two DOM ids constitute the whole interface |
| F-008-RQ-004 | No additional cost | No dynamic data is required to render the page |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-008-RQ-001 | The root route is the only HTML entry point; there is no other page, route, or navigation | Anonymous access; no authentication state is consulted or rendered |
| F-008-RQ-002 | The page's single asset dependency is same-origin `/static/app.js`; there is no CSS, CDN resource, or bundle | Serving the asset requires no credentials |
| F-008-RQ-003 | The ids are a compatibility contract between two files, not a documented API | N/A — no user input reaches the page |
| F-008-RQ-004 | The descriptive text states the project's purpose ("Sample application for Proactive Insights Testing validation") | The page exposes no data and no configuration |

**F-009 Service Liveness Probe**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-009-RQ-001 | Report process liveness with a constant body. | `GET /health` returns 200 with exactly `{"status": "ok"}`; exact-body equality is asserted at `tests/test_api.py:6-7`, so any added, renamed, or removed key fails the suite. | Must-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-009-RQ-001 | Low | None; the handler declares no dependency parameters (`app.py:20-22`) | 200 `{"status": "ok"}` |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-009-RQ-001 | No database access, no dependency resolution, constant response; the cheapest route in the service | None |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-009-RQ-001 | Liveness means "the process answers HTTP", not "the database is reachable" — the route stays green with an unwritable `shop.db` | Anonymous access; discloses only a constant string and no version, build, or environment detail |



### 2.2.6 Platform Requirements (F-010)

**F-010 Persistence Bootstrap and Session Management**

| Requirement ID | Description | Acceptance Criteria | Priority |
|---|---|---|---|
| F-010-RQ-001 | Create the schema automatically when the application is imported. | On a directory containing no `shop.db`, importing `app` creates the file with tables `users`, `products`, `orders` and indexes `ix_users_id`, `ix_users_email`, `ix_products_id`, `ix_orders_id` — the effect of `Base.metadata.create_all(bind=engine)` at `app.py:11`. Probe of the created file confirmed all three tables and four indexes. | Must-Have |
| F-010-RQ-002 | Give each request its own session and always release it. | `get_db()` yields a `SessionLocal()` and closes it in a `finally`, so both the success and exception paths release the connection (`database.py:8-13`); every data-bearing handler receives it through `Depends(get_db)`. | Must-Have |
| F-010-RQ-003 | Persist writes only on explicit commit, and return database-assigned values. | The factory sets `autocommit=False` and `autoflush=False` (`database.py:5`); each write path calls `commit()` then `refresh()`, which is why the 201 bodies carry the database-assigned `id` (`app.py:29`, `app.py:46`, `app.py:57`). | Must-Have |
| F-010-RQ-004 | Operate against a single file datastore resolved from the working directory. | The engine is `create_engine("sqlite:///./shop.db", connect_args={"check_same_thread": False})` (`database.py:4`); `shop.db` appears in the process working directory, and no migration tooling exists, so a model change never alters an existing file. | Should-Have |

| Requirement ID | Complexity | Input Parameters | Output / Response |
|---|---|---|---|
| F-010-RQ-001 | Medium | The imported application module; no configuration input | Side effect: `shop.db` created in the working directory with three tables and four indexes |
| F-010-RQ-002 | Medium | A request handled by any route declaring `db: Session = Depends(get_db)` | A per-request `Session`; closed in `finally` regardless of outcome |
| F-010-RQ-003 | Low | Handler-level `db.add`, `db.commit`, `db.refresh` calls | Rows visible to later requests; `id` populated in the response |
| F-010-RQ-004 | Low | Process working directory and filesystem write permission | One SQLite file; no server, credentials, or connection string configuration |

| Requirement ID | Performance Criteria | Data Requirements |
|---|---|---|
| F-010-RQ-001 | Schema creation runs once per process at import, before the first request is served | Three tables; `users.email` unique and indexed |
| F-010-RQ-002 | One session object per request; no pooling configuration is declared beyond SQLAlchemy's defaults for SQLite | No data persisted by the dependency itself |
| F-010-RQ-003 | One `commit` and one `refresh` round trip per write — `refresh` costs an extra read per created row | Each write is a single-statement transaction; nothing spans multiple statements |
| F-010-RQ-004 | SQLite serialises writers, so concurrent writes queue on the file; `check_same_thread=False` allows the shared engine to be used from FastAPI's worker threads | Entire application state lives in one file; no backup, replication, or migration mechanism |

| Requirement ID | Business and Data Rules | Security and Compliance |
|---|---|---|
| F-010-RQ-001 | A deployment needs only a writable filesystem; there is no provisioning step | The database file's permissions are those of the process, which runs as root in the shipped image (`Dockerfile` has no `USER`) |
| F-010-RQ-002 | A request that raises closes its session rather than leaking it | No `rollback` call exists anywhere, so an uncommitted failed write relies on session closure to discard |
| F-010-RQ-003 | Writes are never committed implicitly; a handler that omits `commit()` persists nothing | No multi-statement transaction, so order creation cannot be made atomic with any future stock update without code change |
| F-010-RQ-004 | Data lives exactly as long as the container filesystem does; the image declares no volume | Absolute path control is absent — the file location follows however uvicorn is launched, so a different working directory yields a different, empty database |



### 2.2.7 Cross-Cutting Error and Validation Contract

Error behaviour is uniform across the eight operations and is part of the product contract, though no single feature owns it. Every application-level failure is signalled with `HTTPException` and a fixed literal; every input failure is signalled by FastAPI before the handler body runs.

| Status | Body `detail` literal | Trigger | Owning requirements |
|---|---|---|---|
| 201 | Created resource (no `detail`) | Successful create on `POST /users`, `/products`, `/orders` | F-001-RQ-001, F-004-RQ-001, F-006-RQ-001 |
| 200 | Resource or result body | Successful reads and login | F-003-RQ-001, F-005-RQ-001, F-007-RQ-001, F-008-RQ-001, F-009-RQ-001 |
| 401 | `Invalid credentials` | Unknown email or failed password verification | F-003-RQ-002 |
| 404 | `User not found` / `Product not found` | Order references a missing row | F-006-RQ-002, F-006-RQ-003 |
| 404 | `Order not found` | Order id does not exist (including `0`) | F-007-RQ-002 |
| 409 | `Email already registered` | Registration with an existing email | F-001-RQ-002 |
| 422 | Array of `{type, loc, msg, input, ctx}` | Any body, path, or query value failing validation | F-001-RQ-004, F-004-RQ-002..004, F-006-RQ-005, F-007-RQ-003, F-003-RQ-003 |
| 404 / 405 | `Not Found` / `Method Not Allowed` | Undeclared path; declared path with undeclared method (probes: `GET /nope`, `DELETE /products`) | Framework behaviour, asserted by no test |

**Validation envelope.** The 422 body is Pydantic v2's error list, not a custom shape — for example `[{"type": "string_too_short", "loc": ["body","name"], "msg": "String should have at least 2 characters", "input": "A", "ctx": {"min_length": 2}}]`. Because `msg` and `ctx` text come from the library, only `status_code` should be treated as stable: `tests/test_api.py:9-11` deliberately asserts the status alone and ignores the body, which is the pattern any future test should follow.

**Generated documentation surface.** FastAPI derives `/openapi.json` from the route table — probed as title `Shop Demo API`, version `1.0.0`, seven paths (`/`, `/health`, `/login`, `/orders`, `/orders/{order_id}`, `/products`, `/users`) — and serves `/docs` and `/redoc` with 200. The `/docs` page references external assets (`https://cdn.jsdelivr.net/npm/swagger-ui-dist` and a `fastapi.tiangolo.com` favicon), so the interactive console needs outbound browser access even though no server-side code makes outbound calls.

```mermaid
flowchart TD
    Request["HTTP request"] --> Coerce{"Path and query<br/>types valid?"}
    Coerce -->|no| R422a["422 path coercion error"]
    Coerce -->|yes| Body{"Route declares a<br/>Pydantic body model?"}
    Body -->|yes| Validate{"Body satisfies<br/>field constraints?"}
    Body -->|no| Handler
    Validate -->|no| R422b["422 field validation error"]
    Validate -->|yes| Handler["Handler body runs<br/>with Depends(get_db) session"]
    Handler --> Exists{"Referenced rows<br/>exist?"}
    Exists -->|no| R404["404 with fixed detail literal"]
    Exists -->|yes| Write["add, commit, refresh"]
    Write --> R201["201 with database-assigned id"]
    Handler -->|no write path| R200["200 with ORM or literal body"]
```


## 2.3 Feature Relationships

Only relationships visible in the code are documented here. The dependency graph is acyclic and follows the import graph exactly: `database.py` imports nothing from the project, `models.py` imports `Base`, `security.py` and `schemas.py` are leaf utilities, and `app.py` is the only module that imports all of them (`app.py:1-9`).

### 2.3.1 Feature Dependency Map

| Dependent feature | Depends on | Mechanism | Evidence |
|---|---|---|---|
| F-001 Buyer Registration | F-002 Credential Protection | `hash_password(payload.password)` before insert | `app.py:28` |
| F-003 Login Credential Verification | F-002 Credential Protection | `verify_password(payload.password, user.password_hash)` | `app.py:35` |
| F-003 Login Credential Verification | F-001 Buyer Registration | A digest for the email must exist; lookup by `User.email` | `app.py:34` |
| F-001, F-003, F-004, F-005, F-006, F-007 | F-010 Persistence Bootstrap | `Depends(get_db)` session per request; tables created by `create_all` | `app.py:25,33,40,44,50,61`, `app.py:11` |
| F-005 Product Catalogue Retrieval | F-004 Product Catalogue Authoring | Products only exist once authored | `app.py:41` reads what `app.py:43-47` writes |
| F-006 Order Placement | F-001 Buyer Registration | `user_id` must resolve; 404 `User not found` | `app.py:51,53` |
| F-006 Order Placement | F-004 Product Catalogue Authoring | `product_id` must resolve and supplies `price` for the total | `app.py:52,54-56` |
| F-007 Order Retrieval | F-006 Order Placement | The row being read is created by placement | `tests/test_e2e.py:16-19` |
| F-005 browser surface | F-008 Landing Page and Static Assets | Page ships `#load`/`#output`; `/static` mount serves `app.js` | `templates/index.html:4`, `app.py:13` |
| F-009 Service Liveness Probe | — (none) | Declares no dependencies at all | `app.py:20-22` |

```mermaid
flowchart LR
    F010["F-010 Persistence<br/>Bootstrap and Sessions"]
    F002["F-002 Credential<br/>Protection"]
    F001["F-001 Buyer<br/>Registration"]
    F003["F-003 Login<br/>Credential Verification"]
    F004["F-004 Catalogue<br/>Authoring"]
    F005["F-005 Catalogue<br/>Retrieval"]
    F006["F-006 Order<br/>Placement"]
    F007["F-007 Order<br/>Retrieval"]
    F008["F-008 Landing Page<br/>and Static Assets"]
    F009["F-009 Liveness Probe<br/>(no dependencies)"]

    F002 --> F001
    F002 --> F003
    F001 --> F003
    F010 --> F001
    F010 --> F003
    F010 --> F004
    F010 --> F005
    F010 --> F006
    F010 --> F007
    F001 --> F006
    F004 --> F005
    F004 --> F006
    F006 --> F007
    F008 --> F005
```

**Reading the graph.** F-010 is the widest fan-out — every feature that touches data fails without it — and F-002 is the narrowest but most consequential: it has exactly two dependants, and both are identity features whose guarantees collapse if hashing changes. F-005 is the only feature with two independent dependants (F-008 for its browser surface, F-004 for its content).

### 2.3.2 Integration Points

| Integration point | Features served | Mechanism | Evidence |
|---|---|---|---|
| HTTP/JSON route table | All eight operation features | FastAPI routing over 7 declared paths; synchronous handlers run in the thread pool | `app.py:16-64`; `/openapi.json` lists the 7 paths |
| SQLite file datastore | F-001, F-003, F-004, F-005, F-006, F-007 via F-010 | SQLAlchemy engine on `sqlite:///./shop.db`, `check_same_thread=False` | `database.py:4` |
| `/static` asset mount | F-008, F-005 | `StaticFiles(directory="static")` mounted at `/static` | `app.py:13` |
| Jinja2 template directory | F-008 | `Jinja2Templates(directory="templates")` rendering `index.html` | `app.py:14,18` |
| Browser DOM contract | F-005, F-008 | `button#load` and `pre#output` bound by a click listener | `templates/index.html:4`, `static/app.js:1-2` |
| Container TCP port | All features | `EXPOSE 8000`; `uvicorn app:app --host 0.0.0.0 --port 8000` | `Dockerfile:6-7` |
| Generated OpenAPI surface | All features, for integrators | `/openapi.json`, `/docs`, `/redoc` derived from the route table | `app.py:12`; probes returned 200 for all three |
| In-process test client | F-001, F-003, F-004, F-005 (read), F-006, F-007, F-009 | `TestClient(app)` with no live server or network | `tests/test_api.py:1-4`, `tests/test_e2e.py:1-5` |

The dominant runtime integration is the customer purchase journey, in which five features participate in sequence.

```mermaid
sequenceDiagram
    participant B as Buyer client
    participant R as F-001 POST /users
    participant L as F-003 POST /login
    participant P as F-006 POST /orders
    participant H as F-002 hash/verify
    participant D as F-010 session + shop.db

    B->>R: {name, email, password}
    R->>H: hash_password(password)
    H-->>R: salt$digest
    R->>D: INSERT users, commit, refresh
    R-->>B: 201 {id, name, email}
    B->>L: {name, email, password}
    L->>D: SELECT users by email
    L->>H: verify_password(password, stored)
    H-->>L: True
    L-->>B: 200 {message, user_id}
    B->>P: {user_id, product_id, quantity}
    P->>D: SELECT users, SELECT products
    P->>P: total = round(price * quantity, 2)
    P->>D: INSERT orders, commit, refresh
    P-->>B: 201 {id, user_id, product_id, quantity, total}
```

### 2.3.3 Shared Components

| Component | Path | Features served | Shared artefact |
|---|---|---|---|
| Persistence plumbing | `database.py:1-13` | F-001, F-003, F-004, F-005, F-006, F-007, F-010 | One `engine`, one `SessionLocal` factory, one `Base`, one `get_db` generator |
| Request contracts | `schemas.py:1-16` | F-001, F-003, F-004, F-006 | `UserCreate` is shared by registration and login; `ProductCreate` and `OrderCreate` are single-use |
| Credential primitives | `security.py:1-14` | F-001 (write), F-003 (read) | The `salt$digest` stored format is the contract between the two features |
| Domain model | `models.py:1-24` | F-001, F-003, F-004, F-005, F-006, F-007 | `User` (identity), `Product` (catalogue price authority), `Order` (both foreign keys) |
| Composition root | `app.py:1-14` | All ten | The single `FastAPI` instance, the static mount, the template environment, the import-time `create_all` |
| Error literal set | `app.py:27,36,53,54,63` | F-001, F-003, F-006, F-007 | Five fixed `HTTPException` messages that clients and future tests can rely on |

Two sharing details carry product meaning. First, `UserCreate` is the *only* request model reused across features, and that reuse is what forces `name` into the login body (F-003-RQ-003) — a change to `UserCreate` propagates to login immediately. Second, `Product.price` is written under F-004 and read as authoritative money input under F-006, so the two features are coupled through a data value rather than through a call.

### 2.3.4 Common Services

| Common service | Provider | Consuming features | Evidence |
|---|---|---|---|
| Request-scoped session lifecycle | `get_db()` generator | F-001, F-003, F-004, F-005, F-006, F-007 | `database.py:8-13`; `db.close()` in `finally` |
| Schema bootstrap | `Base.metadata.create_all` at import | All data features | `app.py:11` |
| Body validation and coercion | Pydantic v2 models bound by FastAPI | F-001, F-003, F-004, F-006; path coercion for F-007 | `schemas.py:3-16`; probes showed `"9.99"` and `"2"` coerced, `1.5` rejected |
| Response serialisation | FastAPI's default ORM/dict serialisation (no `response_model`) | All operation features | `app.py:30,41,47,58,64` |
| Error signalling | `HTTPException` plus FastAPI's validation handler | All operation features | `app.py:27,36,53,54,63` |
| Credential services | `hash_password`, `verify_password` | F-001, F-003 | `security.py:3-14` |
| Static and template delivery | `StaticFiles` mount and `Jinja2Templates` | F-008, F-005 | `app.py:13-14` |
| API documentation generation | FastAPI from the route table | All features, for external integrators | `/openapi.json`, `/docs`, `/redoc` probed at 200 |


## 2.4 Implementation Considerations

The considerations below are organised by the same ten features so each obligation sits next to the capability that carries it. Every constraint is observable in the code; where the repository defines no requirement at all, the cell says so rather than inventing one.

### 2.4.1 Technical Constraints

| Feature | Constraint | Evidence |
|---|---|---|
| F-001 Buyer Registration | Email uniqueness is case-sensitive because the check compares the raw string; case variants create separate accounts | `app.py:26`, `models.py:8`; probes registered `c-…@example.com` and `C-…@EXAMPLE.COM` as two users |
| F-001 Buyer Registration | Field ceilings are fixed by column widths — name 80, email 160, password 128 — and nothing longer can ever be stored | `models.py:7-9`, `schemas.py:4-6` |
| F-002 Credential Protection | Work factor is a hardcoded literal (120,000) with no algorithm identifier in the stored string, so raising it invalidates existing digests unless they are re-hashed on next login | `security.py:5,11` |
| F-002 Credential Protection | Standard library only — no Argon2id, scrypt, or bcrypt is available without adding a dependency | `security.py:1`, `requirements.txt` |
| F-003 Login Credential Verification | The body model is `UserCreate`, so `name` is mandatory at login although unused | `app.py:33`; probe returned 422 without `name` |
| F-004 Product Catalogue Authoring | `stock` must be present in every request even though the column declares `default=0` | `schemas.py:11` vs `models.py:16`; probe: omission → 422 |
| F-004 Product Catalogue Authoring | Prices are `Float` with no two-decimal quantisation — `19.999` is stored verbatim, and any positive value is accepted | `models.py:15`; probe stored `19.999` |
| F-005 Product Catalogue Retrieval | No pagination, filtering, or sorting input exists, so the full collection is always returned | `app.py:39-41`; probe `?limit=1` returned all rows |
| F-005 Product Catalogue Retrieval | The browser surface requires the exact DOM ids `load` and `output`, and the request is same-origin with no CORS middleware, so no cross-origin client can call the API from a browser | `static/app.js:1-2`, `templates/index.html:4`; `OPTIONS /products` with an `Origin` header → 405, no CORS headers |
| F-006 Order Placement | No second statement accompanies the insert: stock is neither read for validation nor decremented, so an order may exceed available stock | `app.py:49-58`; probe ordered 2 units against `stock: 1` and `stock` stayed 1 |
| F-006 Order Placement | Money arithmetic is binary floating point rounded by `round(…, 2)`; totals are not exact decimal currency amounts | `app.py:56`, `models.py:24`; probe `19.999 × 3 → 60.0` |
| F-006 Order Placement | The buyer is taken from the request body, and no request-scoped identity exists to compare it against | `schemas.py:13-16`; no auth dependency anywhere in `app.py` |
| F-007 Order Retrieval | The read is unscoped by owner; any caller with an integer id receives the full order | `app.py:60-64`; unauthenticated probe returned 200 |
| F-008 Landing Page and Static Assets | Asset and template directories are resolved relative to the process working directory, so the service must be launched with the repository root as CWD (the image sets `WORKDIR /app`) | `app.py:13-14`, `Dockerfile:2` |
| F-008 Landing Page and Static Assets | No CSS, build step, bundler, or external asset is available; the page is a five-line static document | `templates/index.html:1-5` |
| F-009 Service Liveness Probe | The route proves HTTP responsiveness only; it cannot detect an unreachable or read-only database | `app.py:20-22` declares no `Depends` |
| F-010 Persistence Bootstrap | The datastore is one SQLite file at a working-directory-relative path, with no configuration, pooling policy, WAL setting, or volume declaration | `database.py:4`, `Dockerfile:1-7` |
| F-010 Persistence Bootstrap | Schema comes from `create_all` at import with no migration tooling, so a model change never alters an existing `shop.db` | `app.py:11`; no `alembic` or migrations directory exists |
| All features | Every handler is a synchronous `def` run in FastAPI's thread pool against a shared engine with `check_same_thread=False`; no `async def` exists in the repository | `app.py:16-64`, `database.py:4` |

### 2.4.2 Performance Requirements

The repository declares no latency, throughput, or availability target, no benchmark, no timeout, retry, or cache, and no metrics endpoint — the only performance statement in the code is that synchronous handlers run in a thread pool. The figures below are indicative in-process observations on the pinned stack and exist to show where cost concentrates, not as commitments.

| Feature | Work performed per request | Defined bound |
|---|---|---|
| F-001 Buyer Registration | One indexed `SELECT`, one PBKDF2 derivation (~23 ms measured alone), one `INSERT`, one `refresh`; median 43.6 ms end to end in-process | None |
| F-003 Login Credential Verification | One indexed lookup plus one PBKDF2 derivation (~23 ms); the unknown-email path skips hashing entirely | None |
| F-004 Product Catalogue Authoring | One `INSERT`, one `commit`, one `refresh` | None |
| F-005 Product Catalogue Retrieval | One unbounded table scan ordered by `id`; 2.8 ms median with 5 rows; response size and serialisation time grow with row count | None; no `limit` parameter exists |
| F-006 Order Placement | Two primary-key `SELECT`s, one `INSERT`, one `commit`, one `refresh`, in-process float arithmetic | None |
| F-007 Order Retrieval | One primary-key `SELECT` | None |
| F-008 Landing Page and Static Assets | One template render or static file read per request; no cache headers configured | None |
| F-009 Service Liveness Probe | Constant response, no dependency resolution — the cheapest route | Exact body asserted; no timing bound |
| F-010 Persistence Bootstrap | Schema creation once at import; SQLite serialises concurrent writers, so write latency depends on queue depth | None |

Cost concentrates in credential hashing: the 120,000-iteration PBKDF2 derivation is roughly two orders of magnitude more expensive than the database work of a registration, which is the intended trade-off of a slow hash. Because registration and login are the only routes that pay it, an unauthenticated caller can drive CPU cost by replaying `POST /users` or `POST /login` — there is no rate limit anywhere in the repository.

### 2.4.3 Scalability Considerations

| Dimension | Limiting factor | Evidence |
|---|---|---|
| Concurrent writes | One SQLite file, one writer at a time; no WAL mode, retry, or write queue is configured, so contention surfaces as blocked commits | `database.py:4-5`; no pragma or pool configuration in the repository |
| Multiple processes | The schema bootstrap and the file path are per-process, and `create_all` is idempotent — but every worker shares the same `shop.db`, so adding workers adds write contention rather than capacity | `app.py:11`, `database.py:4` |
| Catalogue read growth | `GET /products` returns the entire table and serialises it per request, so latency and payload size rise linearly with catalogue size | `app.py:39-41` |
| Order accumulation | Orders are never aggregated, archived, or pruned, and there is no order-listing endpoint, so growth is invisible to the API but unbounded on disk | `models.py:18-24`; no list route |
| Browser surface | The page loads all products into one `<pre>` as JSON; there is no pagination, virtualisation, or incremental render | `static/app.js:7` |
| Horizontal scaling of reads | Handlers hold no server-side session state, so requests are individually self-contained; the only shared state is the database file | `app.py:16-64`, `database.py:8-13` |
| Deployment shape | One container, one uvicorn process, port 8000, no health-check-driven restart, no resource limits, no volume for `shop.db` | `Dockerfile:1-7` |

### 2.4.4 Security Implications

| Feature | Implication | Evidence |
|---|---|---|
| F-001 Buyer Registration | Open registration with no rate limit, CAPTCHA, or email verification, so account creation and CPU cost are both unbounded; the 409 response discloses whether an email is registered | `app.py:24-30`; no throttling code anywhere |
| F-001 Buyer Registration | Password policy is length 8–128 only — no character classes, no breach-list check, no reuse prevention | `schemas.py:6` |
| F-002 Credential Protection | PBKDF2-HMAC-SHA256 at 120,000 iterations is one fifth of the 600,000 iterations OWASP currently recommends for that function; salts are per-password and 16 bytes, and comparison is constant-time | `security.py:5,11-12`; [web] OWASP Password Storage Cheat Sheet |
| F-003 Login Credential Verification | No token, cookie, or session is issued, so no downstream request carries identity; unlimited credential guessing is possible, and the share of the 401 that fails after hashing differs in cost from the unknown-email path | `app.py:32-37` |
| F-004 Product Catalogue Authoring | Anyone who can reach the port may create or reprice products — there is no role, key, or authorization check on the write route | `app.py:43-47`; `OPTIONS /products` → 405 with no CORS headers, so a browser cannot be redirected from another origin |
| F-005 Product Catalogue Retrieval | Catalogue data is public by design; the browser path is XSS-safe because all output goes through `textContent` | `static/app.js:3,7-8` |
| F-006 Order Placement | Buyers are unauthenticated and assert their own `user_id`, so orders can be created in another user's name; the compensating strength is that the client cannot influence price | `app.py:49-58`, `schemas.py:13-16`; probe with `total: 0.01` returned `49.99` |
| F-007 Order Retrieval | Direct object reference: order ids are sequential integers, the lookup has no owner check, and the body exposes buyer id, product id, quantity, and total | `app.py:60-64`; unauthenticated probe returned 200 |
| F-008 Landing Page and Static Assets | No Content-Security-Policy, no security headers, and no TLS configuration — the image runs uvicorn over plain HTTP, so transport protection must be terminated upstream; `GET /docs` additionally pulls assets from `cdn.jsdelivr.net` | `Dockerfile:7`, `app.py:12-14`; probe of `/docs` HTML |
| F-009 Service Liveness Probe | Discloses only a constant; carries no version, build, or environment detail | `app.py:20-22` |
| F-010 Persistence Bootstrap | The database file inherits the process's permissions and the shipped image runs as root with no `USER` directive, so a compromise of the process exposes every digest | `Dockerfile:1-7`; `database.py:4` |
| All features | No exception middleware, no logging, and no audit trail, so security-relevant events such as duplicate-email attempts and failed logins leave no record | `app.py:1-65`; no `logging` import in any file |

### 2.4.5 Maintenance Requirements

| Area | Maintenance obligation | Risk if deferred |
|---|---|---|
| Test coverage | Six of eight routes have no automated test (F-001 duplicate-email, F-003, F-004 success path, F-005, F-006 404 branches, F-007); the four error contracts beyond those asserted must be re-probed by hand after any change | Regressions in error literals and status codes go undetected; clients depending on `Invalid credentials` or `Order not found` break silently |
| Test isolation | Neither test module uses fixtures or teardown, and both share the real `shop.db`, so repeated runs accumulate products and orders and only the randomised buyer email keeps the suite repeatable | A clean-database assumption cannot be made; parallel runs contend on SQLite |
| Schema evolution | Any model change requires discarding or hand-migrating `shop.db`, because `create_all` never alters existing tables and no migration tool exists | Data loss or silent column drift on deploy |
| Configuration | The database URL, asset paths, template path, PBKDF2 work factor, and five error literals are hardcoded across three modules and `app.py` | Every environment change is a code change; duplicated literals can diverge |
| Dependencies | Seven exact `==` pins with no lockfile, no hashes, and no CI to test upgrades; a security fix requires a deliberate manifest edit and rebuild | Known-vulnerability patching is manual and unverified |
| Quality gates | No linter, formatter, type checker, coverage gate, or CI workflow exists in the repository | Style and typing drift; nothing enforces the suite runs before merge |
| Documentation | `README.md` contains only `# PIT_7651`; the sole machine-readable contract is FastAPI's generated `/openapi.json` | Behaviour must be reverse-engineered from code; no onboarding material |
| Container | No `USER`, `HEALTHCHECK`, `ENV`, volume, or digest-pinned base image; `python:3.12-slim` is a moving tag | Root execution, undetected hung processes, data lost with the container, unreproducible builds |
| Code organisation | Six flat modules with no layering — handlers, persistence, contracts, and crypto utilities are all one import away from each other, and `app.py` is both configuration and route table | Any structural change touches the composition root; no seam exists for unit-testing handlers without the app |


## 2.5 Traceability Matrix

The matrix closes the loop from feature to requirement to the exact code that satisfies it, and states how each requirement is verified. Verification vocabulary is deliberately strict:

- **Automated** — asserted by a test in `tests/` that runs in the pinned suite ("3 passed").
- **Probe only** — confirmed against `TestClient(app)` during this analysis but guarded by no test.
- **Inspection only** — established by reading the code, with no runtime evidence.

### 2.5.1 Traceability Matrix

| Requirement ID | Feature | Implementation | Verification |
|---|---|---|---|
| F-001-RQ-001 | F-001 | `app.py:24-30` | Automated: `tests/test_e2e.py:9-11` |
| F-001-RQ-002 | F-001 | `app.py:26-27`, `models.py:8` | Probe only |
| F-001-RQ-003 | F-001 | `app.py:28-30`, `security.py:3-6` | Probe only |
| F-001-RQ-004 | F-001 | `schemas.py:3-6` | Probe only |
| F-002-RQ-001 | F-002 | `security.py:3-6` | Probe only |
| F-002-RQ-002 | F-002 | `security.py:8-14` | Probe only |
| F-002-RQ-003 | F-002 | `security.py:10-12` | Probe only (digests written to `shop.db` verified from a separate process) |
| F-003-RQ-001 | F-003 | `app.py:32-37` | Automated: `tests/test_e2e.py:12-13` |
| F-003-RQ-002 | F-003 | `app.py:35-36` | Probe only |
| F-003-RQ-003 | F-003 | `app.py:33`, `schemas.py:3-6` | Probe only |
| F-004-RQ-001 | F-004 | `app.py:43-47` | Automated: `tests/test_e2e.py:14-15` |
| F-004-RQ-002 | F-004 | `schemas.py:10` | Automated for `price: -1` (`tests/test_api.py:9-11`); probe only for `0` and `0.01` |
| F-004-RQ-003 | F-004 | `schemas.py:11`, `models.py:16` | Probe only |
| F-004-RQ-004 | F-004 | `schemas.py:9` | Probe only |
| F-005-RQ-001 | F-005 | `app.py:39-41` | Probe only |
| F-005-RQ-002 | F-005 | `app.py:41`, `models.py:11-16` | Probe only |
| F-005-RQ-003 | F-005 | `app.py:39-41` | Probe only |
| F-005-RQ-004 | F-005 | `static/app.js:1-7` | Inspection only (no browser-side test exists) |
| F-005-RQ-005 | F-005 | `static/app.js:6-8` | Inspection only |
| F-006-RQ-001 | F-006 | `app.py:49-58` | Automated: `tests/test_e2e.py:16-17` |
| F-006-RQ-002 | F-006 | `app.py:51,53` | Probe only |
| F-006-RQ-003 | F-006 | `app.py:52,54` | Probe only |
| F-006-RQ-004 | F-006 | `app.py:55-56`, `schemas.py:13-16` | Automated for `99.98` (`tests/test_e2e.py:18`); probe only for the ignored client `total` and rounding boundary |
| F-006-RQ-005 | F-006 | `schemas.py:16` | Probe only |
| F-007-RQ-001 | F-007 | `app.py:60-64` | Automated: `tests/test_e2e.py:19` |
| F-007-RQ-002 | F-007 | `app.py:63` | Probe only |
| F-007-RQ-003 | F-007 | `app.py:61` | Probe only |
| F-007-RQ-004 | F-007 | `app.py:60-64` | Probe only |
| F-008-RQ-001 | F-008 | `app.py:16-18`, `templates/index.html:1-5` | Probe only |
| F-008-RQ-002 | F-008 | `app.py:13` | Probe only |
| F-008-RQ-003 | F-008 | `templates/index.html:4`, `static/app.js:1-2` | Probe only |
| F-008-RQ-004 | F-008 | `templates/index.html:1-5`, `app.py:18` | Probe only |
| F-009-RQ-001 | F-009 | `app.py:20-22` | Automated: `tests/test_api.py:6-7` |
| F-010-RQ-001 | F-010 | `app.py:11`, `database.py:4-6`, `models.py:1-24` | Probe only |
| F-010-RQ-002 | F-010 | `database.py:8-13` | Inspection only |
| F-010-RQ-003 | F-010 | `database.py:5`, `app.py:29,46,57` | Automated indirectly (ids returned by `tests/test_e2e.py:11,15`) |
| F-010-RQ-004 | F-010 | `database.py:4` | Probe only |

**Coverage reading.** Of 37 requirements, 7 carry a direct automated assertion (`F-001-RQ-001`, `F-003-RQ-001`, `F-004-RQ-001`, `F-004-RQ-002`, `F-006-RQ-001`, `F-007-RQ-001`, `F-009-RQ-001`), 2 more are covered indirectly, and 28 rest on probes or inspection. The security-relevant gaps are concentrated: every requirement on the credential path beyond "a user can register and log in" (`F-001-RQ-003`, `F-002-RQ-001/002`, `F-003-RQ-002`) and every authorization-relevant requirement (`F-007-RQ-004`) is probe-only.

### 2.5.2 Requirement Versions and Status

The repository carries no version identifiers for features, requirements, or the API beyond `FastAPI(title="Shop Demo API", version="1.0.0")`, no tags, and no changelog; its history is two commits, the second (`b0296e3`, "Add files via upload") introducing every source file at once. Requirement versions below are therefore a baseline assigned by this specification to the state of that commit, not a repository artefact.

**Versioning convention applied here.** All requirements start at `1.0`. A future change to an acceptance criterion or status code increments the major version; an additive requirement increments the minor version; a clarification with unchanged observable behaviour increments the patch version. Any row whose implementation and criterion diverge after a change is a defect, because each requirement names the exact file and line that satisfies it.

| Feature | Requirement baseline | Status | Basis |
|---|---|---|---|
| F-001 | 1.0 | Completed | `POST /users` implemented and asserted at `tests/test_e2e.py:9-11` |
| F-002 | 1.0 | Completed | `security.py` implemented; digest format and verification probed |
| F-003 | 1.0 | Completed | `POST /login` implemented and asserted at `tests/test_e2e.py:12-13` |
| F-004 | 1.0 | Completed | `POST /products` implemented; success asserted, price bound asserted |
| F-005 | 1.0 | Completed | `GET /products` and `static/app.js` implemented; API probed, UI inspected |
| F-006 | 1.0 | Completed | `POST /orders` implemented; total asserted at `tests/test_e2e.py:18` |
| F-007 | 1.0 | Completed | `GET /orders/{order_id}` implemented; round trip asserted at `tests/test_e2e.py:19` |
| F-008 | 1.0 | Completed | Root route, static mount, and template implemented; probed |
| F-009 | 1.0 | Completed | `GET /health` implemented; exact body asserted at `tests/test_api.py:7` |
| F-010 | 1.0 | Completed | Persistence plumbing implemented; schema creation and commit semantics probed |

### 2.5.3 Assumptions and Constraints

| ID | Assumption | Basis |
|---|---|---|
| A-001 | One storefront, one catalogue, one implicit currency — no tenant, locale, tax, or currency field exists | `models.py:11-16`; full-text search found no locale or currency terms |
| A-002 | Callers may assert their own identity: an order's `user_id` is taken from the request body because no request-scoped identity exists | `schemas.py:13-16`, `app.py:49-58` |
| A-003 | The database file lives on a writable local filesystem and need not survive the container, since no volume is declared | `database.py:4`, `Dockerfile:1-7` |
| A-004 | The catalogue fits comfortably in one response; clients tolerate unpaginated lists | `app.py:39-41` |
| A-005 | A fresh, empty database at deploy is acceptable; schema changes are accompanied by data reset | `app.py:11`; no migration tooling |
| A-006 | Order identifiers are sequential integers and are not treated as secrets, even though reads are unscoped | `models.py:20`, `app.py:60-64` |
| A-007 | The browser supports `fetch`, `async`/`await`, and `JSON` natively; no transpilation or polyfill is available | `static/app.js:1-9` |
| A-008 | No funds move: an order records a price calculation, and no payment, settlement, or refund integration exists | full-text search found no payment terms |
| A-009 | An email address is the sole login identifier and is compared case-sensitively | `app.py:34`, `models.py:8`; case-variant probe created two accounts |
| A-010 | The service is reached over plain HTTP from a same-origin client, with TLS and cross-origin access handled upstream if at all | `Dockerfile:7`; no CORS middleware in `app.py` |

| ID | Constraint | Basis |
|---|---|---|
| C-001 | Python 3.12 with exactly the seven pinned dependencies | `Dockerfile:1`, `requirements.txt:1-7` |
| C-002 | Synchronous handlers on FastAPI's thread pool over a single SQLite file with one writer at a time | `app.py:16-64`, `database.py:4` |
| C-003 | No migrations: the schema is whatever `create_all` derives from `models.py` at import | `app.py:11` |
| C-004 | Stored credentials keep the `salt$digest` PBKDF2-HMAC-SHA256 shape at 120,000 iterations | `security.py:3-6` |
| C-005 | Response bodies are ORM or dict serialisations because no route declares `response_model`, so response shape is not enforced | `app.py:30,41,47,58,64` |
| C-006 | Browser access is same-origin only | no `CORSMiddleware`; `OPTIONS /products` → 405 |
| C-007 | The process must run with the repository root as its working directory for templates, static assets, and `shop.db` to resolve | `app.py:13-14`, `database.py:4`, `Dockerfile:2` |
| C-008 | There is no configuration layer: database URL, paths, work factor, and error literals are code | `database.py:4`, `app.py:13-14`, `security.py:5`, `app.py:27,36,53,54,63` |

### 2.5.4 Related Specification Sections and Diagrams

| Related material | Location | Features involved |
|---|---|---|
| Identity, price-authority, and credential-secrecy invariants that motivate F-001, F-002, F-006 | Section 1.1 Executive Summary | F-001, F-002, F-006 |
| Component responsibilities and the 8-operation capability table these features are drawn from | Section 1.2.2 | All |
| The measurable contracts this section's acceptance criteria reuse, and their coverage gaps | Section 1.2.3 | F-009, F-004, F-001, F-003, F-006, F-007 |
| In-scope workflows and the out-of-scope boundary that fixes each feature's limits | Section 1.3 | All |
| Evidence inventory for every file cited in this section | Section 1.4 References | All |
| Request-lifecycle flowchart: validation → handler → persistence → response | Section 2.2.7 | All operation features |
| Feature dependency flowchart | Section 2.3.1 | All |
| Customer purchase-journey sequence diagram | Section 2.3.2 | F-001, F-002, F-003, F-006, F-010 |
| System architecture and order-placement sequence diagrams | Section 1.2.2 | F-006, F-010 |


### 2.5.5 Requirement Coverage Summary

The 2.5.1 labels are deliberately granular — three requirements are asserted only for part of their criterion — so this table fixes the exact count behind the coverage reading stated there.

| Verification type | Count | Requirement IDs |
|---|---|---|
| Fully automated | 7 | F-001-RQ-001, F-003-RQ-001, F-004-RQ-001, F-004-RQ-002, F-006-RQ-001, F-007-RQ-001, F-009-RQ-001 |
| Partially automated | 1 | F-006-RQ-004 (total asserted at `tests/test_e2e.py:18`; the ignored client `total` and the rounding boundary are probe-only) |
| Automated indirectly | 1 | F-010-RQ-003 (database-assigned ids are asserted through `tests/test_e2e.py:11,15`) |
| Probe only | 26 | F-001-RQ-002, F-001-RQ-003, F-001-RQ-004, F-002-RQ-001, F-002-RQ-002, F-002-RQ-003, F-003-RQ-002, F-003-RQ-003, F-004-RQ-003, F-004-RQ-004, F-005-RQ-001, F-005-RQ-002, F-005-RQ-003, F-006-RQ-002, F-006-RQ-003, F-006-RQ-005, F-007-RQ-002, F-007-RQ-003, F-007-RQ-004, F-008-RQ-001, F-008-RQ-002, F-008-RQ-003, F-008-RQ-004, F-010-RQ-001, F-010-RQ-004, plus F-004-RQ-002's second half |
| Inspection only | 2 | F-005-RQ-004, F-005-RQ-005, F-010-RQ-002 |

| Requirement group | Total requirements | Automated share | Residual risk if unverified |
|---|---|---|---|
| F-001 Buyer Registration | 4 | 1 | Duplicate-email handling and credential secrecy depend on manual probes |
| F-002 Credential Protection | 3 | 0 | The hashing and verification guarantees have no regression guard at all |
| F-003 Login | 3 | 1 | The uniform-401 contract could change without a failing test |
| F-004 Catalogue Authoring | 4 | 2 | Stock and name bounds are unguarded |
| F-005 Catalogue Retrieval | 5 | 0 | Both the API route and the browser flow are unprotected |
| F-006 Order Placement | 5 | 2 | The two 404 branches and the quantity bound are unguarded |
| F-007 Order Retrieval | 4 | 1 | The not-found contract and the absence of owner scoping are unguarded |
| F-008 Landing Page | 4 | 0 | The DOM contract that F-005 depends on could break silently |
| F-009 Liveness Probe | 1 | 1 | Fully guarded by exact-body equality |
| F-010 Persistence | 4 | 1 | Session release and migration absence are inspection-level only |

**What this means for a change review.** Any edit to `security.py`, the 401/404/409 literals, `schemas.py` bounds, or `templates/index.html:4` can regress a documented requirement without the suite failing. Those four locations are where this specification's acceptance criteria are worth more than the existing tests, and they are the natural first targets for extending `tests/`.


### 2.5.6 Verification Ledger

This ledger is the authoritative per-requirement verification record and supersedes the two summary count cells in 2.5.5, which mis-totalled the probe-only and inspection-only rows (25 and 3 respectively, not 26 and 2). The per-feature automated-share table in 2.5.5 is unaffected and sums to 9, matching this ledger.

| Requirement ID | Verification | Evidence |
|---|---|---|
| F-001-RQ-001 | Automated | `tests/test_e2e.py:9-11` |
| F-001-RQ-002 | Probe only | Duplicate email → 409 `Email already registered` |
| F-001-RQ-003 | Probe only | Response keys and stored digest inspected in `shop.db` |
| F-001-RQ-004 | Probe only | Four boundary payloads each returned 422 |
| F-002-RQ-001 | Probe only | Digest shape and salt divergence measured |
| F-002-RQ-002 | Probe only | Correct, wrong, and two malformed stored values |
| F-002-RQ-003 | Probe only | Digests verified from a separate process against `shop.db` |
| F-003-RQ-001 | Automated | `tests/test_e2e.py:12-13` |
| F-003-RQ-002 | Probe only | Wrong password and unknown email both 401, identical bodies |
| F-003-RQ-003 | Probe only | Login without `name` → 422 `body.name` |
| F-004-RQ-001 | Automated | `tests/test_e2e.py:14-15` |
| F-004-RQ-002 | Automated + probe | `-1` at `tests/test_api.py:9-11`; `0` and `0.01` probed |
| F-004-RQ-003 | Probe only | `-1`, absent, and `0` stock cases |
| F-004-RQ-004 | Probe only | 1, 2, 120, and 121-character names |
| F-005-RQ-001 | Probe only | Empty catalogue → `[]`; populated list ordered by `id` |
| F-005-RQ-002 | Probe only | Four-key object shape per element |
| F-005-RQ-003 | Probe only | `?limit=1` returned all rows |
| F-005-RQ-004 | Inspection only | `static/app.js:1-7`; no browser test exists |
| F-005-RQ-005 | Inspection only | `static/app.js:6-8` |
| F-006-RQ-001 | Automated | `tests/test_e2e.py:16-17` |
| F-006-RQ-002 | Probe only | Unknown `user_id` → 404 `User not found` |
| F-006-RQ-003 | Probe only | Unknown `product_id` → 404 `Product not found` |
| F-006-RQ-004 | Automated + probe | `99.98` at `tests/test_e2e.py:18`; ignored client `total` and `19.999 × 3 → 60.0` probed |
| F-006-RQ-005 | Probe only | `0`, `1.5`, and `"2"` quantity cases |
| F-007-RQ-001 | Automated | `tests/test_e2e.py:19` |
| F-007-RQ-002 | Probe only | `99999` and `0` → 404 `Order not found` |
| F-007-RQ-003 | Probe only | `/orders/abc` → 422 `int_parsing` |
| F-007-RQ-004 | Probe only | Unauthenticated read returned 200 |
| F-008-RQ-001 | Probe only | `GET /` → 200 with `<title>Shop Demo</title>` |
| F-008-RQ-002 | Probe only | `GET /static/app.js` → 200 with the file's contents |
| F-008-RQ-003 | Probe only | Rendered HTML contains `id="load"` and `id="output"` |
| F-008-RQ-004 | Probe only | Two requests returned identical bytes; no Jinja tokens present |
| F-009-RQ-001 | Automated | `tests/test_api.py:6-7` |
| F-010-RQ-001 | Probe only | `sqlite_master` showed 3 tables and 4 indexes |
| F-010-RQ-002 | Inspection only | `database.py:8-13`; no test exercises the generator |
| F-010-RQ-003 | Indirect | Ids asserted through `tests/test_e2e.py:11,15` |
| F-010-RQ-004 | Probe only | `shop.db` created in the working directory |

| Verification type | Requirements |
|---|---|
| Automated in full | 7 |
| Automated in part | 1 |
| Automated indirectly | 1 |
| Probe only | 25 |
| Inspection only | 3 |
| Total | 37 |


## 2.6 References

Every feature, requirement, constraint and verification statement in this section rests on the following sources.

**Root files**

- `app.py` — the 8 handlers over 7 paths (`app.py:16-64`), the import-time `create_all` (`app.py:11`), the `FastAPI(title="Shop Demo API", version="1.0.0")` declaration (`app.py:12`), the `/static` mount and Jinja2 environment (`app.py:13-14`), the five `HTTPException` literals (`app.py:27,36,53,54,63`), and the server-side total `round(product.price * payload.quantity, 2)` (`app.py:55-56`).
- `database.py` — engine at `sqlite:///./shop.db` with `check_same_thread=False` (`database.py:4`), the `autocommit=False, autoflush=False` factory (`database.py:5`), `Base`, and the `get_db()` generator that closes in `finally` (`database.py:8-13`).
- `models.py` — `users`, `products`, `orders` column sets and constraints: unique indexed `email` (`models.py:8`), `password_hash` `String(256)` (`models.py:9`), `stock` with `default=0` (`models.py:16`), `Float` money (`models.py:15,24`), and both foreign keys (`models.py:21-22`).
- `schemas.py` — the three request contracts and every validation bound: `name` 2–80 and `password` 8–128 (`schemas.py:4,6`), `EmailStr` (`schemas.py:5`), `price gt=0` and `stock ge=0` (`schemas.py:10-11`), `quantity ge=1` with no `total` field (`schemas.py:13-16`).
- `security.py` — PBKDF2-HMAC-SHA256 with a 16-byte `os.urandom` salt at 120,000 iterations and the `salt$digest` format (`security.py:3-6`), plus `hmac.compare_digest` verification that returns `False` on malformed input (`security.py:8-14`).
- `requirements.txt` — the seven exact pins that fix the stack and make the described runtime model reproducible.
- `Dockerfile` — single-stage `python:3.12-slim`, `WORKDIR /app`, manifest-first copy, `EXPOSE 8000`, uvicorn `CMD`, and the absent `USER`, `ENV`, `HEALTHCHECK` and volume that bound the operational considerations in 2.4.
- `README.md` — the ten-character heading `# PIT_7651`, establishing that no repository prose documents these features.

**Folders**

- `static/` — contains only `static/app.js`, whose click handler, same-origin `fetch("/products")`, `textContent` rendering and single catch-all define F-005's browser requirements (F-005-RQ-004, F-005-RQ-005).
- `templates/` — contains only `templates/index.html`, the five-line page supplying the `#load`/`#output` DOM contract (F-008-RQ-003) and the "Sample application for Proactive Insights Testing validation" description.
- `tests/` — contains `tests/test_api.py` (exact-body health assertion at line 7; 422 price assertion at lines 9-11) and `tests/test_e2e.py` (registration, login, product creation, order total 99.98, order read-back at lines 9-19); together they are the only automated evidence cited in the verification ledger (2.5.6).
- Repository root — `find`/`ls` listing of 12 files and 2 git commits on branches `main` and `Dec09_PIT`, confirming the absence of `LICENSE`, `pyproject.toml`, `.github`, `conftest.py`, `pytest.ini`, and any migrations directory.

**Runtime observations**

- Request probes with `fastapi.testclient.TestClient(app)` on a Python 3.12 virtual environment built from `requirements.txt` (`pytest`: "3 passed"), covering every route and approximately 50 request variants: success bodies, the 409/401/404/405 literals, each 422 boundary pair (name, password, price, stock, quantity, path type), case-sensitive email uniqueness, the ignored client-supplied `total`, stock left unchanged after an oversell attempt, identical page bytes across requests, and the CDN references in the `/docs` HTML.
- Direct inspection of the generated `shop.db` via `sqlite3` — three tables, four indexes (`ix_users_id`, `ix_users_email`, `ix_products_id`, `ix_orders_id`), digests only in `users.password_hash`, and successful verification of stored digests from a separate process.
- Timings measured in-process on the pinned stack (hash 23.3 ms median, `POST /users` 43.6 ms median, `GET /products` 2.8 ms with 5 rows) — reported in 2.4.2 as indicative observations, not repository targets.
- Repository-wide text searches over every tracked file, which established the absences underpinning 2.4.1 and 2.4.3: no `response_model`, pagination, `CORSMiddleware`, `logging`, `rollback`, `async def`, JWT/bearer/OAuth2 dependency, `relationship()`, `Decimal`/`Numeric`, `TODO`, or `FIXME`.

**Web sources**

- [web] OWASP Foundation, "Password Storage Cheat Sheet" (`https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html`), corroborated by OWASP ASVS Appendix C — established the 600,000-iteration recommendation for PBKDF2-HMAC-SHA256 against which `security.py`'s 120,000 iterations are compared in 2.4.4.


# 3. Technology Stack

## 3.1 Programming Languages

The system is written in exactly two programming languages plus one markup language: Python 3.12 for every server-side concern, JavaScript for the single browser asset, and HTML5 for the single view. There is no compile, transpile or bundle step anywhere in the repository, and no second server-side runtime.

### 3.1.1 Allocation by Component

| Component | Files | Language | Runtime / interpreter | Evidence |
|---|---|---|---|---|
| HTTP composition root and all request handlers | `app.py` | Python | CPython 3.12, loaded by `uvicorn app:app` | `app.py:1-65`, `Dockerfile:1,7` |
| Persistence plumbing (engine, session factory, `Base`, `get_db`) | `database.py` | Python | same process | `database.py:1-13` |
| ORM entity mapping | `models.py` | Python | same process | `models.py:1-25` |
| Request/response contracts and validation | `schemas.py` | Python | same process | `schemas.py:1-16` |
| Password hashing | `security.py` | Python, standard library only (`hashlib`, `hmac`, `os`) | same process | `security.py:1-14` |
| Automated tests | `tests/test_api.py`, `tests/test_e2e.py` | Python | pytest 8.3.4, in-process `TestClient` | `tests/test_api.py:1-11`, `tests/test_e2e.py:1-19` |
| Browser interaction | `static/app.js` | JavaScript — classic script, no module system | the client browser engine | `static/app.js:1-9`, `templates/index.html:4` |
| Presentation | `templates/index.html` | HTML5 | browser; rendered server-side through `Jinja2Templates` | `templates/index.html:1-5`, `app.py:14` |

Every `.py` file sits at the repository root (plus `tests/`); no module is packaged, so the Python sources are imported directly from the working directory `/app` set by `Dockerfile:2`.

### 3.1.2 Language Level Actually Exercised

The source uses a deliberately small slice of Python and JavaScript, which bounds the interpreter and browser versions that can run it:

- **Python annotations are decorative, not enforced.** Type hints appear only on the two `security.py` function signatures (`security.py:3,8`) and as Pydantic field declarations (`schemas.py:4-16`); no handler in `app.py` annotates anything beyond the FastAPI dependency parameter, and no type checker is configured, so the annotations are documentation rather than a verified contract.
- **No modern-only syntax is required.** There is no `from __future__` import, no `match` statement, no walrus operator and no `async def` in any module. The newest syntax present is PEP 515 underscore grouping in the literal `120_000` (`security.py:5`) and f-strings, which occur only in the tests (`tests/test_e2e.py:8,19`).
- **Concurrency is expressed with threads, not coroutines.** All eight handlers are plain `def` (`app.py:16-64`), so FastAPI dispatches them to a worker thread pool; the engine compensates with `connect_args={"check_same_thread": False}` (`database.py:4`). This is a language-level decision with direct runtime consequences documented in section 3.5.
- **The JavaScript is browser-baseline ES2017.** `static/app.js` uses `const`, an `async` arrow function, `await`, template literals, `fetch` and `JSON`, all as globals inside one top-level statement (`static/app.js:1-9`). There is no `import`/`export`, no declared class or global, no transpiler and no polyfill, so the browser must natively support `async`/`await` and the Fetch API.
- **The template is language-free.** `templates/index.html` contains no Jinja2 expressions, tags, blocks or placeholders despite being loaded through `Jinja2Templates` (`app.py:14,18`), so the Jinja2 templating language is available but never exercised.
- **Zero comments.** No `.py` file in the repository contains a comment, so nothing in the source states intent beyond the code itself.

### 3.1.3 Selection Criteria

The language choices are not documented in the repository — `README.md` is ten characters, `# PIT_7651` — so the criteria below are the ones the code demonstrably satisfies:

1. **One interpreter for the whole backend.** Every framework in the manifest is Python-only (FastAPI, Starlette, Uvicorn, SQLAlchemy, Pydantic, Jinja2), so a single CPython runtime serves HTTP, validation, persistence and templating with no cross-language boundary or FFI layer.
2. **The interpreter version is fixed by the image, not by the project.** No `.python-version`, `pyproject.toml`, `setup.py` or `tox.ini` exists, and `requires-python` is declared nowhere; the only statement of the required interpreter is `FROM python:3.12-slim` (`Dockerfile:1`). Python 3.12 is therefore a deployment fact rather than a declared constraint.
3. **No client build toolchain.** Keeping the browser asset as a classic script means the deployment pipeline needs no Node.js, npm registry access, bundler or transpiler; `static/app.js` is copied verbatim and served by the `/static` mount (`app.py:13`).
4. **Validation expressed as declarative Python types.** Pydantic v2 reads the annotations in `schemas.py` directly, which is why constraints such as `Field(gt=0)` and `EmailStr` are the only validation code in the system; a language without runtime-visible annotations would have required hand-written validators.
5. **Cryptography from the standard library.** `security.py` imports only `hashlib`, `hmac` and `os` (`security.py:1`), so password hashing needs no compiled extension, no native toolchain in the image and no additional dependency.

### 3.1.4 Constraints and Dependencies

| Constraint | Detail | Evidence |
|---|---|---|
| Interpreter version is bound to a moving image tag | `python:3.12-slim` is not digest-pinned, so the patch level of CPython (and the bundled `sqlite3` library) changes whenever the tag is re-resolved at build time | `Dockerfile:1`; no digest reference |
| Minimum interpreter floor is set by a transitive pin | Of the pinned distributions the highest `Requires-Python` is `>=3.9`, from Starlette 0.46.2 and Uvicorn 0.34.0; FastAPI, Pydantic, pytest and httpx declare `>=3.8`, SQLAlchemy and Jinja2 `>=3.7`. The image's 3.12 satisfies all of them, and nothing in the repository states the floor | installed distribution metadata; `requirements.txt:1-7` |
| Thread-pool execution model | Because handlers are synchronous `def`, blocking database work runs in FastAPI's thread pool, which is why the SQLite connection check is disabled; switching to `async def` would change the datastore access pattern required | `app.py:16-64`, `database.py:4` |
| No static verification | No linter, formatter, type checker or coverage tool is configured, so `security.py`'s annotations and `schemas.py`'s field types are unchecked at build time | repository tree: no `pyproject.toml`, `setup.cfg`, `tox.ini`, `.flake8`, `mypy.ini` |
| Python is the only test language | Both test modules are pytest modules importing `from app import app`; there is no browser automation for `static/app.js` and no HTTP client test of the rendered page beyond a status code | `tests/test_api.py:1-11`, `tests/test_e2e.py:1-19` |
| Browser capability is assumed, not declared | No `nomodule` fallback, polyfill or minimum-browser statement exists; the page simply loads the script | `templates/index.html:4`, `static/app.js:1-9` |

### 3.1.5 Languages in the Reference Stack Not Present

The reference stack's other platform languages have no counterpart in this repository. A full-text search across every tracked file found no reference to any of them, and no corresponding project, manifest or source file exists.

| Language | Reference-stack role | Status here | Evidence |
|---|---|---|---|
| TypeScript | Web and React-Native client code | Absent — the browser asset is plain JavaScript | `static/app.js:1-9`; no `package.json`, `tsconfig.json`, `.ts` or `.tsx` file exists |
| Swift | iOS application | Absent | no `.swift` file, no Xcode project |
| Kotlin | Android application | Absent | no `.kt` file, no Gradle build |
| Objective-C | macOS application | Absent | no `.m`/`.mm` file, no Xcode project |
| Any other | Desktop via Electron, or an additional backend language | Absent | `git ls-files` returns exactly 12 files, of which 7 are Python, 1 is JavaScript and 1 is HTML |


## 3.2 Frameworks & Libraries

The runtime is a single-process ASGI application assembled from one web framework, one ORM, one validation library, one template engine and one test harness. Five of the seven pinned packages are application frameworks; two exist only for testing.

### 3.2.1 Core Frameworks

| Framework | Version (manifest) | Role in this system | Evidence |
|---|---|---|---|
| **FastAPI** | `0.115.12` | The application framework: route declaration, `Depends` injection of the database session, `HTTPException` to status-code mapping, request-body validation wiring, and the generated OpenAPI/`/docs`/`/redoc` surface | `requirements.txt:1`; `app.py:1-4,12,16-64` |
| **Starlette** | `0.46.2` (transitive; not pinned in the manifest) | The ASGI toolkit FastAPI is built on. All four Starlette-shaped surfaces used by this code are FastAPI re-exports: `HTMLResponse` is `starlette.responses`, `StaticFiles` is `starlette.staticfiles`, `Jinja2Templates` is `starlette.templating`, `TestClient` is `starlette.testclient` | `app.py:2-4`; `tests/test_api.py:1`; resolved by FastAPI's `starlette>=0.40,<0.47` requirement |
| **Uvicorn** | `0.34.0` with the `[standard]` extra | The ASGI server process. Invoked as a CLI from the image `CMD`, serving the `app` object exported by `app.py` on `0.0.0.0:8000` | `requirements.txt:2`; `Dockerfile:7` |
| **Pydantic** | `2.10.6` with the `[email]` extra | Request models and the whole validation layer. `UserCreate`, `ProductCreate` and `OrderCreate` are the only types that describe an HTTP payload, and their `Field` bounds are the only validation code in the repository | `requirements.txt:4`; `schemas.py:1-16` |
| **SQLAlchemy** | `2.0.38` | ORM and database engine: `create_engine`, `sessionmaker`, `declarative_base`, the three mapped entities and every query in `app.py` | `requirements.txt:3`; `database.py:1-6`, `models.py:1-25`, `app.py:26,34,41,51-52,62` |
| **Jinja2** | `3.1.5` | Template engine reached through `Jinja2Templates`, used to render the landing page | `requirements.txt:5`; `app.py:4,14,18` |
| **pytest** | `8.3.4` | Test runner for the three tests; the project's only automated quality gate | `requirements.txt:6`; `tests/test_api.py`, `tests/test_e2e.py` |
| **httpx** | `0.28.1` | HTTP transport underneath `TestClient`; no application code imports it | `requirements.txt:7`; `starlette.testclient` imports it |

```mermaid
flowchart TB
    subgraph BrowserSide["Browser"]
        PageMarkup["templates/index.html<br/>HTML5, static"]
        ClientScript["static/app.js<br/>vanilla ES2017+"]
    end
    subgraph ContainerSide["Container: python:3.12-slim, port 8000"]
        AsgiServer["Uvicorn 0.34.0<br/>httptools + uvloop via auto"]
        StarletteCore["Starlette 0.46.2<br/>responses, staticfiles,<br/>templating, testclient"]
        FastAPIApp["FastAPI 0.115.12<br/>8 handlers, Depends,<br/>HTTPException, OpenAPI"]
        PydanticLayer["Pydantic 2.10.6<br/>3 request models"]
        OrmLayer["SQLAlchemy 2.0.38<br/>engine, Session, Base"]
        TemplateEngine["Jinja2 3.1.5<br/>Jinja2Templates"]
    end
    SqliteStore[("shop.db<br/>SQLite via pysqlite")]

    PageMarkup --> ClientScript
    ClientScript -->|"fetch GET /products"| AsgiServer
    AsgiServer --> StarletteCore
    StarletteCore --> FastAPIApp
    FastAPIApp --> PydanticLayer
    FastAPIApp --> TemplateEngine
    FastAPIApp --> OrmLayer
    TemplateEngine -->|"renders GET /"| PageMarkup
    StarletteCore -->|"serves /static/app.js"| ClientScript
    OrmLayer --> SqliteStore
```

### 3.2.2 Supporting Libraries

Beyond the frameworks above, application code imports exactly one library family, and it is the standard library: `security.py` uses `hashlib`, `hmac` and `os` (`security.py:1`) and nothing else. Every other supporting library arrives transitively:

| Library | Version | Why it is installed | Evidence |
|---|---|---|---|
| `email-validator` | `>=2.0.0` → resolved `2.4.0` | Satisfies the `pydantic[email]` extra so `EmailStr` can validate `UserCreate.email`. Validation is syntax/IDNA only — Pydantic calls `validate_email(email, check_deliverability=False)`, so no DNS lookup occurs per registration | `schemas.py:5`; `pydantic/networks.py:1279` |
| `pydantic-core` | `2.27.2` | The Rust validation core, pinned exactly by `pydantic==2.10.6`, so the two can only move together | `pydantic` distribution metadata |
| `starlette` | `0.46.2` | Supplies the ASGI primitives and the test client described above | `app.py:2-4`, `tests/test_api.py:1` |
| `anyio` | `4.16.0` | Async/thread abstraction used by Starlette and by `TestClient`'s blocking portal | Starlette metadata: `anyio>=3.6.2,<5` |
| `h11`, `httptools` | `0.16.0`, `0.9.0` | HTTP/1.1 parsing for Uvicorn; `auto` selects `httptools` when present, `h11` as fallback | Uvicorn metadata; `uvicorn/protocols/http/auto.py` |
| `uvloop` | `0.24.0` | Event loop; Uvicorn's `loop="auto"` imports it when available, which it is on Linux, so the container runs on uvloop rather than the stdlib `asyncio` loop | `uvicorn/loops/auto.py` |
| `websockets` | `17.4` | Installed by the `[standard]` extra, but **unused**: no WebSocket route exists in `app.py` | `app.py:16-64` |
| `watchfiles` | `1.3.0` | Installed by the `[standard]` extra for `--reload`, which the `CMD` does not pass | `Dockerfile:7` |
| `python-dotenv`, `PyYAML` | `1.2.4`, `6.0.4` | Installed by the `[standard]` extra; no code reads an environment file or a YAML document | repository-wide search for `dotenv`/`yaml` in `.py` files returns nothing |
| `MarkupSafe` | `3.0.4` | Jinja2's escaping dependency. Its protection is never exercised, because `index.html` interpolates no variables | `templates/index.html:1-5` |
| `greenlet` | `3.5.6` | SQLAlchemy's coroutine bridge, installed on x86-64/aarch64 platforms even though no async session is used | SQLAlchemy metadata |
| `click`, `idna`, `dnspython`, `certifi`, `httpcore`, `annotated-types`, `typing_extensions` | `8.5.1`, `3.21`, `2.9.2`, `2026.11.20`, `1.0.9`, `0.8.0`, `4.16.0` | CLI parsing for Uvicorn; IDNA and DNS support for `email-validator`; CA bundle and transport for `httpx`; typing support for Pydantic | resolved closure |
| `iniconfig`, `packaging`, `pluggy` | `2.3.1`, `26.4`, `1.7.0` | pytest's own dependencies: production-irrelevant, but installed in the runtime image because the image installs the single manifest (see 3.6.2) | pytest metadata |

Two consequences follow from this inventory. First, `python-multipart`, `itsdangerous`, a JWT library, `passlib`/`bcrypt`/`argon2-cffi`, `alembic` and `gunicorn` are all **absent** from the resolved environment, so form-encoded endpoints, `SessionMiddleware`, token issuance, alternative password hashes, migrations and a multi-worker process manager are each unavailable without adding a dependency. Second, the `[standard]` extra installs capabilities the application does not use — WebSockets, the reload watcher, dotenv and YAML — which widens the dependency surface beyond what `app.py` actually requires.

### 3.2.3 Compatibility Requirements

| Requirement | Constraint | Evidence |
|---|---|---|
| FastAPI ↔ Starlette | `fastapi==0.115.12` requires `starlette<0.47.0,>=0.40.0`; resolution selects `0.46.2`. Starlette is not itself pinned, so its version is whichever member of that range resolves. FastAPI cannot move to a release requiring the Starlette 1.x line without taking that major bump simultaneously | FastAPI metadata; `requirements.txt:1` |
| Pydantic ↔ pydantic-core | `pydantic==2.10.6` pins `pydantic-core==2.27.2` exactly, so the pair moves as a unit | Pydantic metadata |
| Interpreter floor | The highest `Requires-Python` among resolved distributions is `>=3.9` (Starlette, Uvicorn); FastAPI, Pydantic, pytest and httpx declare `>=3.8`, SQLAlchemy and Jinja2 `>=3.7`. The image's Python 3.12 satisfies all of them | distribution metadata; `Dockerfile:1` |
| Pydantic major version | `fastapi==0.115.12` accepts `pydantic>=1.7.4,<3` while excluding several 1.x/2.0/2.1 releases; the code is written against the Pydantic v2 API (`Field`, `EmailStr`, `model_dump`) and would not run on v1 | `schemas.py:1-16`, `app.py:45` |
| SQLAlchemy API level | The library is 2.0.38 but the code uses the 1.x-style ORM surface — `Column`, `declarative_base()` and `db.query(Entity)` — all of which 2.0 still provides. Moving to SQLAlchemy 2.1, or to the 2.0 `select()` API, is a source change rather than a version bump | `models.py:1-25`, `app.py:26,34,41,51-52,62` |
| Server auto-selection | Uvicorn's defaults resolve to `http=auto`, `loop=auto`, `ws=auto`, `interface=auto`; with the `[standard]` extra installed on Linux this means `httptools` for HTTP parsing and `uvloop` for the event loop | Uvicorn `Config` inspection; `Dockerfile:7` |
| Deprecated call in use | `app.py:18` calls `templates.TemplateResponse("index.html", {"request": request})`, the legacy argument order. Under Starlette 0.46.2 this emits `DeprecationWarning: The name is not the first parameter anymore… Replace TemplateResponse(name, {"request": request}) by TemplateResponse(request, name)` on every `GET /`; the supported form is request-first | observed at runtime on `GET /` |
| Front-end compatibility | Nothing constrains the browser beyond native `fetch`, `async`/`await` and `JSON`; no `CORSMiddleware` is installed, so any client must be same-origin | `static/app.js:1-9`, `app.py:12-14` |

### 3.2.4 Justification of Framework Choices

Each choice below is justified from what the code does with it, not from general preference.

- **FastAPI rather than Flask.** The reference stack names Flask; this repository uses FastAPI, and no Flask import, dependency or WSGI entry point exists anywhere. FastAPI is what keeps the codebase this small: `Depends(get_db)` yields a request-scoped session with no session-management code (`app.py:25`); `HTTPException(409, "Email already registered")` becomes a JSON error body with no error handler (`app.py:27`); and `/openapi.json`, `/docs` and `/redoc` are produced with no schema file (`app.py:12`). The one place framework behaviour costs something is `POST /login`, which reuses `UserCreate` and therefore demands a `name` at login (`app.py:33`).
- **Pydantic at the boundary.** Declaring the three request models in `schemas.py` means a negative price, a seven-character password or a malformed email is rejected with 422 before any handler body or database statement runs. The visible trade-off is that no handler declares a `response_model`, so responses are unvalidated ORM serialisation and the generated OpenAPI document describes request schemas only.
- **SQLAlchemy as the only data-access path.** Every statement goes through the ORM or the `Query` API with bound parameters; there is no raw SQL, no string-formatted query and no second driver. The entities carry column-level constraints only and no `relationship()`, so joins are manual and the mapping is portable to another dialect in principle, even though only SQLite is configured (section 3.5).
- **Jinja2 retained for one static page.** `Jinja2Templates` is instantiated and used once (`app.py:14,18`), and the template it renders contains no template syntax at all. Jinja2 is therefore a required import for a capability the application does not yet exercise — it is the seam where a dynamically rendered page would be added.
- **pytest with `TestClient` rather than a running server.** Both modules drive the ASGI application in-process through `TestClient(app)` (`tests/test_api.py:4`, `tests/test_e2e.py:5`), so the suite needs no port binding, no container and no network — though it does execute against the real `shop.db`, as section 3.5 describes.

**Framework choices in the reference stack that are not adopted:** Flask (replaced by FastAPI); LangChain (no model, prompt, embedding or vector-retrieval code exists — a full-text search for `langchain`, `openai`, `llm`, `prompt`, `embedding` and `vector` returns zero matches); React and TailwindCSS (the view is five lines of hand-written HTML and the repository contains no `.css` file at all); and React-Native and ElectronJS (no mobile or desktop client project exists).


## 3.3 Open Source Dependencies

All third-party code in this system comes from PyPI and is declared in one file. `requirements.txt` is 129 bytes: seven packages, each with a bare exact `==` pin, a trailing newline, and no index directive, hash, environment marker, range or comment (`requirements.txt:1-7`). The declared set is small; the resolved set is four times larger.

### 3.3.1 Direct Dependencies

| Package | Pin | Extra | Scope | How the code reaches it | Evidence |
|---|---|---|---|---|---|
| `fastapi` | `0.115.12` | — | Runtime | Imported by `app.py` for `FastAPI`, `HTTPException`, `Depends`, `Request`, `HTMLResponse`, `StaticFiles`, `Jinja2Templates`; and by both test modules for `fastapi.testclient` | `app.py:1-4`, `tests/test_api.py:1`, `tests/test_e2e.py:1` |
| `uvicorn` | `0.34.0` | `[standard]` | Runtime | Never imported — it is the process executed by the image `CMD` | `Dockerfile:7` |
| `sqlalchemy` | `2.0.38` | — | Runtime | `create_engine`, `declarative_base`, `sessionmaker` (`database.py:1-2`); `Column` and column types (`models.py:1`); `Session` for the dependency type (`app.py:5`) | `database.py`, `models.py`, `app.py:5` |
| `pydantic` | `2.10.6` | `[email]` | Runtime | `BaseModel`, `EmailStr`, `Field` in `schemas.py:1`; also imported internally by FastAPI for its own models | `schemas.py:1-16` |
| `jinja2` | `3.1.5` | — | Runtime | Never imported directly — `starlette.templating.Jinja2Templates` loads it when the template environment is built | `app.py:4,14` |
| `pytest` | `8.3.4` | — | Test only | Never imported — it is the runner invoked over `tests/` | `tests/test_api.py`, `tests/test_e2e.py` |
| `httpx` | `0.28.1` | — | Test only | Never imported directly — `starlette.testclient` imports it to drive the ASGI app | `tests/test_api.py:1` |

Two features of this list matter operationally. Three of the seven — `uvicorn`, `jinja2` and `pytest` — are never imported by name in any file, so a naive unused-import audit would delete a load-bearing dependency. And because the image runs `pip install -r requirements.txt` over the single manifest, `pytest` and `httpx` are installed in the production image even though nothing at runtime uses them (`Dockerfile:4`).

### 3.3.2 Resolved Transitive Closure

The manifest pins seven packages, but a clean install resolves **30**. The repository records none of the following versions: they are a property of PyPI state at install time, verified here by installing `requirements.txt` into an empty virtual environment on Python 3.12.

| Package | Resolved version | Pulled in by |
|---|---|---|
| `starlette` | `0.46.2` | `fastapi` (`>=0.40.0,<0.47.0`) |
| `pydantic-core` | `2.27.2` | `pydantic` (exact pin) |
| `annotated-types` | `0.8.0` | `pydantic` (`>=0.6.0`) |
| `typing_extensions` | `4.16.0` | `fastapi`, `pydantic`, `sqlalchemy`, `anyio`, `starlette` |
| `anyio` | `4.16.0` | `starlette` (`>=3.6.2,<5`), `httpx` |
| `email-validator` | `2.4.0` | `pydantic[email]` (`>=2.0.0`) |
| `dnspython` | `2.9.2` | `email-validator` (`>=2.0.0`) |
| `idna` | `3.21` | `anyio`, `httpx`, `email-validator` |
| `MarkupSafe` | `3.0.4` | `jinja2` (`>=2.0`) |
| `greenlet` | `3.5.6` | `sqlalchemy`, on x86-64/aarch64 platforms |
| `click` | `8.5.1` | `uvicorn` (`>=7.0`) |
| `h11` | `0.16.0` | `uvicorn` (`>=0.8`), `httpcore` (`>=0.16`) |
| `httptools` | `0.9.0` | `uvicorn[standard]` (`>=0.6.3`) |
| `uvloop` | `0.24.0` | `uvicorn[standard]`, non-Windows/non-PyPy only |
| `watchfiles` | `1.3.0` | `uvicorn[standard]` (`>=0.13`) |
| `websockets` | `17.4` | `uvicorn[standard]` (`>=10.4`) |
| `python-dotenv` | `1.2.4` | `uvicorn[standard]` (`>=0.13`) |
| `PyYAML` | `6.0.4` | `uvicorn[standard]` (`>=5.1`) |
| `certifi` | `2026.11.20` | `httpx`, `httpcore` |
| `httpcore` | `1.0.9` | `httpx` (exact major pin, `==1.*`) |
| `iniconfig` | `2.3.1` | `pytest` |
| `packaging` | `26.4` | `pytest` |
| `pluggy` | `1.7.0` | `pytest` (`<2,>=1.5`) |

### 3.3.3 Registries, Resolution and Versioning Policy

| Aspect | Observed policy | Consequence | Evidence |
|---|---|---|---|
| Registry | PyPI only. No `--index-url`, `--extra-index-url`, `--find-links`, `-e` or VCS reference appears in `requirements.txt` or the `Dockerfile`, and the repository holds no `pip.conf` | Builds depend on public PyPI availability and on whatever the public index serves at build time | `requirements.txt:1-7`, `Dockerfile:4` |
| Direct pins | Exact `==` on all seven, so the top-level choices never drift | A rebuild cannot silently take a new FastAPI or SQLAlchemy minor | `requirements.txt:1-7` |
| Transitive pins | None. There is no `pip freeze` output, `constraints.txt`, `poetry.lock`, `Pipfile.lock` or hash-checked install | The 23 transitive versions float on every rebuild; only the ranges the seven pins impose constrain them | repository tree: 12 files, no lockfile |
| Integrity | No `--require-hashes`, no `--no-deps`, no signature check | Installed artefacts are not verified beyond TLS to PyPI | `Dockerfile:4` |
| Platform variance | The closure is not identical across platforms: `uvloop` is excluded on Windows/Cygwin/PyPy, `greenlet` installs only for the enumerated architectures, and `pytest` adds `colorama`/`tomli`/`exceptiongroup` only on Windows or Python <3.11 | A developer on Windows and the Linux container do not run identical dependency sets | distribution metadata |
| Upgrade path | A dependency change is a hand edit to `requirements.txt` followed by an image rebuild; the image rebuild is also the only trigger for a transitive refresh | Patching a transitive CVE requires no manifest change at all, only a rebuild, which is why builds are not reproducible | `requirements.txt`, `Dockerfile:3-5` |
| Runtime vs test split | None is expressed. `pytest` and `httpx` sit in the same manifest as the server dependencies | The production image carries the test toolchain | `requirements.txt:6-7`, `Dockerfile:4` |
| Vulnerability scanning | Absent. No CI, no `pip-audit`, `safety` or Dependabot configuration exists | Known-vulnerable pins persist until someone notices manually | repository tree |

### 3.3.4 Currency of the Pins

Every pin is an exact version but none is current. The comparison below is external information — published release metadata as of 2026-12-09 — set against the repository's pins; it changes nothing about what the code does, but it defines the upgrade backlog an adopter inherits.

| Package | Pinned here | Current upstream stable | Gap of note |
|---|---|---|---|
| FastAPI | `0.115.12` | `0.165.2` (2026-12-05) [web] | Current FastAPI requires `starlette>=1.6.0`, so this pin cannot follow without a Starlette major bump |
| Starlette | `0.46.2` (transitive) | `1.10.0` (2026-10-24) [web] | A whole major version behind; the 1.x line's `full` extra additionally caps `httpx<0.29` |
| Uvicorn | `0.34.0` | `0.56.0` (2026-12-07) [web] | Current releases require Python ≥3.11 |
| SQLAlchemy | `2.0.38` | `2.0.59` on the pinned 2.0 maintenance line; `2.1.10` on the current series (both 2026-12-04) [web] | 21 patch releases behind within 2.0 |
| Pydantic | `2.10.6` | `2.14.3` (2026-11-04) [web] | Current line requires Python ≥3.10 |
| Jinja2 | `3.1.5` | `3.1.6` (2025-03-05) [web] | 3.1.6 carries the sandbox fix for GHSA-cpwx-vrp4-4pq7, which this pin lacks |
| pytest | `8.3.4` | `9.2.0` (2026-10-27) [web] | Current line requires Python ≥3.10 |
| httpx | `0.28.1` | `0.29.0` (2026-11-26) [web] | Current line requires Python ≥3.10 |

Two of these gaps are security-relevant rather than cosmetic, and both are narrow in this codebase. The Jinja2 3.1.6 fix hardens the sandbox — mitigation for rendering untrusted templates — whereas `templates/index.html` is a fixed file containing no expressions and no user data, so the exposure is latent until a dynamic template is introduced (`templates/index.html:1-5`). The SQLAlchemy 2.0.59 change (GHSA-r8f3-r58r-x62g) concerns identifiers and inline literals built from untrusted input; every query here uses the ORM `filter()` API with bound parameters and no raw SQL, so it is not currently reachable either — but a future raw-SQL addition would make it live. In short, all seven pins are behind, none is currently exploited by the code as written, and upgrading raises the interpreter floor above the `python:3.12-slim` baseline for at least four of the eight.


## 3.4 Third-Party Services

The application integrates with no third-party service at runtime. There is no identity provider, no cloud API, no payment gateway, no notification service and no monitoring backend: a search across every tracked file for `auth0`, `oauth`, `openid`, `jwt`, `bearer`, `boto`, `aws_`, `amazonaws`, `firebase`, `twilio`, `sendgrid`, `stripe`, `payment`, `smtp`, `sentry`, `prometheus`, `opentelemetry`, `datadog` and `webhook` returns nothing, and the only `client.get`/`client.post` calls in the repository are the in-process `TestClient` calls in `tests/`. The single exception is browser-side: the auto-generated documentation pages fetch static assets from public CDNs.

### 3.4.1 Browser-Fetched Assets on the Documentation Pages

`GET /docs` and `GET /redoc` are served by FastAPI's defaults (`app.py:12`), and their HTML references external hosts. These are the only outbound URLs in the system, and they are requested by the reader's browser, not by the server.

| Page | External URL | What it is | Consequence if unreachable |
|---|---|---|---|
| `/docs` | `https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js` | Swagger UI JavaScript | The docs page renders blank; the API itself is unaffected |
| `/docs` | `https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css` | Swagger UI stylesheet | Unstyled page |
| `/docs` | `https://fastapi.tiangolo.com/img/favicon.png` | Favicon | No favicon |
| `/redoc` | `https://cdn.jsdelivr.net/npm/redoc@next/bundles/redoc.standalone.js` | ReDoc bundled client | The ReDoc page renders blank |
| `/redoc` | `https://fonts.googleapis.com/css?family=Montserrat:300,400,700\|Roboto:300,400,700` | Google Fonts stylesheet | Fallback system fonts |
| `/redoc` | `https://fastapi.tiangolo.com/img/favicon.png` | Favicon | No favicon |

All six are versions floats — `swagger-ui-dist@5` and `redoc@next` are deliberately open ranges inside the FastAPI template — so a docs page can load a different asset build over time with no change in this repository. The application's own page is clean: `templates/index.html` references exactly one asset, `/static/app.js`, served from the local `/static` mount with no CDN, analytics, font or tracking request (`templates/index.html:4`, `app.py:13`).

### 3.4.2 Runtime Service Integrations: None

Each integration the reference stack anticipates is absent here. The column on the right is what the code does in its place, so the substitution is explicit rather than a gap left unexplained.

| Reference-stack service | Status | What the repository does instead | Evidence |
|---|---|---|---|
| **Auth0** (external identity) | Not used | Credentials are verified in-process against a PBKDF2 digest stored in the local `users` table. `POST /login` returns only `{"message", "user_id"}` — no token, cookie or session — so there is no identity assertion to federate | `security.py:3-14`, `app.py:32-37` |
| **AWS** (compute, storage, queue, managed database) | Not used | The whole system is one container plus one file: the server is uvicorn in the image, the datastore is `shop.db` next to the code, and there is no queue, object store or managed database to address | `Dockerfile:1-7`, `database.py:4` |
| Monitoring / APM (Sentry, Prometheus, OpenTelemetry, Datadog, New Relic) | Not used | No SDK, no exporter, no metrics endpoint. The only observability surface is `GET /health` returning a constant, plus uvicorn's own stdout access log | `app.py:20-22`; no `logging` import in any module |
| External or internal HTTP APIs | Not used | No outbound HTTP client exists in application code. `httpx` is installed but reachable only through `starlette.testclient` in tests | `requirements.txt:7`, `tests/*` |
| Payment or checkout provider | Not used | An order is a row recording `price × quantity`; no gateway call is made and no external transaction id is stored | `app.py:49-58`, `models.py:18-24` |
| Email, SMS or push delivery | Not used | `email-validator` parses addresses for format only, with deliverability checking disabled, so no message is ever sent and no mailbox is contacted | `pydantic/networks.py:1279`, `schemas.py:5` |
| Managed secret store or configuration service | Not used | No environment variable is read anywhere; the database URL, asset path, template path and PBKDF2 work factor are literals in source | `database.py:4`, `app.py:13-14`, `security.py:5` |
| CDN for application assets | Not used | The single browser asset is served from the container's own `/static` mount | `app.py:13`, `templates/index.html:4` |

### 3.4.3 What Substitutes for the Missing Services

The absence of external services is not a functional hole in the current feature set — each missing integration has an in-process equivalent, with the limits that implies:

- **Identity** is a local password check. Registration writes a per-password salted PBKDF2-HMAC-SHA256 digest with a hardcoded 120,000 iterations, and login re-derives it for comparison using `hmac.compare_digest` (`security.py:3-14`). Nothing follows from a successful login, so the substitute authenticates a password but does not establish a session.
- **Observability** is a single route. `GET /health` returns `{"status": "ok"}` with no dependency resolution, so it proves the process is answering HTTP and nothing about the database (`app.py:20-22`). Uvicorn's default access log is the only other signal.
- **Configuration** is compiled into the image. Because the datastore URL is a literal (`database.py:4`), the same build cannot be pointed at a different database without rebuilding, which is the direct consequence of having no configuration service.
- **Asset delivery** is the container. `/static` is mounted from a directory inside the image (`app.py:13`), so there is no cache, no versioned asset URL and no purge mechanism.

### 3.4.4 Operational Implications

- **No egress is required at runtime.** The container needs no outbound network path to serve any of its eight operations, which makes it deployable behind a fully closed egress policy.
- **Only the documentation pages need the internet.** If `cdn.jsdelivr.net`, `fonts.googleapis.com` or `fastapi.tiangolo.com` are unreachable, `/docs` and `/redoc` degrade to blank or unstyled pages while `/openapi.json` — the machine-readable contract — still resolves locally.
- **TLS must be terminated upstream.** `CMD` runs uvicorn over plain HTTP and no certificate, proxy header or redirect setting is configured (`Dockerfile:7`); there is no TLS termination in the stack.
- **No provider supplies rate limiting, WAF or bot defence.** Nothing in the repository limits request rate, so `POST /users` and `POST /login` can be driven at line rate, each incurring a 120,000-iteration hash (`security.py:5`).
- **No alerting path exists.** Without a metrics or log shipper, the only externally observable failure signals are a closed port and a non-200 `/health`.


## 3.5 Databases & Storage

Storage in this system is one SQLite file, accessed through one SQLAlchemy engine, migrated by nothing. There is no database server, no second datastore, no cache and no object store — a search across every tracked file for `redis`, `memcach`, `celery`, `rabbit`, `kafka`, `sqs`, `s3`, `boto`, `minio`, `elasticsearch`, `postgres`, `mysql` and `mongo` produces exactly one hit, and it is the SQLite URL itself (`database.py:4`).

### 3.5.1 Primary Datastore: SQLite via pysqlite

| Setting | Value | Where it comes from | Evidence |
|---|---|---|---|
| Database | SQLite, `pysqlite` driver | SQLAlchemy's stdlib-backed SQLite dialect | measured `engine.dialect.name`/`driver` |
| URL | `sqlite:///./shop.db` | A relative path resolved against the process working directory — `/app/shop.db` in the image, because `WORKDIR /app` | `database.py:4`, `Dockerfile:2` |
| Connect arguments | `check_same_thread=False` | Allows the pooled connection to be used from FastAPI's worker threads | `database.py:4` |
| Connection pool | `QueuePool`, size 5, max overflow 10, timeout 30 s | SQLAlchemy 2.0's default for file-based SQLite; nothing in the repository overrides it | measured `type(engine.pool)`, `pool.size()` |
| `journal_mode` | `delete` (rollback journal, **not** WAL) | SQLite default; no `PRAGMA` is ever issued | measured `PRAGMA journal_mode` |
| `synchronous` | `2` (`FULL`) | SQLite default | measured `PRAGMA synchronous` |
| `foreign_keys` | `0` (**off**) | SQLite default; no connection event listener enables it | measured `PRAGMA foreign_keys` |
| `cache_size` | `-2000` (2 MiB page cache) | SQLite default | measured `PRAGMA cache_size` |
| Server, credentials, engine version pin | None | The SQLite library is the one bundled with the base image's CPython; no `sqlite3` package is installed or pinned | `requirements.txt` contains no SQLite dependency |

The last row carries more weight than it appears to. Because the storage engine ships inside `python:3.12-slim`, its version is set by the image tag, not by the manifest — the verification environment for this document ran CPython 3.12.3 with SQLite 3.45.1, which is not a version any file in the repository states.

### 3.5.2 Data Model and Persistence Strategy

Three tables, declared as declarative classes with column-level constraints only (`models.py:5-24`):

| Table | Columns | Constraints | Indexes |
|---|---|---|---|
| `users` | `id`, `name`, `email`, `password_hash` | `name` `String(80)` not null; `email` `String(160)` unique, not null; `password_hash` `String(256)` not null | primary key on `id`, plus `ix_users_email` from `unique=True, index=True` |
| `products` | `id`, `name`, `price`, `stock` | `name` `String(120)` not null; `price` `Float` not null; `stock` `Integer` not null default 0 | primary key on `id` |
| `orders` | `id`, `user_id`, `product_id`, `quantity`, `total` | both foreign keys not null; `quantity` `Integer` not null; `total` `Float` not null | primary key on `id` |

No `relationship()` is declared, so there is no ORM join, cascade or lazy load anywhere; every association is resolved by the explicit primary-key lookups in `app.py:51-52`. No table has a created/updated timestamp, a status column or a soft-delete flag.

Schema management and the session lifecycle are both import-time or request-time conventions rather than tooling:

- **Schema creation is an import side effect.** `Base.metadata.create_all(bind=engine)` runs at module import (`app.py:11`), so the file and its tables appear when the application is first loaded, including during a test collection. `create_all` only creates absent tables; it never alters an existing one.
- **No migration tooling exists.** There is no `alembic` in the manifest, no `migrations/` directory and no version table. Any change to `models.py` requires discarding or hand-migrating `shop.db`.
- **Sessions are request-scoped.** `get_db()` opens a `SessionLocal()`, yields it, and closes it in a `finally` so both the success and the exception path release it (`database.py:8-13`).
- **Every write is explicit.** The factory sets `autocommit=False` and `autoflush=False` (`database.py:5`), and each handler issues `db.add(...)`, `db.commit()` and `db.refresh(...)` in sequence so database-generated values are available in the response (`app.py:29,46,57`).
- **No transaction spans a second statement.** Each write commits once; there is no `rollback()` call and no exception middleware, so a failure after a flush relies on the session being closed to discard it.
- **Tests share the production file.** Neither test module uses a fixture, temporary directory or teardown, and both import the application, so a test run writes rows into the same `shop.db` the service uses; repeatability comes only from the random email suffix in `tests/test_e2e.py:8`.

### 3.5.3 Referential Integrity and Transaction Scope

The declared foreign keys (`models.py:21-22`) are not enforced. SQLite disables foreign-key enforcement per connection by default, and `database.py:4` installs no `PRAGMA foreign_keys=ON` listener, so the measured connection reports `foreign_keys = 0`. Verified directly: an `INSERT` into `orders` with `user_id=999` against an empty `users` table succeeded.

The practical effect is that all referential integrity in this system is application-level. `POST /orders` performs two `SELECT`s to confirm the user and product exist and raises 404 when either is absent (`app.py:51-54`), but those checks are separate statements from the `INSERT` that follows, with no transaction isolation spanning them, and the datastore will not object if the referenced row disappears in between. Deleting a user or product is not a supported operation today, so the gap is latent rather than active.

Two further storage-type consequences follow from the column definitions and are recorded in section 2.4:

- **Money is binary floating point.** `price` and `total` are SQLAlchemy `Float` mapped to SQLite's `REAL`, so totals are computed in binary floating point and rounded with `round(..., 2)` (`app.py:56`); there is no `Numeric`/`Decimal` column and no currency table.
- **There is no concurrency control.** No `pragma` for WAL, no isolation-level argument, no retry and no advisory lock exists, so with one writer at a time concurrent writes queue on SQLite's own file lock and surface to callers as commits that block, bounded only by the 30-second pool checkout timeout.

### 3.5.4 Caching and Secondary Storage

| Layer | Present? | Detail |
|---|---|---|
| Application cache (Redis, Memcached) | No | Not in the manifest, not referenced in source, no cache middleware |
| HTTP caching | No | No `Cache-Control`, `ETag` or `Last-Modified` header is set on any route, including the `/static` mount and the HTML page (`app.py:13-18`) |
| Query/identity map | Not used in practice | The session has no `expire_on_commit` override and the default identity map is discarded at request end, since `get_db()` closes the session (`database.py:8-13`) |
| Database page cache | Yes, by default only | SQLite's 2 MiB `cache_size`, the sole caching layer in the system |
| Object storage for media | No | `products` has no image, document or blob column, and no bucket is configured |
| Durable volume | No | The `Dockerfile` declares no `VOLUME`, so `shop.db` lives in the container's writable layer and is lost when the container is replaced; there is no backup, snapshot or export path |

### 3.5.5 Storage Topology

```mermaid
flowchart TB
    Request["Incoming request"] --> SessionDep["get_db() dependency<br/>database.py:8-13"]
    SessionDep --> SessionObj["SessionLocal()<br/>autocommit=False, autoflush=False"]
    SessionObj --> Pool["QueuePool<br/>size 5, overflow 10, timeout 30s"]
    Pool --> Dialect["pysqlite dialect<br/>check_same_thread=False"]
    Dialect --> DbFile[("shop.db<br/>journal_mode=delete<br/>foreign_keys=OFF")]
    SchemaBoot["Base.metadata.create_all<br/>at import, app.py:11"] --> DbFile
    SessionObj -.->|"db.add / commit / refresh"| Dialect
    NoCache["No cache layer"] -.-> Request
    NoMigrate["No migration tool"] -.-> DbFile
    NoVolume["No VOLUME directive:<br/>data dies with the container"] -.-> DbFile
```


## 3.6 Development & Deployment

Development tooling here is CPython, pip and pytest. There is no build system, no packaging metadata, no task runner, no linter and no CI configuration anywhere in the repository — deployment is a single-stage `docker build` followed by `docker run`.

### 3.6.1 Development Toolchain

| Tool | Version | Role | Evidence |
|---|---|---|---|
| CPython | 3.12 as delivered by `python:3.12-slim` (no patch pin, no digest); 3.12.3 in the environment used to verify this document | The interpreter for every module and for the test suite | `Dockerfile:1`; no `.python-version`, no `requires-python` anywhere |
| pip | Bundled with the base image; installs with `--no-cache-dir` | The only package installer; resolves `requirements.txt` inside the image | `Dockerfile:4` |
| pytest | `8.3.4` (pinned `requirements.txt:6`) | The only automated verification: 3 tests collected from `tests/` with no `pytest.ini`, `tox.ini`, `pyproject.toml` or `conftest.py` in scope | `requirements.txt:6`; `pytest --collect-only` reports 3 tests |
| FastAPI `TestClient` | provided by `starlette.testclient` over `httpx==0.28.1` | The in-process HTTP client the tests use in place of a running server | `tests/test_api.py:1-4`, `tests/test_e2e.py:1-5` |
| Docker | Not pinned or referenced by the repository beyond the `Dockerfile` itself | The delivery mechanism for the image | `Dockerfile:1-7` |
| Git | Two commits, branches `main` and `Dec09_PIT`, no tags | The only version control | `git log`, `git branch -a` |

Everything a modern Python project normally carries is absent, and each absence has a consequence:

| Missing tool | Consequence |
|---|---|
| `pyproject.toml` / `setup.py` / `setup.cfg` | The code is not an installable distribution: there is no package name, version metadata, console script or dependency declaration outside `requirements.txt`, and no `requires-python` statement |
| Linter or formatter (ruff, flake8, black, isort) | Style is whatever the author typed; three statements are semicolon-joined on one line (`app.py:29,46,57`) and no file contains a comment |
| Type checker (mypy, pyright) | The annotations in `security.py` and `schemas.py` are unchecked; `app.py`'s handlers are largely unannotated |
| Coverage tool | No coverage figure is measurable without adding a dependency; the suite is three tests over 8 operations |
| `pytest.ini`/`tox.ini`/`conftest.py` | No fixtures, no markers, no test isolation, no configured test paths — collection works only because the tests sit under `tests/` |
| Pre-commit hooks, Makefile, task runner | Every step is a hand-typed command; nothing standardises the local workflow |
| `.gitignore` | Build artefacts such as `shop.db`, `__pycache__/` and `.pytest_cache/` are untracked only by habit, not by rule |
| `.dockerignore` | See 3.6.3 — repository history and test files enter the image |

### 3.6.2 Build System and Packaging

There is no build system. Nothing compiles, bundles, transpiles or packages anything: the Python sources are imported from the working directory, and `static/app.js` is served byte-for-byte. "Build" therefore means exactly one operation — `docker build` — and the only build artefact is the image.

The one deliberate build optimisation is cache ordering: `COPY requirements.txt .` and `RUN pip install --no-cache-dir -r requirements.txt` come before `COPY . .` (`Dockerfile:3-5`), so a change to source code alone reuses the cached dependency layer and does not re-resolve the manifest. Two consequences follow from installing the single manifest rather than a runtime-only subset: the image carries `pytest` and `httpx` even though nothing at runtime imports them, and because no lockfile exists, a source-only change never refreshes dependencies while any change to `requirements.txt` re-resolves the entire closure.

### 3.6.3 Containerization

The image is seven instructions, one stage, no build arguments and no exclusions:

| Instruction | Detail | Operational significance |
|---|---|---|
| `FROM python:3.12-slim` | Debian-based slim CPython image, referenced by tag only | Not digest-pinned, so the base OS, CPython patch and bundled SQLite library all move with the tag |
| `WORKDIR /app` | Sets the working directory the application depends on | Load-bearing: `shop.db` is created relative to it, and the `static`/`templates` directories are resolved from it (`database.py:4`, `app.py:13-14`) |
| `COPY requirements.txt .` then `RUN pip install --no-cache-dir -r requirements.txt` | Dependency layer, installed as root into the system interpreter, no virtualenv, no `--no-cache-dir` retention | Cached across source-only changes; no hashes verified, no lockfile consulted |
| `COPY . .` | Copies the entire context | With no `.dockerignore`, this includes `.git` (356 KB of history), `tests/`, and any local `shop.db`, `__pycache__/` or `.pytest_cache/` present at build time |
| `EXPOSE 8000` | Documentation-only port hint | Matches the `--port 8000` in `CMD` |
| `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` | Exec form, so uvicorn is PID 1 and receives signals directly | Single worker (no `--workers`), no `--proxy-headers`, no `--log-level`, no `--reload`, no `gunicorn` in front |

```mermaid
flowchart LR
    subgraph BuildSteps["docker build - single stage, no build args"]
        BaseImg["FROM python:3.12-slim<br/>moving tag, not digest-pinned"]
        ManifestCopy["COPY requirements.txt<br/>cache key for pip layer"]
        PipLayer["RUN pip install --no-cache-dir<br/>7 direct + 23 transitive packages"]
        ContextCopy["COPY . .<br/>includes .git, tests/, shop.db"]
    end
    Image(["Image artefact"])
    subgraph RunSteps["docker run"]
        PortBind["0.0.0.0:8000<br/>plain HTTP, runs as root"]
        UvicornProc["uvicorn app:app<br/>1 worker, uvloop, httptools"]
        AppImport["app import side effects:<br/>create_all, /static mount,<br/>Jinja2 environment"]
        DbFileW[("shop.db in container layer<br/>no VOLUME, data lost on replace")]
    end
    HealthRoute["GET /health<br/>no HEALTHCHECK configured"]

    BaseImg --> ManifestCopy --> PipLayer --> ContextCopy --> Image
    Image --> PortBind --> UvicornProc --> AppImport --> DbFileW
    HealthRoute -.->|"exists but unused by Docker"| UvicornProc
```

Hardening gaps that the operator inherits, each observable in the file:

| Gap | Consequence |
|---|---|
| No `USER` directive | The server process runs as root, so a compromise of the app has root inside the container and reads every password digest in `shop.db` |
| No `HEALTHCHECK` | Docker cannot detect a hung process even though `GET /health` exists for exactly that purpose (`app.py:20-22`) |
| No `VOLUME` and no bind mount in the repository | `shop.db` lives in the writable layer; replacing the container destroys all users, products and orders |
| No `ENV` and no build args | No environment-driven configuration is possible; the database URL and paths are literals (`database.py:4`, `app.py:13-14`) |
| Moving base tag | Two builds of the same commit can produce different OS and Python patch levels |
| No `.dockerignore` | Image layers carry Git history and test code; `.git` alone is roughly twice the size of the application source |
| Single worker, no process manager | Throughput is bounded by one uvicorn process in one container; scaling means adding containers that then contend on the same `shop.db` file |
| No TLS, no proxy-header trust | Transport security and client-IP awareness must be added by an upstream proxy |

### 3.6.4 CI/CD Requirements

The repository contains no CI/CD of any kind: no `.github/` directory, no workflow, no `Jenkinsfile`, no `.gitlab-ci.yml`, no `azure-pipelines.yml`, no build script and no version tags. Nothing runs the three tests automatically, so the passing suite observed for this document came from a manual `pytest`. There is likewise no infrastructure-as-code: no Terraform, CloudFormation, Kubernetes manifest, Helm chart or `docker-compose.yml` exists, so the reference stack's Terraform and GitHub Actions components have no counterpart here.

An adopter must therefore supply the whole pipeline. The stages below are the minimum implied by what the stack already depends on, each tied to an observed fact rather than to a preference:

| Required stage | Why this stack needs it | Evidence |
|---|---|---|
| Install `requirements.txt` and run `pytest` | The suite is the only executable contract (exact `/health` body, 422 on negative price, the 99.98 order total) and nothing currently runs it | `tests/test_api.py:6-11`, `tests/test_e2e.py:7-19` |
| Provision or isolate a database path before testing | Tests drive the real engine and write to the relative `shop.db`, so a clean run needs a clean working directory or an injected URL — which the current hardcoded literal does not allow | `database.py:4`, `app.py:11`, `tests/test_e2e.py:8` |
| Build the image and smoke-test `/health` | The image is the only artefact, and `GET /health` is the only readiness signal; no `HEALTHCHECK` exists to carry that role | `Dockerfile:1-7`, `app.py:20-22` |
| Resolve and record the transitive closure | Only seven of the 30 resolved packages are pinned, so builds are not reproducible without a lock or constraint file | `requirements.txt:1-7` |
| Scan dependencies and the base image | No vulnerability scanning exists, and every pin is behind current upstream releases (section 3.3.4) | section 3.3.4 |
| Gate on container hardening | No `USER`, `HEALTHCHECK`, `VOLUME` or digest-pinned base exists, so nothing prevents a regression from shipping root execution with ephemeral data | `Dockerfile:1-7` |
| Add lint/format/type gates only alongside their tooling | No such tool is configured, so adding a gate requires adding the dependency and a configuration file first | section 3.6.1 |


## 3.7 References

Every claim in this section rests on the tracked files of the repository, on measurement of the pinned stack in a clean Python 3.12 virtual environment built from `requirements.txt`, or on the external release metadata cited at the end.

**Repository files**

- `requirements.txt` — the seven exact `==` pins (`fastapi==0.115.12`, `uvicorn[standard]==0.34.0`, `sqlalchemy==2.0.38`, `pydantic[email]==2.10.6`, `jinja2==3.1.5`, `pytest==8.3.4`, `httpx==0.28.1`), their extras, the absence of hashes, ranges and index directives, and the 129-byte file that is the whole dependency declaration.
- `Dockerfile` — the single-stage `python:3.12-slim` build, the manifest-before-source copy order that caches the pip layer, the `--no-cache-dir` install, the `WORKDIR /app` the code depends on, `EXPOSE 8000`, the exec-form uvicorn `CMD` with one worker, and the absent `USER`, `ENV`, `HEALTHCHECK` and `VOLUME`.
- `app.py` — the FastAPI instance and its title/version (line 12), the `/static` mount and `Jinja2Templates` construction (lines 13–14), the import-time `create_all` (line 11), the legacy `TemplateResponse` call that raises the Starlette deprecation warning (line 18), all eight `def` handlers (lines 16–64), and the server-side order total (lines 55–56).
- `database.py` — the `sqlite:///./shop.db` engine with `check_same_thread=False` (line 4), the `sessionmaker` with `autocommit=False, autoflush=False` (line 5), `Base` (line 6) and the request-scoped `get_db()` generator (lines 8–13).
- `models.py` — the three mapped entities, their `String`/`Float`/`Integer` column types, the unique-indexed `email`, the two `ForeignKey` declarations that the driver does not enforce, and the absence of `relationship()`.
- `schemas.py` — `UserCreate`, `ProductCreate` and `OrderCreate`, the `Field` bounds that constitute the entire validation layer, and the `EmailStr` annotation that requires the `pydantic[email]` extra.
- `security.py` — PBKDF2-HMAC-SHA256 with a 16-byte `os.urandom` salt and 120,000 iterations (lines 3–6) using only `hashlib`, `hmac` and `os`, and constant-time verification (lines 8–14).
- `static/app.js` — the nine-line classic browser script, establishing the JavaScript language level, the absence of a module system or bundler, and the only client-side network call.
- `templates/index.html` — the five-line static HTML5 page, establishing that the template contains no Jinja2 syntax, that the only asset it loads is the local `/static/app.js`, and that no CDN, font, analytics or CSS request exists.
- `tests/test_api.py`, `tests/test_e2e.py` — the pytest plus `TestClient` test harness, the in-process request path, and the absence of fixtures, teardown or database isolation.
- `README.md` — the ten-character `# PIT_7651`, establishing that the repository documents none of its own technology choices.

**Folders**

- `static/` — contains `static/app.js` only; establishes that the client-side dependency set is a single unbundled file.
- `templates/` — contains `templates/index.html` only; establishes the presentation layer and the `#load`/`#output` DOM contract. Its folder summary describes `app.py` as a "Flask backend", which `app.py:1-4,12` contradicts; FastAPI is the framework of record.
- `tests/` — contains the two test modules and no `conftest.py`, `pytest.ini` or package `__init__.py`, establishing that no test configuration exists.

**Measured runtime evidence**

- Clean virtual environment built from `requirements.txt` on CPython 3.12.3 — resolved 30 packages (the 7 direct pins plus 23 transitive), recorded version by version in 3.3.2; `pytest` reported 3 passed with one `DeprecationWarning` from `starlette/testclient.py`.
- Engine inspection of the project's own `database.py` — `dialect sqlite/pysqlite`, `QueuePool` of size 5 with overflow 10 and a 30-second timeout, `connect_args` resolving `shop.db` against the process working directory.
- SQLite pragma measurement — `journal_mode=delete`, `synchronous=2`, `foreign_keys=0`, `cache_size=-2000`; a direct `INSERT` into `orders` with a non-existent `user_id` succeeded, proving the declared foreign keys are unenforced.
- Distribution metadata of the installed packages — `Requires-Python` floors (Starlette and Uvicorn `>=3.9`, FastAPI/Pydantic/pytest/httpx `>=3.8`, SQLAlchemy and Jinja2 `>=3.7`), FastAPI's `starlette>=0.40,<0.47` range, Pydantic's exact `pydantic-core==2.27.2` pin, and the `uvicorn[standard]` extra's members.
- Uvicorn configuration inspection — `http=auto`, `loop=auto`, `ws=auto`, `interface=auto`, with `uvicorn/loops/auto.py` importing `uvloop` when available and `uvicorn/protocols/http/auto.py` selecting `httptools`.
- Pydantic source inspection — `validate_email(email, check_deliverability=False)` at `pydantic/networks.py:1279`, establishing that `EmailStr` performs no DNS lookup.
- Presence check inside the project environment — `python-multipart`, `itsdangerous`, `jwt`, `jose`, `passlib`, `bcrypt`, `argon2`, `alembic`, `gunicorn` and `orjson` are all absent.
- HTTP probes with `fastapi.testclient` — `/openapi.json`, `/docs` and `/redoc` return 200; the `/docs` and `/redoc` HTML reference `cdn.jsdelivr.net`, `fastapi.tiangolo.com` and `fonts.googleapis.com`; `GET /` emits the `TemplateResponse` deprecation warning on the legacy argument order.
- Repository-wide text searches over every tracked file — zero matches for `auth0`, `oauth`, `openid`, `jwt`, `bearer`, `boto`, `aws_`, `amazonaws`, `firebase`, `twilio`, `sendgrid`, `stripe`, `payment`, `smtp`, `sentry`, `prometheus`, `opentelemetry`, `datadog`, `webhook`, `redis`, `memcach`, `celery`, `rabbit`, `kafka`, `sqs`, `s3`, `minio`, `elasticsearch`, `postgres`, `mysql`, `mongo`, `langchain`, `openai`, `llm`, `prompt`, `embedding`, `vector`, `terraform`, `cloudformation`, `kubernetes`, `docker-compose`, `helm`, `github/workflows`, and for the languages TypeScript, Swift, Kotlin and Objective-C; the single hit for the storage terms is the SQLite URL in `database.py:4`.
- Repository inventory and history — `git ls-files` returns exactly 12 files, `git log` shows 2 commits, and no `.dockerignore`, `.gitignore`, `LICENSE`, `pyproject.toml`, `setup.py`, `pytest.ini`, `conftest.py` or migration directory exists.
- Mermaid diagram validation — the three diagrams in 3.2.1, 3.5.5 and 3.6.3 were parsed with mermaid 11 and each parsed without error.

**External sources**

- [web] FastAPI release notes and 0.165.2 package metadata (fastapi.tiangolo.com/release-notes; pypi.org) — current stable 0.165.2, its Python floor and its `starlette>=1.6.0` requirement.
- [web] Starlette release notes and 1.10.0 `pyproject.toml` — current stable 1.10.0 and the `httpx<0.29` cap in its `full` extra.
- [web] Uvicorn release feed and 0.56.0 `pyproject.toml` — current stable 0.56.0 and its Python 3.11 floor.
- [web] SQLAlchemy release blog and PyPI metadata — 2.0.59 on the pinned maintenance line and 2.1.10 on the current series, including the GHSA-r8f3-r58r-x62g change.
- [web] Pydantic release notes and 2.14.3 metadata — current stable 2.14.3 and its Python floor.
- [web] Jinja changelog and Jinja2 3.1.6 PyPI metadata — current stable 3.1.6 and its sandbox fix for GHSA-cpwx-vrp4-4pq7.
- [web] pytest 9.2.0 and httpx 0.29.0 PyPI metadata and changelog — current stables and their Python floors.


# 4. Process Flowchart

## 4.1 Workflow Conventions, Actors, and Diagram Inventory

This section documents the control flow of the running application: the bootstrap sequence that executes when `app.py` is imported, the synchronous request paths through its eight handlers, the one browser interaction in `static/app.js`, and the persistence and error boundaries every path crosses. Three properties of the code shape every diagram that follows, so they are stated once here rather than repeated in each flow.

**Every flow is synchronous and request-scoped.** All eight path operations are plain `def` functions (`app.py:16-64`), so FastAPI executes each in a worker thread rather than on the event loop; `connect_args={"check_same_thread": False}` exists for exactly that reason (`database.py:4`). No handler schedules deferred work: a search of every tracked file for `BackgroundTasks`, `asyncio`, `sleep`, `threading`, `celery`, `kafka`, `rabbit`, `sqs` and `retry` returns no hit, so no flow outlives the response that triggers it.

**Every flow terminates in exactly one HTTP response.** There is no middleware, no `exception_handler`, no `add_middleware` call and no `rollback` anywhere in the tracked files, so a flow ends either at a handler's `return`, at an `HTTPException` raised inside a handler, at FastAPI's validation rejection before the handler body runs, or at an escaping exception.

**No flow identifies, attributes or scopes its caller.** `POST /login` returns a `user_id` and creates no token, cookie or server-side session (`app.py:32-37`), and no handler reads an `Authorization` header, a cookie, or any dependency that could carry identity. Consequently the only principal boundary in the system is "reachable over HTTP"; buyer, catalogue writer and operator are the same principal at the protocol level.

### 4.1.1 Actors, Lanes, and System Boundaries

| Actor / lane | What it is | Where it appears in the flows | Evidence |
|---|---|---|---|
| Anonymous browser | A human on `GET /` clicking the *Load products* button | Landing-page render, catalogue browse | `templates/index.html:4`, `static/app.js:1-9` |
| API client | Any HTTP caller — buyer, catalogue writer, operator, or a script | Every JSON route; no route distinguishes them | `app.py:24-64` |
| FastAPI / Starlette layer | Router, path-parameter coercion, Pydantic body validation, dependency resolution, response serialisation, default error responses | Every request, before and after every handler body | `app.py:1-14`; `schemas.py:3-16` |
| Handler body | The single function per route that executes business logic | Decision points of every flow | `app.py:16-64` |
| `get_db()` session | One `SessionLocal()` per request, closed in `finally` | Every data-bearing route | `database.py:8-13` |
| SQLite file | `shop.db` in the process working directory | Persistence terminal of every write; source of every read | `database.py:4`, `app.py:11` |
| `security.py` utility | `hash_password` / `verify_password`, pure functions over strings | Registration and login only | `security.py:3-14` |
| Container / orchestrator | `uvicorn app:app --host 0.0.0.0 --port 8000` | Process start; liveness polling | `Dockerfile:6-7` |

The system boundary is one process serving one HTTP API over one database file. Everything to the left of the handler body is framework behaviour; everything to the right is SQLAlchemy over SQLite. There is no outbound network call in any flow — the only client-side request in the repository is the browser's same-origin `fetch("/products")` (`static/app.js:5`).

### 4.1.2 Feature-to-Flow Index

Feature identifiers follow section 2.1, so a reader can move between the catalogue, the requirements table and the flows below without re-identifying a component.

| Feature | Route(s) | Handler | Flow documented in | Primary evidence |
|---|---|---|---|---|
| F-010 Persistence bootstrap | (import side effect) | `Base.metadata.create_all` | 4.2.1 | `app.py:11`, `database.py:1-13` |
| F-001 Buyer registration | `POST /users` → 201 | `create_user` | 4.3.2 | `app.py:24-30` |
| F-002 Credential protection | (function calls) | `hash_password`, `verify_password` | 4.3.2, 4.3.3 | `security.py:3-14` |
| F-003 Login verification | `POST /login` → 200 / 401 | `login` | 4.3.3 | `app.py:32-37` |
| F-004 Catalogue authoring | `POST /products` → 201 | `create_product` | 4.3.4 | `app.py:43-47` |
| F-005 Catalogue retrieval | `GET /products` → 200; browser `#load` click | `list_products`, `app.js` handler | 4.3.5 | `app.py:39-41`, `static/app.js:1-9` |
| F-006 Order placement | `POST /orders` → 201 | `create_order` | 4.3.6 | `app.py:49-58` |
| F-007 Order retrieval | `GET /orders/{order_id}` → 200 / 404 | `get_order` | 4.3.7 | `app.py:60-64` |
| F-008 Landing page | `GET /`, `/static/*` | `home`, `StaticFiles` mount | 4.3.8 | `app.py:13-18`, `templates/index.html:1-5` |
| F-009 Liveness | `GET /health` → 200 | `health` | 4.3.8 | `app.py:20-22` |

### 4.1.3 Notation and Evidence Conventions

- **Decision diamonds mirror an explicit branch in source.** Each diamond restates the code's own condition — for example `if not user or not verify_password(...)` (`app.py:35`) — and each carries the line reference so the diagram can be checked against the file.
- **Error terminals carry the exact wire contract**: status code plus the literal `detail` string. Every application error in the system is an `HTTPException` with a fixed literal, so the diagrams can name them precisely rather than generically.
- **Timing figures are measured, not specified.** No latency, throughput, availability or timeout target exists anywhere in the repository: there is no benchmark, no `timeout=` argument, no pool override and no SLA document. The numbers in the flow tables and in section 4.8 are medians I measured in-process against `TestClient(app)` on the pinned stack (`fastapi==0.115.12`, `sqlalchemy==2.0.38`, `pydantic==2.10.6`, CPython 3.12.3). They describe the cost of the work each flow performs; they are not commitments the code makes.
- **Diagrams are read off the code and probes, not from a design document.** The repository contains no architectural documentation beyond a single-line `README.md` (`# PIT_7651`), so each diagram is a rendering of observed control flow.
- **Where a probe refined a statement made elsewhere in this specification, the measurement is reported with its evidence** (section 4.6.4 and section 4.6.3 respectively revisit the transaction-scope and static-header wording of section 3.5).

### 4.1.4 Diagram Inventory

| Diagram | Type | Sub-section | What it establishes |
|---|---|---|---|
| Bootstrap and startup sequence | Flowchart with swim lanes | 4.2.1 | The import-time order of schema creation, app construction, mount and template setup, and the two startup failure modes |
| Request lifecycle | Flowchart with swim lanes | 4.2.2 | The framework pipeline every request traverses and where each rejection short-circuits |
| End-to-end buyer purchase journey | Flowchart across three lanes | 4.3.1 | The five-request sequence pinned by `tests/test_e2e.py`, with its two facts: no session is carried between requests, and `stock` never changes |
| Buyer registration (F-001) | Flowchart | 4.3.2 | Pre-check, hashing, insert, projection; the non-atomic uniqueness window |
| Login verification (F-003) | Flowchart | 4.3.3 | The single 401 for both failure modes and the body model that requires `name` |
| Catalogue authoring (F-004) | Flowchart | 4.3.4 | Validation envelope, model spread, commit/refresh |
| Catalogue retrieval and browse (F-005) | Flowchart across browser and server lanes | 4.3.5 | The click-to-render path and its single catch-all error terminal |
| Order placement (F-006) | Flowchart | 4.3.6 | Both lookups executing before either 404, and server-side price authority |
| Order retrieval (F-007) | Flowchart | 4.3.7 | Path coercion before the handler, and the absent-authorization step |
| Presentation and liveness (F-008, F-009) | Flowchart | 4.3.8 | Static rendering and the dependency-free probe |
| Data flow between systems | Flowchart | 4.4.1 | The JSON → Pydantic → ORM → SQLite → JSON transformation of one request |
| API interaction sequences | Sequence diagrams (two) | 4.4.2 | Registration/login and browse/order/read interactions in time order |
| Global error handling | Flowchart | 4.7.1 | Every rejection point and every terminal status in one graph |
| Entity state transitions | State diagrams | 4.6.1 | The three persisted entities' lifecycles, which are all one-way |


## 4.2 High-Level System Workflow

Two flows surround every business process: the one-time bootstrap that runs when the process starts, and the framework pipeline that every request traverses before and after a handler body executes. Both are documented here once; the per-feature flows in section 4.3 begin at the handler and end at the response.

### 4.2.1 Bootstrap and Startup Sequence

Startup is entirely import-time. `app.py` has no lifespan handler, no `@app.on_event` hook and no initialization function — a search of every tracked Python file for `on_event`, `lifespan`, `startup` and `shutdown` returns nothing — so the sequence below executes once, in source order, when uvicorn imports `app:app`.

```mermaid
flowchart TD
    subgraph ContainerStartup["Container startup (Dockerfile)"]
        BaseImage["FROM python:3.12-slim<br/>WORKDIR /app"]
        Deps["COPY requirements.txt + pip install -r<br/>7 exact == pins"]
        CopySrc["COPY . .<br/>static/, templates/, source"]
        Cmd["CMD uvicorn app:app<br/>--host 0.0.0.0 --port 8000"]
    end
    subgraph ImportPhase["Import of app.py"]
        Imports["Lines 1-9: import fastapi, sqlalchemy,<br/>database, models, schemas, security"]
        Engine["database.py:4-6<br/>engine sqlite:///./shop.db, SessionLocal, Base"]
        Models["models.py:5-24<br/>User, Product, Order on Base.metadata"]
        CreateAll{"create_all succeeds?<br/>app.py:11<br/>working dir writable"}
        FastApiObj["app.py:12<br/>FastAPI title=Shop Demo API version=1.0.0"]
        Mount{"static/ exists?<br/>app.py:13"}
        Templates["app.py:14<br/>Jinja2Templates directory=templates"]
        Ready["Routes registered<br/>8 operations on 7 paths"]
    end
    subgraph Runtime["Serving on :8000"]
        Serve["uvicorn accepts requests"]
        Home500["GET / returns 500<br/>other routes unaffected"]
        Refuse["RuntimeError: Directory static does not exist<br/>process exits, no port bound"]
        Crash["OperationalError on first DB access<br/>process up, every data route fails"]
    end

    BaseImage --> Deps --> CopySrc --> Cmd --> Imports
    Imports --> Engine --> Models --> CreateAll
    CreateAll -->|yes| FastApiObj
    CreateAll -->|no| Crash
    FastApiObj --> Mount
    Mount -->|yes| Templates
    Mount -->|no| Refuse
    Templates --> Ready --> Serve
    Ready -.->|"templates/ missing:<br/>failure deferred to render"| Home500
```

| Step | Action | Evidence | Failure mode observed |
|---|---|---|---|
| 1 | Base image and working directory | `Dockerfile:1-2` | n/a |
| 2 | Dependencies installed from seven exact pins | `Dockerfile:3-4`, `requirements.txt:1-7` | Version resolution cannot drift; a missing wheel fails the build |
| 3 | Source copied after the manifest, so the pip layer caches across source-only changes | `Dockerfile:5` | n/a |
| 4 | `database.py` builds the engine, the `SessionLocal` factory (`autocommit=False`, `autoflush=False`) and `Base`. `create_engine` is lazy: no connection is opened here | `database.py:4-6` | n/a |
| 5 | `models.py` maps three classes onto `Base.metadata`; no `relationship()` is declared, so no join metadata is generated | `models.py:5-24` | n/a |
| 6 | `Base.metadata.create_all(bind=engine)` opens `shop.db` relative to the working directory and creates `users`, `products`, `orders` plus `ix_users_id`, `ix_users_email`, `ix_products_id`, `ix_orders_id`. A fresh directory yields a 32,768-byte file | `app.py:11` | An unwritable working directory raises here, before any route exists |
| 7 | `FastAPI(title="Shop Demo API", version="1.0.0")` — the strings published in `/openapi.json` | `app.py:12` | n/a |
| 8 | `app.mount("/static", StaticFiles(directory="static"), name="static")` — `StaticFiles` validates the directory in its constructor | `app.py:13` | Probe: `RuntimeError: Directory 'static' does not exist` (`starlette/staticfiles.py:56`) — a hard startup failure with no port bound |
| 9 | `Jinja2Templates(directory="templates")` — constructs without touching the directory | `app.py:14` | Probe: with `templates/` renamed away, construction succeeds; `GET /` then returns 500 `Internal Server Error` while `GET /health` still returns 200 — a deferred failure, not a startup one |
| 10 | uvicorn binds `0.0.0.0:8000`; the image declares no `HEALTHCHECK` and no `VOLUME` | `Dockerfile:6-7` | The only liveness signal is `GET /health` |

Two operational consequences follow. Step 6 is where a read-only filesystem or an unexpected working directory becomes either an immediate crash or data written to a location nobody expects. Step 9's failure is silent until the first HTML request, because nothing probes the template directory at startup.

### 4.2.2 Request Lifecycle and Swim Lanes

Every request — including the ones that fail — traverses the pipeline below. Rejections short-circuit before the handler body runs, which is why no invalid input ever reaches a database session.

```mermaid
flowchart TD
    subgraph Transport["uvicorn / ASGI"]
        Req["HTTP request<br/>host 0.0.0.0:8000"]
    end
    subgraph Framework["FastAPI / Starlette layer"]
        Route{"Path declared?<br/>7 paths"}
        Method{"Method declared<br/>on that path?"}
        PathType{"Path parameter<br/>coerces to int?<br/>app.py:61"}
        HasBody{"Route declares a<br/>Pydantic body model?"}
        BodyValid{"Body satisfies<br/>field constraints?<br/>schemas.py:3-16"}
        Dep["Resolve Depends(get_db)<br/>SessionLocal() opened"]
        Serialize["Serialise return value<br/>no response_model declared"]
        Close["get_db finally: db.close()"]
    end
    subgraph Handler["Handler body (worker thread)"]
        Logic["Business logic<br/>app.py:16-64"]
        Raise["raise HTTPException<br/>fixed detail literal"]
    end
    subgraph Persistence["SQLAlchemy / SQLite"]
        Sql["SELECT / INSERT on shop.db"]
    end

    Req --> Route
    Route -->|no| E404["404 Not Found"]
    Route -->|yes| Method
    Method -->|no| E405["405 Method Not Allowed"]
    Method -->|yes| PathType
    PathType -->|no| E422a["422 int_parsing"]
    PathType -->|yes| HasBody
    HasBody -->|no| Dep
    HasBody -->|yes| BodyValid
    BodyValid -->|no| E422b["422 detail array"]
    BodyValid -->|yes| Dep
    Dep --> Logic
    Logic -->|"raises"| Raise
    Logic -->|"queries or writes"| Sql
    Sql --> Logic
    Raise --> Close
    Logic -->|"returns value"| Serialize --> Close --> Resp["HTTP response to caller"]
    E422b -.->|"session never opened"| Resp
```

| Stage | Behaviour | Evidence |
|---|---|---|
| Routing | Seven declared paths. An undeclared path yields framework `404 {"detail": "Not Found"}`; a declared path with an undeclared method yields `405 {"detail": "Method Not Allowed"}` (probed with `GET /nope` and `DELETE /products`) | `app.py:16-64`, probe |
| Path coercion | Only `GET /orders/{order_id}` declares a path parameter, typed `int`; `GET /orders/abc` returns 422 `int_parsing` on `["path","order_id"]` before the handler runs | `app.py:61`, probe |
| Body validation | Four routes declare a Pydantic body (`POST /users`, `POST /login`, `POST /products`, `POST /orders`); the three GET routes and `/health` declare none. A violation returns 422 with Pydantic v2's `detail` array, and no session is opened | `app.py:25,33,44,50`, `schemas.py:3-16` |
| Dependency resolution | `Depends(get_db)` opens one `SessionLocal()` per request; `GET /` and `GET /health` declare no dependency and therefore never touch the database | `database.py:8-13`, `app.py:17,20` |
| Handler execution | Synchronous bodies run in FastAPI's worker thread pool; the only exception type raised deliberately is `HTTPException` | `app.py:16-64` |
| Serialisation | No handler declares `response_model`, so the return value is encoded by FastAPI's default encoder — an ORM object becomes its column dict, and `create_user` returns an explicitly built dict | `app.py:30,41,47,58,64` |
| Cleanup | `get_db`'s `finally` closes the session on both the success and exception paths; the close emits the implicit rollback traced in section 4.6.4 | `database.py:12-13` |


## 4.3 Core Business Processes

The application has one genuine business journey — a buyer registering, logging in, and placing an order — and a set of single-request flows that each serve one step of it. Each flow below is documented from its handler in `app.py`, its contract in `schemas.py`, and its persistence effect on `shop.db`.

### 4.3.1 End-to-End Buyer Purchase Journey

The complete journey is the sequence pinned by `tests/test_e2e.py:7-19`: register, log in, create a product, place an order, read the order back. Two properties of it are worth stating before the diagram, because they are the easiest things to misread:

- **No state carries between requests.** `/login` returns `{"message": "Login successful", "user_id": ...}` and sets no token, cookie or server session (`app.py:37`), so the `user_id` returned at registration is the only identity artefact the buyer carries forward. Every later request is anonymous; `user_id` is asserted by the caller, not proven (`app.py:51`).
- **`stock` never moves.** `POST /orders` reads `products.id`, `products.name` and `products.price` but never reads or decrements `stock` (`app.py:52-56`), and the probe of the journey left the ordered product's `stock` unchanged at 1 after a two-unit order.

```mermaid
flowchart TD
    subgraph BuyerLane["Buyer lane (API client)"]
        Start(["Buyer intends to purchase"])
        RegReq["POST /users<br/>name, email, password"]
        LoginReq["POST /login<br/>name, email, password"]
        CatReq["POST /products<br/>catalogue setup"]
        OrdReq["POST /orders<br/>user_id, product_id, quantity"]
        ReadReq["GET /orders/{order_id}"]
        Done(["Order confirmed"])
        Fail(["Journey aborts"])
    end
    subgraph ServiceLane["Service lane (FastAPI + handlers)"]
        RegH["create_user<br/>app.py:24-30"]
        LoginH["login<br/>app.py:32-37"]
        CatH["create_product<br/>app.py:43-47"]
        OrdH["create_order<br/>app.py:49-58"]
        ReadH["get_order<br/>app.py:60-64"]
    end
    subgraph DataLane["Data lane (SQLite shop.db)"]
        UsersT[("users")]
        ProductsT[("products")]
        OrdersT[("orders")]
    end

    Start --> RegReq --> RegH
    RegH -->|"409 duplicate"| Fail
    RegH -->|"INSERT + COMMIT"| UsersT
    RegH -->|"201 id"| LoginReq
    LoginReq --> LoginH
    LoginH -->|"401 invalid"| Fail
    LoginH -->|"SELECT users"| UsersT
    LoginH -->|"200 user_id"| CatReq
    CatReq --> CatH
    CatH -->|"422 invalid"| Fail
    CatH -->|"INSERT + COMMIT"| ProductsT
    CatH -->|"201 product id"| OrdReq
    OrdReq --> OrdH
    OrdH -->|"404 user or product"| Fail
    OrdH -->|"SELECT users, products"| UsersT
    OrdH -->|"SELECT products"| ProductsT
    OrdH -->|"INSERT + COMMIT"| OrdersT
    OrdH -->|"201 order"| ReadReq
    ReadReq --> ReadH
    ReadH -->|"404 not found"| Fail
    ReadH -->|"SELECT orders"| OrdersT
    ReadH -->|"200 order"| Done
```

| Journey attribute | Observed behaviour | Evidence |
|---|---|---|
| Trigger | A buyer deciding to buy; in the test, a single Python function making five sequential `TestClient` calls | `tests/test_e2e.py:7-19` |
| Requests in the happy path | 5 (register, log in, create product, create order, read order) | `tests/test_e2e.py:9-19` |
| Requests that mutate state | 3 (register, create product, create order) | `app.py:29,46,57` |
| Identity mechanism | `user_id` passed in the order body; nothing proves the caller owns it | `app.py:51`, `schemas.py:14` |
| Cross-request server state | None — the session is created and closed inside each request | `database.py:8-13` |
| Journey-level error terminals | 409, 401, 422, 404 on the four data-bearing steps; 500 on any escaping exception | `app.py:27,36,53,54,63` |
| Recovery at journey level | None automatic; the client must re-issue the failed request. A half-finished journey leaves the earlier rows committed, so a failed order still leaves the registered user and the product behind | `app.py:29`, `app.py:46` |
| Timing | Sum of the five measured medians ≈ 61 ms in-process: registration 43.03 ms, login 26.17 ms, product 6.89 ms, order 7.45 ms, order read 2.79 ms | measured, section 4.8 |
| Test repeatability | A `uuid4` suffix on the buyer email is the only isolation between runs; product rows accumulate | `tests/test_e2e.py:8` |

### 4.3.2 F-001 Buyer Registration Flow

```mermaid
flowchart TD
    Start(["POST /users"]) --> Body{"Body valid?<br/>name 2-80, EmailStr,<br/>password 8-128"}
    Body -->|no| E422["422 detail array<br/>no session opened"]
    Body -->|yes| Open["get_db session opened"]
    Open --> Lookup["SELECT users WHERE email = payload.email<br/>uses ix_users_email"]
    Lookup --> Dup{"Email already<br/>present?"}
    Dup -->|yes| E409["409 Email already registered"]
    Dup -->|no| Hash["hash_password<br/>os.urandom 16 bytes<br/>PBKDF2-HMAC-SHA256 x120000<br/>salt_hex $ digest_hex"]
    Hash --> Insert["INSERT INTO users<br/>name, email, password_hash"]
    Insert --> Commit["db.commit()"]
    Commit -->|"commit raises"| E500["500 Internal Server Error<br/>plain text"]
    Commit -->|"ok"| Refresh["db.refresh user<br/>reads database-assigned id"]
    Refresh --> Project["return dict<br/>id, name, email only"]
    Project --> Ok(["201 Created"])
    E422 --> End(["Response returned"])
    E409 --> End
    E500 --> End
    Ok --> End
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | Validated `{name, email, password}` body reaches the handler | `app.py:25`, `schemas.py:3-6` |
| Decision points | (1) Pydantic field constraints, (2) email already present, (3) commit outcome | `schemas.py:4-6`, `app.py:26-27`, `app.py:29` |
| Business rules enforced | One account per email; `password_hash` never returned; `id` is server-assigned | `app.py:26-30` |
| Persistence point | One `INSERT` into `users` committed at `app.py:29` | `app.py:29` |
| User touchpoint | The client supplies all three fields; there is no confirmation step, no email verification and no re-authentication | `schemas.py:3-6` |
| Error terminals | 422 (bounds or bad email), 409 `Email already registered`, 500 on a database failure | `app.py:27`, probe |
| Recovery | 409 and 422 are recoverable by changing the request. A 500 is not: nothing was committed and no retry logic exists | probe |
| Timing | Median 43.03 ms per new email, of which one PBKDF2 derivation at 120,000 iterations is the dominant term (22.5 ms measured in isolation) | measured |
| Known race | The `SELECT` pre-check and the `INSERT` are not atomic. Eight concurrent identical registrations produced one 201 and seven 500 responses; the escaping exception was `sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) UNIQUE constraint failed: users.email` | probe; `models.py:8` |

The race is the one place where a designed error path is missing. The uniqueness rule is enforced twice — by the pre-check that produces a clean 409 and by the `unique=True` index — but the handler has no `try/except` around `db.commit()`, so the index violation surfaces as an unhandled 500 rather than a retry or a 409.

### 4.3.3 F-003 Login Credential Verification Flow

```mermaid
flowchart TD
    Start(["POST /login"]) --> Body{"Body valid?<br/>model is UserCreate<br/>name required and 2-80"}
    Body -->|"no name, or name shorter than 2"| E422["422 detail array"]
    Body -->|yes| Lookup["SELECT users WHERE email = payload.email"]
    Lookup --> Known{"user row<br/>found?"}
    Known -->|no| E401["401 Invalid credentials<br/>short-circuits before hashing"]
    Known -->|yes| Verify["verify_password payload.password,<br/>user.password_hash<br/>compare_digest"]
    Verify --> Match{"digest<br/>matches?"}
    Match -->|"no, or stored value malformed"| E401
    Match -->|yes| Ok(["200 Login successful<br/>user_id"])
    E422 --> End(["Response returned"])
    E401 --> End
    Ok --> End
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | Login body reaches the handler | `app.py:33` |
| Decision points | (1) body constraints including the unused `name`, (2) user found by email, (3) digest comparison | `schemas.py:4-6`, `app.py:34-35` |
| Business rule | Both failure modes must be indistinguishable: unknown email and wrong password both produce 401 with the identical literal `Invalid credentials` | `app.py:35-36`, probe |
| Side effects | None — no write, no session created, no token issued. The flow is a pure credential check | `app.py:32-37` |
| User touchpoint | The buyer must send `name`, `email` and `password`; `name` is validated and then never read | `app.py:33`, probe (422 `missing` on `body.name`) |
| Error terminals | 422 (missing or short `name`, bad email, short password), 401 for every credential mismatch | probe |
| Recovery | Re-submit with correct credentials; there is no lockout, no attempt counter and no rate limit anywhere in the code | `app.py:32-37` |
| Timing | Median 26.17 ms with a valid password and 28.33 ms with a wrong one. An unregistered email is cheaper because the hash comparison is skipped, which is the only observable asymmetry between the two failure modes | measured |
| Failure-mode detail | `verify_password` returns `False` — never raises — for a stored value without `$` or with non-hex salt, so a corrupted row cannot authenticate anyone | `security.py:9-14` |

### 4.3.4 F-004 Product Catalogue Authoring Flow

```mermaid
flowchart TD
    Start(["POST /products"]) --> Body{"Body valid?<br/>name 2-120, price gt 0,<br/>stock ge 0"}
    Body -->|no| E422["422 detail array"]
    Body -->|yes| Spread["Product(**payload.model_dump())<br/>client cannot set id"]
    Spread --> Insert["INSERT INTO products<br/>name, price, stock"]
    Insert --> Commit["db.commit()"]
    Commit -->|"raises"| E500["500 Internal Server Error"]
    Commit -->|ok| Refresh["db.refresh product"]
    Refresh --> Ok(["201 Created<br/>ORM row serialisation"])
    E422 --> End(["Response returned"])
    E500 --> End
    Ok --> End
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | `{name, price, stock}` body reaches the handler | `app.py:44`, `schemas.py:8-11` |
| Decision points | (1) field constraints, (2) commit outcome. There is no duplicate-name check, no SKU uniqueness and no authorization branch | `app.py:43-47` |
| Validation rules | `price` must be strictly greater than 0 (probe: `-1` and `0` → 422 `greater_than`, `ctx.gt == 0`); `stock` must be present and `>= 0` even though the column declares `default=0`; `name` is 2–120 characters | `schemas.py:9-11`, `models.py:16`, probe |
| Persistence point | One `INSERT` into `products` committed at `app.py:46` | `app.py:46` |
| User touchpoint | Any reachable caller may write the catalogue; no role, key or check separates this from registration | `app.py:43-47` |
| Error terminals | 422, or 500 on a database failure. No 409 exists because no uniqueness rule applies to products | probe |
| Recovery | Fix the payload and re-submit; a re-submitted identical product creates a duplicate row, because the table has no uniqueness constraint | `models.py:11-16` |
| Timing | Median 6.89 ms, which is the read-only baseline plus one `INSERT`, one `COMMIT` and one post-commit `SELECT` from `refresh` | measured |

### 4.3.5 F-005 Catalogue Retrieval and Browser Browse Flow

The read path has two halves: a server route that returns every product, and a browser handler that renders the response as text.

```mermaid
flowchart TD
    subgraph BrowserLane["Browser lane (static/app.js)"]
        Click(["User clicks button#load"])
        Loading["output.textContent = Loading..."]
        Fetch["fetch /products<br/>same-origin, no headers,<br/>no credentials, no timeout"]
        OkCheck{"response.ok?"}
        Render["output.textContent =<br/>JSON.stringify(payload, null, 2)"]
        Caught["output.textContent =<br/>Unable to load products: message"]
    end
    subgraph ServiceLane["Service lane (FastAPI)"]
        RouteH["list_products<br/>app.py:39-41"]
        Session["get_db session"]
    end
    subgraph DataLane["Data lane (SQLite)"]
        Query["SELECT all FROM products<br/>ORDER BY id"]
    end

    Click --> Loading --> Fetch --> RouteH
    RouteH --> Session --> Query
    Query -->|"JSON array"| OkCheck
    OkCheck -->|yes| Render
    OkCheck -->|"no: throw HTTP status"| Caught
    Fetch -->|"network or parse rejection"| Caught
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | Click on the element with id `load`, supplied by `templates/index.html:4` | `static/app.js:1` |
| Server behaviour | `db.query(Product).order_by(Product.id).all()` — the entire table, ascending by primary key, with no pagination, filter or sort input | `app.py:39-41` |
| Decision points | (1) `response.ok`, (2) implicit JSON parse success; every other rejection lands in one `catch` | `static/app.js:6-8` |
| Rendering rule | Writes go through `textContent`, so catalogue values are inert text and are never parsed as markup | `static/app.js:7-8` |
| User touchpoints | One button, one output region. The placeholder text `Click to load products.` is replaced on first use and never restored | `templates/index.html:4` |
| Error terminals | Client-side message `Unable to load products: <message>`; for HTTP failures the message is a bare status number (`HTTP 500`), and no server body is surfaced. Server-side 422 does not apply because the route accepts no input | `static/app.js:6,8` |
| Recovery | Pressing the button again re-issues the request; there is no retry, no backoff, no abort signal and no debounce | `static/app.js:1-9` |
| Timing | Server median 2.54 ms for the query and serialisation; the browser adds one round trip and a JSON parse. No budget or timeout exists on either side | measured |
| Boundary condition | The script fails at load time if the page omits `#load`, and the page is the only producer of that id | `static/app.js:1` |

### 4.3.6 F-006 Order Placement Flow

Order placement is the system's only multi-step handler: a validation gate, two existence lookups, a price calculation, and a write.

```mermaid
flowchart TD
    Start(["POST /orders"]) --> Body{"Body valid?<br/>user_id int, product_id int,<br/>quantity int ge 1"}
    Body -->|no| E422["422 detail array"]
    Body -->|yes| Open["get_db session opened"]
    Open --> UserSel["SELECT users WHERE id = user_id"]
    UserSel --> ProdSel["SELECT products WHERE id = product_id<br/>always runs, even if user is absent"]
    ProdSel --> UserChk{"user row<br/>found?"}
    UserChk -->|no| E404u["404 User not found"]
    UserChk -->|yes| ProdChk{"product row<br/>found?"}
    ProdChk -->|no| E404p["404 Product not found"]
    ProdChk -->|yes| Calc["total = round(product.price * quantity, 2)<br/>price read from the row"]
    Calc --> Insert["INSERT INTO orders<br/>user_id, product_id, quantity, total"]
    Insert --> Commit["db.commit()"]
    Commit -->|raises| E500["500 Internal Server Error"]
    Commit -->|ok| Refresh["db.refresh order"]
    Refresh --> Ok(["201 Created<br/>id, user_id, product_id, quantity, total"])
    E422 --> End(["Response returned"])
    E404u --> End
    E404p --> End
    E500 --> End
    Ok --> End
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | `{user_id, product_id, quantity}` body reaches the handler | `app.py:50`, `schemas.py:13-16` |
| Decision points | (1) field constraints, (2) user exists, (3) product exists, (4) commit outcome | `schemas.py:16`, `app.py:53-54`, `app.py:57` |
| Ordering nuance | Both `SELECT`s execute before either check, so a request naming a missing user and a missing product still performs two queries and reports the user 404 first | `app.py:51-54` |
| Price authority | The total is computed from the stored `products.price`, never from the request; a request carrying an extra `"total": 0.01` was accepted and ignored, producing 49.99 for quantity 1 | `app.py:56`, probe |
| Absent inventory rule | `stock` is not read, compared or decremented — a two-unit order against `stock: 1` succeeded and left `stock` at 1 | `app.py:52-56`, probe |
| Quantity rule | `quantity` must be an integer `>= 1` (probe: `0` → 422 `greater_than_equal`); there is no upper bound and no relationship to stock | `schemas.py:16`, probe |
| Persistence point | One `INSERT` into `orders` committed at `app.py:57` | `app.py:57` |
| User touchpoint | The caller supplies `user_id`; no credential is presented, so an order can be created on behalf of any registered user | `app.py:49-58` |
| Error terminals | 422, 404 `User not found`, 404 `Product not found`, 500 on a database failure | probe |
| Recovery | A 404 is recoverable by creating the missing row first; nothing rolls back because nothing was written before the failure | trace, section 4.6.4 |
| Timing | Median 7.45 ms: two indexed lookups, in-process arithmetic, one `INSERT`, one `COMMIT` and one `refresh` `SELECT` | measured |

### 4.3.7 F-007 Order Retrieval Flow

```mermaid
flowchart TD
    Start(["GET /orders/{order_id}"]) --> Coerce{"Path value parses<br/>as int?"}
    Coerce -->|no| E422["422 int_parsing<br/>handler never runs"]
    Coerce -->|yes| Open["get_db session opened"]
    Open --> Sel["SELECT orders WHERE id = order_id"]
    Sel --> Found{"row found?"}
    Found -->|no| E404["404 Order not found"]
    Found -->|yes| AuthNote["no ownership or credential check"]
    AuthNote --> Ok(["200 order JSON"])
    E422 --> End(["Response returned"])
    E404 --> End
    Ok --> End
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | Integer path segment accepted | `app.py:61` |
| Decision points | (1) path coercion, (2) row exists. There is no authorization branch, so the diagram's only "identity" step is the absence of one | probe, `app.py:60-64` |
| Idempotence | Repeated reads return the same body and change nothing; the read transaction is rolled back at session close | trace, section 4.6.4 |
| Error terminals | 422 for a non-integer id (`GET /orders/abc`), 404 `Order not found` for `0` or any unused id | probe |
| Recovery | None needed — a 404 is the terminal state for an identifier that never existed; order ids are never reused because SQLite assigns increasing rowids and no delete path exists | `models.py:20` |
| Timing | Median 2.79 ms: one primary-key lookup with no join, because `models.py` declares no `relationship()` | measured |

### 4.3.8 Presentation and Operational Flows (F-008, F-009)

```mermaid
flowchart TD
    subgraph BrowserLane["Browser lane"]
        Nav(["GET /"])
        Asset(["GET /static/app.js"])
    end
    subgraph ServiceLane["Service lane"]
        HomeH["home: TemplateResponse index.html<br/>app.py:16-18"]
        Mount["StaticFiles mount /static<br/>app.py:13"]
        HealthH["health: return status ok<br/>app.py:20-22"]
    end
    subgraph DiskLane["Filesystem"]
        Tpl["templates/index.html<br/>5 lines, no Jinja expressions"]
        Js["static/app.js<br/>447 bytes"]
    end
    Prober["Operator or orchestrator"] --> HealthH

    Nav --> HomeH --> Tpl
    HomeH -->|"template missing or unreadable"| E500["500 Internal Server Error"]
    Asset --> Mount --> Js
    HealthH -->|"200 status ok"| Prober
```

| Flow attribute | Observed behaviour | Evidence |
|---|---|---|
| Start | Browser navigation or operator probe | `templates/index.html:4`, `Dockerfile:6` |
| Page rendering | The template contains no Jinja2 expression, tag or placeholder, so every request renders identical bytes; the handler supplies only `{"request": request}` | `app.py:14-18`, `templates/index.html:1-5` |
| Static delivery | `GET /static/app.js` returns 200 with the file's 447 bytes; `StaticFiles` adds `etag` and `last-modified` validators but no `Cache-Control` | probe |
| Liveness | `{"status": "ok"}` from a handler with no dependency, so it stays green while the database is unreachable or `templates/` is missing | `app.py:20-22`, probe |
| User touchpoints | One heading, one descriptive sentence, one button, one `<pre>` region; no navigation, no stylesheet, no form | `templates/index.html:3-4` |
| Error terminals | 500 `Internal Server Error` when the template cannot be found; the static mount's own 404 for an unknown asset path | probe |
| Timing | `GET /` median 1.75 ms and `GET /health` median 1.60 ms — the two cheapest flows, since neither opens a session | measured |
| Operational gap | Liveness means "the process answers HTTP", not "the data layer works"; no route reports database reachability | `app.py:20-22` |

### 4.3.9 Consolidated Flow Facts

| Feature | Start | Success end | Error terminals | Persists | Measured median |
|---|---|---|---|---|---|
| F-001 Registration | `POST /users` | 201 `{id, name, email}` | 422, 409, 500 (race) | `users` INSERT | 43.03 ms |
| F-003 Login | `POST /login` | 200 `{message, user_id}` | 422, 401 | nothing | 26.17 ms (valid), 28.33 ms (wrong password) |
| F-004 Catalogue authoring | `POST /products` | 201 product row | 422, 500 | `products` INSERT | 6.89 ms |
| F-005 Catalogue retrieval | `GET /products` or `#load` click | 200 array, rendered JSON | client-side error text | nothing | 2.54 ms |
| F-006 Order placement | `POST /orders` | 201 order row | 422, 404 user, 404 product, 500 | `orders` INSERT | 7.45 ms |
| F-007 Order retrieval | `GET /orders/{id}` | 200 order row | 422, 404 | nothing | 2.79 ms |
| F-008 Landing page | `GET /` or `/static/*` | 200 HTML or asset | 500, 404 asset | nothing | 1.75 ms |
| F-009 Liveness | `GET /health` | 200 `{"status":"ok"}` | none | nothing | 1.60 ms |

No flow in this table has a repository-defined latency, throughput, availability or recovery target: every timing figure is a measurement of work performed, not a commitment. Section 4.8 records what each figure is composed of.

## 4.4 Integration Workflows

The application integrates with nothing outside its own process boundary. It makes no outbound network call, resolves no identity provider, publishes no event and consumes no queue; a search of every tracked file for broker and client libraries (`redis`, `celery`, `kafka`, `rabbit`, `sqs`, `boto`, `requests`, `httpx` outside the test dependency) returns no usage in application code, and the only client-side request in the repository is the browser's same-origin `fetch("/products")` (`static/app.js:5`). What remains to document is therefore the internal data flow across the five seams listed in section 1.2, and the ordering of interactions within a single request.

### 4.4.1 Data Flow Between Systems

One request transforms a value four times: JSON bytes into a validated model, a model into an ORM entity, an entity into bound SQL parameters, and a row back into JSON.

```mermaid
flowchart LR
    subgraph Untrusted["Untrusted zone (network)"]
        Client["API client<br/>JSON body"]
        Browser["Browser<br/>fetch /products"]
    end
    subgraph Process["Service process (trust boundary at Pydantic)"]
        Http["Starlette request parsing"]
        Model["Pydantic model<br/>UserCreate / ProductCreate / OrderCreate"]
        Handler["Handler body<br/>app.py"]
        Orm["SQLAlchemy entity<br/>User / Product / Order"]
        Encoder["FastAPI default JSON encoder"]
    end
    subgraph Store["File zone"]
        File[("shop.db<br/>tables users, products, orders")]
    end

    Client -->|"raw bytes"| Http
    Browser -->|"GET"| Http
    Http -->|"422 if invalid"| Client
    Http --> Model -->|"typed, constrained values"| Handler
    Handler -->|"queries and writes"| Orm
    Orm -->|"bound parameters (?, ?, ?)"| File
    File -->|"row tuples"| Orm
    Handler --> Encoder
    Encoder -->|"JSON response"| Client
    Encoder -->|"JSON response"| Browser
```

| Crossing | Direction | Representation change | Control applied at the crossing | Evidence |
|---|---|---|---|---|
| API client → service | Inbound over TCP 8000 | JSON text → Pydantic model | Four routes declare a body model; a violation returns 422 before a session exists | `app.py:25,33,44,50`, `schemas.py:3-16` |
| Browser → service (page) | Inbound | HTTP GET → template render | No input is read; the template has no placeholders | `app.py:16-18`, `templates/index.html:1-5` |
| Browser → service (asset) | Inbound | URL path → file lookup under `static/` | `StaticFiles` resolves the path; no application code runs | `app.py:13`, probe (200, 447 bytes) |
| Browser → service (data) | Inbound | `GET /products` → JSON array | None; the route accepts no parameters | `app.py:39-41`, `static/app.js:5` |
| Service → SQLite | Outbound, in-process | ORM entity → SQL with bound parameters | No string interpolation of client values; the trace shows `VALUES (?, ?, ?)` with a parameter tuple | trace, `app.py:45,55-56` |
| SQLite → service | Inbound | Row tuples → ORM instances | Column types coerced by SQLAlchemy; no post-read validation | trace, `models.py:5-24` |
| Service → client | Outbound | ORM instance → JSON | No `response_model`, so the encoder emits every loaded column | `app.py:30,41,47,58,64` |
| Operator → service | Inbound | HTTP GET → constant JSON | None | `app.py:20-22` |
| Browser → CDN (documentation only) | Outbound, browser-side | `/docs` HTML references `cdn.jsdelivr.net` and `fastapi.tiangolo.com` assets | None | probe of `/docs` |

Two properties of this flow matter for anyone extending it. First, **validation happens only on the inbound edge**: nothing validates what comes back out, so an unexpected column reaches the client unchanged. Second, **the trust boundary is inside the process**: a value is untrusted until Pydantic accepts it, and thereafter it is used directly as a SQL parameter and as a response field.

### 4.4.2 API Interaction Sequence Diagrams

The first sequence covers identity acquisition and shows why login cannot serve as a session: the successful response is a message and an id, nothing more.

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant V as FastAPI layer
    participant H as Handler (app.py)
    participant S as security.py
    participant D as Session (get_db)
    participant Q as SQLite shop.db

    C->>V: POST /users {name, email, password}
    alt constraint violated
        V-->>C: 422 detail array, no session opened
    else valid body
        V->>D: SessionLocal()
        V->>H: create_user(payload, db)
        H->>D: query(User).filter(User.email == payload.email)
        D->>Q: SELECT users
        alt email already present
            H-->>C: 409 Email already registered
        else email free
            H->>S: hash_password(password)
            S-->>H: salt_hex $ digest_hex (PBKDF2 x120000)
            H->>D: add, commit
            D->>Q: INSERT users, COMMIT
            H->>D: refresh(user)
            D->>Q: SELECT users by id
            H-->>C: 201 {id, name, email}
        end
        Note over D,Q: get_db finally closes the session
    end
    C->>V: POST /login {name, email, password}
    V->>H: login(payload, db)
    H->>D: query(User).filter(User.email == payload.email)
    D->>Q: SELECT users
    alt unknown email
        H-->>C: 401 Invalid credentials, no hashing
    else known email
        H->>S: verify_password(password, user.password_hash)
        S-->>H: True or False
        alt False
            H-->>C: 401 Invalid credentials
        else True
            H-->>C: 200 {message, user_id}
        end
    end
```

The second sequence pairs the browser's read path with the API client's write path, and shows that the two share only the `products` table — no session, credential or identifier passes between them.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (app.js)
    participant C as API client
    participant H as Handlers (app.py)
    participant D as Session (get_db)
    participant Q as SQLite shop.db

    B->>H: GET /products (same-origin fetch)
    H->>D: query(Product).order_by(Product.id)
    D->>Q: SELECT products
    H-->>B: 200 JSON array
    alt response.ok
        B->>B: textContent = JSON.stringify(payload, null, 2)
    else non-2xx or parse failure
        B->>B: textContent = Unable to load products message
    end
    Note over B,C: no session, token or cookie is carried between the two flows
    C->>H: POST /orders {user_id, product_id, quantity}
    H->>D: query(User) by id
    D->>Q: SELECT users
    H->>D: query(Product) by id
    D->>Q: SELECT products
    alt user or product absent
        H-->>C: 404 User not found or Product not found
    else both present
        H->>H: total = round(product.price * quantity, 2)
        H->>D: add, commit
        D->>Q: INSERT orders, COMMIT
        H->>D: refresh(order)
        H-->>C: 201 order JSON
    end
    C->>H: GET /orders/{order_id}
    H->>D: query(Order) by id
    D->>Q: SELECT orders
    alt row absent
        H-->>C: 404 Order not found
    else row present
        H-->>C: 200 order JSON
    end
```

| Sequence | Message count (happy path) | Database statements | Interval that carries no state | Evidence |
|---|---|---|---|---|
| Registration and login | 4 request/response pairs plus 2 internal `security.py` calls | 1 `SELECT` + 1 `INSERT` + 1 refresh `SELECT` for registration; 1 `SELECT` for login | Between the 201 and the login request, the only artefact is the `id` the client stores itself | `app.py:24-37`, trace |
| Browse, order, read | 3 request/response pairs plus 2 internal DOM writes | 1 `SELECT` for the browse; 2 `SELECT`s + 1 `INSERT` + 1 refresh `SELECT` for the order; 1 `SELECT` for the read | The browser's browse and the client's order are independent; neither shares the other's identifiers | `static/app.js:1-9`, `app.py:39-64`, trace |

### 4.4.3 Event Processing and Batch Sequences

**Event processing does not exist in this system.** There is no producer, consumer, subscriber, webhook, outbox, dead-letter path or scheduler: no handler enqueues work, no route is triggered by anything other than an inbound HTTP request, and no background task is registered. Consequently there is no asynchronous flow to diagram — the closest analogue is the synchronous request/response chain in section 4.2.2, which completes entirely within the request that triggers it.

**Two batch-style sequences do exist**, neither of them part of the serving path:

1. **The test run.** `python -m pytest` collects two modules, each of which constructs `TestClient(app)` at import; the import itself runs `create_all` against the working directory's `shop.db`. The three tests then execute in sequence in one process against that same file, with no fixture, teardown or transaction rollback, so the run's side effects accumulate.
2. **The container build.** Seven ordered instructions, with `requirements.txt` copied before the source so the dependency layer is reused when only source changes.

```mermaid
flowchart TD
    Start(["python -m pytest"]) --> Collect["Collection imports tests/test_api.py and tests/test_e2e.py<br/>each does from app import app"]
    Collect --> Import["Module import of app.py<br/>create_all runs against ./shop.db"]
    Import --> T1["test_health: GET /health, exact body equality"]
    T1 --> T2["test_product_validation: POST /products price -1, expects 422"]
    T2 --> T3["test_customer_purchase_workflow<br/>register, login, create product, order, read order"]
    T3 --> Rows["rows accumulate in the real shop.db<br/>no fixture, no teardown, no isolation"]
    Rows --> Done(["suite exits 0 or 1"])
```

| Sequence | Ordering guarantee | State carried across steps | Evidence |
|---|---|---|---|
| Test run | File order as collected, then definition order within each module; no parallelism, no randomisation | One real `shop.db` shared by every test; repeatability comes only from the random buyer email | `tests/test_api.py:1-11`, `tests/test_e2e.py:5-19` |
| Container build | Source order of the `Dockerfile`; layer cache keyed on the copied files | Installed site-packages inherited by the run layer | `Dockerfile:1-7` |
| Scheduled or recurring work | None — no cron, scheduler, timer or worker process exists | N/A | absence in every tracked file |


## 4.5 Validation Rules and Checkpoints

Validation in this system happens in exactly one place — the Pydantic models in `schemas.py` — plus two existential lookups inside `create_order` and one uniqueness pre-check inside `create_user`. Authorization happens nowhere. This section records both what is enforced and, with equal precision, where no checkpoint exists.

### 4.5.1 Business Rules at Each Step

| Step | Business rule | Where enforced | Violation response | Evidence |
|---|---|---|---|---|
| Registration | Email must be syntactically valid | Pydantic `EmailStr` | 422 `value_error` on `body.email` | `schemas.py:5` |
| Registration | Password length 8–128; this is the entire password policy | Pydantic `min_length`/`max_length` | 422 `string_too_short` / `string_too_long` | `schemas.py:6` |
| Registration | Display name 2–80 characters | Pydantic plus `String(80)` column | 422 `string_too_short` | `schemas.py:4`, `models.py:7` |
| Registration | One account per email address | Application pre-check, then the `unique=True` index | 409 `Email already registered`; 500 if the pre-check is raced | `app.py:26-27`, `models.py:8` |
| Login | Credentials must match | `verify_password` over PBKDF2 digest | 401 `Invalid credentials` | `app.py:35-36` |
| Login | Body must carry `name` as well | Reuse of `UserCreate` as the login model | 422 `missing` on `body.name` | `app.py:33`, probe |
| Catalogue authoring | Price strictly greater than zero | Pydantic `Field(gt=0)` | 422 `greater_than`, `ctx.gt == 0` | `schemas.py:10`, probe |
| Catalogue authoring | Stock non-negative and explicitly supplied | Pydantic `Field(ge=0)`, required field | 422 `greater_than_equal` / `missing` | `schemas.py:11`, probe |
| Catalogue authoring | Product name 2–120 characters | Pydantic | 422 `string_too_short` / `string_too_long` | `schemas.py:9` |
| Order placement | Quantity is an integer of at least 1 | Pydantic `Field(ge=1)` | 422 `greater_than_equal`, `ctx.ge == 1` | `schemas.py:16`, probe |
| Order placement | Referenced buyer must exist | Handler lookup | 404 `User not found` | `app.py:51,53` |
| Order placement | Referenced product must exist | Handler lookup | 404 `Product not found` | `app.py:52,54` |
| Order placement | Total is derived from the catalogue price, rounded to two decimals | Handler arithmetic | None — client-supplied `total` is not part of the model and is ignored | `app.py:56`, probe |
| Order retrieval | Identifier must be an integer and must exist | Path coercion, then lookup | 422 `int_parsing`; 404 `Order not found` | `app.py:61-63`, probe |

Two rules a storefront would normally carry are absent, and their absence is observable rather than inferred: **no rule relates `quantity` to `stock`** (an order for two units of a product with `stock: 1` returned 201 and left stock at 1), and **no rule restricts who may write the catalogue** (`POST /products` has no guard at all).

### 4.5.2 Data Validation Requirements

| Requirement | Behaviour | Evidence |
|---|---|---|
| Where validation runs | In the framework layer, before the handler body and before a session is opened | `app.py:25,33,44,50`; probe (422 responses open no session) |
| Envelope | Pydantic v2's `detail` array: `[{type, loc, msg, input, ctx}]`. `msg` and `ctx` text come from the library, so only `status_code` is a stable contract | probe, e.g. `{"type":"greater_than","loc":["body","price"],"ctx":{"gt":0.0}}` |
| Type coercion | Lax mode is in force: `"9.99"` is accepted as `price`, `"3"` as `stock`, `"1"`/`"2"` as `user_id`/`quantity` and echoed as numbers | probe |
| Unknown fields | Silently dropped, not rejected: an extra `"sku"` on a product and an extra `"total"` on an order were both ignored and the request succeeded with 201 | probe |
| Email normalisation | The domain is lower-cased by `EmailStr` while the local part keeps its case, and uniqueness is therefore case-sensitive on the local part: `Case-9df5cf@Example.com` and its upper-cased twin both registered successfully | probe, `schemas.py:5` |
| Response validation | None — no handler declares `response_model`, so no field is checked, coerced or filtered on the way out | `app.py:16-64` |
| Column length enforcement | Not performed by the datastore: a 300-character name inserted directly was stored unchanged despite `String(120)`. Only the Pydantic bound protects the column | probe, `models.py:14` |
| Referential integrity | Not enforced by the datastore: `PRAGMA foreign_keys` reads `0` and an `orders` row referencing non-existent `users.id`/`products.id` was accepted. The handler's two lookups are the only protection | probe; `models.py:21-22`; consistent with section 3.5.3 |
| Boundary of trust | A value is untrusted until Pydantic accepts it; after acceptance it is used directly as a SQL bind parameter and as a response field | section 4.4.1 |

### 4.5.3 Authorization Checkpoints

The checkpoint map below shows every guard the request path actually applies. Nothing on the right-hand side of a route is a guard against an unauthorized caller; the dotted edges mark the guards that do not exist.

```mermaid
flowchart TD
    subgraph Routes["Route entry points"]
        R1["POST /users"]
        R2["POST /login"]
        R3["POST /products"]
        R4["POST /orders"]
        R5["GET /orders/{order_id}"]
        R6["GET /products"]
    end
    subgraph Checks["Checkpoints actually applied"]
        V1["UserCreate constraints<br/>schemas.py:3-6"]
        V2["ProductCreate constraints<br/>schemas.py:8-11"]
        V3["OrderCreate constraints<br/>schemas.py:13-16"]
        U1["email uniqueness pre-check<br/>app.py:26"]
        E1["user exists, 404<br/>app.py:53"]
        E2["product exists, 404<br/>app.py:54"]
        E3["order exists, 404<br/>app.py:63"]
        P1["path int coercion<br/>app.py:61"]
    end
    NoAuth1["no authentication"]
    NoAuth2["no authorization"]
    NoInv["no inventory check"]
    NoPage["no pagination or auth"]

    R1 --> V1 --> U1
    R1 -.-> NoAuth1
    R2 --> V1
    R2 -.-> NoAuth1
    R3 --> V2
    R3 -.-> NoAuth2
    R4 --> V3 --> E1 --> E2
    R4 -.-> NoAuth2
    R4 -.-> NoInv
    R5 --> P1 --> E3
    R5 -.-> NoAuth2
    R6 --> NoPage
```

| Checkpoint | Present? | Observed behaviour | Evidence |
|---|---|---|---|
| Authentication of the caller | No | No handler reads a credential, header, cookie or dependency carrying identity; `POST /login` issues neither token nor session | `app.py:16-64`, probe |
| Authorization on order creation | No | `user_id` is taken from the body and trusted, so an order can be created on behalf of any registered user | `app.py:51`, `schemas.py:14` |
| Ownership on order read | No | An unauthenticated request for an existing order returned 200 with the full body; no comparison against any caller exists | `app.py:60-64`, probe |
| Role separation for catalogue writes | No | The `users` table has no role or admin column, and `POST /products` is unguarded | `models.py:4-9`, `app.py:43-47` |
| Inventory guard | No | `stock` is neither read nor decremented by `create_order` | `app.py:52-56`, probe |
| Rate limiting, lockout, brute-force throttling | No | Nothing counts attempts; `POST /login` can be retried without limit | `app.py:32-37` |
| Audit trail | No | No request log, no actor recorded on any row, no timestamp column on any table | `models.py:5-24` |

The practical consequence: the only identity signal in the system is a `user_id` a client supplies about itself. Any caller who can reach the port can create catalogue rows, read any order, and place orders for any buyer, which is consistent with the gap recorded in sections 1.3.2 and 2.4.4 and is not mitigated anywhere in the flow.

### 4.5.4 Regulatory and Compliance Checks

The repository declares no compliance regime — no privacy notice, no terms, no data-retention rule, no consent capture, no audit requirement, no data-processing annotation in any file. Compliance-relevant behaviour therefore consists only of the side effects the implementation happens to produce:

| Concern | What the implementation does | What it does not do | Evidence |
|---|---|---|---|
| Credential confidentiality | Stores a salted PBKDF2-HMAC-SHA256 digest (16-byte random salt, 120,000 iterations) and never returns the column | No algorithm identifier in the stored value, no pepper, no work-factor configuration, no rehash-on-login path | `security.py:3-14`, `app.py:30` |
| Personal data minimisation | The `users` table holds exactly `name`, `email` and the digest; the registration response projects only `id`, `name`, `email` | No purpose limitation, consent record, deletion path or export path; no request can delete a user | `models.py:4-9`, `app.py:30` |
| Data-at-rest protection | None — `shop.db` is a plain file with no encryption, in a container that runs as root | No volume encryption, no file-permission hardening, no `VOLUME` declaration | `database.py:4`, `Dockerfile:1-7` |
| Retention and erasure | Data persists as long as the container filesystem does; there is no delete operation on any entity | No retention window, no purge, no tombstone | `models.py:5-24` |
| Monetary accounting | Totals are `Float` rounded with `round(..., 2)` | No decimal type, currency, tax or rounding policy that a financial control could cite | `models.py:15,24`, `app.py:56` |
| Access logging for investigations | Nothing is logged; no timestamp exists on any row | No audit trail that could answer who created an order | absence in every tracked file |
| Transport security | Nothing in the repository terminates or requires TLS; the container serves plain HTTP on 8000 | No redirect, no HSTS, no trusted-proxy handling | `Dockerfile:7` |

Consequently, no regulatory checkpoint exists anywhere in the flows of section 4.3. An adopter who needs one — for example an audit entry on order creation, or a record that a password was rehashed — must add it, and the natural insertion points are the `db.commit()` sites at `app.py:29`, `app.py:46` and `app.py:57`.


## 4.6 State Management

State in this system is either a row in `shop.db` or a request-scoped SQLAlchemy session. There is no in-memory application state, no cache tier and no cross-request object graph: the only value that survives a request is what was committed to the database file.

### 4.6.1 Entity State Transitions

All three entities share the same shape of lifecycle — created once, never updated, never deleted — because no handler issues an `UPDATE` or a `DELETE` and no model declares a status, timestamp or soft-delete column.

```mermaid
stateDiagram-v2
    direction LR
    state "users" as Users {
        [*] --> NoUser
        NoUser --> UserRow: POST /users 201, INSERT and COMMIT
        UserRow --> UserRow: read by login or by order lookup
        UserRow --> [*]: no update or delete path
    }
    state "products" as Products {
        [*] --> NoProduct
        NoProduct --> ProductRow: POST /products 201, INSERT and COMMIT
        ProductRow --> ProductRow: listed by GET /products, priced by POST /orders
        ProductRow --> [*]: no update or delete path
    }
    state "orders" as Orders {
        [*] --> NoOrder
        NoOrder --> OrderRow: POST /orders 201, INSERT and COMMIT
        OrderRow --> OrderRow: read by GET /orders/id
        OrderRow --> [*]: no status, cancel or delete path
    }
```

| Entity | States | Transitions | Terminal behaviour | Evidence |
|---|---|---|---|---|
| `users` row | absent → present | Exactly one: the `INSERT` at registration | No password change, no profile edit, no deletion; the row is immutable after creation | `app.py:24-30`, `models.py:4-9` |
| `products` row | absent → present | Exactly one: the `INSERT` at authoring | `stock` is never decremented or incremented, so it is fixed at its created value; price cannot be changed | `app.py:43-47`, `models.py:11-16`, probe |
| `orders` row | absent → present | Exactly one: the `INSERT` at placement | No `status`, `cancelled`, `shipped` or timestamp column exists, so an order has no lifecycle beyond existence | `app.py:49-58`, `models.py:18-24` |
| Buyer session (client-side) | none | None — login issues no state | The `user_id` returned by login or registration is the client's own bookkeeping; the server holds nothing | `app.py:32-37`, probe |

Because every entity is append-only, the transitions that normally complicate a storefront — reserving then releasing stock, cancelling an order, editing a price — have no representation in the model and no code path.

The second state machine governs the session, and it is the one that actually changes during a request.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> SessionOpen: get_db yields SessionLocal()
    SessionOpen --> TxActive: first statement autobegins
    TxActive --> TxActive: further SELECT or INSERT in the same handler
    TxActive --> Committed: db.commit() in a write handler
    Committed --> TxActive: db.refresh() opens a new transaction
    TxActive --> Closed: read path, rollback on close
    Committed --> Closed: db.close() in finally
    TxActive --> Closed: exception inside commit, rollback then raise
    Closed --> [*]
```

| Session state | What moved it there | What ends it | Evidence |
|---|---|---|---|
| `SessionOpen` | `get_db` calling `SessionLocal()` (no connection consumed yet — `create_engine` and the factory are lazy) | The first query or write, which begins a transaction implicitly | `database.py:8-13`, `database.py:5` |
| `TxActive` | SQLAlchemy's autobegin on the first statement | `commit()` on a write path, or session close on a read path | trace |
| `Committed` | `db.commit()` in `create_user`, `create_product` or `create_order` | The following `db.refresh(...)`, which starts a fresh transaction | `app.py:29,46,57` |
| `Closed` | `db.close()` in the `finally` of `get_db`, on every path | — | `database.py:12-13` |
| Failed (rolled back) | An exception raised by `commit()` — SQLAlchemy rolls the transaction back and re-raises | Session close in `finally` | trace: `INSERT` → `ROLLBACK` → `IntegrityError` |

### 4.6.2 Data Persistence Points

| Point | When it fires | What it writes | Durability consequence | Evidence |
|---|---|---|---|---|
| Schema bootstrap | Once per process, at import | `CREATE TABLE` for `users`, `products`, `orders` plus four indexes, if absent | A model change never alters an existing file; `create_all` creates only what is missing | `app.py:11` |
| Registration commit | Inside `POST /users` | One `users` row with `name`, `email`, `password_hash` | Durable before the response is serialised; a later failure in the same request cannot undo it because there is nothing after it | `app.py:29` |
| Catalogue commit | Inside `POST /products` | One `products` row | Same as above | `app.py:46` |
| Order commit | Inside `POST /orders` | One `orders` row with the computed `total` | Same as above | `app.py:57` |
| Post-commit read | Immediately after each commit | None — reads back the row so the response carries the database-assigned `id` | Costs a second transaction per write and is the reason 201 bodies contain `id` | `app.py:29,46,57` |
| Session close | End of every data-bearing request | A rollback of any transaction still open | Read paths leave nothing behind; nothing is ever committed implicitly because `autocommit=False` | `database.py:5,12-13` |

No flow has a second persistence point after its first, so there is no partial-write scenario within a single request: a request either commits exactly one row or writes nothing. Across requests there is no compensation either — a failed order leaves the earlier product row committed, and a failed registration step leaves no trace at all.

### 4.6.3 Caching Requirements

| Layer | Present? | Observed behaviour | Evidence |
|---|---|---|---|
| Application cache (Redis, Memcached, in-process dict) | No | No cache client appears in `requirements.txt` and no module holds a shared dictionary or `lru_cache` | `requirements.txt:1-7`, absence in source |
| HTTP caching on JSON routes | No | `GET /products` responds with only `content-length` and `content-type` — no `Cache-Control`, `ETag` or `Last-Modified` | probe |
| HTTP caching on the HTML page | No | `GET /` responds with only `content-length` and `content-type` | probe |
| Validators on the static asset | Emitted by the framework, not configured | `GET /static/app.js` returns `etag: "3bd667dbf103099d09377eebb6eff5a5"` and a `last-modified` header, with no `Cache-Control`. Section 3.5.4 records that the repository sets no caching headers; the distinction is that `StaticFiles` adds conditional-request validators itself while the application configures nothing | probe, `app.py:13` |
| ORM identity map | Per request only | Each request gets a fresh session and `get_db` closes it, so the identity map is discarded at request end; no `expire_on_commit` override exists, so `refresh` is required to read committed values | `database.py:8-13`, `app.py:29,46,57` |
| Database page cache | Yes, SQLite default | 2 MiB `cache_size`, the only caching layer in the system (section 3.5.4) | `database.py:4` |
| Invalidation logic | Not needed and not present | Nothing caches a derived value, so there is nothing to invalidate | N/A |

The practical requirement for an adopter is the inverse of a caching requirement: because every route reads through to SQLite and every write commits immediately, a second process pointed at the same file sees changes on its next query, and no cache coherence problem exists — at the cost of paying the full query cost per request.

### 4.6.4 Transaction Boundaries

The boundaries were captured with SQLAlchemy statement logging rather than inferred from the source, because the interesting detail is what the session does on its own.

| Request type | Statement sequence observed | Boundary | Evidence |
|---|---|---|---|
| Read (`GET /products`, `GET /orders/{id}`) | `BEGIN (implicit)` → `SELECT` → `ROLLBACK` | A transaction is opened by the first query and discarded at session close; nothing is committed | trace |
| Write (`POST /users`, `/products`, `/orders`) | `BEGIN (implicit)` → `SELECT`s → `INSERT` → `COMMIT` → `BEGIN (implicit)` → refresh `SELECT` → `ROLLBACK` | One committed transaction carrying every statement the handler issued, then a second short transaction for the refresh that is rolled back at close | trace |
| Failed write | `BEGIN (implicit)` → `INSERT` → `ROLLBACK` → exception to caller | The failed transaction is rolled back by SQLAlchemy, not by application code | trace |

Three consequences follow, and they matter more than the mechanics:

1. **The existence checks and the insert share one transaction.** For `POST /orders` the trace shows a single `BEGIN` before the user `SELECT` and a `COMMIT` after the `INSERT INTO orders`, so the two lookups and the write execute inside one SQLAlchemy transaction. Section 3.5.3 describes the checks as separate statements from the insert with no transaction spanning them; the trace refines that: they are separate *statements* but they are enclosed in one transaction, and that transaction is deferred — SQLite takes no write lock until the `INSERT` — with no isolation level configured, so the envelope offers little protection against a concurrent change between the lookups and the write.
2. **There is no explicit rollback and no explicit transaction control anywhere.** No `db.rollback()`, no `begin()`, no `with db.begin()` and no `isolation_level` argument exists in the tracked files; the only rollbacks in the traces are the ones SQLAlchemy performs on its own — on commit failure and on close.
3. **Transactions never span requests.** `get_db` creates and closes one session per request, so no handler can see another request's uncommitted state, and no unit of work can include two HTTP calls. The registration uniqueness race documented in section 4.3.2 follows directly: the pre-check and the insert are in one transaction, but the transaction begins after the competing request has already read, so the index violation surfaces as an unhandled 500.


## 4.7 Error Handling Flows

Error handling in this system is thin by construction: the only deliberate error type is `HTTPException` with a fixed literal, nothing is caught anywhere in application code, and no middleware or exception handler is registered. That produces a small, fully enumerable set of terminals — which is what makes the flows below complete rather than representative.

### 4.7.1 Global Error Handling Flowchart

```mermaid
flowchart TD
    Req(["Any HTTP request"]) --> Route{"Path declared?"}
    Route -->|no| F404["404 Not Found (framework)"]
    Route -->|yes| Meth{"Method declared?"}
    Meth -->|no| F405["405 Method Not Allowed (framework)"]
    Meth -->|yes| Coerce{"Path param coerces?"}
    Coerce -->|no| V422["422 int_parsing"]
    Coerce -->|yes| Body{"Pydantic body valid?"}
    Body -->|no| V422b["422 detail array"]
    Body -->|yes| Handler["Handler body"]
    Handler --> Biz{"HTTPException raised?"}
    Biz -->|"401 / 404 / 409"| HErr["Status + fixed detail literal"]
    Biz -->|no| Db{"Database call raises?"}
    Db -->|"IntegrityError, OperationalError"| Unhandled["No handler, no middleware"]
    Db -->|no| Ok["200 / 201 response"]
    Unhandled --> S500["500 text/plain Internal Server Error"]
```

| Terminal | Exact body | Raised by | Reached when | Evidence |
|---|---|---|---|---|
| 200 | resource or result body | handler `return` | successful read, login, page, health | `app.py:18,22,37,41,64` |
| 201 | created row or projection | handler `return` under `status_code=201` | successful create on the three write routes | `app.py:24,43,49` |
| 401 | `{"detail": "Invalid credentials"}` | `HTTPException(401, ...)` | unknown email or failed digest comparison | `app.py:35-36` |
| 404 | `{"detail": "User not found"}` | `HTTPException(404, ...)` | order references a missing user | `app.py:53` |
| 404 | `{"detail": "Product not found"}` | `HTTPException(404, ...)` | order references a missing product | `app.py:54` |
| 404 | `{"detail": "Order not found"}` | `HTTPException(404, ...)` | order id absent, including `0` | `app.py:63` |
| 409 | `{"detail": "Email already registered"}` | `HTTPException(409, ...)` | registration pre-check finds the email | `app.py:26-27` |
| 422 | `{"detail": [{type, loc, msg, input, ctx}]}` | FastAPI validation | any failing body or path value | `schemas.py:3-16`, probe |
| 404 / 405 | `{"detail": "Not Found"}` / `{"detail": "Method Not Allowed"}` | framework routing | undeclared path; declared path with undeclared method | probe |
| 500 | `Internal Server Error` as `text/plain` | Starlette's default server-error middleware | any exception escaping a handler: an `IntegrityError` from a raced registration, an undecodable template, a failed commit | probe |

The 500 row is the important one. Because no `try/except` exists anywhere in application code, an unhandled exception does not become a JSON error with a `detail` key like every other failure — it becomes Starlette's plain-text body. A client that parses `detail` on every error will therefore fail on the one error class it cannot anticipate.

### 4.7.2 Retry Mechanisms and Fallback Processes

| Layer | Retry | Fallback | Evidence |
|---|---|---|---|
| Application code | None. No loop, no backoff, no attempt counter and no `tenacity`/`urllib3` retry configuration exists in any tracked file | None for a failed write: the request fails and the client decides what to do | absence in every tracked file |
| Database layer | None configured. `create_engine` receives only `connect_args={"check_same_thread": False}`, so no `pool_pre_ping`, no `pool_recycle` and no busy-timeout argument is set; lock contention waits on the driver's own default | None — a `SQLITE_BUSY` or an `OperationalError` propagates as a 500 | `database.py:4` |
| Browser (`static/app.js`) | None. One `fetch`, one `catch` | Yes, of a limited kind: every failure is converted into user-visible text `Unable to load products: <message>` instead of an unhandled rejection, and the page stays usable for another click | `static/app.js:4-8` |
| `verify_password` | Not applicable | Yes, and deliberately fail-closed: a malformed stored value yields `False` rather than an exception, so a corrupted row cannot authenticate anyone | `security.py:9-14` |
| Uniqueness on registration | None | The `unique=True` index is the backstop, but its violation is not converted into a 409 for the losing request | `models.py:8`, probe |

```mermaid
flowchart TD
    Click(["User clicks button#load"]) --> Loading["output.textContent = Loading..."]
    Loading --> Fetch["fetch /products"]
    Fetch --> Ok{"response.ok?"}
    Ok -->|yes| Parse{"response.json() parses?"}
    Parse -->|yes| Show["output.textContent = pretty JSON"]
    Parse -->|no| Catch["catch: output.textContent =<br/>Unable to load products: message"]
    Ok -->|no| Throw["throw new Error HTTP status"]
    Throw --> Catch
    Fetch -->|"network rejection"| Catch
    Catch --> Again(["No automatic retry<br/>user may click again"])
```

The consequence for an adopter is that every retry decision belongs to the client. Nothing in the server distinguishes a transient failure from a permanent one: a 500 caused by a raced registration looks exactly like a 500 caused by a full disk, and neither response carries a retry hint such as `Retry-After`.

### 4.7.3 Error Notification Flows

| Audience | What reaches them | Latency | Evidence |
|---|---|---|---|
| API client | The status code and, for `HTTPException` and validation failures, a JSON `detail`; for a 500, the fixed text `Internal Server Error` with no cause, stack or correlation id | Immediate, with the response | probe |
| Browser user | The sentence `Unable to load products: <message>`, where the message is a bare status number for HTTP failures or the runtime's message for network and parse failures | Immediate, on the click that failed | `static/app.js:8` |
| Operator watching the process | uvicorn's default access log line for every request, plus `ERROR: Exception in ASGI application` and a full Python traceback on stderr for each unhandled exception. Verified end-to-end against a live uvicorn process, where `GET /` returned 500 while stderr showed `jinja2.exceptions.TemplateNotFound: 'index.html' not found in search path: 'templates'` | Immediate to stderr, but only if the process's output is collected | probe with a live uvicorn server |
| Metrics, tracing, alerting | Nothing. No OpenTelemetry, Prometheus, Sentry or statsd integration exists, and no module imports `logging` | — | absence in every tracked file |
| Durable record | Nothing. No application log line, no error table, no audit row | — | absence in every tracked file |

The single notification channel for failures that are not the client's fault is the process's standard error, produced by the runtime rather than by the application. Since the shipped image sets no log configuration and declares no log driver, whether that output survives the container depends entirely on the deployment.

### 4.7.4 Recovery Procedures

```mermaid
flowchart TD
    Fail(["Unhandled exception, or a 500 response"]) --> Where{"What failed?"}
    Where -->|"template missing or unreadable"| Tpl["GET / returns 500<br/>other routes unaffected"]
    Where -->|"unique index violation on users.email"| Dup["POST /users returns 500<br/>one concurrent request won"]
    Where -->|"database locked, disk full, file unwritable"| Io["Every data route fails<br/>GET /health still 200"]
    Tpl --> Restore1["Restore templates/ on disk<br/>no restart required"]
    Dup --> Client2["Client retries; a retry after the winner<br/>returns 409"]
    Io --> Restore2["Fix filesystem or replace container"]
    Restore2 --> Data{"shop.db intact?"}
    Data -->|yes| Resume["Restart process, data preserved"]
    Data -->|"no, or schema drifted"| Reset["Delete shop.db and restart<br/>create_all rebuilds empty tables"]
    Reset --> Lost(["All prior rows lost"])
```

| Failure | Recovery the repository supports | Recovery it does not support | Evidence |
|---|---|---|---|
| Failed request of any kind | Re-issue the request; the handler is idempotent only where it writes nothing, so a re-sent `POST` creates a second row | No deduplication, no idempotency key, no request replay | `app.py:24-58` |
| Failed commit | Nothing to undo: the failed transaction is rolled back by SQLAlchemy and the session is closed | No compensating action, no outbox, no retry queue | trace |
| Missing template | Restore `templates/index.html`; the next request renders normally because nothing is cached | No fallback page and no error template | probe |
| Missing `static/` | Rebuild the image or restore the directory and restart — the process cannot start without it | No degraded mode | probe |
| Corrupted or drifted schema | Delete `shop.db` and restart; `create_all` recreates empty tables | No migration path, no backup, no export. Section 3.5.4 notes the image declares no `VOLUME`, so replacing the container discards the database regardless | `app.py:11`, `Dockerfile:1-7` |
| Stuck SQLite lock | Restart the process, which releases file locks | No busy-timeout tuning, no WAL mode, no write queue | `database.py:4` |
| Lost process | Restart; state lives only in the file, so recovery depends entirely on whether that file was on durable storage | No replication, no snapshot, no restore procedure | `database.py:4` |
| Data correction | None through the API — no `UPDATE` or `DELETE` route exists on any entity | Operators must edit `shop.db` out of band with a SQLite client | `models.py:5-24`, `app.py:16-64` |

In short: the system's entire recovery story is "re-issue, restart, or delete the database file". That is sufficient for the demonstration workload the repository targets and is the first thing an adopter must replace before holding data anyone cares about.


## 4.8 Timing and SLA Considerations

The repository defines no service-level objective. There is no latency, throughput, availability or error-budget target, no timeout argument on any call, no request deadline, no rate limit, no benchmark and no `Retry-After` header. The only operational contract it commits to is that `GET /health` returns `{"status": "ok"}` (asserted at `tests/test_api.py:7`). Everything in this section is therefore a measurement of the work each flow performs, taken on the pinned stack, offered as the baseline an adopter needs in order to set a target of their own.

### 4.8.1 Measured Cost per Flow

In-process medians over 50 iterations against `TestClient(app)`, plus single-shot wall-clock figures over real HTTP against `uvicorn` on the same host:

| Flow | In-process median | Live HTTP (single shot) | What the time is spent on | Evidence |
|---|---|---|---|---|
| `GET /health` | 1.60 ms | 0.87–1.11 ms | Constant body, no session, no database access. The first request after start measured 11 ms, which is the one-off cost of the first ASGI round trip | measured |
| `GET /` | 1.75 ms | — | Jinja2 template lookup plus a 390-byte response; no session | measured |
| `GET /static/app.js` | — | — | Static file read of 447 bytes with `etag`/`last-modified` validators | probe |
| `GET /products` | 2.54 ms | 4.51 ms | One unbounded `SELECT` over `products` ordered by primary key, plus JSON encoding of every row | measured |
| `GET /orders/{id}` | 2.79 ms | — | One primary-key lookup with no join, because no `relationship()` is declared | measured |
| `POST /products` | 6.89 ms | — | Validation, one `INSERT`, one `COMMIT`, then a second transaction for `refresh` | measured |
| `POST /orders` | 7.45 ms | — | Two indexed lookups, in-process arithmetic, one `INSERT`, one `COMMIT`, one `refresh` | measured |
| `POST /login` (valid password) | 26.17 ms | 23.80 ms | One indexed lookup plus one PBKDF2 derivation of 120,000 iterations | measured |
| `POST /login` (wrong password) | 28.33 ms | — | Same work; the digest comparison is the only difference | measured |
| `POST /login` (unknown email) | — | — | One indexed lookup only — the hash comparison is skipped, making this the cheapest credential path | `app.py:35` |
| `POST /users` (new email) | 43.03 ms | 54.08 ms | One lookup, one PBKDF2 derivation with a 16-byte salt, one `INSERT`, one `COMMIT`, one `refresh` | measured |
| `security.hash_password` / `verify_password` in isolation | 22.5 ms median | — | 120,000 PBKDF2-HMAC-SHA256 iterations plus a 16-byte `os.urandom` read; the dominant term in both credential flows | measured |

The e2e journey of section 4.3.1 therefore costs roughly 85 ms of measured handler time when the five requests run back to back in one process, of which about 70 ms is password hashing. That ratio is the single most important timing fact about this system: **the credential flows are two orders of magnitude slower than every data flow**, by design of the PBKDF2 work factor, which is a hardcoded literal rather than configuration (`security.py:5`).

### 4.8.2 Concurrency and Throughput Bounds

| Bound | Value | Set by | Evidence |
|---|---|---|---|
| Concurrent synchronous handlers | 40 | anyio's default thread limiter, which FastAPI's threadpool uses for `def` endpoints | framework default, measured `total_tokens == 40` |
| Database connections | 5 pooled plus 10 overflow = 15, 30-second checkout timeout | SQLAlchemy's default `QueuePool` for a file SQLite URL; the repository overrides nothing | measured on the live engine |
| Concurrent writers | 1 | SQLite's file locking; the repository enables no WAL mode and configures no busy timeout | `database.py:4`, section 3.5.3 |
| Password operations per second per core | ≈ 44 | Arithmetic from the measured 22.5 ms per derivation; nothing in the code limits or queues this work | measured |
| Request body size | Unbounded — no maximum is configured anywhere | No middleware, no `limit` setting | absence in every tracked file |
| Response size for `GET /products` | Unbounded — grows with the catalogue | No pagination, no `limit`/`offset` parameter | `app.py:39-41` |
| Keep-alive and idle timeouts | uvicorn defaults, because the image's command passes only `--host` and `--port` | `Dockerfile:7` | `Dockerfile:7` |

Three practical consequences follow for anyone setting an SLA against this service. First, a modest burst of login attempts consumes the threadpool: at 40 concurrent requests each holding a worker for ~25 ms, the cryptographic work alone saturates the pool before the database is touched. Second, writes serialise on the SQLite file regardless of the 15-connection pool, so extra connections add queueing rather than parallelism. Third, nothing anywhere produces a latency metric, so an SLA would have to be measured from outside — the uvicorn access log lines are the only per-request timing artefact the deployment emits.

### 4.8.3 Timing Constraints Inside Each Flow

| Flow step | Constraint | Consequence if the step is slow or stuck |
|---|---|---|
| Body validation | None; bounded by payload size, which is unbounded | A very large body is read fully before validation can reject it |
| `hash_password` / `verify_password` | Fixed 120,000 iterations; no timeout | Each attempt costs ~22.5 ms of CPU with no ceiling on how often it may be requested |
| Existence lookups in `POST /orders` | Two indexed queries, no timeout | Both run before either 404, so even a doubly-invalid request pays for two round trips (`app.py:51-54`) |
| `db.commit()` | No statement timeout; SQLite's driver-level lock wait applies | Under a write lock held elsewhere, the request blocks up to the driver's own wait, then fails as a 500 |
| Connection checkout | 30-second `QueuePool` timeout | If all 15 connections are busy, the request raises after 30 s rather than waiting indefinitely |
| Browser `fetch("/products")` | No `AbortSignal`, no `timeout`, no retry | A hung server leaves `#output` showing `Loading...` indefinitely, with no error and no recovery affordance (`static/app.js:3-5`) |
| Test run | No timeout, no isolation | A hung test blocks the suite; each run adds rows to the shared `shop.db` |


## 4.9 References

- `app.py` — the composition root and all eight handlers: the import-time `create_all`, `FastAPI(title="Shop Demo API", version="1.0.0")`, the `/static` mount and template environment (lines 11-14), and every decision point and error literal in the flows of section 4.3 (`app.py:24-64`).
- `database.py` — the engine at `sqlite:///./shop.db` with `check_same_thread=False`, the `SessionLocal` factory with `autocommit=False, autoflush=False`, and the `get_db` generator whose `finally` closes the session (lines 4-13); the basis of sections 4.6.4 and 4.8.2.
- `models.py` — the three declarative entities and their column-level constraints, including the unique-and-indexed `users.email` that backs the 409 and the race documented in section 4.3.2 (lines 5-24).
- `schemas.py` — `UserCreate`, `ProductCreate` and `OrderCreate`, the field constraints that form the whole validation envelope of section 4.5.2 (lines 3-16).
- `security.py` — `hash_password` (16-byte salt, 120,000 PBKDF2-HMAC-SHA256 iterations) and the fail-closed `verify_password` (lines 3-14).
- `static/app.js` — the browser click flow: `Loading...` state, same-origin `fetch("/products")`, the `response.ok` branch and the single catch-all error terminal (lines 1-9); source for sections 4.3.5 and 4.7.2.
- `templates/index.html` — the five-line page that supplies the `#load` and `#output` DOM contract and loads no other asset (lines 1-5).
- `tests/test_api.py` — the exact-body liveness assertion and the 422 price-validation assertion (lines 6-11).
- `tests/test_e2e.py` — the five-request buyer journey that defines the flow in section 4.3.1, including the 99.98 total assertion and the uuid-based email isolation (lines 7-19).
- `Dockerfile` — the seven-step build and the `uvicorn app:app --host 0.0.0.0 --port 8000` command that fixes the startup sequence in section 4.2.1 (lines 1-7).
- `requirements.txt` — the seven exact pins that identify the stack version every flow was verified against (lines 1-7).
- `README.md` — the single line `# PIT_7651`, the only repository-level documentation of the project's identity.
- `static/` — folder holding the single browser asset, the only client-side code in the system.
- `templates/` — folder holding the single template; its absence was probed to establish the deferred-failure mode in section 4.2.1.
- `tests/` — folder holding the two test modules that constitute the only batch sequence in section 4.4.3.
- Verification runs against the pinned stack (fastapi 0.115.12, sqlalchemy 2.0.38, pydantic 2.10.6, CPython 3.12.3, in-isolation virtual environment) that produced the probe evidence cited throughout: route-by-route request probes for every status and literal; eight-way concurrent duplicate registration (one 201, seven 500, `sqlalchemy.exc.IntegrityError UNIQUE constraint failed: users.email`); SQLAlchemy `echo=True` traces for the transaction boundaries in section 4.6.4; startup probes with `static/` and `templates/` removed; direct `PRAGMA foreign_keys` and 300-character-insert checks; a live uvicorn run that confirmed the access log and `Exception in ASGI application` traceback on stderr; and 50-iteration timing runs for section 4.8.1.
- Mermaid CLI (`mmdc`) — used to parse-check each diagram in this section against the Mermaid flowchart, state-diagram and sequence-diagram grammars.


# 5. System Architecture

## 5.1 High-Level Architecture

The system is documented here as it exists in the repository: five application modules at the repository root, two static assets, two test modules, one dependency manifest and one seven-line `Dockerfile`. There is no service mesh, no second process, no message broker and no external datastore, so the architecture below is complete rather than representative.

### 5.1.1 System Overview

**Architecture style.** Shop Demo API is a single-process, single-artefact HTTP monolith with a flat module layout and no application framework beyond FastAPI itself. One OS process (`uvicorn`, `Dockerfile:7`) hosts one ASGI application object (`app = FastAPI(title="Shop Demo API", version="1.0.0")`, `app.py:12`), which serves every operation the system offers — eight handlers across seven paths, all declared in `app.py`. Internal structure comes from module responsibility rather than from a framework: `database.py` owns persistence plumbing, `models.py` the schema, `schemas.py` the request contracts, `security.py` the credential primitives, and `app.py` is simultaneously the composition root and the entire HTTP surface. There are no routers, no service or repository classes, no dependency-injection container, no event bus and no background workers.

```mermaid
flowchart LR
    subgraph Boundary["Runtime boundary — one container, one uvicorn process, port 8000"]
        Root["app.py<br/>composition root + 8 handlers"]
        TplSvc["Jinja2Templates<br/>templates/"]
        StaticSvc["StaticFiles mount<br/>/static"]
        SessionSvc["get_db() session per request"]
        DbFile[("shop.db<br/>SQLite file")]
    end
    Browser["Browser<br/>templates/index.html + app.js"]
    ApiClient["HTTP client<br/>JSON on 7 paths"]
    DocConsumer["API consumer<br/>/openapi.json /docs /redoc"]
    Operator["Operator<br/>docker build + docker run"]

    Operator -.->|starts process| Root
    Browser -->|GET /| Root
    Browser -->|GET /static/app.js| StaticSvc
    Browser -->|fetch GET /products| Root
    ApiClient --> Root
    DocConsumer --> Root
    Root --> TplSvc
    Root --> SessionSvc
    SessionSvc --> DbFile
```

**Rationale.** No design note, comment or ADR in the repository records why this shape was chosen; the rationale is inferred from the structure and from the requirements each choice removes:

- **One process and one artefact.** The workload is eight operations over three tables with no cross-service call, so a monolith keeps every request in-process. The entire delivery pipeline is `docker build` followed by `docker run` (`Dockerfile:1-7`); the image is the only artefact and there is no orchestration, compose file or infrastructure code in the tree.
- **Import-time bootstrap instead of a startup framework.** Everything that must exist once is constructed at import in source order: the schema (`Base.metadata.create_all(bind=engine)`, `app.py:11`), the application object (`app.py:12`), the static mount (`app.py:13`) and the template environment (`app.py:14`). There is no lifespan handler, no `on_event` hook and no initialization function, which is why a bare filesystem is enough to boot the service.
- **Flat modules instead of layers.** With five application modules the dependency graph stays acyclic and inspectable by reading five imports: `security.py`, `schemas.py` and `database.py` import only third-party or standard-library modules; `models.py` imports `Base` from `database`; `app.py` imports from all four; the tests import nothing but `from app import app` (`tests/test_api.py:2`, `tests/test_e2e.py:2`).
- **Synchronous handlers.** Every handler is declared `def`, not `async def`, so FastAPI dispatches each one to the AnyIO worker thread pool rather than running it on the event loop — appropriate because all work is blocking SQLAlchemy I/O against a local file. A probe of the running application confirmed handler execution on a thread named `AnyIO worker thread`, with the default limiter at 40 tokens.
- **Zero-configuration posture.** The database URL (`database.py:4`) and the asset and template directories (`app.py:13-14`) are literals; there is no `os.environ` or `getenv` call in any tracked file and no Pydantic `BaseSettings` model. Deployment therefore requires no environment contract, at the price of no environment variability.

**Key architectural principles and patterns.**

| Principle or pattern | How it appears in the code | Evidence |
|---|---|---|
| Single composition root | One module builds the app object, mounts assets, owns the template environment, creates the schema and declares every route; state that must exist once is created once at import | `app.py:11-18` |
| One-way dependency fan-in | Imports flow only toward `database.py` and the third-party layer; no cycles, no module imports `app` except the tests | `app.py:1-9`, `models.py:2`, `tests/test_api.py:2` |
| Request-scoped resource via dependency injection | `Depends(get_db)` yields one `SessionLocal()` per request and closes it in a `finally`, so success and exception paths both release the connection | `database.py:8-13`, `app.py:25` |
| Validate at the boundary | All input constraints live in Pydantic field definitions, so an invalid payload is rejected with 422 before a handler body or a session exists; no handler declares a `response_model` | `schemas.py:3-16`, `app.py:16-64` |
| Explicit write protocol | `autocommit=False` and `autoflush=False` force each write to be `add` → `commit` → `refresh`, so the response carries the database-assigned `id` | `database.py:5`, `app.py:29,46,57` |
| Server-side authority over money | The order total derives from the catalogue row, not the request: `total=round(product.price * payload.quantity, 2)`; `OrderCreate` deliberately has no `total` field | `app.py:55-56`, `schemas.py:13-16` |
| Stateless request handling | Login returns `{"message": ..., "user_id": ...}` and issues no token, cookie or server-side session, so no request depends on another | `app.py:32-37` |
| Fail-closed credential verification | A malformed stored hash yields `False` instead of raising, and comparison uses `hmac.compare_digest` | `security.py:8-14` |
| Additive-only data model | No handler issues an `UPDATE` or `DELETE`; no table carries a status, timestamp or soft-delete column | `models.py:5-24`, `app.py:16-64` |

**System boundaries and major interfaces.** The boundary is narrow and fully enumerable: four inbound HTTP surfaces and one outbound store, with no outbound network dependency of any kind.

| Boundary edge | Direction | Interface contract | Evidence |
|---|---|---|---|
| JSON REST API | Inbound | Eight operations on seven paths; request bodies validated by Pydantic v2; responses are untyped ORM serialisations; errors are `HTTPException` literals or 422 validation arrays | `app.py:16-64` |
| HTML landing page | Inbound | `GET /` renders `templates/index.html` with only `{"request": request}` in the context; the template contains no Jinja2 expression, so output is identical for every request | `app.py:16-18`, `templates/index.html:1-4` |
| Static asset mount | Inbound | `app.mount("/static", StaticFiles(directory="static"), name="static")` serves `static/app.js` with framework-generated `etag` and `last-modified` validators | `app.py:13` |
| Generated API documentation | Inbound | `/openapi.json`, `/docs`, `/docs/oauth2-redirect` and `/redoc` are supplied by FastAPI; a probe returned 200 for all and seven declared paths in the schema | `app.py:12` |
| Liveness probe | Inbound | `GET /health` returns the constant body `{"status": "ok"}` with no dependency resolution, so it stays healthy while data routes fail | `app.py:20-22` |
| SQLite database file | Outbound, in-process | `create_engine("sqlite:///./shop.db", connect_args={"check_same_thread": False})` — a path relative to the process working directory, which the image fixes at `/app` | `database.py:4`, `Dockerfile:2` |
| Template filesystem | Internal | `Jinja2Templates(directory="templates")`, resolved relative to the working directory at render time | `app.py:14` |

**Deployment topology.** The runtime is one container from a single-stage `python:3.12-slim` image, started with the exec-form command `uvicorn app:app --host 0.0.0.0 --port 8000` (`Dockerfile:1-7`). Three consequences belong to the architecture rather than to operations alone: the process runs as root because the image declares no `USER`; `shop.db` lives in the container's writable layer because no `VOLUME` is declared, so replacing the container discards all rows; and the process keeps a single worker because no `--workers` flag or process manager is configured, so horizontal scaling means running additional containers that then contend on the same file-based store.

### 5.1.2 Core Components Table

The prompt's five component attributes are presented as two four-column tables so that neither exceeds the four-column limit.

| Component name | Primary responsibility | Key dependencies | Integration points |
|---|---|---|---|
| HTTP and composition root (`app.py`) | Builds the FastAPI object, mounts `/static`, owns the Jinja2 environment, creates the schema at import, and implements all eight handlers | `fastapi==0.115.12` (Starlette 0.46.2), `sqlalchemy==2.0.38`, `jinja2==3.1.5`, `pydantic==2.10.6`; local `database`, `models`, `schemas`, `security` | Every inbound HTTP edge; `Depends(get_db)` at `app.py:25,33,40,44,50,61`; calls `hash_password`/`verify_password` at `app.py:28,35` |
| Persistence plumbing (`database.py`) | Owns the engine, the session factory, the declarative `Base` and the `get_db` request dependency | `sqlalchemy.create_engine`, `sessionmaker`, `declarative_base`; stdlib `sqlite3` driver via the pysqlite dialect | Consumed by all six data-bearing handlers; holds the only connection to `shop.db`; `Base` imported by `models.py` |
| Domain model (`models.py`) | Declares the three tables and their column-level constraints on `Base.metadata` | `sqlalchemy` `Column`, `Integer`, `String`, `Float`, `ForeignKey`; `Base` from `database.py` | `Base.metadata` read by `create_all` at `app.py:11`; `User`, `Product`, `Order` constructed in handlers |
| Request contracts (`schemas.py`) | Defines the four request body shapes and every input constraint (lengths, ranges, email format) | `pydantic` `BaseModel`, `EmailStr`, `Field` (the `[email]` extra) | Bodies of `POST /users`, `/login`, `/products`, `/orders`; `payload.model_dump()` at `app.py:45` |
| Credential utility (`security.py`) | Hashes and verifies passwords with PBKDF2-HMAC-SHA256 and a per-password salt | Standard library only: `hashlib`, `hmac`, `os` | Called from `POST /users` (`app.py:28`) and `POST /login` (`app.py:35`) |
| Template presentation (`templates/index.html`) | Static HTML page that hosts the button and output area the browser script binds to | Rendered through `Jinja2Templates`; references `/static/app.js` | Rendered by `GET /` (`app.py:18`); loaded by the browser as the application's only page |
| Browser client (`static/app.js`) | Fetches `/products` on click and renders the JSON into the page | Browser `fetch` and DOM APIs; no framework, no bundler | Calls `GET /products` (`app.py:39-41`); served by the `/static` mount; binds DOM ids `load` and `output` |
| Verification suite (`tests/`) | Asserts the liveness body, boundary rejection and the end-to-end purchase arithmetic | `pytest==8.3.4`, `httpx==0.28.1` via `TestClient`, stdlib `uuid` | Imports `from app import app`, which triggers `create_all` and writes to the same `shop.db` |
| Runtime packaging (`Dockerfile`, `requirements.txt`) | Pins seven direct dependencies and defines the image, working directory, port and start command | `python:3.12-slim` base; `uvicorn[standard]==0.34.0` | Produces the only deliverable; `WORKDIR /app` fixes the working directory all relative paths depend on |

| Component name | Critical considerations |
|---|---|
| HTTP and composition root (`app.py`) | A single 65-line module holds all routing, so every change touches it; no exception handlers, middleware, CORS or response models exist; import-time side effects mean the schema is created before the first request; unhandled exceptions surface as plain-text 500s rather than JSON |
| Persistence plumbing (`database.py`) | The URL is a literal and the path is working-directory relative, so no environment can redirect storage; `check_same_thread=False` is what allows the pooled connection to be used from worker threads; no `PRAGMA` is issued, so `foreign_keys` stays off, the journal stays in `delete` mode and `busy_timeout` stays at the driver default of 5 000 ms |
| Domain model (`models.py`) | No `relationship()` exists, so every association is a manual primary-key lookup; no timestamp, status or soft-delete column, so rows are immutable once inserted; `Float` columns make money binary floating point; foreign keys are declared but unenforced by the engine |
| Request contracts (`schemas.py`) | No response models exist, so response shapes are whatever the ORM serialises and can drift silently; `POST /login` reuses `UserCreate`, so `name` is required to authenticate; `OrderCreate` accepts an unbounded `quantity` above 1 |
| Credential utility (`security.py`) | 120 000 PBKDF2 iterations with a 16-byte random salt per hash, stored as `salt_hex$digest_hex` in the same `String(256)` column; there is no pepper, no iteration count recorded alongside the digest, and no rehash-on-login path, so the cost cannot be raised without breaking existing rows |
| Template presentation (`templates/index.html`) | Contains no Jinja2 expression, so it is effectively a static file routed through the template engine; a missing or unreadable template fails only `GET /` while data routes keep serving |
| Browser client (`static/app.js`) | One `fetch`, one `catch`: every failure becomes the visible sentence `Unable to load products: <message>` and nothing is retried; JSON is written with `textContent`, which keeps the page safe from injected markup |
| Verification suite (`tests/`) | Three tests cover the health body, one validation rejection and one purchase workflow; both modules drive the real engine, use no fixture or teardown and share the deployed `shop.db`, relying on a random email suffix for repeatability |
| Runtime packaging (`Dockerfile`, `requirements.txt`) | Root execution, no `HEALTHCHECK`, no `VOLUME`, no lockfile for the transitive closure, and `COPY . .` with no `.dockerignore`, so Git history and tests enter the image |

### 5.1.3 Data Flow Description

Every flow in the system is a synchronous request/response either between an HTTP client and the ASGI application or between the browser and the same application. There is no message bus, no event publication, no scheduled job, no streaming and no outbound call, so data moves in exactly seven request paths plus one import-time bootstrap.

**Primary data flows.**

- **Bootstrap (import time).** `app.py` imports the four local modules, which constructs the engine, the session factory and the declarative `Base` (`database.py:4-6`) and registers three mapped classes (`models.py:5-24`). `Base.metadata.create_all(bind=engine)` then opens or creates `shop.db` in the working directory and adds the three tables and four indexes that are absent (`app.py:11`). The app object, static mount and template environment are built next (`app.py:12-14`). No connection is held after this step, because `create_engine` is lazy and the schema step closes what it opened.
- **Landing page.** `GET /` resolves no dependency, so no session is opened. Jinja2 reads `templates/index.html` from disk on each request (no template caching is configured) and returns HTML; the page then references `/static/app.js`, which the mount serves as a static file.
- **Catalogue read.** The browser's click handler issues `fetch("/products")` (`static/app.js:5`); `list_products` opens a session, runs one `SELECT` ordered by `Product.id` (`app.py:39-41`), FastAPI serialises each ORM object to its column dictionary, and the script writes the result into `<pre id="output">` (`static/app.js:7`). No pagination, filter or cache is involved, so response size grows with the table.
- **Registration.** The body is coerced and validated by `UserCreate`, then `create_user` runs a `SELECT` on `users.email`, raises 409 if a row is found, hashes the password with a fresh 16-byte salt (`security.py:3-6`), inserts and commits, refreshes to read the assigned `id`, and returns an explicit projection of `id`, `name` and `email` (`app.py:24-30`) — the hash never leaves the process.
- **Credential check.** `login` looks the user up by email, runs `verify_password` against the stored `salt$digest` value with `hmac.compare_digest`, and returns a message plus `user_id`; no token, cookie or server-side record is produced (`app.py:32-37`).
- **Order placement.** The most complex flow: one `SELECT` on `users`, one on `products` (`app.py:51-52`), two 404 branches, a total computed from the catalogue price and rounded to two decimals (`app.py:55-56`), then one insert, commit and refresh. `stock` is neither read nor decremented, so the flow never consults inventory.
- **Order retrieval.** One `SELECT` on `orders.id` with no ownership or authorization predicate, returning 404 for an absent row (`app.py:60-64`).

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Browser["Browser<br/>index.html + app.js"]
        ApiClient["JSON HTTP client"]
    end
    subgraph AppProcess["uvicorn process"]
        Validation["Pydantic validation<br/>schemas.py"]
        Handlers["Handlers in app.py<br/>8 operations"]
        Hashing["security.py<br/>PBKDF2-HMAC-SHA256"]
        Serializer["Response encoder<br/>no response_model"]
        SessionMgr["get_db session<br/>per request"]
    end
    subgraph Store["Storage"]
        Pool["QueuePool<br/>size 5, overflow 10"]
        DbFile[("shop.db<br/>users, products, orders")]
    end

    Browser -->|GET / HTTP| Handlers
    Browser -->|fetch GET /products| Handlers
    ApiClient -->|JSON POST /users /login /products /orders| Validation
    ApiClient -->|GET /products, /orders/id| Handlers
    Validation --> Handlers
    Handlers --> Hashing
    Handlers -->|SELECT / INSERT / COMMIT| SessionMgr
    SessionMgr --> Pool --> DbFile
    Handlers --> Serializer
    Serializer -->|JSON or HTML| ApiClient
    Serializer --> Browser
```

**Integration patterns and protocols.** The external protocol is plain HTTP/1.1 with JSON bodies on every operation except `GET /`, which returns `text/html; charset=utf-8`; an unhandled exception returns `text/plain` from Starlette's default server-error middleware. The internal protocol is the SQLAlchemy 2.0 ORM session over the stdlib SQLite driver, in the same process, over a file. There is no asynchronous messaging, no webhook and no callback, so every client interaction is a blocking round trip whose latency is the sum of validation, one or more queries, and serialisation.

**Data transformation points.**

| Transformation | Input → Output | Location |
|---|---|---|
| Request coercion | Untyped JSON → validated Pydantic model, or 422 with a `detail` array | `schemas.py:3-16` by FastAPI before the handler |
| Sparse payload to entity | Validated model → `Product` columns via `Product(**payload.model_dump())`; `User` and `Order` are built field by field | `app.py:28`, `app.py:45`, `app.py:55-56` |
| Password transform | Plaintext → `salt_hex$pbkdf2_sha256_hex` (120 000 iterations, 16-byte salt) | `security.py:3-6` |
| Price arithmetic | Catalogue `Float` price × integer quantity → `total` rounded to two decimals | `app.py:56` |
| ORM to response | ORM instance → column dictionary (no `response_model`, no field filtering beyond what the model exposes) | FastAPI default encoder; `app.py:41,47,58,64` |
| Registration projection | `User` row → `{"id", "name", "email"}` only | `app.py:30` |
| Template render | Template file + `{"request": request}` → HTML document | `app.py:18`, `templates/index.html` |
| Client render | JSON response → pretty-printed text in the `<pre>` element | `static/app.js:7` |

**Key data stores and caches.**

| Store or cache | Role | Configuration as observed |
|---|---|---|
| `shop.db` SQLite file | The only durable store; three tables, four indexes, `journal_mode=delete`, `foreign_keys` off | `database.py:4`, `app.py:11` |
| SQLAlchemy `QueuePool` | Connection reuse per process: size 5, max overflow 10, 30-second checkout timeout | `database.py:4`, measured pool attributes |
| ORM identity map | Valid only for the life of one request, since `get_db` closes the session in a `finally` | `database.py:8-13` |
| SQLite page cache | 2 MiB (`cache_size = -2000`), the only caching layer in the system | measured pragma; no configuration in source |
| Application or HTTP cache | None: no cache client, no `Cache-Control`, no application-level memoisation | `requirements.txt:1-7`; no header configuration in `app.py` |
| Static asset cache | Conditional-request validators only (`etag`, `last-modified`), emitted by `StaticFiles` rather than configured | `app.py:13`, probe of `GET /static/app.js` |

Because every route reads through to SQLite and every write commits immediately, a second process pointed at the same file would observe changes on its next query; the system trades that absence of cache-coherence problems for the full query cost on every request.

### 5.1.4 External Integration Points

The application integrates with nothing outside its container. The rows below are every boundary crossing the code defines, and none of them is a third-party service: there is no identity provider, payment gateway, email provider, queue, object store or outbound HTTP client in the runtime dependency set, and a search of every tracked file for `requests`, `redis`, `celery`, `boto` and equivalent names returns nothing (see section 3.5 for the storage-specific search).

| System name | Integration type | Data exchange pattern | Protocol / format |
|---|---|---|---|
| API clients (curl, scripts, test harness) | Inbound API | Synchronous request/response, one resource per call, no batching, no pagination | HTTP/1.1, JSON bodies and `application/json` error details |
| Browser (landing page) | Inbound presentation | Server-rendered HTML on `GET /`, then static asset delivery | HTTP/1.1, `text/html; charset=utf-8`, `application/javascript` |
| Browser script (`static/app.js`) | Outbound client call, same origin | One `fetch` per click, no retry, response rendered as text | HTTP/1.1 GET on `/products`, JSON response |
| API consumers of generated documentation | Inbound documentation | Read-only schema discovery | HTTP/1.1, OpenAPI 3 JSON at `/openapi.json`, Swagger UI at `/docs`, ReDoc at `/redoc` |
| Container runtime (Docker, then uvicorn) | Deployment and transport | Long-running process bound to a port; image carries the code and the interpreter | `docker build` / `docker run`; ASGI served by uvicorn on `0.0.0.0:8000` |
| Local filesystem | Outbound, in-process | Read the template and static directories; open, create and write `shop.db` | POSIX file I/O relative to `WORKDIR /app` |
| Monitoring or orchestrator probes | Inbound liveness | Polled readiness check with a constant body | HTTP GET on `/health`; no `HEALTHCHECK` is configured in the image |

| System name | SLA requirements as observed |
|---|---|
| API clients | None stated. No timeout, retry, rate limit, concurrency cap or documented latency target exists in the codebase; the only bounds are the 40-thread worker limiter, the 5-connection pool with 30-second checkout, and SQLite's 5-second busy timeout |
| Browser (landing page, static asset) | None stated. The page depends on `templates/` and `static/` existing at the working directory; a missing template degrades only `GET /` to a 500 |
| Browser script (`static/app.js`) | None stated. No retry or backoff exists; the user must click again after a failure |
| API consumers of generated documentation | None stated. The schema is generated at request time from the route table, so documentation cannot drift from the code |
| Container runtime | None stated. No `HEALTHCHECK`, no `VOLUME`, no restart policy and no resource limit is declared in the image or the repository |
| Local filesystem | Not stated and not enforced. The schema exists only if the working directory is writable at import time, and durability depends entirely on what the host mounts |
| Monitoring or orchestrator probes | `/health` returns 200 whenever the process is running, including when every data route fails, because it resolves no dependency and touches no store |


## 5.2 Component Details

Each component below is described on the same five axes: purpose and responsibilities, technologies and frameworks, key interfaces, data persistence requirements, and scaling considerations. The components are the runtime and asset modules of the repository; the test and packaging components are covered last because they carry no request-path behaviour but do constrain how the system is built and started.

### 5.2.1 HTTP and Composition Root (`app.py`)

**Purpose and responsibilities.** `app.py` is both the composition root and the complete HTTP surface of the system. At import it performs four side effects in source order — schema creation (`app.py:11`), construction of the `FastAPI` object with title and version (`app.py:12`), the `/static` mount (`app.py:13`), and the Jinja2 template environment (`app.py:14`) — and then declares every handler as a module-level synchronous function. It owns no business rules beyond three: duplicate-email rejection, credential verification and order-total arithmetic.

**Technologies and frameworks.** FastAPI 0.115.12 on Starlette 0.46.2, Pydantic 2.10.6 for body models, Jinja2 3.1.5 for the single template, and SQLAlchemy 2.0.38 sessions injected through `Depends`. `StaticFiles` provides the asset mount. No middleware, exception handler, router or CORS configuration is registered.

**Key interfaces and APIs.** The exported symbol is the module-level `app`, which the image starts as `app:app` and the tests import directly. Its route surface is the system's public contract:

| Method and path | Handler | Input → output | Failure modes |
|---|---|---|---|
| `GET /` | `home` | `Request` → rendered `index.html` | 500 plain text if the template is missing |
| `GET /health` | `health` | none → `{"status": "ok"}` | none; no dependency resolved |
| `POST /users` | `create_user` | `UserCreate` → `{"id", "name", "email"}` with 201 | 409 duplicate email, 422 invalid body |
| `POST /login` | `login` | `UserCreate` (all three fields) → `{"message", "user_id"}` | 401 unknown email or bad password, 422 invalid body |
| `GET /products` | `list_products` | none → every product ordered by `id` | none beyond database failure |
| `POST /products` | `create_product` | `ProductCreate` → stored product with 201 | 422 invalid body |
| `POST /orders` | `create_order` | `OrderCreate` → stored order with 201 | 404 missing user or product, 422 invalid body |
| `GET /orders/{order_id}` | `get_order` | integer path parameter → order | 404 absent order, 422 non-integer id |

**Data persistence requirements.** Handlers own no storage of their own: each data-bearing handler receives a session from `Depends(get_db)`, issues at most one commit and one refresh, and leaves cleanup to the dependency's `finally` block. `GET /` and `GET /health` declare no dependency and never touch the store, which is why `/health` stays green when the database fails.

**Scaling considerations.** All eight handlers are `def`, so each runs on an AnyIO worker thread — the pool's default limiter is 40 concurrent thread slots — while the event loop stays free to accept connections. Because the work is blocking local-file I/O, adding worker threads or process workers increases contention on the same SQLite file rather than throughput: the write path serialises on SQLite's file lock, bounded by the 5-second driver busy timeout and the pool's 30-second checkout. State that would need to be shared across replicas — the schema and the database file — is created at import inside the process, so horizontal scaling is a deployment decision with no application support.

### 5.2.2 Persistence Plumbing (`database.py`)

**Purpose and responsibilities.** Thirteen lines that establish the entire persistence layer: one engine bound to a relative SQLite file, one session factory that disables autocommit and autoflush, the declarative `Base` shared with the models, and the `get_db` generator that provides a request-scoped session.

**Technologies and frameworks.** SQLAlchemy 2.0.38 (`create_engine`, `sessionmaker`, `declarative_base`) over the pysqlite dialect that wraps the standard library's `sqlite3`. The SQLite engine itself is the copy bundled with `python:3.12-slim`, so its version follows the image tag rather than the manifest.

**Key interfaces and APIs.** Three importable singletons — `engine`, `SessionLocal`, `Base` — plus one dependency callable, `get_db`, which yields a session and closes it in a `finally` so both success and exception paths release it (`database.py:8-13`). There is no repository or query layer: handlers call `db.query(...)`, `db.add`, `db.commit` and `db.refresh` directly.

**Data persistence requirements.** `create_engine("sqlite:///./shop.db", connect_args={"check_same_thread": False})` (`database.py:4`) resolves the file against the process working directory — `/app/shop.db` in the image. The engine is lazy, so no connection is opened until the first statement; coverage is `QueuePool` with size 5 and max overflow 10 and a 30-second checkout timeout, inherited from SQLAlchemy's defaults for file-based SQLite and not overridden anywhere. No `PRAGMA` is issued: `foreign_keys` stays off, the journal stays in `delete` mode rather than WAL, and `busy_timeout` stays at the driver default of 5 000 ms. No pool health settings (`pool_pre_ping`, `pool_recycle`) and no isolation-level argument exist.

**Scaling considerations.** `check_same_thread=False` is what allows a pooled connection to serve whichever worker thread picks up a request; without it the pool would raise on cross-thread use. Concurrency is therefore bounded twice: at most 15 connections can exist (5 + 10 overflow), and SQLite permits one writer at a time. A second container sharing the file turns every concurrent write into lock contention. Because the URL is a literal, no environment variable or deployment manifest can redirect the store to a server-based database without a code change.

### 5.2.3 Domain Model (`models.py`)

**Purpose and responsibilities.** Declares the three tables the system persists — `users`, `products`, `orders` — as SQLAlchemy declarative classes with column-level types and constraints and no behaviour. There are no methods, no `relationship()` declarations, no validators, no timestamps and no status columns, so all associations are resolved by explicit primary-key lookups in handlers.

**Technologies and frameworks.** SQLAlchemy 2.0.38 column types (`Integer`, `String`, `Float`, `ForeignKey`) attached to `Base` imported from `database.py`. `Float` maps to SQLite `REAL`.

**Key interfaces and APIs.** Three classes usable as query roots and constructors: `User(id, name, email, password_hash)`, `Product(id, name, price, stock)`, `Order(id, user_id, product_id, quantity, total)`. `Base.metadata` is the interface the composition root consumes for `create_all`. `email` is `String(160)`, `unique=True, index=True`; `name` is `String(80)`; `password_hash` is `String(256)`; product `price` is `Float` and `stock` an `Integer` defaulting to 0; `orders.user_id` and `orders.product_id` are indexed-by-constraint foreign keys to `users.id` and `products.id`.

**Data persistence requirements.** The schema exists only because `create_all` runs at import (`app.py:11`); it creates the three tables and four indexes (`ix_users_id`, `ix_users_email`, `ix_products_id`, `ix_orders_id`) when absent and never alters an existing table. There is no migration tool, no version table and no seed data, so a model change means discarding `shop.db`. Foreign keys are declared but unenforced by the engine, leaving referential integrity to the two lookups in `POST /orders`. Money is stored as binary floating point, and no row has an update or delete path.

**Scaling considerations.** The only non-primary-key index is `ix_users_email`, which serves the login and registration lookups; `GET /products` reads the whole table ordered by primary key with no pagination, so response size and query cost grow linearly with catalogue size. Because rows are append-only and never purged, table growth is unbounded and there is no archival or partitioning mechanism.

### 5.2.4 Request Contracts (`schemas.py`)

**Purpose and responsibilities.** Defines the three Pydantic models that validate every request body, and with them the system's only input-boundary enforcement. No response models exist, so output shape is defined by the ORM serialisation rather than by a declaration.

**Technologies and frameworks.** Pydantic 2.10.6 with the `[email]` extra installed, using `BaseModel`, `Field` constraints and `EmailStr`.

| Model | Fields and constraints | Routes that accept it |
|---|---|---|
| `UserCreate` | `name` 2–80 characters; `email` as `EmailStr`; `password` 8–128 characters | `POST /users`, and `POST /login`, which reuses it and therefore also requires `name` |
| `ProductCreate` | `name` 2–120 characters; `price` > 0; `stock` ≥ 0 | `POST /products` |
| `OrderCreate` | `user_id` integer; `product_id` integer; `quantity` ≥ 1 with no upper bound | `POST /orders` |

**Key interfaces and APIs.** Each model is referenced as a handler parameter type, so FastAPI coerces the JSON body and returns a 422 with Pydantic v2's `detail` array on violation before the handler body or a database session exists. `ProductCreate` is the only model consumed structurally, through `payload.model_dump()` (`app.py:45`); the others are read field by field. Notably absent: any `total` field on `OrderCreate` (the server computes it), any upper bound on `quantity`, and any password-strength rule beyond length.

**Data persistence requirements.** None; the module is pure validation and holds no state. It does determine what can reach the store: strings are length-bounded before they hit `String(80)`/`String(120)` columns, but `quantity` is unbounded and `stock` is never consulted.

**Scaling considerations.** Validation is pure CPU work inside the same worker thread as the handler, so its cost is proportional to body size; no request-size limit, rate limit or body-size cap is configured. Because `POST /login` reuses `UserCreate`, every login pays to validate a `name` field it does not use — a contract inefficiency rather than a scaling limit.

### 5.2.5 Credential Utility (`security.py`)

**Purpose and responsibilities.** Supplies the two pure functions the system uses for password handling: `hash_password` for registration and `verify_password` for login. It is the only component with security logic and it holds no state.

**Technologies and frameworks.** Standard library only — `hashlib`, `hmac`, `os` — with `hashlib.pbkdf2_hmac("sha256", ...)` at 120 000 iterations and `hmac.compare_digest` for constant-time comparison. No `passlib`, `bcrypt` or `argon2` dependency exists.

**Key interfaces and APIs.** `hash_password(password: str) -> str` returns `salt_hex + "$" + digest_hex`, where the salt is 16 random bytes from `os.urandom`; `verify_password(password: str, stored: str) -> bool` splits the stored value on `$`, re-derives the digest with the recorded salt, and compares in constant time. A malformed stored value is caught and returns `False`, so a corrupted row can never authenticate.

**Data persistence requirements.** The format is coupled to the `password_hash` column: `String(256)` holds a 32-character salt, a `$` and a 64-character SHA-256 digest. The iteration count is not stored with the digest, so it cannot be raised without invalidating every existing row, and there is no rehash-on-login path, no pepper and no rotation mechanism.

**Scaling considerations.** PBKDF2 at 120 000 iterations costs a few tens of milliseconds of CPU per call, executed inside the worker thread. Registration and login therefore consume thread-pool capacity proportional to the hash cost; under a burst of authentication traffic the 40-slot limiter saturates before any database limit is reached.

### 5.2.6 Presentation Layer (`templates/index.html`, `static/app.js`)

**Purpose and responsibilities.** Provides the only human-facing surface: a single HTML page served by `GET /` and one browser script served from the `/static` mount that fetches `/products` on click and renders the response. Neither asset contains business logic; the script's only contract with the page is the DOM ids `load` and `output`.

**Technologies and frameworks.** HTML5 and vanilla ES2017+ browser JavaScript — no framework, no bundler, no transpiler, no module system. `index.html` is rendered through `Jinja2Templates(directory="templates")`, but contains no Jinja2 expression, so the rendered output is byte-identical for every requester and the template engine adds nothing beyond file loading.

**Key interfaces and APIs.** Inbound, the browser receives HTML from `GET /` and the script from `GET /static/app.js`, which arrives with framework-generated `etag` and `last-modified` validators and no `Cache-Control`. Outbound, the script issues a single `fetch("/products")` on the same origin with no credentials, headers or retry; a non-2xx response is converted into a thrown error, and every failure path writes `Unable to load products: <message>` into the output element, leaving the page usable for another click. Output is written with `textContent`, so returned data cannot inject markup.

**Data persistence requirements.** None. The page holds no state beyond the text content of one `<pre>` element, and there is no cookie, local storage or session state anywhere in the client.

**Scaling considerations.** Both assets are static files read from the container filesystem on demand; there is no CDN, no build step and no compression configuration, so each page load costs one template read plus one file read. Because no `Cache-Control` header is set, browsers revalidate rather than hold copies, which increases request volume against a single process.

### 5.2.7 Verification and Packaging Components (`tests/`, `Dockerfile`, `requirements.txt`)

**Purpose and responsibilities.** Three files outside the request path define how the system is verified and delivered. `tests/test_api.py` asserts the exact health body and a 422 on a negative price; `tests/test_e2e.py` drives a full purchase — registration, login, product creation, order creation with a 99.98 total, and order retrieval — against `TestClient(app)`. `requirements.txt` pins the seven direct dependencies exactly. `Dockerfile` fixes the base image, working directory, port and start command.

**Technologies and frameworks.** pytest 8.3.4 and httpx 0.28.1 (via Starlette's `TestClient`) with standard-library `uuid` for a random buyer email; CPython 3.12 from `python:3.12-slim`; uvicorn 0.34.0 as the only production server.

**Key interfaces and APIs.** The tests import `from app import app` (`tests/test_api.py:2`, `tests/test_e2e.py:2`), which triggers the same import-time side effects as production, including `create_all`. The image's interface is port 8000 and the `app:app` target. There is no `conftest.py`, fixture, marker, CI workflow or migration hook, and no `HEALTHCHECK`, `VOLUME`, `USER` or `ENV` instruction.

**Data persistence requirements.** The suite shares the deployed `shop.db` with no fixtures or teardown, so rows written by a test run persist and repeatability depends on the random email suffix (`tests/test_e2e.py:8`) rather than on isolation. Because `Dockerfile` declares no volume and copies the whole context with no `.dockerignore`, the database file lives in the container's writable layer and is discarded when the container is replaced.

**Scaling considerations.** Verification does not scale with the application: three tests cover eight operations, and no coverage tool is installed. Packaging scales only by building more containers from the same image, each with its own writable layer and therefore its own database — data sharing would require a mount the repository does not declare.

### 5.2.8 Component Interaction Diagram

The interaction structure is a shallow fan-in: every request enters through `app.py`, which alone reaches the session, the models, the contracts and the crypto helper, while the browser assets talk to `app.py` only over HTTP.

```mermaid
flowchart TB
    subgraph Presentation
        HtmlAsset["templates/index.html"]
        JsAsset["static/app.js"]
    end
    subgraph Application
        CompRoot["app.py<br/>composition root"]
        Handlers["8 handler functions<br/>synchronous def"]
        Contracts["schemas.py<br/>3 Pydantic models"]
        Crypto["security.py<br/>hash and verify"]
    end
    subgraph Persistence
        Plumbing["database.py<br/>engine, SessionLocal, Base, get_db"]
        Entities["models.py<br/>User, Product, Order"]
        SqliteDb[("shop.db")]
    end
    subgraph Verification
        ApiTest["tests/test_api.py"]
        E2eTest["tests/test_e2e.py"]
    end
    Runtime["Dockerfile CMD<br/>uvicorn app:app"]

    JsAsset -->|GET /products| Handlers
    Handlers -->|GET / renders| HtmlAsset
    HtmlAsset -->|loads /static/app.js| JsAsset
    CompRoot --> Handlers
    Handlers --> Contracts
    Handlers --> Crypto
    Handlers -->|Depends get_db| Plumbing
    Plumbing --> Entities
    Entities -->|SQL via pysqlite| SqliteDb
    CompRoot -->|create_all at import| Entities
    Runtime -->|imports app:app| CompRoot
    ApiTest -->|TestClient| CompRoot
    E2eTest -->|TestClient| CompRoot
```

### 5.2.9 State Transition Diagrams

Two state machines are architectural rather than per-request: the lifecycle of the deployed process, and the inventory invariant that the order flow never changes.

**Process lifecycle.** Every transition below was observed by starting the application with and without its asset directories.

```mermaid
stateDiagram-v2
    [*] --> Importing: uvicorn imports app:app
    Importing --> StartupFailed: working directory unwritable<br/>or static directory absent
    Importing --> Serving: schema created, app, mount and templates built
    Serving --> Degraded: templates directory removed<br/>GET / returns 500, data routes unaffected
    Degraded --> Serving: templates restored, no restart
    Serving --> DataFailing: shop.db unwritable, locked past 5 s, or disk full
    DataFailing --> Serving: store fixed or process restarted
    Serving --> Replaced: container replaced, writable layer discarded
    DataFailing --> Replaced
    Replaced --> Importing: new container starts empty
    StartupFailed --> [*]
```

| State | What must hold | What the system does there |
|---|---|---|
| `Importing` | The working directory is writable and `static/` exists | Builds schema, app object, mount and template environment (`app.py:11-14`) |
| `StartupFailed` | Nothing binds a port | The process exits; no `HEALTHCHECK` exists to report it |
| `Serving` | `shop.db` writable and unlocked | All eight operations respond; `/health` returns 200 |
| `Degraded` | `templates/` missing | Only `GET /` fails, with a plain-text 500; the failure is deferred to render time because `Jinja2Templates` does not validate the directory |
| `DataFailing` | Store unwritable or locked | Every data route 500s; `/health` still returns 200 because it resolves no dependency |
| `Replaced` | New container, no volume | Tables are recreated empty; all prior rows are gone |

**Order and inventory state.** The order flow transitions an order from absent to present in a single commit, and it never transitions `stock`, which is why the inventory invariant holds only in the sense of never being checked.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> NoOrder
    NoOrder --> Validating: POST /orders body received
    Validating --> Rejected: quantity below 1 or field missing<br/>422 before any session opens
    Validating --> Lookups: payload valid, session opened
    Lookups --> NotFound: user or product absent, 404
    Lookups --> Priced: both rows found
    Priced --> Stored: total = round price × quantity, INSERT and COMMIT
    Stored --> [*]: read once by GET /orders/id,<br/>no cancel, no update, no delete
    Rejected --> [*]
    NotFound --> [*]
```

| Invariant | Reality in the code |
|---|---|
| `stock` bounds what can be ordered | Not enforced: `stock` is stored and range-validated at creation but never read, compared or decremented (`models.py:16`, `app.py:49-58`); a probe ordered quantity 50 against a product with stock 1 and received 201 with a total of 100.0 |
| An order belongs to its buyer | Not enforced at read time: `GET /orders/{order_id}` applies no ownership predicate (`app.py:60-64`) |
| Confirmed orders are immutable | Holds trivially: no `UPDATE` or `DELETE` route exists on any entity |

### 5.2.10 Sequence Diagrams for Key Flows

**Order placement** — the only flow with more than one read, and the one that carries the system's money arithmetic.

```mermaid
sequenceDiagram
    participant C as API client
    participant V as OrderCreate validation
    participant H as create_order
    participant D as Session from get_db
    participant S as SQLite shop.db

    C->>V: POST /orders user_id, product_id, quantity
    alt invalid payload
        V-->>C: 422 detail array, no session opened
    else valid
        V->>H: validated payload
        H->>D: query User by id
        D->>S: SELECT users WHERE id = user_id
        S-->>D: row or none
        alt user absent
            H-->>C: 404 User not found
        else user present
            H->>D: query Product by id
            D->>S: SELECT products WHERE id = product_id
            alt product absent
                H-->>C: 404 Product not found
            else product present
                H->>H: total = round price × quantity, 2
                H->>D: add Order, commit, refresh
                D->>S: INSERT orders, COMMIT, SELECT for id
                H-->>C: 201 order JSON with id and total
            end
        end
        D->>D: close session in finally
    end
```

**Registration and login** — the only flow that touches the crypto helper, and the flow that demonstrates the stateless credential check.

```mermaid
sequenceDiagram
    participant C as API client
    participant U as create_user
    participant L as login
    participant K as security.py
    participant S as SQLite shop.db

    C->>U: POST /users name, email, password
    U->>S: SELECT users WHERE email = email
    alt email exists
        U-->>C: 409 Email already registered
    else new email
        U->>K: hash_password password
        K-->>U: salt_hex$digest_hex, 120000 PBKDF2 iterations
        U->>S: INSERT users, COMMIT
        U-->>C: 201 id, name, email
    end
    C->>L: POST /login name, email, password
    L->>S: SELECT users WHERE email = email
    alt user absent
        L-->>C: 401 Invalid credentials
    else user present
        L->>K: verify_password password, stored
        K-->>L: True or False, compare_digest
        alt stored hash does not match
            L-->>C: 401 Invalid credentials
        else match
            L-->>C: 200 message Login successful, user_id, no token
        end
    end
```

**Browser catalogue load** — the only client-side flow, showing the two-hop asset delivery followed by a same-origin data call.

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as app.py
    participant T as templates directory
    participant M as StaticFiles mount
    participant S as SQLite shop.db

    B->>H: GET /
    H->>T: read index.html
    T-->>H: document
    H-->>B: 200 text/html
    B->>M: GET /static/app.js
    M-->>B: 200 script with etag and last-modified
    B->>B: bind click handler to element id load
    B->>H: fetch GET /products on click
    H->>S: SELECT products ORDER BY id
    S-->>H: all rows
    H-->>B: 200 JSON array
    B->>B: write pretty JSON into element id output,<br/>or Unable to load products on failure
```


## 5.3 Technical Decisions

The repository records no decision log, no design document and no code comment, so the decisions below are reverse-engineered from the observable structure. Each entry states what was chosen, the rationale the code supports, and the cost that choice carries — including the choices that were made by omission.

### 5.3.1 Decision Register (ADRs)

| ID | Decision | Rationale the code supports | Cost accepted |
|---|---|---|---|
| ADR-01 | One process, one artefact: a single FastAPI application serving all eight operations, delivered as one image | The workload has no cross-service call and only three tables; `Dockerfile:1-7` builds one image and starts one `uvicorn` process | No independent deployability, no per-capability scaling, and a single crash domain |
| ADR-02 | FastAPI on Starlette as the only framework layer, with no routers, services or repositories | One module of 65 lines can carry the whole surface; `app.py` declares handlers directly on the app object with no `include_router` call | Every change touches one file; no seam for unit-testing business logic without HTTP |
| ADR-03 | Synchronous `def` handlers instead of `async def` | All work is blocking: SQLAlchemy over a local file, plus PBKDF2. Async handlers would block the event loop | Concurrency is bounded by the 40-slot AnyIO thread limiter; a slow query occupies a thread |
| ADR-04 | Request-scoped sessions delivered by `Depends(get_db)`, with explicit `commit` and `refresh` | The generator closes the session in `finally`, so no path leaks a connection; `autocommit=False` keeps persistence explicit (`database.py:5-13`) | No unit of work spans two requests and no handler can compose a multi-step transaction without new plumbing |
| ADR-05 | SQLite file store instead of a database server | `create_engine("sqlite:///./shop.db")` needs no provisioning, so the container starts on a bare filesystem (`database.py:4`) | Single writer, no replication, data tied to the container's writable layer |
| ADR-06 | Schema created by `create_all` at import, with no migration tool | `app.py:11` makes the service self-bootstrapping for a demo dataset | Model changes require discarding the file; no way to alter existing tables |
| ADR-07 | Validation at the boundary only: Pydantic request models in, untyped ORM serialisation out | Constraints live in `schemas.py:3-16`; no handler declares a `response_model` | Response shapes are implicit and can drift; internal fields are exposed if a model gains them |
| ADR-08 | PBKDF2-HMAC-SHA256 from the standard library instead of a password-hashing library | `security.py:1-6` needs no dependency beyond `hashlib`, `hmac` and `os`, keeping the manifest to seven direct pins | No algorithm agility, no stored iteration count, no rehash-on-login, no pepper |
| ADR-09 | Credential check without session state: login returns `user_id` and nothing else | `app.py:32-37` issues no token or cookie, so no server-side session store is needed | No authenticated identity exists for any later request; authorization is impossible without adding a mechanism |
| ADR-10 | Server-side price authority: the order total is computed from the catalogue row | `app.py:55-56` multiplies the stored price, and `OrderCreate` has no `total` field (`schemas.py:13-16`) | Inventory remains unchecked, so an order can exceed stock |
| ADR-11 | Static page rendered through Jinja2 plus one vanilla-JS asset, with no build step | `app.py:13-14` mounts assets and constructs the template environment; `static/app.js` is served as authored | No bundling, minification or cache policy; the template engine is used for a page with no expressions |
| ADR-12 | Import-time bootstrap rather than lifespan or startup hooks | `app.py:11-14` builds everything in source order; a search of every tracked file finds no `lifespan` or `on_event` | Startup failures surface as import crashes, and schema creation runs during test collection too |
| ADR-13 | Single-stage image installing `requirements.txt` with exact pins, no lockfile and no build args | `Dockerfile:1-7`; the manifest copy precedes the source copy so the pip layer caches across source-only changes | The 23-package transitive closure is unpinned, and no configuration can be injected at run time |

### 5.3.2 Architecture Style Decision Tree

The tree reproduces the branch points that lead to the observed shape. Each leaf is a decision that appears in the code, not a recommendation.

```mermaid
flowchart TD
    Start{"Does any capability need its own<br/>scaling or release cadence?"} -->|no| Monolith{"Single deployable artefact?"}
    Start -->|yes| Services["Service split<br/>not present in this codebase"]
    Monolith -->|yes| SyncQ{"Is all work blocking local I/O?"}
    SyncQ -->|yes| SyncHandlers["Synchronous def handlers<br/>AnyIO thread pool, 40 slots"]
    SyncQ -->|no| AsyncHandlers["async def handlers<br/>not present in this codebase"]
    SyncHandlers --> SharedQ{"Must state be shared across<br/>replicas or survive replacement?"}
    SharedQ -->|no| FileStore["SQLite file in the container<br/>shop.db, no VOLUME"]
    SharedQ -->|yes| ServerDb["Server database with migrations<br/>not present in this codebase"]
    FileStore --> SchemaQ{"Is there a schema owner<br/>outside the process?"}
    SchemaQ -->|no| AutoCreate["create_all at import<br/>no migration tool"]
    SchemaQ -->|yes| Migrations["Alembic-style migrations<br/>not present in this codebase"]
    AutoCreate --> AuthQ{"Does any later request need<br/>the caller's identity?"}
    AuthQ -->|no| NoSession["Credential check only<br/>no token, cookie or session"]
    AuthQ -->|yes| Tokens["Token or session issuer<br/>not present in this codebase"]
    NoSession --> BoundaryQ{"Where should invalid input<br/>be rejected?"}
    BoundaryQ -->|at entry| PydanticGate["Pydantic body models<br/>422 before handler and session"]
    BoundaryQ -->|in handler| ManualChecks["Imperative checks<br/>not present in this codebase"]
```

### 5.3.3 Communication Pattern Choices

| Interaction | Pattern chosen | Why it fits the observed code | Constraint it imposes |
|---|---|---|---|
| Client to application | Synchronous HTTP request/response, one resource per call | Eight independent operations map directly onto routes; `app.py:16-64` | No batching, so a client assembling a purchase needs four round trips |
| Application to store | In-process ORM session per request over a file, no network hop | `database.py:4`, `database.py:8-13` | Blocking I/O inside worker threads; writes serialise on the SQLite lock |
| Application to browser assets | Static file delivery from the container filesystem | `app.py:13`, `app.py:18` | No CDN and no cache policy, so each page load revalidates |
| Application to other services | None | No outbound HTTP client, queue producer or scheduler exists in the runtime dependency set | Any async or external requirement needs a new component and a new failure mode |
| Error signalling | Status code plus a fixed `detail` literal from `HTTPException` | `app.py:27,36,53,54,63` | Clients cannot distinguish transient from permanent failures, because unhandled errors become plain-text 500s with no code |

The system therefore commits to a strictly request-scoped, in-process integration style: every interaction either completes within the request that started it or fails the request. There is no compensating action, no outbox and no deferred work.

### 5.3.4 Data Storage Solution Rationale

| Decision | Justification visible in the repository | Trade-off and its symptom |
|---|---|---|
| SQLite as the only store | One URL literal gives a working database with no provisioning step, so the image starts on a bare filesystem (`database.py:4`) | One writer at a time; lock waits bounded by the driver's 5 000 ms busy timeout and surfaced as 500s |
| File path relative to the working directory | `sqlite:///./shop.db` plus `WORKDIR /app` means the store follows the image layout without configuration (`Dockerfile:2`) | A different working directory silently creates a different, empty database |
| SQLAlchemy ORM instead of raw SQL | Handlers use `db.query`, `db.add`, `db.commit`, `db.refresh` (`app.py:26-58`), giving parameterised SQL and mapped objects | An extra identity-map and unit-of-work layer for three single-table queries; no `relationship()` use, so its benefits are mostly unused |
| `QueuePool` defaults retained | Nothing overrides pool settings, so size 5, overflow 10 and a 30-second checkout timeout apply | A long-running or locked query starves the pool after 15 concurrent connections |
| Float columns for money | `price` and `total` are SQLAlchemy `Float` (`models.py:15,24`), with totals rounded at write time (`app.py:56`) | Binary floating-point rounding in financial totals; no `Numeric` or currency table exists |
| Foreign keys declared but unenforced | `models.py:21-22` declares them; no `PRAGMA foreign_keys=ON` is issued | Only the two lookups in `POST /orders` protect referential integrity; the store itself would accept an orphan row |
| No migration tooling | `create_all` at import (`app.py:11`) is the whole schema strategy | No path to evolve a populated database; deletion is the only reset |

The storage choice is coherent for a demonstration: it removes every operational dependency at the cost of durability, concurrency and schema evolution. Those three costs are the first things an adopter must repay, in that order.

### 5.3.5 Caching Strategy Justification

| Decision | What the repository shows | Consequence |
|---|---|---|
| No application cache | No Redis, Memcached or in-process dictionary cache appears in the manifest or in any module | Every read pays full query cost; correctness is trivially maintained because nothing is stale |
| No HTTP cache headers on application routes | No route sets `Cache-Control`, `ETag` or `Last-Modified`; probes of `GET /` and `GET /products` show only `content-length` and `content-type` | Clients revalidate or refetch every time; catalogue reads repeat on every click |
| Static assets rely on framework validators | `StaticFiles` emits `etag` and `last-modified` for `/static/app.js` (`app.py:13`), while the application configures nothing | Conditional requests work for the script but there is no max-age, so each navigation still validates |
| No template caching | `Jinja2Templates` is constructed with a directory only; no cache size or auto-reload argument is set (`app.py:14`) | Each `GET /` reads the template from disk |
| ORM identity map confined to a request | `get_db` creates and closes a session per request (`database.py:8-13`) | No cross-request object caching, hence no invalidation logic to design |
| SQLite page cache retained | Measured `cache_size = -2000`, a 2 MiB page cache, the only caching layer present | Repeated queries within a process benefit; nothing is shared across processes |

The justification is defensible while the dataset is small and single-process: the correctness argument is that no derived value is ever cached, so there is nothing to invalidate. It stops being defensible as soon as the catalogue grows, because `GET /products` returns every row on every call.

### 5.3.6 Security Mechanism Selection

| Mechanism | Selection observed | Assessment against the code |
|---|---|---|
| Password storage | PBKDF2-HMAC-SHA256, 120 000 iterations, 16-byte `os.urandom` salt per hash, stored as `salt_hex$digest_hex` (`security.py:3-6`) | Sound primitives from the standard library, but no algorithm identifier or iteration count is stored, so the cost cannot be raised without breaking existing rows |
| Password comparison | `hmac.compare_digest` on the derived digests (`security.py:12`) | Constant-time; malformed stored values return `False` instead of raising, so a corrupt row cannot authenticate anyone |
| Password exposure | Registration returns only `id`, `name` and `email` (`app.py:30`); no route returns `password_hash` | Correct — but `GET /orders/{id}` returns raw ORM columns, so any future sensitive column on `orders` would be exposed by the same handler |
| Authentication | A credential check that issues no token, cookie or server-side session (`app.py:32-37`) | No authenticated identity exists, so no later request can be attributed to a user |
| Authorization | None | `GET /orders/{order_id}` applies no ownership predicate, and product creation requires no role; any caller can author the catalogue |
| Transport security | None in the repository: uvicorn binds plain HTTP on `0.0.0.0:8000`; no TLS, no `--proxy-headers` | TLS and client-IP awareness must be supplied by an upstream proxy that the deployment must add |
| Abuse protection | None: no rate limit, lockout, CAPTCHA or delay on `POST /login` | Password guessing is bounded only by PBKDF2's per-attempt cost |
| Injection safety | All queries go through SQLAlchemy bound parameters; the browser writes responses with `textContent` | No string-concatenated SQL and no `innerHTML` sink exists anywhere in the tree |
| Secret management | No secret is configured: no API key, no signing key, no database credential | The only sensitive material is the password digests inside `shop.db`, which runs as root in the container because no `USER` is declared |
| Audit trail | None: no log statement anywhere, so failed logins and account creations leave no record | Incident reconstruction depends entirely on the hosting platform's request logs |

### 5.3.7 Architectural Assumptions and Constraints

| Assumption or constraint | Why the architecture depends on it | What breaks if it fails |
|---|---|---|
| The process runs with a writable working directory | `create_all` runs at import and `shop.db` is resolved relative to the working directory (`app.py:11`, `database.py:4`) | Import fails and no port is bound |
| `static/` exists at the working directory | `StaticFiles` validates the directory when constructed (`app.py:13`) | The process refuses to start at all |
| `templates/` exists at render time | `Jinja2Templates` does not validate until a render occurs (`app.py:14`) | Only `GET /` returns 500; data routes keep serving |
| A single process owns the store | Concurrency is bounded by one writer and the pool defaults; no WAL, no locking policy, no distributed coordination | A second container writes into the same file and contends on SQLite's lock, surfacing as 500s |
| Every caller is trusted | No authentication, authorization, rate limit, CORS policy or transport security exists | Any reachable client can create products and read any order |
| The catalogue fits in one unpaginated response | `GET /products` returns every row ordered by id (`app.py:39-41`) | Response time and payload grow linearly with the table |
| Money arithmetic tolerates binary floats | `Float` columns and `round(..., 2)` (`models.py:15,24`, `app.py:56`) | Rounding drift in totals; no currency or ledger model to correct it |
| Data may be discarded on redeploy | No `VOLUME`, no backup, no migration tool (`Dockerfile:1-7`, `app.py:11`) | Replacing the container destroys every row, with no restore path |
| Clients tolerate non-atomic multi-step purchases | Registration, product creation and order placement are separate requests with no compensation | A failure between steps leaves committed rows behind — a product with no order, or an order whose later failure cannot undo it |


## 5.4 Cross-Cutting Concerns

The cross-cutting mechanisms below are the ones the system actually implements, each followed by its gap. The pattern throughout is that a concern is handled only where a framework provides it by default: FastAPI supplies validation, Starlette supplies the 500 response, uvicorn supplies access logs, and the application itself supplies nothing.

### 5.4.1 Monitoring and Observability

| Signal | Provided by | Detail |
|---|---|---|
| Liveness | The application | `GET /health` returns the constant body `{"status": "ok"}` with no dependency resolution (`app.py:20-22`), so it reports process aliveness only, not store health |
| Readiness | Nothing | No readiness route, no `HEALTHCHECK` in the image, and no startup or warm-up probe exists; Docker cannot detect a hung process |
| Request volume and latency | uvicorn | The default access log line printed to stderr for each request; no aggregation, no percentiles, no dashboards |
| Error rate | uvicorn | `ERROR: Exception in ASGI application` plus a traceback on stderr per unhandled exception; no counter, no rate alarm |
| Metrics endpoint | Nothing | No Prometheus, statsd or OpenTelemetry dependency or instrumentation exists in any tracked file |
| Distributed tracing | Nothing | No trace or span is created, and no request or correlation identifier is generated, echoed or logged |
| Business telemetry | Nothing | No event, audit row or usage counter is written for registrations, logins or orders |
| Dependency health | Nothing | The store is probed only implicitly, when a data route happens to fail |

The consequence is a strictly binary observability posture: an operator can tell whether the process is up and can read per-request lines from stderr, and nothing more. Because `/health` resolves no dependency, the one signal the image exposes stays green during a total storage failure, so it cannot be used as a readiness gate for traffic.

### 5.4.2 Logging and Tracing

No module imports `logging` and no log statement exists anywhere in the repository; the only output is what uvicorn and Starlette emit themselves.

| Aspect | State of the system |
|---|---|
| Application logging | None. `app.py`, `database.py`, `models.py`, `schemas.py` and `security.py` contain no log call and no logger construction |
| Log configuration | None. No `dictConfig`, no `log_level` flag in `Dockerfile:7`, no `--log-config`; uvicorn's defaults apply (access log on, error log at info and above) |
| Structured output | None. Output is uvicorn's text format; there is no JSON formatter, no field set and no severity mapping |
| Correlation | None. No request id is generated, propagated or returned in a response header, so a client-facing error cannot be tied to a log line |
| Trace of business events | None. Account creation, catalogue authoring, successful logins and every order are invisible in logs; the database row is the only record |
| Trace of failures | Partial, and only by accident. An unhandled exception produces a traceback on stderr via Starlette's server-error middleware; a deliberate `HTTPException` (401, 404, 409) produces no log line at all |
| Sensitive-data handling | No log line exists, so no password or hash can leak through logging; equally, no positive control prevents a future log statement from doing so |
| Log destination | stderr of PID 1. The image declares no log driver, no rotation and no sidecar, so retention is whatever the host or platform provides |

For an adopter, the practical gap is that failed authentication attempts leave no trace anywhere in the system, and a 401 is indistinguishable in the logs from a 200 except by the access line's status field.

### 5.4.3 Error Handling Patterns

Error handling is centralised by the framework rather than by the application: four deliberate `HTTPException` raises, Pydantic's validation rejection, and Starlette's default conversion of anything else into a plain-text 500. There is no `try`/`except` block in any tracked file, no exception handler registered with `add_exception_handler`, no middleware, no `rollback()` call and no retry.

```mermaid
flowchart TD
    Req(["Inbound HTTP request"]) --> Coerce{"Path and body coerce<br/>to declared types?"}
    Coerce -->|no| P422["422 JSON detail array<br/>raised by FastAPI, no session opened"]
    Coerce -->|yes| Session["get_db yields a session"]
    Session --> Body{"Handler rule violated?"}
    Body -->|"duplicate email"| E409["409 Email already registered"]
    Body -->|"unknown email or bad hash"| E401["401 Invalid credentials"]
    Body -->|"user or product absent"| E404A["404 User not found / Product not found"]
    Body -->|"order id absent"| E404B["404 Order not found"]
    Body -->|"no rule violated"| Write["add, commit, refresh"]
    Write --> DBErr{"commit or query raises?"}
    DBErr -->|"IntegrityError, OperationalError, SQLITE_BUSY"| Escape["Exception escapes the handler<br/>no handler, no middleware"]
    DBErr -->|no| Ok["200 or 201 with serialised body"]
    Escape --> S500["500 text/plain Internal Server Error<br/>traceback on stderr only"]
    P422 --> Clean["get_db finally closes the session"]
    E409 --> Clean
    E401 --> Clean
    E404A --> Clean
    E404B --> Clean
    Ok --> Clean
    S500 --> Clean
```

| Error class | Signal | Behavioural consequence |
|---|---|---|
| Validation failure | 422 with Pydantic's `detail` array (`schemas.py:3-16`) | Rejected before the handler body and before a session exists; no partial write is possible |
| Business rule violation | 401, 404 or 409 with a fixed literal (`app.py:27,36,53,54,63`) | Deterministic and testable, but the literals are not error codes, so clients must match on prose |
| Persistence failure | Plain-text 500, no `detail`, no code (`app.py` has no `try`) | A client that parses `detail` on every error fails on the one class it cannot anticipate |
| Transaction failure | Implicit rollback by SQLAlchemy, then session close in `finally` (`database.py:12-13`) | Nothing to undo beyond the failed statement, because each request commits at most one row |
| Client-side failure | `Unable to load products: <message>` written into the page (`static/app.js:8`) | The user sees a sentence and may click again; nothing is retried automatically |
| Startup failure | Import crash, no port bound | No `HEALTHCHECK`, so the orchestrator learns of it only from the exit code |

Three architectural consequences follow. First, no error carries a machine-readable code, so error handling in any client is string matching. Second, no error carries a correlation id, so a 500 cannot be matched to a specific stderr traceback when several requests are in flight. Third, transient and permanent failures are indistinguishable — a raced unique-index violation and a full disk both arrive as the same shapless 500, so retry policy cannot be encoded without first changing the server.

### 5.4.4 Authentication and Authorization Framework

| Concern | Implemented mechanism | Gap |
|---|---|---|
| Identity proof | `POST /login` verifies a password against the stored PBKDF2 digest and returns `{"message": "Login successful", "user_id": id}` (`app.py:32-37`) | The response establishes nothing: no token, no cookie, no server-side session |
| Session management | None | There is no session store, no expiry, no logout route and no revocation path |
| Request authentication | None | No route declares a security dependency; `Depends` is used only for the database session (`app.py:25,33,40,44,50,61`) |
| Authorization model | None: no roles, scopes, ownership checks or tenant isolation | `GET /orders/{order_id}` returns any order to any caller; `POST /products` lets any caller extend the catalogue |
| Credential storage | PBKDF2-HMAC-SHA256, 120 000 iterations, per-hash 16-byte salt, constant-time compare (`security.py:3-14`) | No iteration metadata, no algorithm identifier, no rehash path, no pepper |
| Transport and browser policy | None | No TLS termination, no CORS configuration, no security headers; the cookie-less design means the browser flow needs no CORS because `static/app.js` calls the same origin |
| Abuse resistance | None | No rate limit, lockout or delay on `/login`, so guessing is bounded only by PBKDF2 cost per attempt |
| Auditability | None | Neither successful nor failed authentication is recorded |

The security architecture is therefore a credential store plus a verification function, deliberately stopping short of an authentication framework. That is sufficient for the demonstration workload — the only protected secret is a password hash that is never returned — but it makes the "registered user" and "order owner" concepts unrepresentable in the request path, which is why ownership checks are absent rather than optional.

### 5.4.5 Performance Requirements and SLAs

The repository states no latency, throughput, availability or recovery target, and contains no benchmark. The performance envelope below is therefore structural: it is derived from settings that do exist, not from measured production traffic.

| Bound | Value | Where it comes from |
|---|---|---|
| HTTP concurrency | One event loop plus up to 40 worker threads | Single `uvicorn` process (`Dockerfile:7`); AnyIO default thread limiter of 40 tokens, measured |
| Database concurrency | At most 15 live connections, one writer at a time | `QueuePool` size 5 with max overflow 10; SQLite write serialisation (`database.py:4`) |
| Checkout wait before failure | 30 seconds, then a pool-timeout exception surfaces as a 500 | Pool `timeout` default, measured |
| Lock wait inside SQLite | 5 000 ms, then `SQLITE_BUSY` surfaces as a 500 | Driver busy-timeout default, measured; no `PRAGMA` issued |
| Per-request crypto cost | 120 000 PBKDF2-SHA256 iterations on registration and login | `security.py:5,11` |
| Result-set bound | Unbounded on `GET /products`; no pagination, limit or filter parameters | `app.py:39-41` |
| Caching benefit | None beyond SQLite's 2 MiB page cache and framework validators on static files | `database.py:4`, `app.py:13` |
| Timeout, retry and circuit breaking | None anywhere in the server or client | Absence in every tracked file |

Two performance properties are worth stating explicitly because they constrain any deployment plan. First, latency is dominated by whichever of the three costs applies — query, hash, or lock wait — and none of them is instrumented, so the system cannot report its own latency. Second, throughput does not scale by adding workers: because handlers are synchronous and share one SQLite file, additional process workers or replicas convert queueing at the connection pool into lock contention at the file, and the failure mode changes from waiting to 500s.

### 5.4.6 Disaster Recovery Procedures

| Scenario | Recovery the repository supports | Data consequence |
|---|---|---|
| Process crash or restart | Restart the container; state lives only in `shop.db`, so recovery depends on the writable layer surviving | Rows persist only if the layer survived |
| Container replaced or image redeployed | Nothing recoverable from inside the system; no `VOLUME`, no backup, no export route | Every user, product and order is lost (`Dockerfile:1-7`) |
| Corrupted or drifted schema | Delete `shop.db` and restart; `create_all` recreates three empty tables (`app.py:11`) | Total loss of rows, with no migration or repair path |
| Store locked or disk full | Restart the process to release file locks; fix the filesystem | No data loss if the file is intact |
| Missing `templates/` | Restore the directory; the next request renders correctly because nothing is cached | No data loss; only `GET /` is affected |
| Missing `static/` | Rebuild the image and restart; the process cannot start without the directory | No data loss, but total unavailability until redeployed |
| Accidental row deletion or corruption | No `UPDATE` or `DELETE` route exists, so this can only happen out of band; repair requires editing `shop.db` directly | No in-system tooling to detect or fix it |
| Ransomware or host loss | Nothing: no off-host copy, no snapshot policy, no replication | Total loss |

Recovery point and recovery time objectives are undefined, and the architecture supports no better than "restart, or delete the database". The single highest-value addition an adopter can make is a declared volume or bind mount for `shop.db`; without it every other recovery procedure is moot, because the container's writable layer is the only copy.

### 5.4.7 Configuration and Secret Management

| Aspect | State of the system |
|---|---|
| Configuration sources | Source literals only: `sqlite:///./shop.db` (`database.py:4`), `directory="static"` (`app.py:13`), `directory="templates"` (`app.py:14`), title and version strings (`app.py:12`) |
| Environment indirection | None — no `os.environ` or `getenv` call exists in any tracked file, and no Pydantic `BaseSettings` model is defined |
| Container configuration | No `ENV`, no build arguments and no entrypoint script (`Dockerfile:1-7`) |
| Parameterisation hooks | The engine and the template and asset directories are module-level singletons, so a test or deployment cannot redirect them without editing source or monkey-patching |
| Secrets | None are configured. No API key, signing key or database credential exists; the only sensitive data is password digests inside `shop.db` |
| Secret exposure surface | The image installs dependencies as root, runs as root and declares no volume, so anyone with access to the container filesystem reads every digest |
| Environment parity | Development, test and production differ only in the working directory used to start the process; the tests share the production database file because nothing can redirect it |

This is a deliberate consequence of ADR-12 and ADR-13 rather than an oversight: removing configuration removed the environment contract along with it. Any deployment that needs more than one environment — or any test suite that needs isolation — must first introduce a configuration seam where the literals now sit.


## 5.5 References

Every claim in this section rests on a file in the repository or on a measurement taken against the code as it stands. No web source was consulted, and the repository holds no design document or decision record beyond the files listed below.

- `app.py` — the composition root and entire HTTP surface: import-time `create_all`, app object, `/static` mount, Jinja2 environment, and the eight handlers with their status codes, error literals, commit/refresh sequence and server-side total arithmetic
- `database.py` — the engine bound to `sqlite:///./shop.db` with `check_same_thread=False`, the `autocommit=False`/`autoflush=False` session factory, the declarative `Base`, and the `get_db` generator whose `finally` closes the session
- `models.py` — the `users`, `products` and `orders` tables, their column types and constraints, the declared-but-unenforced foreign keys, and the absence of relationships, timestamps and status columns
- `schemas.py` — `UserCreate`, `ProductCreate` and `OrderCreate` with every field constraint, and the absence of a `total` field or any response model
- `security.py` — PBKDF2-HMAC-SHA256 at 120 000 iterations, the 16-byte `os.urandom` salt, the `salt_hex$digest_hex` storage format, `hmac.compare_digest` and the fail-closed parse
- `templates/index.html` — the single page's DOM contract (`load`, `output`), its `/static/app.js` reference, and the absence of any Jinja2 expression
- `static/app.js` — the one `fetch("/products")` client call, its single `catch`, and `textContent` output
- `requirements.txt` — the seven exact pins that define the runtime and test dependency set
- `Dockerfile` — the single-stage `python:3.12-slim` build, `WORKDIR /app`, the requirements-before-source cache ordering, `EXPOSE 8000`, and the exec-form `uvicorn app:app` command with no `USER`, `HEALTHCHECK`, `VOLUME` or `ENV`
- `README.md` — the single heading `# PIT_7651`, establishing that the repository documents no architecture of its own
- `tests/test_api.py` — the exact `/health` body assertion and the 422 rejection of a negative price
- `tests/test_e2e.py` — the end-to-end purchase flow asserting status codes and the 99.98 order total, and its dependence on the shared `shop.db`
- `static/` — the folder served by the `StaticFiles` mount
- `templates/` — the folder read by `Jinja2Templates`, whose absence degrades only `GET /`
- `tests/` — the verification layer, holding no fixtures, configuration or isolation
- repository root — the definitive inventory of twelve tracked files, with no `pyproject.toml`, migration directory, CI workflow, compose file or infrastructure code
- Measured runtime facts used throughout: route table of twelve entries (four framework documentation routes plus eight handlers on seven paths), OpenAPI info `Shop Demo API` 1.0.0 over seven paths, handler execution on an `AnyIO worker thread` with a 40-token limiter, `QueuePool` size 5 with max overflow 10 and a 30-second timeout, SQLite `journal_mode=delete`, `busy_timeout` 5 000 ms, `cache_size` -2000, and a plain-text `Internal Server Error` for unhandled exceptions
- Repository history — two commits on branches `Dec09_PIT` and `main`, confirming no architectural evolution to document


# 6. SYSTEM COMPONENTS DESIGN

## 6.1 Core Services Architecture

### 6.1.1 Applicability Determination

**Determination.** Core Services Architecture is not applicable for this system. The repository defines no independently deployable service, no inter-service network call, no service registry, no load balancer and no cross-process coordination primitive. It defines one ASGI application that serves eight operations from one process: `app = FastAPI(title="Shop Demo API", version="1.0.0")` at `app.py:12` behind `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` at `Dockerfile:7`. Every capability this section normally enumerates — service boundaries, inter-service communication, discovery, load balancing, circuit breaking, autoscaling, failover — is therefore either absent or reduced to a single in-process mechanism, and the sub-sections that follow record which of the two applies in each case.

**Why the determination holds.** The evidence is whole-repository rather than representative. The repository tracks exactly twelve files (`git ls-files`: five application modules, two browser assets, two test modules, `requirements.txt`, `Dockerfile`, `README.md`), root listing shows nothing else, and searches for compose files, Kubernetes manifests, Terraform, nginx configuration, a `Procfile`, a gunicorn or other process manager, or a `.env` file return no results. A case-insensitive search of all twelve tracked files for `retry`, `timeout`, `circuit`, `breaker`, `discovery`, `load balanc`, `replica`, `failover`, `fallback`, `redundan`, `worker`, `scale`, `healthcheck`, `proxy`, `restart`, `backup`, `shard`, `cluster`, `queue`, `async def` and `middleware` returns two matches, both unrelated tokens: `check_same_thread` (`database.py:4`) and `viewport` (`templates/index.html:2`). There is no outbound HTTP client in the runtime dependency set (`requests`, `boto3`, `redis`, `celery` and equivalents appear nowhere), and the only network leg in the whole system is the inbound one to port 8000.

| Capability the prompt asks about | Status in this repository | Evidence |
|---|---|---|
| Independent deployable services | Absent — one image, one process, one application object | `Dockerfile:1-7`, `app.py:12` |
| Inter-service network calls, message brokers, queues | Absent — no outbound client, no queue dependency, no event publication | `requirements.txt:1-7`, absence search above |
| Service discovery and registry | Absent — the port and host are literals in the start command; no environment indirection anywhere | `Dockerfile:7`, `database.py:4`, `app.py:13-14` |
| Load balancing | Absent from the repository; only obtainable from infrastructure outside it | `Dockerfile:7` (no `--workers`), no orchestration artefacts |
| Circuit breaker, retry, backoff, fallback | Absent — every failure degrades to the same plain-text 500 | `app.py:16-64` (no `try`), measured in 6.1.2.4 |
| Autoscaling, replicas, failover | Absent — no `HEALTHCHECK`, no restart policy, no replica definition | `Dockerfile:1-7` (no `HEALTHCHECK`, no `VOLUME`) |
| Connection pooling as the one concurrency control | Present — `QueuePool` of 5 with overflow 10 and a 30 s checkout timeout | `database.py:4`, measured pool attributes |
| Liveness endpoint | Present but minimal — constant body, resolves no dependency | `app.py:20-22` |

**What this section documents instead.** The single service still has internal component boundaries, a measurable scaling envelope and an observable resilience posture, and an adopter needs all three. The sub-sections therefore cover the module-level components and the one boundary that exists (6.1.2), the measured scaling envelope and its limits (6.1.3), and the failure behaviour observed under storage faults, lock contention and concurrency (6.1.4). Each capability is reported as either implemented or absent, with the file and behaviour that establishes it, so that a gap can be read as "not needed for this workload" or "not yet built" rather than as an omission in the documentation.

Where this section states an absence, that statement rests on one of two things: a search of every tracked file, or the measured behaviour of the running application on the pinned stack (`fastapi==0.115.12`, `sqlalchemy==2.0.38`, `uvicorn==0.34.0`, Python 3.12.3). Behavioural statements below — for example that a locked store produces a 500 after a 5.01 s wait, or that a second process does not increase write throughput — are measurements, not inferences from configuration. Error-flow mechanics and observability signals are covered in section 5.4 and are referenced here rather than restated.


### 6.1.2 Service Components

The service boundary in this system is the process boundary. Inside it there are seven runtime components and two packaging artefacts, all named in section 5.1.2 and not re-enumerated here; what follows is their responsibility at that boundary, the protocol each speaks, and the mechanisms a distributed design would place between them, marked present or absent.

#### 6.1.2.1 Service Boundaries and Responsibilities

| Component | Responsibility at the service boundary | Exclusive control it holds | Evidence |
|---|---|---|---|
| HTTP composition root (`app.py`) | Accepts every inbound connection, coerces inputs, applies business rules, returns JSON or HTML | The route table; the import-time schema bootstrap; the only place `commit()` is called | `app.py:11-64` |
| Persistence plumbing (`database.py`) | Translates ORM work into one SQLite connection per request and releases it afterwards | The single engine and `QueuePool` toward `shop.db` | `database.py:4-13` |
| Domain model (`models.py`) | Defines the three tables and column constraints the service enforces | The persisted shape of `users`, `products`, `orders` | `models.py:5-24` |
| Request contracts (`schemas.py`) | Rejects malformed input before a handler or session exists | The accepted request vocabulary of four operations | `schemas.py:3-16` |
| Credential utility (`security.py`) | Converts a password to a salted PBKDF2 digest and verifies it | The credential format stored in `users.password_hash` | `security.py:3-14` |
| Presentation assets (`templates/`, `static/`) | Deliver the one HTML page and the one browser script | The only browser-reachable non-JSON surface | `app.py:13-14,18`, `templates/index.html:1-4`, `static/app.js:1-9` |
| Verification suite (`tests/`) | Asserts the liveness body, one validation rejection and the purchase arithmetic | Nothing at runtime; drives the same in-process app | `tests/test_api.py:6-11`, `tests/test_e2e.py:7-19` |

Four boundary rules follow from the code and constrain any redesign:

- **One writer.** `shop.db` is reached only through the process-local engine (`database.py:4`); no component holds a second store, cache or replica, so there is exactly one authoritative copy of every row.
- **One deployable unit.** Routes, assets, templates and the schema bootstrap all live in the same image, so a change to any component ships the whole service and no partial version skew is possible.
- **Schema ownership is implicit.** `Base.metadata.create_all(bind=engine)` runs at import (`app.py:11`), so the schema is created by whichever process starts first and no component owns migrations.
- **No authentication boundary.** No component enforces identity or ownership (`app.py:16-64` resolves `Depends` only for `get_db`), so the service boundary is the only access boundary in the system.

#### 6.1.2.2 Inter-Service Communication Patterns

All communication is either inbound HTTP or an in-process call. There is no second service to talk to, and no outbound leg of any kind: no HTTP client, no message broker producer, no scheduler and no webhook.

| Communication leg | Mechanism | Failure semantics observed |
|---|---|---|
| API client → service | HTTP/1.1, JSON bodies, eight operations on seven paths; validated by Pydantic before dispatch | 422 with a `detail` array for bad input; 401/404/409 literals for rule violations; plain-text 500 otherwise |
| Browser → service | Same-origin `fetch("/products")` from `static/app.js:5`; HTML on `GET /`; static file from the `/static` mount | Failure surfaces only as the sentence `Unable to load products: <message>` in the page (`static/app.js:8`) |
| Route handler → credential utility | Direct Python call in the same thread (`app.py:28,35`) | No I/O; a malformed stored digest returns `False` instead of raising (`security.py:13-14`) |
| Route handler → database session | `Depends(get_db)` yields one `SessionLocal()` per request, closed in a `finally` (`database.py:8-13`) | Any driver or ORM exception escapes the handler and becomes a plain-text 500 |
| Service → store | SQLAlchemy 2.0 ORM over the stdlib pysqlite driver, in-process, over a file path | Contention appears as a 5.01 s wait then `SQLITE_BUSY` → 500; pool exhaustion as a 30 s wait then 500 |
| Service → documentation consumers | Framework-generated `/openapi.json`, `/docs`, `/redoc` built from the live route table | Cannot drift from the code; the interactive pages load CDN assets in the browser, not on the server |

Handlers are declared `def`, not `async def`, so FastAPI dispatches each to the AnyIO worker thread pool (default limiter measured at 40 tokens). That makes the effective internal concurrency model "up to 40 blocking threads sharing one 15-connection pool", which is why the store, not the event loop, is the contention point.

**Figure 6.1-1 — Service interaction diagram.** Client tier, the single service boundary, and the in-process store, with every communication leg the repository defines.

```mermaid
flowchart LR
    subgraph ClientTier["Client tier — outside the service boundary"]
        BrowserClient["Browser<br/>templates/index.html + static/app.js"]
        ApiClient["JSON API client<br/>and pytest TestClient"]
        DocsConsumer["Documentation consumer<br/>/openapi.json /docs /redoc"]
        Probe["Liveness probe<br/>operator or platform"]
    end
    subgraph ServiceProcess["Service boundary — one uvicorn process, one FastAPI app, port 8000"]
        Router["Route dispatch<br/>8 sync handlers, app.py:16-64"]
        Validator["Pydantic request contracts<br/>schemas.py"]
        Crypto["Credential utility<br/>security.py"]
        SessionDep["get_db request dependency<br/>database.py:8-13"]
        TemplateEngine["Jinja2Templates<br/>templates/"]
        StaticMount["StaticFiles mount<br/>/static"]
        Liveness["GET /health<br/>no dependency resolved"]
    end
    subgraph StorageTier["Storage tier — in-process, no database server"]
        Pool["QueuePool<br/>size 5, overflow 10, timeout 30 s"]
        DbFile[("shop.db<br/>users, products, orders")]
    end

    BrowserClient -->|"GET / returns HTML"| Router
    BrowserClient -->|"GET /static/app.js"| StaticMount
    BrowserClient -->|"fetch GET /products"| Router
    ApiClient -->|"JSON request"| Validator
    DocsConsumer -->|"schema request"| Router
    Probe -->|"GET /health"| Liveness
    Validator --> Router
    Router --> TemplateEngine
    Router --> Crypto
    Router --> SessionDep
    Router -.->|"no dependency"| Liveness
    SessionDep --> Pool
    Pool --> DbFile
```

The absence of a network hop inside the system removes an entire class of problems — no partitions, no serialization cost, no partial-failure domain, no version skew between services — and concentrates every failure in one place, the store, as 6.1.4 shows.

#### 6.1.2.3 Service Discovery and Load Balancing

Neither mechanism exists. Discovery is replaced by four literals, and balancing is left entirely to whatever sits outside the container.

| Concern | Implementation observed | Consequence |
|---|---|---|
| Bind address | `--host 0.0.0.0 --port 8000` in the exec-form command (`Dockerfile:7`); `EXPOSE 8000` (`Dockerfile:6`) | Callers must know the address out of band; no registry, DNS name or environment override exists |
| Client-side addressing | The browser script uses the relative path `/products` (`static/app.js:5`); tests import the app object in-process (`tests/test_api.py:2`) | The only "discovery" is same-origin resolution by the browser; no configurable base URL, no retry against another instance |
| Health contract for infrastructure | `GET /health` returns a constant body (`app.py:20-22`) | Usable as a liveness probe, unusable as readiness: it stayed 200 while a lock held the store for 5.01 s and all data routes returned 500 |
| Load balancing | Nothing in the repository; a single process accepts all traffic, queueing first at the kernel backlog, then at the 40-thread limiter, then at the 15-connection pool | Any balancing is an infrastructure decision that the code neither requires nor resists |
| Session affinity | Not needed: no request depends on another, since login issues no token, cookie or server-side session (`app.py:32-37`) | Any balancing algorithm is safe; replicas can be interchangeable from the client's point of view |

Two measurements bound what balancing replicas can achieve. Reads scale across processes that share the file — 200 concurrent `GET /products` against a 200-row catalogue took 2.05 s on one process and 1.22 s across two. Writes do not: 120 concurrent registrations took 1.20 s on one process and 1.98 s across two, because SQLite admits one writer at a time. A load balancer in front of replicas therefore improves read throughput and makes write latency worse unless the store changes.

#### 6.1.2.4 Circuit Breaker, Retry, and Fallback Mechanisms

None of the three exists in the server, the client or the tests. Every fault below was produced against the running application, and each ends in the same response.

| Fault injected | Wait before the response | Response | Recovery path present |
|---|---|---|---|
| Another connection held `BEGIN EXCLUSIVE` on `shop.db` | 5.01 s (SQLite `busy_timeout`, no `PRAGMA` set) | 500 `Internal Server Error`, `text/plain` | None; the request is lost and the client must decide alone |
| 15 connections checked out of `QueuePool` (5 + overflow 10) | 30.0 s, then `QueuePool limit ... connection timed out` | 500 `Internal Server Error` | None; no queueing policy, no shed-load response |
| `shop.db` replaced with a non-database file | Immediate | `POST /users` → 500; `GET /products` served `[]` from the already-open handle | None; no integrity check, no self-healing |
| Eight concurrent `POST /users` with one email, across two processes | 0.05 s | 1 × 201 and 7 × 500; stderr shows `UNIQUE constraint failed: users.email` escaping `app.py:29` | None; the pre-check at `app.py:26` is not atomic with the insert, and no handler catches the `IntegrityError` |

- **Circuit breaking: absent.** There is no state that opens after repeated failures. Each request re-attempts the store and each pays the full wait; a sustained lock produces a sustained stream of 5 s waits and 500s with no fast-fail path.
- **Retry: absent in both tiers.** The server has no `try` block in any module. The browser client makes one `fetch` and writes an error sentence (`static/app.js:5-8`). No test exercises a retry. Because no dependency client exists, there is nothing that could retry internally either.
- **Fallback: effectively absent.** The only graceful branch in the codebase is credential verification, which returns `False` when the stored digest cannot be parsed (`security.py:13-14`) — a fail-closed check, not a degraded mode. `get_db`'s `finally: db.close()` (`database.py:12-13`) releases the session on the error path; it is cleanup, not recovery.
- **Retry safety is compromised by design.** No operation carries an idempotency key, and no table has a uniqueness constraint on order identity (`models.py:5-24`), so a client that retries `POST /orders` after an ambiguous 500 can create a duplicate order. Only the idempotent reads (`GET /products`, `GET /orders/{order_id}`, `GET /health`) are safe to retry blindly.


### 6.1.3 Scalability Design

Scalability in this system is bounded by four settings that exist and one that does not. The settings that exist are the single uvicorn worker (`Dockerfile:7`), the AnyIO thread limiter at 40 tokens, the `QueuePool` of 5 with 10 overflow (`database.py:4`) and SQLite's single-writer rule; the one that does not is any configuration layer, so none of the four can be changed without editing source or the start command.

#### 6.1.3.1 Horizontal and Vertical Scaling Approach

| Scaling dimension | What the repository supports | Measured effect | Binding limit |
|---|---|---|---|
| Vertical, in-process concurrency | 40 worker threads for synchronous handlers (framework default, not configured); pool of 5 + 10 overflow connections | 200 concurrent `GET /health` in 0.33 s; 200 concurrent `GET /products` in 2.05 s | Beyond 15 concurrent queries, requests wait up to 30 s for a connection, then fail |
| Vertical, host resources | Nothing declared: no CPU or memory limit, no `ENV` tuning, no `--workers`, no `--limit-concurrency` | Resident set ~96 MB and ~91 MB for two separate process instances | Scale-up is an infrastructure act, not a repository setting |
| Horizontal, more processes | Possible only as additional containers started by hand; the image fixes one process and no orchestration artefact exists | Reads improve: 200 concurrent `GET /products` 2.05 s → 1.22 s across two processes. Writes degrade: 120 concurrent `POST /users` 1.20 s → 1.98 s | SQLite admits one writer; every replica must share `shop.db` to stay consistent |
| Horizontal, database tier | Not applicable: no database server to replicate, no read replica, no sharding key | A row written on one process is visible to the other immediately (measured) | The single file is both the scaling unit and the single point of failure |

Three consequences are architectural rather than operational. First, the service is safe to replicate for reads because it is stateless per request — login returns a message and an id, with no token, cookie or server-side session (`app.py:32-37`) — so no affinity is required. Second, replication only makes sense if replicas share one `shop.db`; if each container keeps its own writable layer, the replicas diverge and the system has no single answer for `GET /products`. Third, the write path does not scale with process count under any configuration of this code, so write capacity is a property of the file, not of the deployment.

**Figure 6.1-2 — Scalability architecture.** The current single-replica topology, the hand-built scale-out option, and the store limits that bound both.

```mermaid
flowchart TB
    subgraph Traffic["Inbound traffic"]
        Clients["JSON API clients<br/>and browser"]
    end
    subgraph CurrentTopology["Current topology — one replica, as built"]
        SingleProc["uvicorn app:app<br/>single process, no --workers"]
        Threads["AnyIO worker threads<br/>40 tokens"]
        SinglePool["QueuePool<br/>5 + 10 overflow, 30 s checkout"]
    end
    subgraph ScaledTopology["Hand-built scale-out — outside the repository"]
        Balancer["External load balancer<br/>not defined here"]
        ReplicaA["Replica A<br/>own threadpool and pool"]
        ReplicaB["Replica B<br/>own threadpool and pool"]
    end
    subgraph StoreLimits["Store limits that bound every option"]
        SharedFile[("shop.db<br/>one file, shared to stay consistent")]
        WriterLock["One writer at a time<br/>busy_timeout 5000 ms"]
    end

    Clients --> SingleProc
    SingleProc --> Threads
    Threads --> SinglePool
    SinglePool --> SharedFile
    Clients --> Balancer
    Balancer --> ReplicaA
    Balancer --> ReplicaB
    ReplicaA --> SharedFile
    ReplicaB --> SharedFile
    SharedFile --> WriterLock
```

#### 6.1.3.2 Auto-Scaling Triggers and Resource Allocation

No autoscaling mechanism exists, and none of the signals an autoscaler needs is exposed.

| Signal an autoscaler would use | Available in this system | Why it cannot drive scaling |
|---|---|---|
| Request rate or latency metric | No | No metrics endpoint in any tracked file; uvicorn's access log is unstructured stderr text |
| CPU utilisation | Only from the host | The process exposes nothing; a scheduler would have to infer it from the container |
| Queue depth or saturation | No | Thread limiter and pool occupancy are internal and unpublished; a saturated pool is visible only as a 30 s stall ending in a 500 |
| Readiness for traffic gating | No | `GET /health` returned 200 while a lock held the store and every data route returned 500, so gating on it admits traffic to a failing instance |
| Restart on failure | No | The image declares no `HEALTHCHECK` (`Dockerfile:1-7`), so a hung process is indistinguishable from an idle one |

Resource allocation is equally undeclared. The image runs as root because no `USER` directive exists, declares no memory or CPU constraint, and stores nothing outside the container's writable layer because no `VOLUME` exists. The only quotas in force are internal: 40 worker threads per process and 15 pooled connections per process. Because each additional process opens its own pool with its own 5-connection floor and 30 s checkout, adding replicas multiplies connection attempts against one file while the writer count stays at one.

#### 6.1.3.3 Performance Optimization Techniques

| Technique | Status | Where it appears |
|---|---|---|
| Move blocking I/O off the event loop | Present | All handlers are `def`, so FastAPI dispatches them to worker threads (`app.py:16-64`) |
| Connection reuse | Present | `QueuePool` from the module-level engine, 5 kept open plus up to 10 overflow (`database.py:4`) |
| One session per request, released on both paths | Present | `get_db` yields and closes in `finally` (`database.py:8-13`) |
| Avoid per-request DDL | Present | Schema created once at import via `create_all` (`app.py:11`) |
| Indexed lookups on the hot predicates | Present | `email` is unique and indexed; `id` is the primary key on all three tables (`models.py:5-24`) |
| Conditional GET for assets | Present | `StaticFiles` emits `etag` and `last-modified` for `/static/app.js` (`app.py:13`) |
| Store-level page cache | Present, untuned | SQLite `cache_size = -2000` (2 MiB); no `PRAGMA` is issued anywhere |
| Response pagination or field filtering | Absent | `GET /products` returns every row in one body: 200 rows produced a 10 235-byte response, so payload grows linearly with the catalogue |
| Caching tier or HTTP caching | Absent | No cache client, no `Cache-Control` header, no application memoisation |
| Compression | Absent | No `GZipMiddleware`; large JSON bodies ship uncompressed |
| Write-ahead logging or reader/writer separation | Absent | `journal_mode=delete` was measured; readers block behind a writer, which is why a held lock turned a `GET` into a 500 after 5.01 s |
| Asynchronous handlers or batching | Absent | No `async def` in any tracked file; no batch endpoint |

The dominant per-request cost is deliberately placed on the credential path: 120 000 PBKDF2-HMAC-SHA256 iterations with a 16-byte salt (`security.py:5,11`) measured ~22.5 ms per hash, so registration and login cost roughly an order of magnitude more than a catalogue read (~2.5 ms). Any adjustment to that iteration count changes capacity for the two credential routes and nothing else. There is no N+1 exposure to optimise away because `models.py` declares no `relationship()` and every query returns a single table.

#### 6.1.3.4 Capacity Planning Guidelines

| Bound | Value in this system | Planning implication |
|---|---|---|
| In-flight requests per process | 40 worker threads (framework default) | Above 40 concurrent requests, work queues in the event loop regardless of pool state |
| Concurrent queries per process | 15 connections (5 + 10 overflow) | Saturation surfaces as a 30 s wait, then a 500; there is no queue metric to watch |
| Concurrent writers, whole system | 1, enforced by SQLite | Write throughput cannot be raised by adding processes; measured 120 concurrent writes at 1.20 s on one process versus 1.98 s on two |
| Lock wait before failure | 5 000 ms `busy_timeout` (driver default, not set in source) | A writer holding the file longer than 5 s converts every concurrent read and write into a 500 |
| Credential cost per call | ~22.5 ms per PBKDF2 hash at 120 000 iterations | Registration and login capacity is roughly 44 per second per core-saturating thread, independent of the store |
| Read throughput observed | ~98 req/s one process, ~164 req/s two processes (200 concurrent, 200-row payload) | Read capacity scales with replicas; the 10 KB payload repeats on every call, so client caching matters as much as server capacity |
| Memory footprint | ~91-96 MB resident per process instance | Capacity is bounded per replica at roughly 100 MB before any host limit |
| Durable data | One `shop.db` file on the container's writable layer, no volume declared | Storage capacity and retention are unbounded in code and unpreserved across container replacement |

A defensible planning approach for this codebase, given those bounds, is to size for the write path first: one process handling writes, with read replicas added only against a shared volume, and headroom on the 5 s lock budget rather than on CPU. Because no latency target, timeout or retry budget is defined anywhere in the repository (see section 4.8), those numbers must be set by the deployment, and the system cannot report whether it met them.


### 6.1.4 Resilience Patterns

Resilience in this system rests on two things that do work — a per-request session that is always closed, and a database-level uniqueness constraint — and on nothing else. There is no replica, no backup, no restart policy, no circuit breaker and no degraded mode; every fault that reaches the store becomes the same plain-text 500.

#### 6.1.4.1 Fault Tolerance Mechanisms

| Fault class | Behaviour observed on the pinned stack | Tolerance that exists | Evidence |
|---|---|---|---|
| Store write lock held by another connection | 5.01 s wait, then 500 for both `GET /products` and `POST /users`; `GET /health` stayed 200 | None beyond the 5 s driver busy timeout; requests are lost, not queued | measured with an external `BEGIN EXCLUSIVE` |
| Connection pool exhausted | 30.0 s wait, then 500 with `QueuePool limit of size 5 overflow 10 reached` | None; the checkout timeout is the only bound | measured with 15 held connections |
| Duplicate email in a concurrent race | 1 × 201, 7 × 500, `UNIQUE constraint failed: users.email` escaping `app.py:29` | The unique index keeps the data correct; the client sees a 500 instead of a 409 | measured, 8 concurrent, single and dual process |
| Corrupted store file | `POST /users` → 500 immediately; a read served `[]` from an already-open handle | No integrity check, no self-healing | measured |
| Unhandled exception in any handler | 500 `Internal Server Error`, `text/plain`, traceback on stderr only | Starlette's server-error middleware contains the exception so the process survives | `app.py` has no `try`; `5.4.3` |

Three properties follow. The process is durable — no fault observed kills it, because the framework converts exceptions into responses. The data is protected only where the schema protects it — the unique email index and the primary keys, with foreign keys unenforced because `foreign_keys=0` was measured and no `PRAGMA` is issued. And every fault is reported identically, so a client cannot distinguish a transient lock from a permanent corruption without out-of-band knowledge.

**Figure 6.1-3 — Resilience pattern implementations.** The request path, each point at which a fault becomes a terminal 500, and the two responses that remain available.

```mermaid
flowchart TD
    Request(["Inbound request on port 8000"]) --> Route{"Route and body valid?"}
    Route -->|"no"| R422["422 validation detail<br/>no session opened"]
    Route -->|"yes"| Session["get_db yields one SessionLocal"]
    Session --> Checkout{"Connection available<br/>within 30 s?"}
    Checkout -->|"no"| PoolFail["500 Internal Server Error<br/>no retry, no 503"]
    Checkout -->|"yes"| StoreAccess{"Store reachable and<br/>unlocked within 5 s?"}
    StoreAccess -->|"no"| StoreFail["500 Internal Server Error<br/>no circuit breaker"]
    StoreAccess -->|"yes"| Business{"Business rule violated?"}
    Business -->|"duplicate email"| R409["409 Email already registered"]
    Business -->|"bad credentials"| R401["401 Invalid credentials"]
    Business -->|"missing user, product or order"| R404["404 Not Found literal"]
    Business -->|"no"| Commit{"Commit succeeds?"}
    Commit -->|"no"| CommitFail["500 Internal Server Error<br/>IntegrityError escapes"]
    Commit -->|"yes"| Ok["200 or 201 with serialised row"]
    R422 --> Close["get_db finally closes the session"]
    R409 --> Close
    R401 --> Close
    R404 --> Close
    Ok --> Close
    PoolFail --> Close
    StoreFail --> Close
    CommitFail --> Close
    Close --> Done(["Response returned; no alert, no metric, no log line"])

    subgraph Unaffected["Surfaces that keep answering during a store fault"]
        Health["GET /health returns 200 with a constant body"]
        Page["GET / renders templates/index.html"]
    end
    Request -.->|"no dependency resolved"| Health
    Request -.->|"no dependency resolved"| Page
```

#### 6.1.4.2 Disaster Recovery and Data Redundancy

Data redundancy is zero. There is exactly one copy of every row, in one SQLite file, opened through one engine (`database.py:4`), and no mechanism anywhere in the repository produces a second copy.

| Redundancy mechanism | Present | Consequence |
|---|---|---|
| Replication or standby | No | No second copy exists at any moment; the store is a single point of failure and a single point of loss |
| Backup, snapshot or export endpoint | No | Recovery depends entirely on what the host copies; no route emits a dump |
| Write-ahead log | No — `journal_mode=delete` measured | The rollback journal protects a single transaction, not the database across a crash of the volume |
| Declared volume | No — the image has no `VOLUME`, so `shop.db` lives in the container's writable layer | Replacing the container discards every user, product and order |
| Foreign-key enforcement | No — `foreign_keys=0` measured, no `PRAGMA` issued | Orphan orders cannot be detected or prevented at the store level |
| Schema recovery | Partial, destructive | `create_all` at import (`app.py:11`) recreates three empty tables if the file is removed; it repairs structure by discarding content |

Recovery objectives are undefined: no RPO, RTO, retention or restore procedure is stated in any file, and section 5.4.6 records the same conclusion from the operations angle. What the repository does support is a narrow, destructive set of recoveries.

| Scenario | Recovery the code permits | Data consequence |
|---|---|---|
| Process crash or hang | Restart the container; the schema bootstrap is idempotent, so a clean start is enough | Rows survive only if the writable layer survived |
| Store locked by an orphaned writer | Restart the process, which drops its connections and releases the file lock | No loss if the file is intact |
| Corrupt or drifted schema | Delete `shop.db` and restart | Total loss of rows |
| Container replaced, image redeployed | Nothing recoverable from inside the system | Total loss of rows |
| Missing `static/` directory | None at runtime: the mount is created at import, so the process fails to start | No data loss; total unavailability until redeployed |

#### 6.1.4.3 Failover Configurations

No failover configuration exists. There is no standby, no replica promotion, no leader election, no health-gated restart and no second listening address.

| Failover element | State in the repository | Effect |
|---|---|---|
| Health-gated restart | No `HEALTHCHECK` in the image (`Dockerfile:1-7`) | A hung process looks healthy to the platform, which has no signal to restart it |
| Automatic restart policy | Not expressible in the repository; depends on the container runtime | A crash is visible only as an exit code; no in-image supervision |
| Replica or standby instance | None declared; scaling is manual (see 6.1.3.1) | No automatic takeover; traffic stops with the single process |
| Shared-state handover | Possible in principle: a second process pointed at the same working directory sees committed rows immediately (measured) | A manually started standby can serve the same data, but both processes then contend for the single writer |
| Start-up degradation | None; start-up is all-or-nothing | A missing `static/` directory raises `RuntimeError: Directory 'static' does not exist` at import and the process never binds a port; a missing `templates/` directory instead leaves `GET /health` and all data routes working while only `GET /` returns 500 |

#### 6.1.4.4 Service Degradation Policies

There is no degradation policy, and the responses the system does produce are the inverse of a useful one.

| Degradation level a service could offer | Implemented here | Observed behaviour instead |
|---|---|---|
| Serve cached reads while the store is unavailable | No | Reads fail exactly like writes; a locked file turned `GET /products` into a 500 after 5.01 s |
| Enter read-only mode under write pressure | No | Reads and writes fail together because journal mode is `delete` and there is no snapshot isolation |
| Shed load with 503 and `Retry-After` | No | Overload surfaces as a 30 s stall and then a plain-text 500, so clients cannot back off correctly |
| Keep informational surfaces up | Yes, by construction rather than by policy | `GET /health` returned 200 and `GET /` returned 200 while every data route returned 500 |
| Report degraded status to probes | No | The one probe always answers `{"status": "ok"}`, so the platform is told the service is fine while it is not |
| Protect shared resources from abuse | No | No rate limit or lockout on `POST /login`; guessing is bounded only by ~22.5 ms of PBKDF2 work per attempt |

The practical consequence is a service that never degrades gracefully but often degrades silently: during a store fault an operator watching only the liveness probe and the landing page sees a healthy system, while clients see uniform 500s with no error code, no correlation id and no log line. Any degradation policy added later would need three things this codebase does not yet have — a readiness signal that touches the store, an error class that distinguishes transient from permanent, and a client-side retry budget.


### 6.1.5 Diagram Inventory

Three diagrams belong to this section, one per required view: service interaction, scalability, and resilience. Each is embedded in the sub-section it explains and is listed here with its location and the claim it supports.

| Figure | Appears in | What the diagram establishes |
|---|---|---|
| Figure 6.1-1 — Service interaction diagram | 6.1.2.2 | The complete set of communication legs the repository defines: four inbound client types, one service boundary holding seven components, and one in-process store reached only through `get_db` and the `QueuePool`; no outbound leg exists |
| Figure 6.1-2 — Scalability architecture | 6.1.3.1 | The single-replica topology as built (`Dockerfile:7`, 40-thread limiter, 5 + 10 pool) beside the hand-built scale-out option, with the store's single-writer limit drawn as the bound that applies to both |
| Figure 6.1-3 — Resilience pattern implementations | 6.1.4.1 | Every point in the request path where a fault becomes a terminal plain-text 500 (pool checkout, store access, commit), the four deliberate error responses, and the two surfaces that keep answering because they resolve no dependency |

The two required tables that carry structured detail beyond the diagrams — the capability assessment in 6.1.1 and the fault-per-wait measurements in 6.1.4.1 — stay within four columns, as do all other tables in this section. Related flows are diagrammed elsewhere and not repeated here: the request pipeline and error terminals in section 4.7, the entity and session state machines in section 4.6, and the build and run pipeline in section 3.6.


### 6.1.6 References

- `app.py` - the single service boundary: eight handlers (`app.py:16-64`), import-time schema bootstrap (`app.py:11`), `/static` mount and template environment (`app.py:13-14`), constant liveness body (`app.py:20-22`), the four `HTTPException` literals and the three `commit()` calls whose failures escape as plain-text 500s
- `database.py` - the only store connection: `create_engine("sqlite:///./shop.db", ...)` (`database.py:4`), the `QueuePool` of 5 with 10 overflow, and the `get_db` generator that closes the session on both paths (`database.py:8-13`)
- `models.py` - the three tables and their constraints: unique indexed `email`, primary keys, foreign keys that the engine does not enforce, no `relationship()` and no timestamp or status columns
- `schemas.py` - the request contracts that reject malformed input before a session exists, and the absence of any idempotency key field
- `security.py` - PBKDF2-HMAC-SHA256 at 120 000 iterations (`security.py:5,11`) and the fail-closed `verify_password` that returns `False` on an unparsable digest (`security.py:13-14`)
- `Dockerfile` - the single-process, single-stage runtime: `EXPOSE 8000` and the exec-form `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` with no `--workers`, no `USER`, no `HEALTHCHECK` and no `VOLUME`
- `requirements.txt` - the seven exact pins that bound the runtime, and the absence of any queue, cache, metrics or HTTP client dependency
- `static/app.js` - the one browser call: `fetch("/products")` (`static/app.js:5`) with no timeout, retry or abort, and the error sentence written into the page (`static/app.js:8`)
- `templates/index.html` - the single page whose `viewport` token accounted for one of the two matches in the absence search, and the asset that `GET /` renders independently of the store
- `tests/test_api.py` - the liveness-body and validation assertions that define the only machine-checked service contract
- `tests/test_e2e.py` - the end-to-end purchase workflow used to confirm the service works in-process and that no load, concurrency or failover test exists
- `README.md` - the twelfth tracked file counted in the repository-wide inventory of 6.1.1
- `static/` - the directory mounted at `/static`; its absence at import is a start-up failure, cited in 6.1.4.3
- `templates/` - the template directory whose absence degrades only `GET /`, cited in 6.1.4.3
- `tests/` - the verification suite folder that drives the same in-process app against the same `shop.db`

Cross-referenced sections of this specification: 3.5 Databases & Storage for pool, journal and pragma facts; 3.6 Development & Deployment for the image and start command; 4.6 State Management for the entity and session state machines; 4.7 Error Handling Flows for the request pipeline and error terminals; 4.8 Timing and SLA Considerations for per-route timings; 5.1 High-Level Architecture and 5.2 Component Details for the component inventory and naming reused here; 5.4 Cross-Cutting Concerns for observability, logging and the operations-side disaster-recovery view.

No external web sources were consulted for this section: every statement about scaling, contention, failover behaviour and failure responses derives from the twelve tracked files or from measurements of the running application on the pinned stack (Python 3.12.3, `fastapi==0.115.12`, `sqlalchemy==2.0.38`, `uvicorn==0.34.0`).


## 6.2 Database Design

### 6.2.1 Persistence Applicability and Storage Topology

Database design is applicable to this system. The application writes directly to a persistent relational store: every `POST` handler issues an `INSERT` and an explicit `commit()`, and every read path issues a SQL query against that store (`app.py:24-64`). Storage is a single embedded **SQLite** database file named `shop.db`, reached through one SQLAlchemy 2.0 engine and one session factory, both defined as module-level singletons in `database.py`.

| Concern | Implementation | Where it is defined |
|---|---|---|
| Database engine | SQLite via the stdlib `pysqlite` driver, URL `sqlite:///./shop.db` (a path relative to the process working directory) | `database.py:4` |
| Connection arguments | `{"check_same_thread": False}` — permits the pooled connection to be used from FastAPI's worker threads | `database.py:4` |
| Session factory | `sessionmaker(autocommit=False, autoflush=False, bind=engine)` | `database.py:5` |
| Declarative base | `Base = declarative_base()`; three mapped classes in `models.py` | `database.py:6`, `models.py:4-24` |
| Schema bootstrap | `Base.metadata.create_all(bind=engine)` executed as an import side effect | `app.py:11` |
| Request-scoped session | `get_db()` yields `SessionLocal()` and closes it in a `finally` block | `database.py:8-13` |
| Database file location | `/app/shop.db` inside the container, because the URL is relative and `WORKDIR` is `/app` | `database.py:4`, `Dockerfile:2` |
| Migration tool, cache tier, replica | None — the manifest pins `sqlalchemy==2.0.38` and carries no Alembic, Redis, or database-driver package | `requirements.txt:1-7` |

The SQLite library itself is not a declared dependency: it ships inside the `python:3.12-slim` base image (`Dockerfile:1`), so its version is fixed by the image tag rather than by the manifest.

```mermaid
flowchart TB
    Req["HTTP request to a data-bearing route"] --> Dep["get_db()<br/>database.py:8-13"]
    Dep --> Sess["SessionLocal()<br/>autocommit=False, autoflush=False"]
    Sess --> Pool["QueuePool<br/>pool_size 5, max_overflow 10, timeout 30s"]
    Pool --> Drv["pysqlite driver<br/>check_same_thread=False"]
    Drv --> File[("shop.db<br/>single file, journal_mode=delete")]
    Models["Declarative Base<br/>User, Product, Order<br/>models.py:4-24"] --> Boot["Base.metadata.create_all(bind=engine)<br/>app.py:11, import-time"]
    Boot --> File
```

Three properties of this topology drive every other subsection. The store is **embedded** — there is no server process, no network hop, no credential, and no privilege boundary between the application and the data file. The store is **single-file and single-node** — one URL, one engine, no second datastore anywhere in the repository. And the store is **container-local** — the `Dockerfile` declares no `VOLUME` (`Dockerfile:1-7`), so the file lives in the container's writable layer and does not outlive the container.


### 6.2.2 Schema Design

#### 6.2.2.1 Data Models and Entity Relationships

The schema is three tables declared as declarative classes with column-level constraints only (`models.py:4-24`). No `relationship()`, `backref`, `cascade`, `ondelete` or `onupdate` is declared anywhere, so the ORM never emits a join, a lazy load or a cascading write; the one association the application resolves — an order's buyer and product — is looked up with two explicit primary-key `SELECT`s (`app.py:51-52`).

```mermaid
erDiagram
    users {
        INTEGER id PK
        VARCHAR_80 name
        VARCHAR_160 email UK
        VARCHAR_256 password_hash
    }
    products {
        INTEGER id PK
        VARCHAR_120 name
        FLOAT price
        INTEGER stock
    }
    orders {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER product_id FK
        INTEGER quantity
        FLOAT total
    }
    users ||--o{ orders : "user_id (declared, not enforced)"
    products ||--o{ orders : "product_id (declared, not enforced)"
```

| Relationship | Cardinality | Declared how | Resolved by |
|---|---|---|---|
| `orders.user_id` → `users.id` | Many orders to one user | `ForeignKey("users.id")`, nullable `False` (`models.py:21`) | Pre-insert `SELECT` on `users.id`, 404 when absent (`app.py:51,53`) |
| `orders.product_id` → `products.id` | Many orders to one product | `ForeignKey("products.id")`, nullable `False` (`models.py:22`) | Pre-insert `SELECT` on `products.id`, 404 when absent (`app.py:52,54`) |
| `users` ↔ `products` | None | No column, no association table | Not modelled; a user has no catalogue ownership |

Both foreign keys are **declarative only**. The connection reports `PRAGMA foreign_keys = 0` because SQLite disables enforcement per connection by default and `database.py` installs no enabling listener; an `INSERT` into `orders` with `user_id = 999` and `product_id = 999` against empty parent tables was accepted. Referential integrity is therefore entirely application-level and exists only on the `POST /orders` path.

#### 6.2.2.2 Table and Column Specifications

The DDL emitted from `models.py` by the SQLite dialect, abbreviated to one table:

```sql
CREATE TABLE orders (id INTEGER NOT NULL, user_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
  quantity INTEGER NOT NULL, total FLOAT NOT NULL, PRIMARY KEY (id),
  FOREIGN KEY(user_id) REFERENCES users (id), FOREIGN KEY(product_id) REFERENCES products (id))
```

**`users`** — the identity table; its `email` index is the only query-serving index in the schema.

| Column | DDL type | Constraint | Application bound |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY`, autoincrement rowid alias | Assigned by the database |
| `name` | `VARCHAR(80)` | `NOT NULL` | `min_length=2, max_length=80` (`schemas.py:4`) |
| `email` | `VARCHAR(160)` | `NOT NULL`, `UNIQUE` via `ix_users_email` | `EmailStr` (`schemas.py:5`) |
| `password_hash` | `VARCHAR(256)` | `NOT NULL` | Derived; 97 chars as written (salt 32 + `$` + digest 64) |

**`products`** — the catalogue table; no ownership column and no lifecycle column.

| Column | DDL type | Constraint | Application bound |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Assigned by the database |
| `name` | `VARCHAR(120)` | `NOT NULL` | `min_length=2, max_length=120` (`schemas.py:9`) |
| `price` | `FLOAT` | `NOT NULL` | `gt=0` (`schemas.py:10`) |
| `stock` | `INTEGER` | `NOT NULL`, Python-side `default=0` only | `stock` is required, `ge=0` (`schemas.py:11`) |

**`orders`** — the transaction record; prices are copied in, never referenced.

| Column | DDL type | Constraint | Application bound |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Assigned by the database |
| `user_id` | `INTEGER` | `NOT NULL`, FK → `users.id` (unenforced) | None; existence checked before insert |
| `product_id` | `INTEGER` | `NOT NULL`, FK → `products.id` (unenforced) | None; existence checked before insert |
| `quantity` | `INTEGER` | `NOT NULL` | `ge=1` (`schemas.py:16`); no upper bound |

`orders.total` is a fifth column of the same shape: `FLOAT NOT NULL`, value computed as `round(product.price * payload.quantity, 2)` from the catalogue row at insert time (`app.py:55-56`), never recomputed or referenced again.

Four storage-type consequences follow from the DDL and were each confirmed against a live database:

- **Lengths are advisory.** SQLite applies `TEXT` affinity and does not enforce `VARCHAR(n)`; a 300-character `name` and `email` were both accepted through the ORM. Only the Pydantic bounds in `schemas.py` constrain length, and any writer bypassing the API is unconstrained.
- **Money is binary floating point.** `price` and `total` store with `typeof = 'real'`; there is no `NUMERIC`/`DECIMAL` column and no currency column, so rounding is done in Python at two decimal places.
- **`products.stock` has no server-side default.** `default=0` (`models.py:16`) is applied by SQLAlchemy on ORM insert only; the emitted DDL carries no `DEFAULT`, and `stock` is a required request field anyway, so the default is unreachable through the API.
- **No temporal or status columns exist.** No table has `created_at`, `updated_at`, a status enum or a soft-delete flag, so rows carry no record of when or by whom they were written.

#### 6.2.2.3 Constraint Inventory

| Constraint | Definition | Enforced by | Evidence |
|---|---|---|---|
| Primary key, `users.id` | `PRIMARY KEY (id)` | SQLite (rowid alias) | DDL from `models.py:6` |
| Primary key, `products.id` | `PRIMARY KEY (id)` | SQLite (rowid alias) | DDL from `models.py:13` |
| Primary key, `orders.id` | `PRIMARY KEY (id)` | SQLite (rowid alias) | DDL from `models.py:20` |
| Not-null, all 13 columns | `NOT NULL` on every column of every table | SQLite — verified: omitting `stock` raises `IntegrityError` | DDL from `models.py:6-24` |
| Unique, `users.email` | `UNIQUE` index `ix_users_email` | SQLite, plus an application pre-check | `models.py:8`, `app.py:26-27` |
| Foreign key, `orders.user_id` | `REFERENCES users (id)`, no `ON DELETE`/`ON UPDATE` action | **Nothing** — `foreign_keys = 0`; orphan insert accepted | `models.py:21`, measured pragma |
| Foreign key, `orders.product_id` | `REFERENCES products (id)`, no action clause | **Nothing** — orphan insert accepted | `models.py:22`, measured pragma |
| Check constraints | None declared | — | No `CheckConstraint` or `__table_args__` in `models.py` |
| Server-side defaults | None declared | — | No `server_default` in `models.py` |

Uniqueness of `users.email` is the only constraint with a real correctness role, and it is guarded twice: an application `SELECT` returns `409 "Email already registered"` before the insert (`app.py:26-27`), and the unique index is the backstop. Because the check and the insert are not serialized against a concurrent writer, the index violation can still surface, and no `try`/`except` exists anywhere in `app.py`, so it escapes as an unhandled server error rather than a controlled response.


### 6.2.3 Indexing, Partitioning, Replication and Backup Architecture

#### 6.2.3.1 Indexing Strategy and Index Inventory

Four indexes exist in the physical database, all generated by `index=True` flags in `models.py`; nothing else is indexed.

| Index | Definition | Unique | What it serves |
|---|---|---|---|
| `ix_users_email` | `users (email)` | Yes | The only query-serving index: the duplicate check at registration (`app.py:26`) and the login lookup (`app.py:34`) are both single-column equality filters on it |
| `ix_users_id` | `users (id)` | No | Nothing — the primary key is already the rowid, so this duplicates the table lookup path |
| `ix_products_id` | `products (id)` | No | Nothing beyond the rowid path; `GET /products`' `ORDER BY id` can already stream in rowid order (`app.py:41`) |
| `ix_orders_id` | `orders (id)` | No | Nothing beyond the rowid path used by `GET /orders/{id}` (`app.py:62`) |

The strategy the code implements, read from its access paths, is minimal and accidental rather than designed:

- **Every equality filter is indexed.** The three `filter(...).first()` queries filter on `users.email`, `users.id`, `products.id` and `orders.id` (`app.py:26,34,51,52,62`), and each column carries an index or is the rowid.
- **Three of the four indexes are redundant.** Declaring `index=True` on a primary key column makes SQLAlchemy emit a secondary index over a column the rowid already locates. The cost is real on writes: each row insert maintains them, and none of them narrows a scan.
- **The foreign-key columns are unindexed.** `orders.user_id` and `orders.product_id` (`models.py:21-22`) carry no index. No current route filters on them — there is no per-user order history and no product sales report — so this costs nothing today and becomes a full scan of `orders` on the first such query. SQLite also does not create implicit indexes for foreign keys, so nothing fills the gap.
- **No composite, covering, partial or full-text index exists**, and `products.name` (the only human-searchable attribute) is unindexed; there is no name-search route.

#### 6.2.3.2 Partitioning Approach

No partitioning strategy is implemented, and none is available in the chosen store. The database is one file (`database.py:4`), each entity is one ordinary table with no `__table_args__`, no `CHECK`-based range partition and no time-based split, and nothing in the repository issues `ATTACH DATABASE` or references a second file. The only natural partitioning boundary that exists is the one imposed by the container: the file is written to the container's writable layer, so a replacement container begins with a fresh, empty database (`Dockerfile:1-7`).

Growth is bounded by nothing except table size in a single file. Because the schema has no time column, no tenant column and no status column (`models.py:4-24`), there is no key available on which a range or list partition could later be defined without a schema change.

#### 6.2.3.3 Replication Architecture

There is no replication configuration of any kind. The repository contains exactly one database URL (`database.py:4`), one `create_engine` call, and no second engine, reader endpoint, `sqlite3` backup connection, log-shipping job or change-capture mechanism. `requirements.txt` carries no driver for a server database (`requirements.txt:1-7`), so there is no replication-capable store to configure, and `PRAGMA journal_mode` is `delete`, meaning even SQLite's single-file WAL mode — the prerequisite for a shipped WAL standby — is not enabled.

```mermaid
flowchart LR
    subgraph Writers["Request handlers (FastAPI threadpool)"]
        W1["POST /users"]
        W2["POST /products"]
        W3["POST /orders"]
        R1["GET /products<br/>GET /orders/id"]
    end
    Pool["One shared QueuePool<br/>pool_size 5, max_overflow 10"]
    Eng["One engine<br/>sqlite:///./shop.db"]
    File[("shop.db<br/>the only database node")]
    Absent["Absent: read replica<br/>Absent: standby or WAL shipping<br/>Absent: remote copy or snapshot"]
    W1 --> Pool
    W2 --> Pool
    W3 --> Pool
    R1 --> Pool
    Pool --> Eng
    Eng --> File
    Absent -.-> File
```

Every connection in the pool targets the same file, so all reads and writes share one node; there is no topology to fail over between, and no second copy of the data exists at any point in the system's operation.

#### 6.2.3.4 Backup Architecture

No backup architecture exists. There is no scheduled job, no scheduler dependency, no `sqlite3` backup-API call, no `.backup`/`.dump` invocation, no export endpoint, and no snapshot or volume declaration (`Dockerfile:1-7`). A repository-wide search for `backup`, `snapshot`, `dump` and `archive` across all tracked files returns no match.

| Backup capability | Status | Consequence |
|---|---|---|
| Scheduled logical dump | Absent | No recoverable artifact is ever produced |
| Physical file copy or snapshot | Absent | No `VOLUME`, so no host path is preserved for copying |
| Point-in-time recovery | Absent | `journal_mode = delete` discards the rollback journal at commit; no WAL archive exists |
| Restore procedure | Absent | Recovery is limited to `create_all` recreating empty tables at next import (`app.py:11`) |
| Durability of committed rows | Filesystem-level only | `synchronous = 2` (`FULL`) fsyncs each commit, so a committed row survives a process crash but not the loss of the container |

The practical recovery objective is therefore loss of all data: a replacement container starts with a database containing the three tables and zero rows.


### 6.2.4 Data Management

#### 6.2.4.1 Schema Creation and Migration Procedures

Schema creation is a single import-time statement: `Base.metadata.create_all(bind=engine)` (`app.py:11`). It runs before the FastAPI object is constructed, so merely importing the application — from `uvicorn`, from `pytest` collection, or from an interactive session — creates `shop.db` if absent and creates any missing table and index inside it.

There are no migration procedures. No `alembic.ini`, no `migrations/` directory, no version table, no SQL script, and no `alembic` or other migration package in `requirements.txt:1-7` exists. The operational consequences follow directly from `create_all`'s semantics:

| Change to `models.py` | What `create_all` does at next import | Effective procedure today |
|---|---|---|
| New table | Creates it | Works unattended |
| New index on an existing table | Creates it | Works unattended |
| New nullable column | Nothing — the existing table is not altered | Undefined; requires manual `ALTER TABLE` or deleting the file |
| Changed column type, nullability or default | Nothing | Undefined |
| Renamed or dropped column | Nothing; the old column and its data remain | Undefined |
| Dropped table or index | Nothing; it persists | Undefined |

There is no down-migration, no rollback script and no seed script. In practice the only repeatable path a developer has for a schema change is to delete `shop.db` and let the next import recreate it, which discards all data; the tests already tolerate this because they assert only on rows they create in the same run (`tests/test_e2e.py:8-19`).

#### 6.2.4.2 Versioning Strategy

No schema-versioning strategy is implemented at any layer.

| Versioning artefact | Present? | Evidence |
|---|---|---|
| Migration version table (e.g. `alembic_version`) | No | `sqlite_master` contains only the three tables and four indexes |
| SQLite `PRAGMA user_version` | No — reads `0` | Nothing sets it; `database.py:1-13` issues no pragma |
| Version column on any row | No | No table declares a version or revision column (`models.py:4-24`) |
| Schema hash or startup compatibility check | No | `app.py:11` calls `create_all` and never compares schema to models |
| Application version string | Yes, but not a schema version | `FastAPI(title="Shop Demo API", version="1.0.0")` (`app.py:12`) describes the API, and no code path reads it |

The consequence is that schema drift is undetectable at runtime. An application deployed against a `shop.db` created by an older `models.py` will start successfully, pass `create_all` without altering anything, and fail only when a statement touches a column that does not exist. Nothing records which model shape produced the file that is running.

#### 6.2.4.3 Archival and Data Lifecycle

The store is append-only and unbounded. No handler issues `UPDATE`, `DELETE`, `TRUNCATE` or a bulk delete, and no `.update()`/`.delete()` ORM call appears in any tracked file, so a committed row is never modified or removed by the application. There is no archive table, no `archived_at` or `is_deleted` column, no purge job, no scheduler dependency and no partitioning boundary to offload to.

| Entity | Created by | Updated | Deleted by the app | Grows without bound |
|---|---|---|---|---|
| `users` row | `POST /users` (`app.py:29`) | Never — no password-change or profile-edit route | Never | Yes; even test runs add one |
| `products` row | `POST /products` (`app.py:46`) | Never — `stock` is never decremented, `price` never revised | Never | Yes |
| `orders` row | `POST /orders` (`app.py:57`) | Never — no status, cancel or fulfil path | Never | Yes; the fastest-growing table |

One deliberate form of archival exists inside the schema: `orders` stores `total` and `quantity` as copied values rather than referencing `products.price` (`models.py:23-24`, `app.py:55-56`). The order row is therefore a point-in-time record of what was charged, independent of any later catalogue change — although since prices cannot be edited, no divergence can arise today.

The practical lifecycle ends only with the container: because the `Dockerfile` declares no `VOLUME` (`Dockerfile:1-7`), replacing the container discards every row, which is the sole deletion mechanism in the system and also the reason no archival job is needed for it. Test data follows the same rule — `tests/test_e2e.py` writes a user, a product and an order on each run through the public API, with no fixture, temporary directory or teardown, so a repeated test run accumulates rows in the same file the service uses. Uniqueness holds across runs only because the email carries a random suffix (`tests/test_e2e.py:8`).

#### 6.2.4.4 Data Storage and Retrieval Mechanisms

All access goes through the ORM session yielded by `get_db()` (`database.py:8-13`). Writes are built as ORM objects and flushed with an explicit `add` → `commit` → `refresh` sequence; reads are `db.query(...)` calls with bound parameters, so no SQL string is ever assembled from input. The write path for the system's most involved transaction is:

```mermaid
flowchart TB
    C["Client request body"] --> V["Pydantic validation<br/>OrderCreate, schemas.py:13-16"]
    V -->|"fails bounds"| E422["422 — no database contact"]
    V --> U["SELECT users WHERE id = :user_id"]
    U -->|"absent"| E404U["404 User not found"]
    U --> P["SELECT products WHERE id = :product_id"]
    P -->|"absent"| E404P["404 Product not found"]
    P --> T["total = round(price x quantity, 2)<br/>app.py:55-56"]
    T --> I["db.add(order)<br/>INSERT INTO orders"]
    I --> CM["db.commit()<br/>single implicit transaction ends"]
    CM --> RF["db.refresh(order)<br/>new transaction, SELECT by id"]
    RF --> RESP["201 with the order row"]
```

The read path never writes, but it opens a transaction all the same, because SQLAlchemy autobegins on the first statement and the session then discards it at close:

```mermaid
flowchart LR
    R["GET /products or GET /orders/{id}"] --> Q["db.query(...)<br/>bound parameters"]
    Q --> I["Index or rowid lookup<br/>ix_users_email, rowid"]
    I --> M["ORM objects materialised"]
    M --> S["Serialised as JSON response"]
    S --> CL["get_db finally: db.close()<br/>open transaction rolled back"]
```

| Route | Query shape | Access path | Rows touched |
|---|---|---|---|
| `POST /users` (`app.py:26`) | `SELECT ... WHERE email = :email LIMIT 1` | `ix_users_email` | 1 or 0 |
| `POST /login` (`app.py:34`) | `SELECT ... WHERE email = :email LIMIT 1` | `ix_users_email` | 1 or 0 |
| `POST /orders` (`app.py:51-52`) | Two `SELECT ... WHERE id = :id LIMIT 1` | Rowid / primary key | 1 each |
| `GET /products` (`app.py:41`) | `SELECT ... ORDER BY id` with no limit | Full table scan in rowid order | All |
| `GET /orders/{id}` (`app.py:62`) | `SELECT ... WHERE id = :id LIMIT 1` | Rowid / primary key | 1 or 0 |

Two retrieval characteristics are worth recording because they shape the store's role. First, responses are serialised from ORM instances directly (`app.py:47,58,64`), so the entire row — including `password_hash` if a `User` were ever returned this way — would be exposed; today no route returns a `User` instance, and `POST /users` builds a three-field dictionary instead (`app.py:30`). Second, `GET /products` returns every catalogue row with no pagination, so response size and result-set size grow linearly with the table.

#### 6.2.4.5 Caching Policies

The system defines no caching policy. There is no Redis or Memcached client, no `lru_cache`, no shared in-process dictionary, no second-level ORM cache, no cache middleware and no `Cache-Control`/`ETag` configuration on any JSON route (`requirements.txt:1-7`, `app.py:12-64`).

| Layer | Present? | Observed behaviour |
|---|---|---|
| Application cache | No | No cache client in the manifest and no memoisation in source |
| HTTP response caching | No | JSON routes set only `content-length` and `content-type`; nothing sets `Cache-Control`, `ETag` or `Last-Modified` |
| ORM identity map | Per request only | `get_db()` closes the session at request end, discarding the identity map (`database.py:12-13`) |
| Database page cache | Yes, by default | SQLite's 2 MiB `cache_size` (`-2000`); the only caching tier in the system |
| Invalidation logic | Not applicable | Nothing caches a derived value, so nothing needs invalidating |

Reads therefore always reach the file, and a write is visible to the next reader because `commit()` ends the transaction immediately. Correctness is preserved at the cost of paying full retrieval cost per request; the only latency relief is the OS page cache and SQLite's own page cache, neither of which the repository configures.


### 6.2.5 Compliance Considerations

#### 6.2.5.1 Data Retention Rules

No retention rule is implemented or configurable. There is no TTL column, no `expires_at`, no retention window in code or configuration, and no job that deletes or anonymises aged rows; nothing in the repository issues a `DELETE`. The effective policy is **indefinite retention**: every row written stays until the container that holds the file is replaced, which is the only deletion mechanism in the system (`Dockerfile:1-7`).

| Data class | Retained because | Deletion path available to the application |
|---|---|---|
| Account identifier (`users.name`, `users.email`) | No purge exists | None — no `DELETE /users`, no anonymisation route |
| Credential derivative (`users.password_hash`) | No purge exists | None |
| Purchase record (`orders.*`) | No purge exists | None |

Two compliance-relevant gaps follow. A data-subject erasure request cannot be honoured through the application at all — removing a row requires direct filesystem access to the SQLite file, and even then the schema offers no way to detach the order history from the deleted user, because `orders.user_id` carries no `ON DELETE` action and foreign keys are unenforced. Conversely, because nothing ever deletes, no accidental over-retention control (a maximum lifetime, an archive tier) exists either.

#### 6.2.5.2 Backup and Fault Tolerance Policies

No backup policy and no stated recovery objective exist; `6.2.3.4` records the absent backup architecture. Fault tolerance is limited to the durability SQLite itself provides:

| Failure mode | Survives? | Mechanism |
|---|---|---|
| Crash mid-transaction | Yes — partial write is discarded | Rollback journal (`journal_mode = delete`) replays or discards on next open |
| Crash immediately after `commit()` | Yes | `synchronous = 2` (`FULL`) fsyncs the journal and database at commit |
| Corrupted or lost database file | No | No snapshot, replica or export exists from which to restore |
| Container replaced or rescheduled | No | No `VOLUME`; the file lives in the writable layer and is discarded |
| Host lost | No | The only copy is on that host |

The sole `dump`-related token in the entire repository is `payload.model_dump()` at `app.py:45`, a Pydantic serialisation call; no database dump, snapshot, restore script or backup job exists. Recovery from file loss is `create_all` on the next import (`app.py:11`), which recreates the three tables and four indexes empty.

One configuration risk belongs here because it affects tolerance of an operator action: the engine defines no `pool_pre_ping` and no `pool_recycle` (`database.py:4`), so a database file replaced underneath a checked-in pooled connection is not detected by the pool.

#### 6.2.5.3 Privacy Controls

| Personal data stored | Location | Protection in place |
|---|---|---|
| Name | `users.name` (`models.py:7`) | None beyond row storage — plaintext in the database file |
| Email address | `users.email`, unique (`models.py:8`) | Unique index only; plaintext in the file |
| Password | Never stored | Replaced by a salted PBKDF2 digest before insert (`app.py:28`) |
| Purchase behaviour | `orders.user_id` → `users.email` | Joins a person to a product, quantity and amount; plaintext |

The credential handling is the strongest privacy control in the system. `hash_password` generates a 16-byte salt from `os.urandom`, derives a 32-byte digest with PBKDF2-HMAC-SHA256 at 120,000 iterations, and stores the pair as `salt_hex$digest_hex` (97 characters, comfortably inside `String(256)`); `verify_password` recomputes and compares with `hmac.compare_digest`, returning `False` rather than raising on a malformed stored value (`security.py:3-14`). Plaintext passwords never reach the database and, since the repository contains no `logging` call at all, are never written to a log.

The controls that are absent matter as much as the one that is present:

- **No encryption at rest.** The SQLite file is unencrypted; anyone who can read `shop.db` reads every email and every purchase. There is no column-level encryption and no key management.
- **No exposure control on order records.** `GET /orders/{order_id}` performs no ownership or authentication check (`app.py:60-64`), and identifiers are sequential integers, so any caller can enumerate other buyers' orders. This is the clearest privacy defect in the data layer.
- **No transport protection at the data boundary.** The database is a local file, so there is no database connection to secure; the HTTP boundary carries the personal data and is terminated by plain `uvicorn` with no TLS in the `Dockerfile` command (`Dockerfile:7`).
- **No data-minimisation on reads.** `GET /products` returns every column of every row, and responses elsewhere serialise ORM instances whole (`app.py:47,58,64`); no projection or response schema narrows what leaves the store.

#### 6.2.5.4 Audit Mechanisms

The data layer records no audit trail. There is no audit or history table, no `created_at`/`updated_at` column on any of the three tables, no actor column beyond `orders.user_id`, no request or correlation identifier, and no logging of writes, reads or failures — a search for `logging`, `print`, Sentry, Prometheus and OpenTelemetry across every Python file returns nothing.

| Audit question | Answerable from the store? | Why |
|---|---|---|
| Which rows were written, and in what order? | Partially | `id` is an autoincrementing rowid, so ascending ids reflect insertion order |
| When was a row written? | No | No timestamp column exists on any table |
| Who wrote a row? | Only for orders | `orders.user_id` names a buyer; `products` and `users` have no author column, and no route authenticates a caller |
| Was a write attempted and failed? | No | No handler logs, no `try`/`except` exists in `app.py`, and a failed commit is rolled back with no record left behind |
| Has a row ever been changed? | Not applicable | Nothing updates or deletes, so there is no change history to keep |

#### 6.2.5.5 Access Controls

Access control to the database is **filesystem-only**; there is no database-level authorization of any kind. SQLite has no users, roles, grants or password, the engine URL carries no credential (`database.py:4`), and the application opens the file with the full authority of its own process. The repository also declares no `USER` in the `Dockerfile`, so the service runs as root and `shop.db` is written with that identity's permissions (`Dockerfile:1-7`). Any code able to execute inside the container — including any future dependency — can read and rewrite every row.

Application-level access control is equally absent at the data boundary:

| Control | Status | Evidence |
|---|---|---|
| Authentication dependency on data routes | Absent | The only `Depends(...)` in the codebase is `Depends(get_db)` (`app.py:25,33,40,44,50,61`) |
| Session or token issuance | Absent | Login verifies a password and returns `user_id`; it sets no cookie, token or server-side session (`app.py:32-37`) |
| Row-level authorisation | Absent | `GET /orders/{id}` does not compare the order's `user_id` to a caller |
| Role or privilege distinction | Absent | No user role column, no admin route, no scoped credential |
| Database credentials or secret material | Absent | None required and none stored; `security.py` reads no configuration |
| Rate limiting or lockout on credential checks | Absent | `POST /login` accepts unlimited attempts |

The mitigation that exists is topological rather than configured: the database is not a network service, so it is unreachable from outside the container. Its exposure is exactly the container's exposure.


### 6.2.6 Performance Optimization

#### 6.2.6.1 Query Optimization Patterns

The code applies a small, consistent set of patterns, and its cost profile is dominated by the ones it omits rather than the ones it uses. There is no raw SQL and no string interpolation: every predicate is a bound parameter built through the ORM (`app.py:26,34,41,51-52,62`), so statements are stable, cache-friendly in SQLite's statement cache, and not injectable.

| Pattern | Where it appears | Effect |
|---|---|---|
| Single-column equality on an indexed column | `users.email` lookups (`app.py:26,34`) | Index seek on `ix_users_email`; no scan |
| Primary-key lookup | `users.id`, `products.id`, `orders.id` (`app.py:51,52,62`) | Direct rowid access, the cheapest possible path |
| `.first()` instead of `.all()` on lookups | All four point queries | Adds `LIMIT 1`, so a duplicate match costs one row |
| Ordering by the rowid key | `ORDER BY Product.id` (`app.py:41`) | Needs no sort step; results stream in rowid order |
| Denormalised value at write time | `orders.total` computed once (`app.py:56`) | Order reads never join to `products` to price a historical order |

The missing patterns are where latency and growth risk sit:

- **No pagination or `LIMIT` on `GET /products`.** The entire catalogue is materialised, serialised and returned per call (`app.py:41`). Cost is linear in the row count, and because the table is append-only and never pruned, that row count only grows.
- **No joins, therefore no N+1** — but also no way to fetch an order with its buyer or product in one statement; the two lookups in `POST /orders` are the only association resolution in the system.
- **No projection.** Queries select whole entities, so the login path reads `password_hash` even though only two columns are needed, and every response serialises full rows (`app.py:47,58,64`).
- **Index selection was never reviewed.** Three of the four indexes are redundant with the primary key (`6.2.3.1`), so they cost write time without shortening any read.

Each write additionally pays a second transaction for a read-back: the handler commits, then calls `db.refresh(...)`, which opens a new transaction and issues another `SELECT` (`app.py:29,46,57`). A `POST /orders` therefore executes roughly eight statements across two transactions with one fsync-bearing commit — `BEGIN`, two `SELECT`s, `INSERT`, `COMMIT`, `BEGIN`, refresh `SELECT`, `ROLLBACK` — to write a single row.

#### 6.2.6.2 Caching Strategy

The data layer's caching strategy is "none configured, page cache only", documented layer by layer in `6.2.4.5`. From a performance standpoint the consequences are precise:

| Effect | Value | Source |
|---|---|---|
| Concurrency relief from caching | None | No application, HTTP or second-level ORM cache exists |
| Page cache available to SQLite | 2 MiB (`cache_size = -2000`) | SQLite default; nothing sets it |
| Cost of a repeated identical read | Full query execution each time | `GET /products` re-reads and re-serialises on every call |
| Cost of a write becoming visible | Immediate | `commit()` ends the transaction, so the next reader sees the row |

Because `GET /products` is both uncached and unbounded, it is the route where client-side polling converts directly into repeated full-table work; the browser script calls it on every button click (`static/app.js`), and each click is a fresh full read.

#### 6.2.6.3 Connection Pooling

Pooling is the one performance mechanism the engine gets for free, and it is entirely default behaviour — `database.py:4` passes no pool argument, so SQLAlchemy 2.0 creates its standard pool for a file-backed SQLite URL.

| Pool property | Measured value | Origin |
|---|---|---|
| Pool class | `QueuePool` | SQLAlchemy default for `sqlite:///` |
| Base connections | `pool_size = 5` | Default |
| Burst allowance | `max_overflow = 10`, so at most 15 live connections | Default |
| Checkout wait before error | `pool_timeout = 30` seconds | Default |
| Recycle and pre-ping | Absent | Not configured |

The handlers are plain `def` functions, so FastAPI runs each in a worker thread and concurrent requests can exceed the 15-connection ceiling; the excess waits on the pool for up to 30 seconds and then fails. `check_same_thread=False` is what makes this pool viable at all — it removes pysqlite's assertion that the creating thread is the only one allowed to touch the connection, so a connection created on one worker thread can be reused by another. The pool still hands exactly one connection to one session at a time; `get_db` closes the session in `finally`, returning the connection on both the success and the failure path (`database.py:8-13`).

#### 6.2.6.4 Read/Write Splitting and Write Concurrency

There is no read/write splitting. One engine, one URL and one file serve every read and every write (`database.py:4`), and the `6.2.3.3` topology diagram shows why no split is possible: there is no second database to route reads to. No read-replica engine, no lazy secondary session, no `SQLALCHEMY_BINDS`-style routing and no read-only connection exists.

Write concurrency is therefore governed directly by SQLite's locking, with three measured settings determining behaviour:

| Setting | Value | Consequence for concurrency |
|---|---|---|
| `journal_mode` | `delete` | A committing writer needs exclusive access while it flushes, so readers and writers serialize at commit; WAL, which would let readers proceed during a write, is not enabled |
| `busy_timeout` | `5000` ms | A writer blocked by another writer waits up to 5 seconds; past that SQLite returns `SQLITE_BUSY`, which surfaces as `OperationalError` with no retry and no handler |
| `pool_timeout` | `30` s | Independent of the above — this bounds the wait for a free pooled connection, not the wait for the file lock |

The practical shape is one writer at a time. A single-row write is fast enough that this is invisible at demo scale, but a bulk load or a long transaction would block every other writer for the duration and, beyond five seconds, fail the queued ones with an unhandled error.

#### 6.2.6.5 Batch Processing Approach

There is no batch processing in the data layer. Every write is one row produced by one HTTP request: `db.add(...)` receives a single instance and `db.commit()` immediately follows (`app.py:29,46,57`). No repository file contains `executemany`, a bulk-save helper, a chunked import, a background task, a queue consumer or a scheduled job, so there is no path that writes many rows in one transaction.

| Batch capability | Status | Effect on loading data |
|---|---|---|
| Multi-row insert or `executemany` | Absent | A 1,000-product catalogue needs 1,000 requests |
| Single transaction for many rows | Absent | One commit and one fsync per row, each behind the file's exclusive write lock |
| Asynchronous or deferred write | Absent | No `BackgroundTasks` usage; every write is synchronous and inside the request |
| Bulk read or streaming response | Absent | Full result sets are materialised in memory and serialised whole |

The consequence for adoption is that any data-volume operation must be driven request by request, and each row pays the full per-write cost described in `6.2.6.1` — two transactions and one fsync — while serialising against every other writer.


### 6.2.7 References

- `database.py` — the engine URL `sqlite:///./shop.db`, the `check_same_thread=False` connect argument, the `autocommit=False`/`autoflush=False` session factory, the declarative `Base`, and the `get_db()` session lifecycle; the origin of every pool and connection setting in this section.
- `models.py` — the three declarative classes and every column, type, nullability flag, index and foreign key; the source of all DDL, index and constraint statements in `6.2.2` and `6.2.3.1`.
- `app.py` — the import-time `Base.metadata.create_all` bootstrap, all eight handlers, every query, the `add`/`commit`/`refresh` write pattern, and the 409/401/404 error paths that define referential and access behaviour.
- `schemas.py` — the only enforced field bounds (`UserCreate`, `ProductCreate`, `OrderCreate`), used to contrast application validation with SQLite's non-enforcement of `VARCHAR` lengths.
- `security.py` — PBKDF2-HMAC-SHA256 password hashing with a 16-byte salt at 120,000 iterations, the `salt$digest` storage format, and constant-time verification; the basis of the privacy assessment in `6.2.5.3`.
- `requirements.txt` — `sqlalchemy==2.0.38` as the only data-layer dependency, and the absence of any migration, cache, driver or scheduler package.
- `Dockerfile` — `WORKDIR /app` resolving the relative database path to `/app/shop.db`, and the absence of `VOLUME`, `USER`, `ENV` and `HEALTHCHECK`, which drive the durability, retention and access-control findings.
- `tests/test_api.py` — confirmation that request validation rejects an invalid payload with 422 before it reaches the database.
- `tests/test_e2e.py` — confirmation that tests write real rows through the public API with no fixture or teardown, and that a server-computed order total of `99.98` is read back from the store.
- `static/app.js` — the browser call to `GET /products` on every button click, establishing the repeat-read pattern assessed in `6.2.6.2`.
- `tests/` — the folder contained exactly two test modules and no `conftest.py`, temporary database or teardown of any kind.
- Technical Specification section 3.5 Databases & Storage — the physical storage stack and default SQLite settings, referenced rather than restated here.
- Technical Specification section 4.6 State Management — the traced statement sequence and transaction boundaries per request, which `6.2.4.4` and `6.2.6.1` reuse.

Values reported as measured — pool class and sizing, `PRAGMA journal_mode`, `foreign_keys`, `synchronous`, `page_size`, `cache_size`, `busy_timeout` and `user_version`, the accepted out-of-range `VARCHAR` values, and the accepted orphan `orders` insert — were obtained by executing the engine and models defined in `database.py:4` and `models.py:4-24`. No web sources were used; every statement in this section rests on the repository files listed above.


## 6.3 Integration Architecture

### 6.3.1 Integration Scope and Posture

**Determination.** Integration Architecture applies to this system in one direction only. The application **publishes** an integration surface — eight HTTP operations on seven paths, described by a machine-readable OpenAPI 3.1.0 document — and it **consumes** nothing: no third-party API, no message broker, no identity provider, no database server, no scheduled job and no webhook. Outbound integration is therefore not applicable and is documented here as absent with the evidence that establishes the absence, while the inbound API that external clients integrate against is specified in full.

| Integration direction | Status in this repository | Evidence |
|---|---|---|
| Inbound: JSON API clients → application | Present, 8 operations on 7 paths, HTTP/1.1, JSON bodies | `app.py:16-64`; measured `/openapi.json` route table |
| Inbound: browser → application | Present, same origin, one HTML page, one script, one data call | `templates/index.html:1-4`, `static/app.js:1-9` |
| Inbound: platform probes → application | Present, one constant liveness body, no dependency resolved | `app.py:20-22` |
| Outbound: application → any external service | Absent — no HTTP client, broker, queue or scheduler in application code | `requirements.txt:1-7`; absence search of all 12 tracked files |
| Outbound: browser → public CDN (documentation pages only) | Present, but issued by the reader's browser, not by the server | `/docs` and `/redoc` HTML, recorded in 3.4.1 |

**Why the outbound direction is empty.** The repository tracks exactly twelve files, and a case-insensitive search of all of them for `httpx`, `requests`, `aiohttp`, `urllib`, `socket`, `celery`, `kafka`, `rabbit`, `redis`, `sqs`, `boto`, `webhook`, `scheduler`, `cron`, `websocket`, `sse`, `asyncio` and `background` returns no application-code match: `httpx` appears only as an installed pin that `starlette.testclient` uses in `tests/` (`requirements.txt:7`), and the single `async` keyword in the repository is the browser's event handler (`static/app.js:1`). Every handler is a synchronous `def` and every one of them ends by returning a row or raising an `HTTPException` (`app.py:16-64`). There is nothing to publish to and nothing to poll.

**What the inbound surface obliges.** Because callers do integrate with this API, the reverse-documentation obligation shifts: the protocol, the identity model, the failure envelopes, the versioning posture and the machine-readable contract all become externally visible commitments, and each is specified in the sub-sections that follow. Three properties of the code raise the cost of changing them later, so they are stated up front rather than buried:

- **The contract is generated, not written.** `GET /openapi.json` is built from the live route table and Pydantic models (`app.py:12`), so it cannot drift from routing and validation — but it documents no response bodies, as 6.3.2.6 shows, so a generated client can call the API and cannot type what comes back.
- **The failure envelopes are two different shapes.** Validation failures return a `detail` array of structured objects; every business error returns `detail` as a bare string (`app.py:27,36,53-54,63`). Both are measured in 6.3.2.7.
- **Nothing between the client and the handler is owned by the repository.** TLS, routing, admission control and abuse defence are absent from the image and must exist upstream, which 6.3.4.3 records as a deployment obligation rather than a code path.

Figure 6.3-1 in 6.3.5.1 draws the complete integration graph — three inbound client classes, one process boundary, one in-process store — and is the reference picture for every claim in this section.


### 6.3.2 API Design

The published contract is small enough to state exhaustively. Eight operations sit on seven paths, every one of them on the single application object `app = FastAPI(title="Shop Demo API", version="1.0.0")` (`app.py:12`), and every one of them is declared on `app` directly — no `APIRouter`, no `include_router`, no prefix (`app.py:16-64`).

| Operation | Request contract | Success response | Declared error literals |
|---|---|---|---|
| `GET /` | none | 200 `text/html`, `templates/index.html` | none |
| `GET /health` | none | 200 `{"status":"ok"}` constant | none |
| `POST /users` | `UserCreate` body | 201 `{"id","name","email"}` | 409 `Email already registered` |
| `POST /login` | `UserCreate` body | 200 `{"message","user_id"}` | 401 `Invalid credentials` |
| `GET /products` | none | 200 array of full `Product` rows | none |
| `POST /products` | `ProductCreate` body | 201 full `Product` row | none |
| `POST /orders` | `OrderCreate` body | 201 full `Order` row | 404 `User not found`, 404 `Product not found` |
| `GET /orders/{order_id}` | integer path parameter | 200 full `Order` row | 404 `Order not found` |

Three contract facts follow from that table and constrain every client. Validation errors are added by the framework to the four body routes and to `GET /orders/{order_id}` (integer coercion), never by the code. Serialisation has no `response_model` anywhere, so responses are whatever the object holds. And the two credential operations share one model: `POST /login` declares `UserCreate` (`app.py:33`), so a login request without `name` is rejected with 422 before the handler runs — measured as `{"type":"missing","loc":["body","name"],"msg":"Field required"}`.

#### 6.3.2.1 Protocol and Transport Specification

| Aspect | Specification observed | Consequence for an integrator |
|---|---|---|
| Application protocol | HTTP/1.1 request/response only; ASGI server `uvicorn==0.34.0` with the `httptools` and `uvloop` implementations from the `standard` extra | No streaming, server-push or callback channel exists |
| Transport security | None inside the stack: `CMD` binds plain HTTP on `0.0.0.0:8000`, and `uvicorn.Config` reports `ssl_certfile=None`, `ssl_keyfile=None` | TLS must be terminated upstream or credentials cross the wire in clear text |
| HTTP version | HTTP/2 not available — no `h2`, `hypercorn` or TLS ALPN in the resolved dependency set | Clients must speak HTTP/1.1; no multiplexing gain |
| WebSocket | No route defined; `websockets==17.4` is installed by the `standard` extra, but an upgrade attempt on `/ws` ends in a disconnect during the handshake | No duplex channel; all interaction is request/response |
| Binding and exposure | `EXPOSE 8000`; `--host 0.0.0.0 --port 8000`; one worker, no `--limit-concurrency`, `timeout_keep_alive` at the 5 s default | Scaling, TLS termination and connection limits are upstream concerns (6.1.3) |
| Media types | `application/json` on the seven API routes; `text/html; charset=utf-8` on `GET /`; files from the `/static` mount | No content negotiation: no route reads `Accept`, and no vendor media type exists |
| Response headers | Measured on `GET /products`: only `content-length` and `content-type` | No CORS, caching, security, rate-limit or correlation headers are emitted |
| Compression | Absent — no `GZipMiddleware`, no `Content-Encoding` observed | Catalogue payloads ship uncompressed |
| Request parameters | No query parameter on any route; one integer path parameter (`order_id`); all other input is a JSON body | No pagination, filtering, sorting or sparse-field selection exists |

Two of these deserve emphasis because they change client code. **Cross-origin browsers cannot read the API**: a `GET /products` carrying `Origin: https://evil.example` returned 200 with no `Access-Control-Allow-Origin` header, and no `CORSMiddleware` is registered, so only same-origin callers (the bundled page at `static/app.js:5`) work without an upstream proxy. **Idle connections are short-lived**: the 5 s keep-alive default closes pooled connections, so a client pool must reconnect rather than assume persistence.

#### 6.3.2.2 Authentication Methods

The only credential operation is `POST /login`. It looks the user up by email and verifies the supplied password against a stored digest, with no further effect.

```python
if not user or not verify_password(payload.password, user.password_hash):
    raise HTTPException(401, "Invalid credentials")
return {"message": "Login successful", "user_id": user.id}
```

| Property | Observed implementation | Evidence |
|---|---|---|
| Credential type | Email + password in the JSON body, bound to the `UserCreate` model (so `name` is also required) | `app.py:32-37`, `schemas.py:3-6` |
| Digest algorithm | PBKDF2-HMAC-SHA256, 120 000 iterations, 16-byte random salt, stored as `salt_hex$digest_hex` | `security.py:3-6` |
| Comparison | `hmac.compare_digest` on the hex digests; an unparsable stored value returns `False` instead of raising | `security.py:8-14` |
| Result of success | A message and a numeric `user_id`; no token, no `Set-Cookie`, no server-side session, no expiry | `app.py:37` |
| Re-authentication | Not possible as a state: nothing issued at login is presented on later calls, because nothing is issued | absence in every tracked file |
| Bearer / Basic / API key | Not implemented — no handler reads `Authorization`, `Cookie` or an API-key header; OpenAPI `securitySchemes` is null | `app.py:16-64`; measured `/openapi.json` |
| In-band identity | Identity is asserted per request by the client as `user_id` in the `OrderCreate` body, which the handler looks up but does not authenticate | `app.py:50-57` |
| Logout, refresh, reset, MFA | None of the four routes or mechanisms exists | absence in every tracked file |
| Enumeration resistance | `POST /login` returns the same 401 for unknown email and wrong password, but `POST /users` returns 409 `Email already registered`, which discloses membership | `app.py:26-27,35-36` |

The practical authentication model is therefore **anonymous with a password-verification oracle**: `POST /login` proves a password to the server and returns nothing a subsequent request can use, so every other operation is as available to an unauthenticated caller as to a logged-in one. Any deployment needing caller identity must add it upstream — a proxy that authenticates and injects a trusted header, or an in-code dependency the repository does not yet have.

#### 6.3.2.3 Authorization Framework

No authorization framework exists. There is no role, scope, policy, ownership check or permission dependency in any tracked file; the `users` table carries `name`, `email` and `password_hash` only, with no role column (`models.py:4-9`), and the sole `Depends` in the codebase resolves a database session (`app.py:25,33,40,44,50,61`).

| Operation | Effective caller class | Why | Evidence |
|---|---|---|---|
| `GET /`, `GET /health`, `GET /products` | Anonymous | No dependency, no parameter, no ownership notion | `app.py:16-22,39-41` |
| `POST /users`, `POST /products` | Anonymous | Open registration and open catalogue write | `app.py:24-30,43-47` |
| `POST /orders` | Anonymous | Trusts the client-supplied `user_id`; no check that the caller is that user | `app.py:49-57` |
| `GET /orders/{order_id}` | Anonymous | Sequential integer ids returned to any caller | `app.py:60-64` |
| `POST /login` | Anonymous | The only route that inspects a secret, and it grants nothing | `app.py:32-37` |

Two exposures are architectural rather than incidental. **Order data is readable by identifier**: because `GET /orders/{order_id}` resolves the row with no reference to a caller (`app.py:62`), anyone who can guess or enumerate an integer reads another customer's `user_id`, `product_id`, `quantity` and `total`. **Catalogue and user creation are unauthenticated writes**: `POST /products` (`app.py:43-47`) and `POST /users` (`app.py:24-30`) accept anonymous input, so an exposed instance can be used to fill the store. Both follow from the deliberate absence of an identity model recorded in 6.3.2.2, not from a check that failed.

#### 6.3.2.4 Rate Limiting Strategy

No rate limiting of any kind is implemented: no counter, no token bucket, no middleware, no gateway configuration in the repository, and no `429` status anywhere in `app.py`. The only brake on abuse is computational — each credential attempt costs a 120 000-iteration PBKDF2 hash, measured at roughly 22.5 ms in 6.1.3.3 — which bounds guessing speed without preventing it.

| Control that would limit a client | Present | Observed substitute or consequence |
|---|---|---|
| Request rate or burst limit per caller | No | Any route can be driven at the rate the 40-thread limiter and 15-connection pool allow (6.1.3.4) |
| Login attempt throttling or account lockout | No | Unlimited attempts; the ~22.5 ms hash is the only per-attempt cost |
| Response-size or row-count cap | No | `GET /products` returns the entire catalogue in one body; 200 rows measured at 10 235 bytes |
| Queueing, shedding or `503` with `Retry-After` | No | Overload appears as a 30 s pool wait, then a plain-text 500 (6.1.4.1) |
| Per-key quota headers | No | No `X-RateLimit-*` header is emitted; measured header set is `content-length` and `content-type` only |
| Upstream enforcement | Not in the repository | Must be supplied by an ingress, API gateway or WAF that the image neither configures nor forbids |

Because `POST /users` and `POST /login` are the two routes that spend CPU on credential work and both are anonymous, the practical exposure is a cheap denial-of-service against a single process: flooding them saturates the worker thread limiter before it saturates the store. Admission control belongs outside the container, and the code offers no hook — there is no middleware chain to attach one to without editing `app.py`.

#### 6.3.2.5 Versioning Approach

The API is unversioned. There is no path prefix, no media-type version (`application/vnd.*+json`), no `Accept` header parse, no query-parameter version and no `X-API-Version` header in any tracked file.

| Versioning mechanism | Present | What exists instead |
|---|---|---|
| URL path version (`/v1/...`) | No | All seven paths are unqualified: `/users`, `/login`, `/products`, `/orders` (`app.py:24-64`) |
| Media-type or header versioning | No | No route reads `Accept` or any custom header |
| Version metadata | Documentation only | `FastAPI(title="Shop Demo API", version="1.0.0")` sets `info.version` in the OpenAPI document; routing is unaffected (`app.py:12`; measured `info={"title":"Shop Demo API","version":"1.0.0"}`) |
| Deprecation or sunset signalling | No | No `Deprecation`, `Sunset` or `Warning` header, and no deprecation policy file |
| Simultaneous versions | Not expressible | One deployable unit serves one route table; two versions cannot run side by side from one image |
| Change discipline | Not enforced | No schema-migration tool, no contract test beyond two assertions in `tests/` |

What this means concretely for an integrator: a change to a field name, a tightened validator, or the `UserCreate` reuse on `POST /login` (`app.py:33`) takes effect for every caller the moment the image is replaced, with no interval in which both shapes are served. Additive changes are safe — a new route, or a new optional field on a request model (unknown incoming fields are ignored rather than rejected, measured by `POST /users` accepting `{"role":"admin"}` with 201) — while renames, removals and added constraints are breaking on deploy. Because the version string lives only in documentation metadata, a client cannot detect which contract it is talking to at runtime; the only reliable check is to compare `GET /openapi.json` against expectations at start-up.

#### 6.3.2.6 Documentation Standards

Documentation is generated from the live application rather than authored, which guarantees the paths, methods, status codes and request schemas are accurate and leaves the response bodies, the prose and the operational guidance undocumented.

| Documentation artefact | Location | Content observed |
|---|---|---|
| Machine-readable contract | `GET /openapi.json` (200) | OpenAPI **3.1.0**; `info.title` `Shop Demo API`; `info.version` `1.0.0`; seven paths, eight operations |
| Interactive reference | `GET /docs` (200) | Swagger UI, default title and no description block |
| Alternative reference | `GET /redoc` (200) | ReDoc over the same document |
| Request schemas | `components.schemas` | `UserCreate`, `ProductCreate`, `OrderCreate`, plus `HTTPValidationError` and `ValidationError` |
| Response schemas | absent | Every `200`/`201` response declares `content: {"application/json": {"schema": {}}}` — no `response_model` on any handler |
| Operation summaries, descriptions, tags | absent | `tags` is null; no `summary` or `description` is set on any operation; `operationId` values are framework-generated: `home__get`, `health_health_get`, `create_user_users_post`, `login_login_post`, `list_products_products_get`, `create_product_products_post`, `create_order_orders_post`, `get_order_orders__order_id__get` |
| Server base URL | absent | No `servers` entry, so every client must be configured with the origin out of band |
| Security declaration | absent | `securitySchemes` is null, consistent with 6.3.2.2 |
| Examples | absent | No `examples` or `example` on any field |
| Written integration guide | `README.md` | Ten characters, `# PIT_7651` — no setup, auth, endpoint, error or changelog prose |

The practical effect is a contract that a generator can use for **requests** and not for **responses**: typed request models produce usable client methods, while every response arrives as an untyped `{}`, so response handling must be hand-written against the field lists in the table at the top of this sub-section. Adding a `response_model` per route, a `summary`, tags and an `info.description` would close the gap without changing behaviour, because the document is regenerated on each start.

#### 6.3.2.7 Wire Contracts and Error Envelopes

Every error the service emits uses one of three shapes, and only the first is self-describing.

| Condition | Status and media type | Body shape observed | Source |
|---|---|---|---|
| Invalid body, bad email format, non-integer `order_id` | 422 `application/json` | `{"detail":[{"type","loc","msg","input"[,"ctx"]}]}` | framework validation |
| Duplicate email | 409 `application/json` | `{"detail":"Email already registered"}` | `app.py:27` |
| Bad credentials | 401 `application/json` | `{"detail":"Invalid credentials"}` | `app.py:36` |
| Unknown user, product or order | 404 `application/json` | `{"detail":"User not found"}` / `"Product not found"` / `"Order not found"` | `app.py:53-54,63` |
| Unmatched path or wrong verb | 404 / 405 `application/json` | `{"detail":"Not Found"}` / `{"detail":"Method Not Allowed"}` with an `Allow` header | framework router |
| Any unhandled exception (lock contention, pool exhaustion, `IntegrityError`) | 500 `text/plain` | `Internal Server Error` — no `detail`, no code, no correlation id | framework server-error handling; measured in 6.1.4.1 |

Three consequences for a client integrator. A parser must accept `detail` as either a string or an array, since the same endpoint family produces both. A 500 cannot be distinguished from another 500 — the body carries no cause — so retry logic can only be blind, and it is unsafe for `POST /orders` because no idempotency key exists on the request or the row (`models.py:18-24`); only `GET /products`, `GET /orders/{order_id}` and `GET /health` are safe to replay. And there is no correlation identifier in either direction: no `X-Request-ID` is emitted or echoed, so a client-side error cannot be matched to a server log line, which carries only uvicorn's access record.


### 6.3.3 Message Processing

Message processing in this system is the HTTP request/response exchange and nothing else. There is no producer, consumer, topic, queue, subscription, outbox table, dead-letter path, scheduler or background worker in any of the twelve tracked files, and no handler enqueues work or returns before its store write completes. Each of the five areas the section prompt enumerates is therefore reported as either absent with the search that establishes it, or present only in the synchronous form the code actually implements.

#### 6.3.3.1 Event Processing Patterns

No event is published, consumed, projected or replayed. The two occurrences a commerce system normally emits as events — a registration and an order placement — exist only as committed rows in `users` and `orders` (`models.py:4-24`), with no status column, no timestamp column and no change stream to observe them.

| Event pattern | Present | What the code does instead |
|---|---|---|
| Domain event publication on write | No | `create_user` and `create_order` call `db.add`, `db.commit`, `db.refresh` and return the row (`app.py:28-30,55-58`); no message is emitted and no listener is notified |
| Event consumption or subscription | No | No route, thread or process waits on anything other than an inbound HTTP request (`app.py:16-64`) |
| Outbox or transactional messaging | No | No outbox table, no relay, no two-phase sequence; the store write is the whole transaction |
| Webhook dispatch to subscribers | No | No outbound HTTP client exists, so no callback could be made (6.3.1) |
| Event-sourced or CQRS projection | No | Rows are mutated in place; there is no history table and no read model distinct from the write model |
| Internal notification within the process | No | Handlers call `security.py` directly (`app.py:28,35`); nothing is dispatched or observed |

The processing pattern that does exist is **strictly synchronous, one message in, one row out**: the request body is validated, the handler performs at most three store operations, and the response is built from the refreshed entity. Figure 6.3-3 in 6.3.5.3 draws that lane, which is the closest thing to a message flow the repository defines.

#### 6.3.3.2 Message Queue Architecture

There is no queue, broker or bus. The only bounded buffers in the system are concurrency controls inside the process, and they are not message queues: they hold *requests*, not durable messages, and a request lost in them is lost permanently.

| Queue concern | Present | Substitute in this system |
|---|---|---|
| Broker or queue service | No | None; no client library and no connection string exists (`requirements.txt:1-7`) |
| Durable message store | No | None; a request that fails is not persisted anywhere |
| Producer/consumer decoupling | No | The caller blocks for the full handler duration, including the store round-trip |
| Back-pressure signal | No | Pressure appears as waiting: 40-thread limiter, then 15-connection `QueuePool`, then a 30 s checkout timeout and a 500 (6.1.4.1) |
| Dead-letter or poison-message path | No | A failed request is answered with an error and discarded; nothing is retained for replay |
| At-least-once delivery, acknowledgement, visibility timeout | No | Delivery semantics are HTTP's: exactly the attempts the client makes, with no server-side record of them |
| Delay, schedule or priority | No | Every request is served in arrival order subject to thread and connection availability |

The one ordering guarantee that does exist is a store property, not a messaging property: SQLite admits a single writer at a time, so committed writes are totally ordered on `shop.db` (`database.py:4`; measured contention in 6.1.3.4). Reads carry no such guarantee, and a client that needs ordering across two requests gets it only by issuing them sequentially from one connection.

#### 6.3.3.3 Stream Processing Design

No stream exists in either direction. Responses are fully buffered — the measured `GET /products` response carries a `content-length` rather than a chunked body — and the server never pushes.

| Streaming capability | Present | Observed instead |
|---|---|---|
| Server-sent events | No | No `text/event-stream` response, no generator return type, no `StreamingResponse` import |
| WebSocket duplex channel | No | `websockets==17.4` is installed by the `uvicorn[standard]` extra, but no route is declared, and an upgrade attempt on `/ws` disconnects during the handshake |
| Chunked or incremental JSON | No | The handler returns a fully materialised list from `db.query(Product).order_by(Product.id).all()` (`app.py:41`) |
| Cursor or resume token | No | No `offset`, `limit`, `cursor` or `page` parameter on any route |
| Append-only log or changefeed | No | The store is a single mutable SQLite file with no log consumer |
| Long-polling | No | No blocking endpoint, no request timeout of its own beyond uvicorn's 5 s keep-alive |

The practical limit of the snapshot approach is size, not latency: `GET /products` serialises every row in the catalogue into one body (200 rows measured at 10 235 bytes in 6.1.3.3), so an integrator that needs incremental synchronisation must poll the whole collection and diff it client-side, with no `updated_at` or `since` field available to narrow the read.

#### 6.3.3.4 Batch Processing Flows

Two batch flows exist and neither is part of the serving path; a third is a batch read on the API surface.

| Flow | Trigger | Ordering and state | Evidence |
|---|---|---|---|
| Verification run | `python -m pytest` | Collection imports both modules, each constructing `TestClient(app)`, which runs `create_all` against the working directory's `shop.db`; the three tests then run sequentially in one process with no fixture, teardown or rollback, so rows accumulate | `tests/test_api.py:1-11`, `tests/test_e2e.py:3-19` |
| Container build | `docker build` | Seven instructions in source order; `requirements.txt` is copied and installed before the source is copied, so the dependency layer is cached when only code changes | `Dockerfile:1-7` |
| Bulk read via API | `GET /products` | One unbounded query returning the whole catalogue in `id` order; no batch write, no partial-success semantics | `app.py:39-41` |

No scheduled, recurring or windowed job exists: there is no cron entry, no APScheduler or Celery dependency, no `while True` worker and no sidecar process in or around the image. Anything periodic — backup, purge, reconciliation, reporting — would have to be added as a separate deployment, because the image's single command is the API server (`Dockerfile:7`). The test-run flow is diagrammed in 4.4.3 and the build pipeline in 3.6; neither is repeated here.

#### 6.3.3.5 Error Handling Strategy

Failure handling for a message is uniform and shallow: validate before the session opens, raise a literal `HTTPException` for a known business violation, and let everything else reach the framework, which answers with a plain-text 500.

| Failure class | Handling | Message disposition | Evidence |
|---|---|---|---|
| Malformed or out-of-range body | Rejected by Pydantic before a session exists; 422 with the `detail` array | Never processed; nothing written | `schemas.py:3-16`, measured 422 |
| Known business violation (duplicate email, bad password, missing referenced row) | Explicit `HTTPException` with a literal status and message | Rejected; no partial write | `app.py:26-27,35-36,53-54,63` |
| Concurrent constraint violation | Not caught: `IntegrityError` escapes the handler and becomes a 500 | The unique index keeps data correct; the client sees a server error instead of a 409 | measured 8-way race in 6.1.4.1 |
| Store locked or pool exhausted | Not caught by the application; the driver waits 5 s (lock) or 30 s (checkout), then the exception becomes a 500 | The request is lost with no durable trace and no way to replay it | measured in 6.1.4.1 |
| Client retry after any error | Nothing in the server detects or de-duplicates it | Retrying `POST /orders` can create a duplicate order: neither `OrderCreate` nor the `orders` table carries an idempotency key | `schemas.py:13-16`, `models.py:18-24` |

There is no retry, no exponential backoff, no circuit breaker, no compensating action and no dead-letter path anywhere in the repository — the counterpart details and the measured waits are in 6.1.4 and the request-pipeline error terminals in 4.7. Two consequences belong to the integration contract rather than to internal resilience. First, the server tells a client nothing about retryability: a 500 body is the constant string `Internal Server Error`, so an integrator cannot distinguish a transient lock from a permanent fault by inspecting the response. Second, because `POST /orders` is not idempotent, a client that retries a timed-out commit can double-charge the arithmetic `total = round(product.price * quantity, 2)` (`app.py:56`) into two rows; the only safe client strategy available today is to retry reads and to treat a failed write as needing manual reconciliation, since `GET /orders/{order_id}` requires an id the failure did not return.


### 6.3.4 External Systems

The application talks to no external system. This sub-section documents the four integration categories the prompt enumerates — third-party patterns, legacy interfaces, gateway configuration and external contracts — as they apply to a service whose only external relationship is a client calling it.

#### 6.3.4.1 Third-Party Integration Patterns

No third-party service is integrated at any layer. A search of all twelve tracked files for identity, cloud, payment, messaging, observability and secret-management vendors (`auth0`, `oauth`, `openid`, `jwt`, `boto`, `aws_`, `firebase`, `twilio`, `sendgrid`, `stripe`, `smtp`, `sentry`, `prometheus`, `opentelemetry`, `datadog`, `vault`) returns nothing, and section 3.4 records the resulting substitution for each anticipated service. What matters for integration architecture is the *pattern* those substitutions produce, because it is the one pattern an extender would have to break:

| Pattern a distributed system usually applies | What this system does | Integration consequence |
|---|---|---|
| Remote call to an owned or vendor API, with client, timeout, retry and circuit breaker | In-process Python call — for example `hash_password` / `verify_password` invoked directly from the handler (`app.py:28,35`) | No network failure domain exists; no client configuration, credentials, base URL or secret store is needed |
| Credential federation to an identity provider | Local PBKDF2 digest comparison against the `users` table (`security.py:3-14`) | Identity cannot be federated without adding a provider, and no token format or claims mapping exists to receive one |
| Message or event hand-off to another system | None; the store write ends the interaction (`app.py:29,57`) | Nothing downstream can be notified of a registration or order without new code and new egress |
| Telemetry export to an APM or metrics backend | None; `GET /health` is the only signal and uvicorn's access log the only record (`app.py:20-22`) | An operator integrates at the infrastructure layer, scraping or logging outside the process |
| Configuration from a managed parameter or secret service | Literals in source — database URL, template and static directories, PBKDF2 iteration count (`database.py:4`, `app.py:13-14`, `security.py:5`) | One image serves one configuration; environment indirection does not exist to be wired |

The resulting posture is vendor-free and egress-free: the container serves all eight operations with no outbound network path, which makes it deployable behind a closed egress policy, and equally means every integration requirement — identity, payments, notification, telemetry — is a code change rather than a configuration change. Sections 3.4.3 and 3.4.4 carry the service-by-service detail and the operational implications.

#### 6.3.4.2 Legacy System Interfaces

No legacy interface exists: no SOAP or XML endpoint, no CORBA or RMI bridge, no EDI or fixed-width file exchange, no FTP or SFTP drop, no shared-database link to another application, no message-format adapter and no mainframe connector. The repository contains no XML, XSD, WSDL, fixed-width reader or file-watcher code, and no `xml`, `csv`, `ftplib`, `smtplib` or `paramiko` import appears in application code.

| Legacy interface category | Present | Closest thing in the repository |
|---|---|---|
| File-based exchange (drop, poll, watch) | No | `shop.db` is a file, but it is opened exclusively by this process through SQLAlchemy (`database.py:4`); it is a private store, not a published interface |
| XML/SOAP or other RPC protocol | No | All eight operations are JSON or HTML over HTTP/1.1 (`app.py:16-64`) |
| Adapter or anti-corruption layer | No | Pydantic request models (`schemas.py:3-16`) are the only boundary translation, and they translate from JSON only |
| Scheduled reconciliation against an external system of record | No | No scheduler and no outbound client exist (6.3.3.4) |
| Asset or template delivery from a legacy host | No | `templates/` and `static/` ship inside the image (`app.py:13-14`, `Dockerfile:5`) |

The one boundary that behaves like a legacy coupling is the datastore: a single SQLite file at `sqlite:///./shop.db` (`database.py:4`) whose path is a literal, so a process expecting a shared store must be given the same working directory, and no connection string or environment override exists to point it elsewhere. That is a deployment-time coupling to the file, not an interface another system can consume.

#### 6.3.4.3 API Gateway Configuration

No gateway, ingress, reverse proxy, service mesh or load-balancer configuration exists in the repository: no nginx or Caddy file, no Kubernetes `Ingress`, no compose file, no Terraform, no `Procfile`. The image exposes plain HTTP on port 8000 (`Dockerfile:6-7`) and terminates nothing itself. The integration obligations that therefore fall to whatever sits in front are specific, not generic:

| Gateway responsibility | State in the repository | What the deployment must supply |
|---|---|---|
| TLS termination and HTTP→HTTPS redirect | Absent; `uvicorn.Config` reports `ssl_certfile=None` and there is no redirect middleware | Terminate TLS at the proxy; the credential body of `POST /login` is otherwise sent in clear text (6.3.2.2) |
| Path routing and prefix mounting | Absent; every path is rooted at `/`, and `FastAPI(...)` sets no `root_path` and the document declares no `servers` (`app.py:12`) | Strip or preserve a prefix deliberately: the generated contract cannot express a mounted base path |
| Client-IP and scheme propagation | Partly, by framework default: uvicorn runs with `proxy_headers=True` and `forwarded_allow_ips='127.0.0.1'`, since `CMD` passes no flags | `X-Forwarded-For` / `X-Forwarded-Proto` are honoured only from a loopback peer, so a proxy in another container must share the network namespace for those headers to count |
| Admission control, rate limiting, WAF | Absent (6.3.2.4) | All of it; the code offers no middleware hook to attach it in-process |
| CORS for cross-origin browsers | Absent; measured responses carry no `Access-Control-Allow-Origin` | Either front all browser traffic so it is same-origin, or add CORS at the proxy or in code |
| Health gating | `GET /health` returns a constant `{"status":"ok"}` and resolves no dependency (`app.py:20-22`) | Use it for liveness only; readiness needs a probe that touches the store, which no route provides |
| Connection and request timeouts | Server-side: no concurrency limit, 5 s keep-alive default, 5 s lock wait and 30 s pool checkout as the only bounds (measured) | Set client-facing timeouts above 30 s or expect gateway 504s to mask the application's own 500s |

Two of these are silent failure modes rather than missing features. A gateway that proxies from a non-loopback address gets no forwarded-header processing, so logs record the proxy's address and any scheme-dependent behaviour sees `http`. A gateway that mounts the service under a path prefix produces a contract whose paths are still rooted at `/`, since the document has no `servers` block to declare the prefix.

#### 6.3.4.4 External Service Contracts

No contract with a third party exists — no SLA, quota, credential, webhook secret or vendor schema. Four contracts do exist and are consumed by parties outside the repository, and they differ sharply in stability:

| Contract | Consumer | Stability and terms | Evidence |
|---|---|---|---|
| OpenAPI 3.1.0 document at `/openapi.json` | Any integrator or client generator | Generated on demand from the live route table, so it always matches routing and request validation; response bodies are untyped `{}` and no version negotiation exists | measured document; `app.py:12` |
| JSON response fields of the eight operations | API clients | Field names are whatever the ORM entity exposes — `id, name, price, stock` for products, `id, user_id, product_id, quantity, total` for orders — with no `response_model` to pin them | `app.py:30,41,47,58,64`, `models.py:11-24` |
| Browser DOM and fetch contract | The bundled page | `static/app.js` calls `fetch("/products")` and writes the JSON into `#output`; the page is served by `GET /` from `templates/index.html`, which references only `/static/app.js` | `static/app.js:1-9`, `templates/index.html:4` |
| CDN assets on the documentation pages | The reader's browser | Six external URLs with open version ranges (`swagger-ui-dist@5`, `redoc@next`), so a docs page can load a different build with no repository change | 3.4.1 |

The load-bearing consequence is the second row: because no response model constrains output, adding, renaming or dropping a column in `models.py` changes the wire format of `GET /products`, `POST /orders` and `GET /orders/{order_id}` in the same deploy, and the generated document will not show the change — it keeps reporting an empty schema. An integrator holding this API to a contract must therefore pin expectations against samples rather than against the published document, which is the reverse of the usual arrangement and the single largest integration risk in the current design.


### 6.3.5 Integration Diagrams

Four diagrams carry this section: the integration graph, the API's internal layering, the synchronous message lane, and two integration-facing sequences. Each is drawn from the same eight-operation route table in `app.py:16-64` and the single store dependency in `database.py:4-13`.

#### 6.3.5.1 Integration Flow Diagram

Figure 6.3-1 shows every external party and every leg the repository defines. The dashed legs are the ones that do not exist: no outbound client, broker, queue or scheduler leaves the process, and the entire edge tier — TLS, routing, admission control — is outside the image.

**Figure 6.3-1 — Integration flow.**

```mermaid
flowchart LR
    subgraph Parties["External parties"]
        ApiClient["API client<br/>JSON over HTTP/1.1"]
        Browser["Browser<br/>index.html and app.js"]
        DocsReader["Integrator reading<br/>docs or openapi.json"]
        Probe["Platform liveness probe"]
    end
    subgraph Edge["Upstream edge, not in the repository"]
        TlsTerm["TLS termination<br/>and path routing"]
        Admission["Admission control<br/>and rate limiting"]
    end
    subgraph Process["Application process on port 8000"]
        Api["JSON API surface<br/>7 body and path operations"]
        Presentation["HTML and asset surface<br/>GET / and /static"]
        Health["GET /health"]
        Contract["Generated contract<br/>openapi.json docs redoc"]
    end
    subgraph StorageTier["In-process storage"]
        DbFile[("shop.db<br/>users products orders")]
    end
    OutboundGap["No outbound integration exists<br/>no HTTP client, broker, queue, scheduler"]

    ApiClient --> TlsTerm
    Browser --> TlsTerm
    TlsTerm --> Admission
    Admission --> Api
    Admission --> Presentation
    Probe --> Health
    DocsReader --> Contract
    Api --> DbFile
    Presentation --> DbFile
    Contract -.->|"introspects"| Api
    Api -.-> OutboundGap
```

#### 6.3.5.2 API Architecture Diagram

Figure 6.3-2 is the internal counterpart: what sits between an accepted request and a committed row, and which layer is missing. Validation precedes the session, so a rejected body never touches the store; the contract surface is generated from the same route table rather than maintained beside it.

**Figure 6.3-2 — API architecture.**

```mermaid
flowchart TB
    Client["API client or browser"]
    subgraph EdgeGap["Absent from the repository"]
        Missing["Authentication, authorization, CORS, rate limiting, gateway"]
    end
    subgraph ApiSurface["API surface"]
        Routes["Route table: 8 operations on 7 paths"]
        Validation["Request models: UserCreate, ProductCreate, OrderCreate"]
        Handlers["Handlers in app.py, synchronous def bodies"]
        Crypto["security.py: PBKDF2-HMAC-SHA256, 120000 iterations"]
    end
    subgraph Persistence["Persistence surface"]
        Dep["get_db: one SessionLocal per request"]
        Orm["SQLAlchemy entities: User, Product, Order"]
    end
    subgraph Generated["Generated contract surface"]
        OpenApiDoc["openapi.json, OpenAPI 3.1.0"]
        DocsUi["docs and redoc pages"]
    end
    subgraph Presentation["Presentation surface"]
        PageRoute["GET / via Jinja2Templates"]
        StaticDir["/static mount"]
    end
    Store[("shop.db")]
    Reject["422 detail array"]
    Result["JSON 200 or 201, or 401 404 409 literal"]

    Client --> Missing
    Missing --> Routes
    Routes --> Validation
    Validation -->|"valid body"| Handlers
    Validation -->|"invalid body"| Reject
    Handlers --> Crypto
    Handlers --> Dep
    Dep --> Orm
    Orm --> Store
    Handlers --> Result
    Routes -.->|"introspected per request"| OpenApiDoc
    OpenApiDoc --> DocsUi
    Client --> PageRoute
    Client --> StaticDir
    PageRoute --> Store
```

#### 6.3.5.3 Message Flow Diagram

Figure 6.3-3 is the whole message-processing model: one message, one synchronous lane, four terminal outcomes, and no intermediate buffer. The dashed edge into the client's retry loop is the only recovery mechanism in the system, and it is unsafe for the write routes because nothing de-duplicates a repeat.

**Figure 6.3-3 — Message flow.**

```mermaid
flowchart LR
    subgraph Producer["Caller side"]
        SendReq["Serialize JSON request"]
        Await["Block waiting for the response"]
        Retry["Client-side retry, no backoff advice"]
    end
    subgraph Lane["Synchronous processing lane"]
        Parse["Parse body"]
        Validate{"Request model valid?"}
        Exec["Handler runs 1 to 3 store statements"]
        Commit{"Commit succeeded?"}
        Serialize["Serialize entity or row"]
    end
    subgraph Terminals["Terminal outcomes"]
        Ok["200 or 201 JSON"]
        Bad["422 detail array"]
        Biz["401 404 409 string detail"]
        Fail["500 text/plain, no detail"]
    end
    NoQueue["No broker, queue, DLQ, outbox or server-side replay"]

    SendReq --> Parse
    Parse --> Validate
    Validate -->|"no"| Bad
    Validate -->|"yes"| Exec
    Exec -->|"business rule violated"| Biz
    Exec --> Commit
    Commit -->|"no"| Fail
    Commit -->|"yes"| Serialize
    Serialize --> Ok
    Ok --> Await
    Bad --> Await
    Biz --> Await
    Fail --> Await
    Await --> Retry
    Retry -.->|"unsafe for POST orders: no idempotency key"| SendReq
    Exec -.-> NoQueue
```

#### 6.3.5.4 Sequence Diagrams for Key Flows

The first sequence is the identity flow as an integrator experiences it: registration, login, and the discovery that the successful login grants nothing that the following call can present. The internal store statements behind each step are traced in 4.4.2 and are not repeated.

**Figure 6.3-4 — Credential exchange and the anonymous follow-up call.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Integrating client
    participant S as Service routes
    participant K as security.py
    participant D as shop.db

    C->>S: POST /users name, email, password
    S->>D: SELECT users by email
    alt email already present
        S-->>C: 409 detail Email already registered
    else email free
        S->>K: hash_password PBKDF2 120000 iterations
        K-->>S: salt_hex and digest_hex
        S->>D: INSERT users and COMMIT
        S-->>C: 201 id, name, email
    end
    C->>S: POST /login name, email, password
    Note over C,S: name is required because login declares UserCreate
    S->>D: SELECT users by email
    alt unknown email or wrong password
        S-->>C: 401 detail Invalid credentials
    else verified
        S->>K: verify_password with compare_digest
        K-->>S: True
        S-->>C: 200 message and user_id
    end
    Note over C,S: no token, cookie, session or expiry is issued
    C->>S: POST /orders with user_id in the body
    Note over C,S: identity is asserted by the caller and never verified
    S-->>C: 201 order row
```

The second sequence is the failure path an integrator must design around: three different faults produce the same opaque 500, and the third case — a commit that succeeds while the response is lost — is indistinguishable from a failure the client can safely retry.

**Figure 6.3-5 — Write failure, retry ambiguity and the duplicate-order risk.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Integrating client
    participant S as Service routes
    participant P as Connection pool
    participant D as shop.db

    C->>S: POST /orders user_id, product_id, quantity
    S->>P: checkout a connection
    alt pool saturated at 5 plus 10 overflow
        P-->>S: checkout timeout after 30 s
        S-->>C: 500 text/plain Internal Server Error
    else connection obtained but the file is locked
        D-->>S: SQLITE_BUSY after 5 s busy_timeout
        S-->>C: 500 text/plain Internal Server Error
    else commit succeeds and the response is lost
        S->>D: INSERT orders and COMMIT
        S--xC: response never reaches the client
        Note over C,D: the row exists, the client cannot know, and a retry inserts a second order
    end
    Note over C,S: no error code, correlation id or Retry-After distinguishes these cases
```

#### 6.3.5.5 Diagram Inventory

| Figure | Appears in | What it establishes |
|---|---|---|
| Figure 6.3-1 — Integration flow | 6.3.5.1 | Four external party types, an upstream edge the repository does not define, one process with four surfaces, one in-process store, and the explicit absence of any outbound leg |
| Figure 6.3-2 — API architecture | 6.3.5.2 | Validation before session creation, the handler-to-store path through `get_db`, the generated contract beside the live route table, and the missing identity and admission layers |
| Figure 6.3-3 — Message flow | 6.3.5.3 | One synchronous lane with four terminal outcomes and no buffer, dead-letter path or server-side replay between caller and store |
| Figure 6.3-4 — Credential exchange | 6.3.5.4 | Login issues no credential, so the follow-up order call carries asserted, unverified identity |
| Figure 6.3-5 — Write failure | 6.3.5.4 | Three distinct faults collapse into one opaque 500, and a lost response is indistinguishable from a failed write, making `POST /orders` unsafe to retry |


### 6.3.6 External Dependencies Inventory

Every dependency the system integrates against is a Python package installed into the image, plus one browser-side CDN dependency on the documentation pages. The runtime set is fixed by seven pins, and the capabilities the `standard` extra adds are partly unused — a distinction worth recording because it decides what transport the service can be made to speak without a new dependency.

| Declared pin | Integration role | Surface it defines | Used by |
|---|---|---|---|
| `fastapi==0.115.12` | Application framework and contract generator | Routing, request validation, OpenAPI 3.1.0 document, Swagger UI and ReDoc pages | all eight operations (`app.py:12-64`) |
| `uvicorn[standard]==0.34.0` | ASGI server and HTTP transport | HTTP/1.1 listener on `0.0.0.0:8000`, WebSocket protocol support, keep-alive and forwarded-header handling | the container command (`Dockerfile:7`) |
| `sqlalchemy==2.0.38` | Store access | Engine, `QueuePool`, session lifecycle, ORM entities | `database.py:4-13`, `models.py:5-24` |
| `pydantic[email]==2.10.6` | Request contract and email validation | `UserCreate`, `ProductCreate`, `OrderCreate`, 422 envelope | `schemas.py:1-16` |
| `jinja2==3.1.5` | HTML rendering | `GET /` returning `templates/index.html` | `app.py:14,16-18` |
| `pytest==8.3.4` | Verification driver | The two-module test run against the in-process app | `tests/test_api.py`, `tests/test_e2e.py` |
| `httpx==0.28.1` | Test transport only | `starlette.testclient` requires it; no application code imports it | `tests/` only |

The remainder of the installed set is resolved transitively, and the measurement below distinguishes what the running process actually exercises from what merely sits on disk.

| Package and version measured | Used by the running service | Note |
|---|---|---|
| `starlette==0.46.2` | Yes | Request parsing, `StaticFiles`, `Jinja2Templates`, server-error handling |
| `httptools==0.9.0` | Yes | Selected as the HTTP protocol implementation: `Config.load()` resolves to `HttpToolsProtocol` |
| `uvloop==0.24.0` | Yes | `loop: auto` selects it because the extra installs it |
| `anyio==4.16.0` | Yes | Worker thread limiter that dispatches the synchronous handlers (40 tokens, measured in 6.1.3.4) |
| `greenlet==3.5.6`, `MarkupSafe==3.0.4`, `pydantic_core==2.27.2`, `email-validator==2.4.0` | Yes | ORM runtime, template escaping, Pydantic core, address format checks |
| `websockets==17.4` | No application route uses it | Loading the config resolves a WebSocket protocol class, but no WebSocket route exists, so an upgrade attempt disconnects during the handshake |
| `watchfiles==1.3.0` | No | Only used by `--reload`, which `CMD` does not pass |
| `python-dotenv==1.2.4`, `PyYAML==6.0.4` | No | Environment-file and YAML support for uvicorn options; the command passes neither, and no `.env` exists in the checkout |

Three integration conclusions follow. **The transport cannot be upgraded in place**: no `h2` package is installed and uvicorn speaks HTTP/1.1, so HTTP/2 or gRPC would require a different server or a proxy that terminates HTTP/2 upstream. **A duplex channel is one route away**: the WebSocket protocol implementation is already loaded, so adding a `@app.websocket` handler needs no new dependency. **Configuration cannot be externalised at the server level silently**: the `python-dotenv` and `PyYAML` packages are present but unused because `CMD` passes no `--env-file`, so any `.env` file dropped into the image would be ignored.

| External network dependency at runtime | Count | Where it applies |
|---|---|---|
| Outbound calls made by the application process | 0 | No client library, no egress needed to serve any operation |
| Browser-fetched assets on `/docs` and `/redoc` | 6 URLs on 3 hosts (`cdn.jsdelivr.net`, `fonts.googleapis.com`, `fastapi.tiangolo.com`), all version floats | Reader's browser only; enumerated in 3.4.1 |
| Registries contacted at build time | 2 sources | `python:3.12-slim` base image and the Python package index used by `pip install` (`Dockerfile:1-4`) |
| Runtime services required for the container to start | 0 | No database server, cache, broker, identity provider or secret store is contacted |

The build-time side is the only place credentials or network policy matter: `pip install --no-cache-dir -r requirements.txt` runs before the source is copied, so any proxy or index configuration belongs to the build environment rather than to the running service (`Dockerfile:2-4`).


### 6.3.7 References

- `app.py` - the integration surface in full: `FastAPI(title="Shop Demo API", version="1.0.0")` (`app.py:12`), the `/static` mount and template environment (`app.py:13-14`), the eight handlers on seven paths (`app.py:16-64`), the constant `GET /health` body (`app.py:20-22`), `POST /login` bound to `UserCreate` (`app.py:33`), the identity-free `GET /orders/{order_id}` lookup (`app.py:60-64`), and the four `HTTPException` literals that form the business-error envelope
- `schemas.py` - the three request models and their constraints (`schemas.py:3-16`): the shared `UserCreate` body, `EmailStr` validation, and the absence of any idempotency or correlation field
- `security.py` - the credential contract behind `POST /login`: PBKDF2-HMAC-SHA256 at 120 000 iterations with a 16-byte salt (`security.py:3-6`) and constant-time comparison via `hmac.compare_digest` with fail-closed parsing (`security.py:8-14`)
- `database.py` - the single store dependency: `create_engine("sqlite:///./shop.db", ...)` (`database.py:4`), the `QueuePool` bound, and `get_db` yielding and closing one session per request (`database.py:8-13`)
- `models.py` - the three tables whose columns become the undocumented response fields (`models.py:4-24`), including the absence of role, status, timestamp and order-identity columns
- `templates/index.html` - the HTML surface returned by `GET /` and the single same-origin asset reference (`templates/index.html:1-4`)
- `static/app.js` - the only browser integration call, `fetch("/products")` (`static/app.js:5`), and the error sentence written on failure (`static/app.js:8`)
- `tests/test_api.py` - the liveness-body and 422-validation assertions that pin two parts of the contract (`tests/test_api.py:6-11`)
- `tests/test_e2e.py` - the end-to-end registration, login, product, order and read-back flow that demonstrates the anonymous identity model and the `99.98` order arithmetic (`tests/test_e2e.py:7-19`)
- `requirements.txt` - the seven declared pins, and the absence of any HTTP client, broker, queue, metrics or configuration dependency in application code
- `Dockerfile` - the transport and exposure facts: `python:3.12-slim`, `EXPOSE 8000`, `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` with no TLS, no `--workers`, no `--limit-concurrency`, no `HEALTHCHECK` and no `VOLUME` (`Dockerfile:1-7`)
- `README.md` - the ten-character document (`# PIT_7651`) establishing that no written integration guide exists
- `static/` - the folder mounted at `/static`; the only asset surface
- `templates/` - the folder holding the single Jinja2 page
- `tests/` - the verification suite that drives the same in-process app and constitutes the only machine-checked contract

Cross-referenced sections of this specification: 3.4 Third-Party Services for the substitution table behind 6.3.4.1 and the six CDN URLs; 6.1 Core Services Architecture for the 40-thread limiter, the 5 s lock wait, the 30 s pool checkout and the single-writer bound cited in 6.3.2.4, 6.3.3.2 and 6.3.3.5; 4.4 Integration Workflows for the internal data-flow crossings and the registration and order traces this section references rather than repeats; 4.7 Error Handling Flows for the request-pipeline error terminals; 4.8 Timing and SLA Considerations for per-route timings; 3.6 Development & Deployment for the build and run pipeline; 6.2 Database Design for the schema detail behind the response fields.

No web sources were consulted. An absence claim in this section rests on a case-insensitive search of all twelve tracked files, and a behaviour claim rests on a request issued to the application on the pinned stack (`fastapi==0.115.12`, `pydantic==2.10.6`, `sqlalchemy==2.0.38`, `uvicorn==0.34.0`, Python 3.12) — specifically the measured OpenAPI document, the measured header and error-envelope sets, the 422 produced by a login body without `name`, the 201 returned for a body carrying an unknown field, the disconnect on a WebSocket upgrade, and the protocol, loop, keep-alive and forwarded-header defaults resolved by `uvicorn.Config`.


## 6.4 Security Architecture

### 6.4.1 Security Posture and Scope Determination

Security Architecture applies to this repository, but only one of its three pillars is built. The system implements a credential-storage control with sound primitives (`security.py:1-14`), and it implements no authentication framework and no authorization system: `POST /login` verifies a password and issues nothing a later request can present (`app.py:32-37`), and no route resolves a caller identity. A blanket "not applicable" determination would therefore be wrong in both directions — there is substantial security material to document (hashing parameters, the validation boundary, parameterised SQL, output encoding) and there are absent controls that any adopter must supply before the service is exposed (transport security, caller identity, resource ownership, abuse limits, audit trail).

The repository describes itself as a validation harness rather than a product: `README.md` is the ten-character string `# PIT_7651`, and `templates/index.html:3` calls the page "Sample application for Proactive Insights Testing validation." That context explains the omissions as deliberate scope (ADR-08, ADR-09 in section 5.3) but does not change what the code does, which is what this section records.

**Table 6.4-1 — Security pillars and their implementation status.**

| Pillar | Implemented | Mechanism | Evidence |
|---|---|---|---|
| Credential protection | Yes | PBKDF2-HMAC-SHA256, 120,000 iterations, 16-byte salt, constant-time compare | `security.py:3-14` |
| Input validation boundary | Yes | Pydantic request models reject invalid bodies before the handler and before a session opens | `schemas.py:3-16` |
| Injection defence | Yes | SQLAlchemy bound parameters only; no SQL string is assembled from input | `app.py:26,34,41,51-52,62` |
| Browser output encoding | Yes | Responses written only through `textContent`; no `innerHTML` sink exists | `static/app.js:3,7,8` |
| Authentication framework | No | Login issues no token, cookie or server-side session | `app.py:32-37` |
| Authorization and RBAC | No | No role column, scope, policy or ownership predicate anywhere | `models.py:4-9`, `app.py:60-64` |
| Transport security | No | `uvicorn` binds plain HTTP on `0.0.0.0:8000`; no certificate, no redirect | `Dockerfile:7` |
| Session / token management | No | Nothing is issued, stored, expired or revoked | absence in all 12 tracked files |
| Audit logging | No | No module imports `logging`; no log call exists | absence in all 12 tracked files |
| Encryption at rest | No | Unencrypted SQLite file, created mode `0644` | `database.py:4` |
| Abuse and rate limiting | No | Unlimited credential attempts; no counter, lockout or delay | `app.py:32-37` |

#### Trust Boundaries

Four boundaries exist, and only the innermost is enforced by anything the repository defines.

**Table 6.4-2 — Trust boundaries and the control at each crossing.**

| Boundary crossed | What crosses it | Control present | Evidence |
|---|---|---|---|
| Browser → HTTP edge | Credentials, JSON bodies, cookies (none set) | None — no TLS, no CSRF token, no CORS policy, no security headers | `Dockerfile:7`; measured header set |
| HTTP edge → application process | HTTP/1.1 requests | None — no authentication dependency, no admission control | `app.py:16-64` |
| Application process → data store | SQL statements | Filesystem permission only (`0644 root:root`), same process identity | `database.py:4`; measured `stat` |
| Operator → container | Shell, filesystem | None — the image declares no `USER`, so the server runs as root | `Dockerfile:1-7` |

The first boundary is the load-bearing one: because nothing authenticates a request at the HTTP edge, every crossing behind it is trusted implicitly. The fourth compounds it — a process running as root with a world-readable database file means the two inner boundaries collapse into the container's own exposure, which is the position already recorded in 6.2.5.5.

#### Security Objectives and Satisfaction

**Table 6.4-3 — Objectives the system can and cannot currently meet.**

| Objective | Mechanism | Status | Evidence |
|---|---|---|---|
| Credential confidentiality at rest | Salted PBKDF2 digest; plaintext never persisted | Met | `app.py:28`, `security.py:3-6` |
| Order-pricing integrity | Total derived from the catalogue price, never from the request | Met | `app.py:55-56`, `schemas.py:13-16` |
| Injection resistance | Bound parameters end to end | Met | `app.py:26,34,41,51-52,62` |
| Credential confidentiality in transit | TLS termination | Not met — cleartext; must be supplied upstream | `Dockerfile:7` |
| Caller authenticity | Authentication issuing a verifiable credential | Not met | `app.py:32-37` |
| Resource authorization | Ownership or role predicate on reads and writes | Not met | `app.py:60-64` |
| Accountability for authentication events | Audit record of success and failure | Not met | no `logging` import |
| Availability under credential abuse | Rate limit or lockout | Not met | `app.py:32-37` |

#### Highest-Severity Exposures

**Table 6.4-4 — Ranked exposures with measured or code-level evidence.**

| Exposure | Consequence | Evidence |
|---|---|---|
| Credentials cross the wire in cleartext | Any network observer on the path captures email and password for every login | `Dockerfile:7`; no `ssl_certfile` in the server config |
| Orders readable by any caller who knows an integer | Buyer identity, product, quantity and amount disclosed across users; ids are sequential | `app.py:60-64`; measured `GET /orders/1` → 200 for an anonymous caller |
| Identity is asserted, never verified | `POST /orders` accepts any `user_id` and creates an order attributed to that user | `app.py:50-57`; measured anonymous `user_id=1` → 201 |
| Account existence disclosed | `409 Email already registered` names registered addresses, and login timing separates unknown from wrong-password in ~25 ms | `app.py:26-27`; measured 3.2 ms vs 28.5 ms |
| Unlimited credential guessing | No lockout, delay or throttle; each attempt costs one 120,000-iteration hash | `app.py:32-37`; measured 27 ms per attempt |
| Unauthenticated catalogue writes | Any reachable client can add products, so a public instance can be filled | `app.py:43-47`; measured anonymous `POST /products` → 201 |
| World-readable credential digests | Any process or user able to read `shop.db` reads every email and every digest | `database.py:4`; measured mode `0644` |
| No record of authentication events | A brute-force campaign leaves no trace in the application | no `logging` import in any tracked file |

The standard practices an operator must supply in place of the absent controls — TLS 1.2+ termination, an authenticated identity source, ownership enforcement, per-caller rate limits and an audit sink — are itemised as a control matrix in 6.4.8, and mapped to their governing standards in 6.4.9.


### 6.4.2 Authentication Framework

The repository contains one credential operation and one identity table. Everything an authentication framework normally holds — an identity provider, a credential exchange, an authenticator lifecycle, a session store and a token format — is absent, so this sub-section documents what exists at the level of detail its small surface permits, and records each absent component with the evidence that establishes the absence.

#### 6.4.2.1 Identity Management

Identity is a row in `users`, created by `POST /users` and identified thereafter by an email address.

**Table 6.4-5 — Identity record and its lifecycle.**

| Aspect | Implementation | Evidence |
|---|---|---|
| Identity entity | `users` row: `id`, `name` (`String(80)`), `email` (`String(160)`), `password_hash` (`String(256)`) | `models.py:4-9` |
| Login identifier | `email`, unique via `ix_users_email`; the only indexed lookup on the login path | `models.py:8`, `app.py:34` |
| Identifier verification | None — the address is never confirmed by mail or challenge, so any syntactically valid address is accepted | `schemas.py:5` (`EmailStr` only) |
| Duplicate handling | Application pre-check returns `409 Email already registered`; the unique index is the backstop | `app.py:26-27`, `models.py:8` |
| Attribute ownership | Only `name`, `email` and the hash; no role, tenant, status or verification column exists | `models.py:4-9` |
| Registration response | `id`, `name`, `email` only — the hash is never echoed | `app.py:30` |
| Lifecycle operations | Create and authenticate only. No update, no disable, no delete, no password change, no password reset | absence in all 8 routes, `app.py:16-64` |
| Identity federation | None — no OIDC, SAML, LDAP or social login package is pinned | `requirements.txt:1-7` |

The lifecycle gap is the more consequential one. Because no route issues `UPDATE` or `DELETE` against `users`, a compromised password cannot be rotated by any means the application offers: `verify_password` reads whatever hash the row holds, and only direct filesystem surgery on `shop.db` can change it. Every account created is therefore permanent.

#### 6.4.2.2 Multi-Factor Authentication

Multi-factor authentication is not implemented, and no component capable of it exists.

**Table 6.4-6 — Second-factor mechanisms and their presence.**

| Factor type | Present | Evidence |
|---|---|---|
| TOTP / HOTP software token | No | No `pyotp`, `oathtool` or HMAC-based OTP code; no seed column on `users` |
| WebAuthn / FIDO2 security key | No | No `webauthn`, `fido2` or credential-store dependency |
| Push or device-bound authenticator | No | No device registry, no mobile channel, no vendor SDK |
| Out-of-band email or SMS code | No | No mail or SMS library (`smtplib` is used at build time by pip only, never in source); no one-time-code table |
| Recovery codes | No | No recovery artefact, no backup-credential table |

Authentication is single-factor and password-only throughout (`app.py:32-37`). This is a scope decision consistent with the demonstration context, but it fixes the maximum assurance the system can offer at "something the user knows", and it is why the password-length standard cited in 6.4.2.5 applies at its strictest setting: NIST SP 800-63B-4 requires 15 characters for a password used as a single factor, and permits 8 only where a second factor is present.

#### 6.4.2.3 Session Management

There is no session. `POST /login` verifies the credential and returns a message plus a numeric identifier; it sets no cookie, creates no server-side record, and establishes no state that a later request can present.

**Table 6.4-7 — Session lifecycle capabilities.**

| Capability | Present | What happens instead |
|---|---|---|
| Session creation | No | `{"message": "Login successful", "user_id": 1}` (`app.py:37`); measured: no `Set-Cookie` header on the login response |
| Session identifier | No | Nothing is generated, signed or stored |
| Session store | No | No in-memory map, no table, no cache client |
| Expiry / idle timeout | No | Nothing exists to expire |
| Renewal / sliding window | No | No refresh route |
| Logout / revocation | No | No `/logout` route; nothing to revoke |
| Cookie attributes (`Secure`, `HttpOnly`, `SameSite`) | Not applicable | No cookie is ever issued, so no attribute policy is reachable |
| CSRF exposure | None through the session | A cookie-less design removes the classic CSRF vector; the residual exposure is that every state-changing route is already anonymous (`6.4.3`) |

The practical result is that the login response is a **verification oracle, not an authenticated session**. A client that logs in successfully gains nothing: the very next call to `POST /orders` or `GET /orders/{id}` carries no evidence of the login, and would behave identically had no login occurred. Section 6.3.2.2 records the same conclusion from the integration contract's point of view.

Because the browser flow stores nothing, the client-side asset needs no credential handling either — `static/app.js` calls `fetch("/products")` with no headers, no `credentials` option and no token (`static/app.js:5`), so no credential material is exposed to script in the browser.

#### 6.4.2.4 Token Handling

Token handling is entirely absent. The system neither issues, accepts, validates, refreshes nor revokes any token.

**Table 6.4-8 — Token capabilities and evidence of absence.**

| Token mechanism | Present | Evidence |
|---|---|---|
| Bearer / JWT issuance | No | No `pyjwt`, `python-jose`, `authlib` or `itsdangerous` pin (`requirements.txt:1-7`); no encoding call in source |
| `Authorization` header parsing | No | No handler reads a request header; the only `Request` use is template rendering (`app.py:1,17-18`) |
| API keys | No | No key column, no key route, no key comparison |
| Signed cookie / session token | No | No `Set-Cookie`, no signing key, no secret |
| Refresh or rotation | No | Nothing to refresh |
| Declared security scheme | No | Measured `/openapi.json`: `components.securitySchemes` is null and top-level `security` is null |

Identity is instead **asserted in the request body**. `POST /orders` reads `user_id` from `OrderCreate` and looks the row up, using it to attribute the order (`app.py:50-57`, `schemas.py:13-16`). The handler verifies that the user exists and never that the caller is that user, so any caller can place an order as any registered account. That is the precise mechanism by which the missing token layer becomes an impersonation path rather than merely an unauthenticated surface.

#### 6.4.2.5 Password Policies

Password policy is enforced by two Pydantic bounds and a maximum column width, and by nothing else.

**Table 6.4-9 — Enforced and absent password rules.**

| Rule | Enforced value | Assessment | Evidence |
|---|---|---|---|
| Minimum length | 8 characters | Meets the NIST MFA-attendant floor, below the 15-character single-factor floor that applies here | `schemas.py:6`; measured 7 chars → 422 |
| Maximum length | 128 characters | Sound — PBKDF2 has no truncation limit, unlike bcrypt's 72 bytes | `schemas.py:6`; measured 128 → 201, 129 → 422 |
| Complexity (classes, dictionary, breach lookup) | None | `aaaaaaaa` is accepted (measured 201), so neither a commons-password block nor a breach corpus is consulted | absence in `schemas.py` |
| Reuse / history | None | No password history table and no change route exist to enforce it against | absence in `models.py`, `app.py` |
| Expiry or forced rotation | None | No timestamp on `users`, so age cannot be computed | `models.py:4-9` |
| Attempt throttling / lockout | None | Unlimited attempts per address; the only brake is the per-attempt hash cost | `app.py:32-37` |
| Hash upgrade on login | None | `verify_password` never re-hashes, so a weak stored factor stays weak | `security.py:8-14` |
| Server-side pepper | None | No secret is configured anywhere in the repository | absence of `os.environ` in all 12 files |

The 128-character ceiling is worth noting as a control that works: because the bound is applied by Pydantic before the handler runs, an oversized body cannot drive a longer PBKDF2 computation, so the hash cost per request is bounded at 128 bytes of input regardless of what a client sends.

#### 6.4.2.6 Credential Storage Mechanics

Credential storage is the strongest security control in the repository and is implemented in fourteen lines with the standard library only (ADR-08).

```python
salt = os.urandom(16)
digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
return salt.hex() + "$" + digest.hex()
```

**Table 6.4-10 — Credential storage parameters.**

| Parameter | Value | Assessment | Evidence |
|---|---|---|---|
| KDF | PBKDF2-HMAC-SHA256 | Approved under FIPS 140 and OWASP ASVS Appendix C; OWASP prefers Argon2id where available | `security.py:5,11` |
| Iteration count | 120,000, hardcoded twice | Below OWASP's current 600,000 recommendation for PBKDF2-HMAC-SHA256 | `security.py:5,11` |
| Salt | 16 bytes from `os.urandom` = 128 bits, unique per hash | Meets the RFC 8018 / NIST minimum of 128 bits | `security.py:4` |
| Stored format | `salt_hex$digest_hex`, 97 characters | Fits `String(256)` with headroom; measured 32 + 1 + 64 | `security.py:6`; measured row value |
| Comparison | `hmac.compare_digest` on the hex digests | Constant-time; no early-exit leak | `security.py:12` |
| Failure behaviour | Returns `False` on `ValueError` / `TypeError` | Fail-closed: a truncated or non-hex digest cannot authenticate anyone (measured) | `security.py:13-14` |
| Algorithm identifier | Not stored | A future algorithm or cost change cannot be detected per row | `security.py:6` |
| Iteration metadata | Not stored | The count is implicit in the code, so raising it invalidates every existing digest | `security.py:5,11` |
| Measured cost | ~27 ms per hash and per verify on the development host | Consistent with the ~22.5 ms recorded in 6.1.3.3 | measured |

Three limits follow from the format rather than the primitive. The digest string is not a modular-crypt encoding, so it cannot be handed to `passlib` or `bcrypt` for later verification; migrating to a stronger KDF requires a custom re-hash on next successful login or a forced credential reset. The iteration count appears as a literal in both `hash_password` and `verify_password`, so the two must be changed together — a divergence would silently invalidate every stored credential. And because no count is stored per row, all accounts share one cost factor, which is why a cost increase cannot be rolled out gradually.

One robustness detail is worth recording precisely because it is narrower than it appears: the `except (ValueError, TypeError)` clause covers a stored value with no `$` separator and a non-hex salt, but not a `None` stored value, which raises `AttributeError` from `stored.split("$", 1)`. That path is unreachable through the API because `password_hash` is `NOT NULL` (`models.py:9`), so it is a latent edge rather than an exploitable one.

#### 6.4.2.7 Measured Authentication Weaknesses

Three weaknesses were confirmed by request against the pinned stack, and together they make account enumeration and offline-free guessing practical.

**Table 6.4-11 — Authentication weaknesses with measured evidence.**

| Weakness | Measurement | Consequence |
|---|---|---|
| Timing oracle on `POST /login` | Unknown email: 3.2 ms average. Known email, wrong password: 28.5 ms average. Ratio ~9×, delta ~25 ms | An attacker distinguishes registered addresses from unregistered ones without a successful login, because the PBKDF2 hash runs only when the row exists (`app.py:34-35`) |
| Membership disclosure on `POST /users` | Duplicate email → `409 Email already registered`; a unique email → `201` | A second, deterministic enumeration channel that needs no timing analysis (`app.py:26-27`) |
| Unlimited guessing | No counter, no lockout, no delay; the same `401 Invalid credentials` for unknown email and wrong password | Guessing is bounded only by the ~27 ms hash cost and the 40-thread worker limiter, which is a throughput constraint rather than a policy (see 6.3.2.4) |

The generic `401 Invalid credentials` message (`app.py:36`) is itself correct practice — it does not distinguish the two failures in the response body — but the response time does, so the message-level mitigation is defeated at the transport level.

A fourth, structural weakness belongs here because it determines how much the others matter: every one of the above happens in cleartext, so the credential itself is exposed to a network observer whether or not guessing succeeds (`Dockerfile:7`).


### 6.4.3 Authorization System

No authorization system exists in this repository. There is no role, scope, permission, policy store, ownership predicate or access-control dependency in any of the twelve tracked files, and every route has exactly one effective caller class: anonymous.

#### 6.4.3.1 Authorization Model and RBAC Assessment

The data model cannot express a privilege distinction. `users` carries `name`, `email` and `password_hash` and nothing else (`models.py:4-9`), so there is no column in which a role, group, scope, tenant or status could be stored without a schema change.

**Table 6.4-12 — RBAC elements and their presence.**

| RBAC element | Present | Evidence |
|---|---|---|
| Role or group definition | No | No role column (`models.py:4-9`), no role table, no enum or constant naming a role |
| Role-to-permission assignment | No | No permission list, no policy file, no grant mechanism |
| User-to-role assignment | No | No assignment table and no route that could set one; measured `POST /users` accepts an extra `role: admin` field and ignores it, with no effect on behaviour |
| Privileged route or operation | No | All eight operations are declared on one `app` object with no distinction (`app.py:16-64`) |

The effective model is a **single implicit role**: every request, including `POST /products` and `GET /orders/{order_id}`, is served to an anonymous principal with the same authority. Because `Depends` appears in the codebase only as `Depends(get_db)` (`app.py:25,33,40,44,50,61`), no route even has a slot in which an authorization dependency could be evaluated.

#### 6.4.3.2 Permission Management

There is no permission to manage. The route table below is the complete authority model: it lists what each operation allows and what would have to be true for a caller to be allowed to do it — which, for all eight, is nothing.

**Table 6.4-13 — Operation authority and the check that would be required.**

| Operation | Effective authority granted | Authorization check present | Evidence |
|---|---|---|---|
| `GET /`, `GET /health`, `GET /products` | Read the catalogue and the page | None needed in principle; but catalogue reads are also unthrottled and unpaginated | `app.py:16-22,39-41` |
| `POST /users` | Create an arbitrary account | None — open registration with no challenge | `app.py:24-30` |
| `POST /login` | Verify a password, receive `user_id` | None; grants no authority | `app.py:32-37` |
| `POST /products` | Author the catalogue — normally a privileged, back-office operation | None — anonymous write (measured 201) | `app.py:43-47` |
| `POST /orders` | Create an order attributed to any `user_id` | None — the body's `user_id` is trusted (measured 201 for `user_id=1`) | `app.py:49-57` |
| `GET /orders/{order_id}` | Read any order by identifier | None — no ownership comparison (measured 200 across users) | `app.py:60-64` |

`POST /products` is the sharpest example: it is the only operation in a commerce system that is conventionally restricted to staff, and in this repository it is indistinguishable from a public read in terms of access control.

#### 6.4.3.3 Resource Authorization

Resource-level authorization is absent on both routes that touch a user's own record. The two defects are different in kind and each is confirmed by request.

**Table 6.4-14 — Resource authorization on the two order routes.**

| Route | Trust assumption | Consequence | Evidence |
|---|---|---|---|
| `POST /orders` | The `user_id` in the body is the caller | Orders created in any account's name; the handler checks existence only (`if not user: raise 404`) | `app.py:51-57`; measured anonymous create with `user_id=1` → 201 |
| `GET /orders/{order_id}` | Knowing the identifier proves entitlement | Any order read by any caller; identifiers are sequential integers, so enumeration is trivial | `app.py:60-64`; measured anonymous `GET /orders/1` → 200 returning `user_id`, `product_id`, `quantity`, `total` |

The read defect is the more serious because it is silent and scalable: an attacker needs no account, no credential and no write access, only an incrementing integer, and the response discloses which user bought which product in what quantity for what amount. That is a personal-data disclosure across the user boundary, and section 6.2.5.3 records it as the clearest privacy defect in the data layer.

Two adjacent properties limit the blast radius without being authorization controls. The `404 Order not found` message is uniform for absent and inaccessible orders (`app.py:63`), so once a check were added the response shape would already be enumeration-resistant. And the price authority in `create_order` (`app.py:55-56`) means a caller cannot tamper with the amount even while impersonating a buyer — the integrity control holds where the identity control does not.

#### 6.4.3.4 Policy Enforcement Points

The system has no authorization policy to enforce, so the enforcement points that exist are of a different kind: validation gates and business-rule pre-checks. They are listed here because they are the only places in the request path where a decision is made.

**Table 6.4-15 — Enforcement points in the request path.**

| Enforcement point | Kind of decision | Location | Covers |
|---|---|---|---|
| Pydantic request model | Structural and range validation, before any session opens | `schemas.py:3-16`, applied by FastAPI on 5 of 8 routes | Malformed bodies; negative price; quantity below 1; password length bounds |
| Duplicate-email pre-check | Uniqueness, then `409` | `app.py:26-27` | Registration only |
| Credential verification | Proof of knowledge of one secret, then `401` | `app.py:35-36` | Login only; grants no authority |
| Referenced-row existence check | Referential precondition, then `404` | `app.py:51-54` | Order creation only |
| Order-existence check | Presence only, not entitlement, then `404` | `app.py:62-63` | Order read |

**What is missing from the chain.** There is no `Depends` security dependency, no `add_middleware` call, no decorator, no `APIRouter` with `dependencies=[...]`, and no `TrustedHostMiddleware` — nothing in the framework's own enforcement mechanisms is used for access control. The consequence is structural rather than cosmetic: an authorization layer cannot be switched on by configuration, because there is no seam to attach it to. Adding one requires editing every handler signature in `app.py`, which is the position ADR-09 records as the cost of the credential-only design.

#### 6.4.3.5 Audit Logging

No audit trail exists. No module imports `logging`, no `print` call exists in application code, and no audit, history or event table is declared (`models.py:4-24`). The only record of a request anywhere in the system is the `uvicorn` access line on stderr, which carries the method, path, status and duration and **no user identity**, because no identity exists to record.

**Table 6.4-16 — Audit questions and whether the system can answer them.**

| Audit question | Answerable | Why |
|---|---|---|
| Was a login attempted, and did it succeed? | Partially, and only from outside the application | The access line shows `401` or `200` on `/login` but not the email or the caller; a deliberate `HTTPException` produces no application log line (see 5.4.2) |
| Which account was targeted by a failed login? | No | The request body is never logged and no `logging` call exists |
| Who created a product? | No | `products` has no author column and no route records a caller (`models.py:11-16`) |
| Who created an order? | Only as a claim | `orders.user_id` names a buyer, but the value was asserted by the client, not proven (`app.py:50-57`) |
| When was any row written? | No | No table has a timestamp column (`models.py:4-24`) |
| What was denied by an authorization decision? | Not applicable | No authorization decision is ever made |

Two consequences for incident response follow directly. A brute-force campaign against `/login` produces a stream of `401` access lines with no account attribution, so the targeted address is recoverable only if an upstream proxy logs request bodies — which would then also log the plaintext password. And because the login timing difference is measurable (6.4.2.7), an enumeration sweep leaves a pattern only in latency, which nothing records.


### 6.4.4 Data Protection

Data protection in this system consists of one strong control — password hashing — surrounded by no encryption in transit, no encryption at rest, no key management and no masking. The data classes below are the subject of every statement in this sub-section.

**Table 6.4-17 — Data classification and the protection applied.**

| Data class | Where it lives | Protection applied | Evidence |
|---|---|---|---|
| Credential (password) | Never persisted in clear; the request body only | Salted PBKDF2 digest at 120,000 iterations | `app.py:28`, `security.py:3-6` |
| Credential derivative (`password_hash`) | `users.password_hash`, plaintext in the file | None beyond the KDF — readable by anyone who reads `shop.db` | `models.py:9`; measured mode `0644` |
| Personal identifier (`name`, `email`) | `users.name`, `users.email` | None — plaintext; the unique index is for correctness, not protection | `models.py:7-8` |
| Transaction record (`user_id`, `product_id`, `quantity`, `total`) | `orders` | None — plaintext; disclosed to any caller by id | `models.py:18-24`, `app.py:60-64` |
| Catalogue (`name`, `price`, `stock`) | `products` | None required; treated as public | `models.py:11-16` |

#### 6.4.4.1 Encryption and Hashing Standards

**Table 6.4-18 — Cryptographic operations and their standards conformance.**

| Operation | Algorithm and parameters | Standard conformance | Evidence |
|---|---|---|---|
| Password derivation | PBKDF2-HMAC-SHA256, 120,000 iterations, 128-bit salt | Primitive approved; work factor is one fifth of OWASP's 600,000 recommendation | `security.py:5,11` |
| Password comparison | `hmac.compare_digest` over the hex digests | Constant-time comparison, as required | `security.py:12` |
| Encryption of stored data | None — no symmetric or asymmetric primitive is used anywhere | Not met: no data-at-rest encryption | absence in all 12 tracked files |
| Encryption in transit | None — plain HTTP | Not met: no TLS, so no confidentiality or integrity on the wire | `Dockerfile:7` |
| Digital signature / MAC | None | Not required today; no token or message is signed | `requirements.txt:1-7` |
| Randomness source | `os.urandom(16)` (CSPRNG) | Correct — a cryptographically secure generator, not `random` | `security.py:4` |

No cryptographic library beyond the standard library is present: `requirements.txt` pins no `cryptography`, `passlib`, `bcrypt`, `argon2-cffi`, `pyjwt`, `python-jose`, `authlib` or `itsdangerous` (`requirements.txt:1-7`). That is a deliberate consequence of ADR-08 and it means the entire cryptographic surface of the system is fourteen lines that can be read in full.

#### 6.4.4.2 Key Management

There is no key management because there is no key. The only secret material in the system is the set of salts embedded in each stored digest.

**Table 6.4-19 — Key material and its handling.**

| Key material | Present | Handling |
|---|---|---|
| KMS / secret manager integration | No | No Vault, KMS, SSM or secret-service client in the manifest; no `os.environ` read in any tracked file |
| Application secret / signing key | No | Nothing is signed or encrypted, so no application key exists |
| Database credential | No | SQLite over a local file requires none (`database.py:4`) |
| Salt | Yes, per credential | 16 random bytes generated at hash time and stored beside the digest (`security.py:4-6`) |
| Pepper | No | No server-side secret is mixed into the KDF |
| Key rotation path | Not applicable | Nothing to rotate; the salt is not a key and is never reused |

Two consequences follow. First, because no configuration seam exists (5.4.7), a pepper or signing key could not be introduced without new code and a new configuration mechanism — the values would have to be literals, which is exactly the pattern the repository avoids by having no secrets at all. Second, the absence of key material is what makes the SQLite file's world-readable mode (`0644 root:root`) survivable: there is no encryption key to steal alongside it, because there is no encryption. The exposure and its mitigation are therefore the same fact.

#### 6.4.4.3 Data Masking and Minimization

Masking is not implemented, but two minimization behaviours exist and one serialization pattern is a latent disclosure risk.

**Table 6.4-20 — Response-field disclosure by route.**

| Route | Fields returned | Minimization assessment | Evidence |
|---|---|---|---|
| `POST /users` | `id`, `name`, `email` | Good — the response is built as an explicit three-field dictionary, so `password_hash` cannot leak even if the model changes | `app.py:30` |
| `POST /login` | `message`, `user_id` | Good — no hash, no credential echo | `app.py:37` |
| `GET /products`, `POST /products` | Whole `Product` ORM instance | Acceptable today; the catalogue is public. No `response_model` pins the shape | `app.py:41,47` |
| `POST /orders`, `GET /orders/{id}` | Whole `Order` ORM instance | **Latent risk** — whole-row serialization means any sensitive column added to `orders` is exposed by the same handler with no code change | `app.py:58,64` |

No masking rule, redaction filter, tokenisation or pseudonymisation exists anywhere, and there is no log statement that would need one — the absence of logging removes the commonest leakage path (passwords or personal data written to a log) at the cost of the audit capability recorded in 6.4.3.5. Section 6.3.2.6 records the related gap that no `response_model` is declared on any route, which is why whole-row serialization is the default rather than an explicit choice.

The single deliberate minimization worth naming is the explicit dictionary in `create_user` (`app.py:30`): it is the only handler that does not return an ORM instance, and it is the reason the hash cannot be exposed at registration.

#### 6.4.4.4 Secure Communication

Nothing in the repository protects data on the wire. `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` binds a plain HTTP listener on all interfaces, and uvicorn's configuration resolves with `ssl_certfile=None` and `ssl_keyfile=None` (`Dockerfile:7`).

**Table 6.4-21 — Transport and browser-facing controls.**

| Control | Present | Observed state | Evidence |
|---|---|---|---|
| TLS termination | No | Plain HTTP on port 8000; `EXPOSE 8000` with no certificate, no key, no redirect | `Dockerfile:6-7` |
| HTTP→HTTPS redirect | No | No middleware and no redirect response anywhere | `app.py:12-14` |
| HSTS | No | No `Strict-Transport-Security` header; measured headers on `/`, `/docs`, `/health` and `/products` are `content-length` and `content-type` only | measured |
| `X-Content-Type-Options`, `X-Frame-Options`, `Content-Security-Policy`, `Referrer-Policy` | No | None emitted on any route, including the HTML page at `GET /` | measured |
| CORS policy | No | No `CORSMiddleware`; a request with `Origin: https://evil.example` returned 200 with no `Access-Control-Allow-Origin` | measured |
| Cache policy on sensitive responses | No | `GET /orders/{id}` emits no `Cache-Control: no-store`, so an intermediary may retain an order record | `app.py:60-64`; measured headers |
| Forwarded-header trust | Framework default only | `proxy_headers=True` with `forwarded_allow_ips='127.0.0.1'`, honoured only from a loopback peer | 6.3.4.3 |
| Request body size limit | Absent | No `limit_max_request` or proxy limit; bounded only by Pydantic's 128-char password ceiling | `schemas.py:3-16` |

The practical consequence is that `POST /login` transmits the email and password in cleartext, and every order response travels unencrypted. OWASP's TLS guidance requires TLS 1.3 by default with TLS 1.2 as the compatibility floor, and TLS 1.0/1.1 are deprecated by RFC 8996; PCI DSS treats "early TLS" as not constituting strong cryptography, so its Requirement 4.2.1 is only satisfied at TLS 1.2 or above. Because the image terminates nothing, that requirement is entirely a deployment obligation — the same conclusion section 6.3.4.3 records for the integration edge. The positive corollary is that the design is proxy-friendly: no cookie, no absolute URL and no security header is baked into the application, so an upstream terminator can add all of them without conflicting with anything the code emits.

#### 6.4.4.5 Compliance Controls

Compliance-relevant controls fall into two groups: the ones the data layer implements, and the ones whose absence makes specific obligations unmeetable.

**Table 6.4-22 — Compliance-oriented controls in the data layer.**

| Obligation area | Control present | Assessment | Evidence |
|---|---|---|---|
| Credential confidentiality | Salted KDF; hash never returned by any route | Meets the storage requirement in principle, at a work factor below current guidance | `security.py:3-14`, `app.py:30` |
| Data-subject erasure | None | No `DELETE` route, no anonymisation, no cascade; erasure requires direct file surgery | `app.py:16-64`, `models.py:4-24` |
| Retention limit | None | Rows are kept indefinitely; the only deletion mechanism is replacing the container | 6.2.5.1 |
| Access logging for personal data | None | No application log, no timestamp column, no actor column on `products` | 6.4.3.5 |
| Least privilege at the process level | None | Image declares no `USER`, so the server and the database file share root authority | `Dockerfile:1-7` |
| Data-at-rest confidentiality | None | Unencrypted file at mode `0644` | `database.py:4`; measured |
| Breach detection | None | No alerting, no metric, no failed-login counter | absence in all 12 tracked files |

The erasure gap is the one with a direct regulatory consequence rather than a hygiene one: because `users` has no deletion path and `orders.user_id` carries no `ON DELETE` action, an erasure request cannot be satisfied through the application at all, and satisfying it out of band would leave order rows orphaned rather than anonymised. That is recorded as a retention finding in 6.2.5.1 and mapped to its governing standards in 6.4.9.


### 6.4.5 Authentication Flow Diagrams

Two flows constitute authentication in this system: credential creation at registration and credential verification at login. Neither terminates in an authenticated state, and the diagrams make that endpoint explicit.

#### 6.4.5.1 Credential Creation Flow

**Figure 6.4-1 — Registration: identity creation and credential derivation.**

```mermaid
flowchart TD
    Req(["POST /users with name, email, password"]) --> Val{"Pydantic UserCreate valid?<br/>name 2-80, EmailStr, password 8-128"}
    Val -->|"no"| R422["422 detail array<br/>handler never runs, no session opened"]
    Val -->|"yes"| Lookup["SELECT users WHERE email = :email<br/>ix_users_email, app.py:26"]
    Lookup --> Taken{"Row found?"}
    Taken -->|"yes"| R409["409 Email already registered<br/>discloses account membership"]
    Taken -->|"no"| Salt["salt = os.urandom(16)<br/>security.py:4"]
    Salt --> Kdf["PBKDF2-HMAC-SHA256<br/>120000 iterations, security.py:5"]
    Kdf --> Store["password_hash = salt_hex + $ + digest_hex<br/>97 characters"]
    Store --> Ins["INSERT INTO users<br/>db.add, commit, refresh"]
    Ins --> R201["201 id, name, email<br/>hash never returned, app.py:30"]
    Ins -->|"unique index race"| R500["500 text/plain<br/>no try/except in the handler"]
```

The flow has no confirmation step, no address verification and no second factor: a syntactically valid address and an 8-character password are sufficient to create a durable identity.

#### 6.4.5.2 Credential Verification Flow and the Absent Session

**Figure 6.4-2 — Login: verification succeeds, but no credential is issued.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser or API client
    participant A as app.py login handler
    participant S as security.py
    participant D as shop.db

    C->>A: POST /login name, email, password
    Note over C,A: name is required because login reuses UserCreate schemas.py:3-6
    A->>D: SELECT users WHERE email = :email
    alt No row for that email
        D-->>A: empty result
        A-->>C: 401 Invalid credentials in about 3.2 ms
        Note over C,A: no PBKDF2 is computed, so the response is fast
    else Row exists
        D-->>A: user row including password_hash
        A->>S: verify_password password, password_hash
        S->>S: recompute PBKDF2 120000 iterations
        S->>S: hmac.compare_digest on hex digests
        alt Digest differs
            S-->>A: False
            A-->>C: 401 Invalid credentials in about 28.5 ms
            Note over C,A: the 25 ms difference is a user-enumeration oracle
        else Digest matches
            S-->>A: True
            A-->>C: 200 message Login successful and user_id
            Note over C,A: no token, no Set-Cookie, no server-side session
        end
    end
    Note over C,D: the next request carries no evidence of this login
    C->>A: POST /orders with user_id in the body
    A-->>C: 201 order row, identity asserted by the caller and never verified
```

#### 6.4.5.3 What the Flow Establishes and What It Does Not

**Table 6.4-23 — Authentication flow outcomes.**

| Step | State change it makes | Authority it confers |
|---|---|---|
| Registration | One `users` row with a salted digest | None — the response discloses `id` only as data |
| Duplicate rejection | None; `409` returned | None — and it leaks whether an address is registered |
| Successful verification | None; nothing is written or cached | None — `user_id` is a plain number the client already chose to send |
| Failed verification | None; no counter, no lockout, no log line | None — but the elapsed time leaks whether the row exists |

The terminal state of the login flow is therefore identical for a caller who authenticated and one who did not. Every subsequent request in the diagrams of 6.4.6 is served to the same anonymous principal regardless of whether a login preceded it, which is the precise sense in which this system has a credential check rather than an authentication framework.


### 6.4.6 Authorization Flow Diagrams

#### 6.4.6.1 Request Authorization Decision Flow

**Figure 6.4-3 — Every request bypasses the authorization stage because the stage does not exist.**

```mermaid
flowchart TD
    In(["Inbound request on any of the 8 routes"]) --> Body{"Declared request model valid?"}
    Body -->|"no"| E422["422 detail array<br/>the only enforceable gate in the chain"]
    Body -->|"yes"| Missing["No security dependency, no middleware,<br/>no router dependency, no ownership predicate"]
    Missing --> Handler["Handler executes with anonymous authority"]
    Handler --> Kind{"Which operation?"}
    Kind -->|"POST /products"| WriteCat["INSERT products<br/>no role checked"]
    Kind -->|"POST /orders"| WriteOrd["SELECT user by body user_id<br/>existence checked, caller not verified"]
    Kind -->|"GET /orders/id"| ReadOrd["SELECT order by id<br/>ownership never compared"]
    Kind -->|"GET /products, GET /health, GET /"| ReadOpen["Read-only response"]
    WriteCat --> Ok["201 row returned"]
    WriteOrd --> Ok
    ReadOrd --> Ok2["200 full order row returned to any caller"]
    ReadOpen --> Ok3["200 response"]
    Ok --> NoAudit["No authorization decision and no audit record anywhere in the path"]
    Ok2 --> NoAudit
    Ok3 --> NoAudit
```

The gate at the top is the entire access-control surface: a request that parses is served. Pydantic rejects a malformed body, but no stage asks who is calling or whether the caller may perform the operation.

#### 6.4.6.2 Unauthorized Read and Impersonated Write

**Figure 6.4-4 — Two complete attacks that need no credential.**

```mermaid
sequenceDiagram
    autonumber
    participant X as Anonymous attacker
    participant A as app.py
    participant D as shop.db
    participant V as Victim account

    Note over X,V: Attack 1 — read another customer's order by enumerating integers
    X->>A: GET /orders/1
    A->>D: SELECT orders WHERE id = 1
    D-->>A: order row for user_id of the victim
    A-->>X: 200 user_id, product_id, quantity, total
    Note over X,A: no ownership predicate, so the response is identical for any caller

    Note over X,V: Attack 2 — create an order in another customer's name
    X->>A: POST /products name, price, stock
    A-->>X: 201 catalogue row, anonymous write accepted
    X->>A: POST /orders with user_id of the victim
    A->>D: SELECT users WHERE id = victim
    D-->>A: row exists
    A->>D: INSERT orders for that user_id
    A-->>X: 201 order row attributed to the victim
    Note over X,V: identity was asserted in the body and never verified
```

Both attacks are measured behaviours, not hypotheticals: `GET /orders/1` returned `200` with the row, and `POST /orders` with `user_id=1` returned `201` for a caller that had never logged in.

#### 6.4.6.3 Authorization Outcome Matrix

**Table 6.4-24 — Required versus actual authorization for each operation.**

| Operation | Authorization required | Authorization performed | Observed outcome |
|---|---|---|---|
| `GET /orders/{id}` | Caller is the order's owner, or holds staff privilege | None | Anonymous read of any order → 200 (measured) |
| `POST /orders` | Caller is the authenticated owner of `user_id` | Existence check on `users` only | Anonymous create as any user → 201 (measured) |
| `POST /products` | Caller holds a catalogue-authoring privilege | None | Anonymous create → 201 (measured) |
| `POST /users` | Caller is anonymous by definition; abuse limits expected | None — no rate limit, no challenge | Unlimited account creation |
| `GET /products`, `GET /health`, `GET /` | Public | Not applicable | 200 |

The pattern is uniform: on the two routes where an ownership decision is the whole point, the decision is absent; on the one route where a privileged role is conventional, there is no role concept to consult.


### 6.4.7 Security Zone Diagram

#### 6.4.7.1 Zone Model

Four zones are relevant, and only one of them is defined by the repository. The edge zone is drawn because its *absence* is the finding: the image terminates nothing, so every control a security zone model would place at the perimeter is a deployment obligation.

**Figure 6.4-5 — Security zones and the trust boundary crossings between them.**

```mermaid
flowchart LR
    subgraph Untrusted["Zone 1 - Untrusted client zone"]
        BrowserN["Browser running index.html and app.js"]
        ApiClientN["API client or script"]
        AttackerN["Anonymous attacker with an integer id"]
    end
    subgraph Edge["Zone 2 - Edge zone, not defined in the repository"]
        TlsN["TLS termination<br/>absent: image serves plain HTTP"]
        WafN["Admission control and rate limiting<br/>absent: no middleware, no gateway config"]
        AuthProxyN["Identity injection proxy<br/>absent: nothing authenticates a caller"]
    end
    subgraph App["Zone 3 - Application container zone, runs as root"]
        UvicornN["uvicorn 0.0.0.0:8000<br/>one worker, 40 thread slots"]
        RoutesN["8 handlers in app.py<br/>no security dependency"]
        ValidateN["Pydantic request models<br/>the only enforceable gate"]
        CryptoN["security.py PBKDF2<br/>120000 iterations"]
        AssetsN["static/ and templates/<br/>served from the container filesystem"]
    end
    subgraph Data["Zone 4 - Data zone, same process identity"]
        DbFileN[("shop.db<br/>unencrypted, mode 0644, root owned")]
    end

    BrowserN --> TlsN
    ApiClientN --> TlsN
    AttackerN --> TlsN
    TlsN --> WafN
    WafN --> AuthProxyN
    AuthProxyN --> UvicornN
    UvicornN --> RoutesN
    RoutesN --> ValidateN
    RoutesN --> CryptoN
    RoutesN --> AssetsN
    RoutesN --> DbFileN
```

**Table 6.4-25 — Zones, contents and the control at each boundary.**

| Zone | Contents | Control at its boundary | Evidence |
|---|---|---|---|
| 1 — Untrusted client | Browser page, API clients, any reachable attacker | None applied by the system; the browser asset itself is well-behaved (`textContent` only, same-origin fetch) | `static/app.js:1-9` |
| 2 — Edge | TLS, WAF, rate limit, identity proxy — all absent from the repository | Not implemented; must be supplied by the deployment | `Dockerfile:1-7`; no proxy, ingress or gateway config exists |
| 3 — Application container | `uvicorn`, eight handlers, Pydantic models, `security.py`, `static/`, `templates/` | Pydantic validation only; no authentication or authorization gate | `app.py:12-64`, `schemas.py:3-16` |
| 4 — Data | `shop.db` with `users`, `products`, `orders` | Filesystem permission only, held by the same root identity as the server | `database.py:4`; measured `0644 root:root` |

#### 6.4.7.2 Zone Collapse

The model above is what the code implies; what it should be is a stricter arrangement. Three properties of the current design collapse zones that a security architecture would keep separate.

**Table 6.4-26 — Collapsed separations and their effect.**

| Separation that should exist | Current state | Effect |
|---|---|---|
| Edge vs application | No TLS, no admission control in the image | Credentials and order data travel in cleartext, and no request is filtered before it reaches a handler |
| Application vs data | Same process, same identity, no credential, no network hop | Any code executing in the container reads and rewrites every row; there is no database-level authorization to fail closed |
| Application vs host privilege | No `USER` in the image; the server runs as root | A compromise of the process inherits root on the container filesystem |

Two qualifications keep this assessment precise. First, the container boundary itself is real: `EXPOSE 8000` publishes only the HTTP port, and the SQLite file is not a network service, so the data zone is unreachable from outside the container's own exposure (6.2.5.5). Second, `StaticFiles` normalizes request paths, so the data file is not reachable through the static mount — a traversal attempt `GET /static/../shop.db` returned `404` when measured. The exposure is therefore not reachable by path traversal; it is reachable by anything that already has code execution inside the container.

#### 6.4.7.3 Target Zone Model

**Table 6.4-27 — Controls each zone needs before exposure.**

| Zone | Control to add | Where it belongs |
|---|---|---|
| 2 — Edge | TLS 1.3 (1.2 floor), HTTP→HTTPS redirect, HSTS, WAF/rate limiting, per-caller quotas | Upstream proxy or gateway; nothing in the image terminates or filters |
| 3 — Application | An authentication dependency on every non-public route, an ownership predicate on order routes, security headers, a non-root `USER` | `app.py` middleware or dependencies, `Dockerfile` |
| 3 — Application | Failed-login throttling and an audit sink for authentication events | Middleware plus a `logging` configuration, neither of which exists |
| 4 — Data | Encryption at rest or a volume with restrictive permissions, plus a mounted secret for any application key | `database.py` engine URL and the deployment's storage configuration |

Because the current code offers no middleware chain, no dependency slot and no `USER`, every row of this table is a code or image change rather than a configuration change — the same conclusion 5.4.7 reaches about configuration generally.


### 6.4.8 Security Control Matrix

The matrix consolidates every control discussed in this section into one status table. Status values are **Implemented** (present in code), **Partial** (present but weaker than the governing standard), and **Absent** (no mechanism exists).

#### 6.4.8.1 Control Coverage

**Table 6.4-28 — Security control matrix.**

| Control domain | Control | Status | Evidence |
|---|---|---|---|
| Credential storage | Salted PBKDF2-HMAC-SHA256, 128-bit salt, constant-time compare | Implemented | `security.py:3-14` |
| Credential storage | Cost factor at OWASP's 600,000 iterations for PBKDF2-SHA256 | Partial — 120,000 used | `security.py:5,11` |
| Credential storage | Stored algorithm and iteration metadata for future rehash | Absent | `security.py:6` |
| Input validation | Typed request models with length and range bounds | Implemented | `schemas.py:3-16` |
| Input validation | Password complexity or breach-corpus check | Absent | `schemas.py:6` |
| Injection defence | Bound-parameter SQL through the ORM | Implemented | `app.py:26,34,41,51-52,62` |
| Output encoding | DOM writes via `textContent`, no HTML sink | Implemented | `static/app.js:3,7,8` |
| Authentication | Credential verification route | Implemented | `app.py:32-37` |
| Authentication | Session, token or cookie issuance | Absent | measured: no `Set-Cookie`; `openapi` `securitySchemes` null |
| Authentication | Multi-factor authentication | Absent | no OTP, WebAuthn or OOB dependency |
| Authentication | Failed-attempt throttling or lockout | Absent | `app.py:32-37` |
| Authentication | Enumeration resistance on login timing and registration | Partial — uniform `401` body, but 25 ms timing delta and `409` | measured 3.2 ms vs 28.5 ms |
| Authorization | Role-based access control | Absent | `models.py:4-9` has no role column |
| Authorization | Resource ownership check on orders | Absent | `app.py:51-64` |
| Authorization | Privileged-operation restriction on catalogue writes | Absent | `app.py:43-47` |
| Authorization | Central policy enforcement point or dependency | Absent | `Depends` used only for the DB session |
| Audit | Authentication event logging | Absent | no `logging` import |
| Audit | Write attribution and timestamps | Absent | no timestamp or actor column |
| Data protection | Data-at-rest encryption | Absent | `database.py:4` |
| Data protection | Transport encryption and HSTS | Absent | `Dockerfile:7` |
| Data protection | Security response headers (CSP, `nosniff`, frame options) | Absent | measured header set |
| Data protection | Response minimization via `response_model` | Partial — registration explicit, orders whole-row | `app.py:30,58,64` |
| Data protection | Key or secret management | Not applicable — no key exists | absence of `os.environ` |
| Operations | Least-privilege container identity | Absent | no `USER` in `Dockerfile` |
| Operations | Request size and rate limits | Absent | no middleware or proxy config |
| Operations | Dependency vulnerability management | Absent | exact pins, no scanner, no lockfile for the transitive closure (ADR-13) |

#### 6.4.8.2 Coverage Summary

**Table 6.4-29 — Status distribution across the 27 controls above.**

| Status | Count | Domains affected |
|---|---|---|
| Implemented | 6 | Credential storage, input validation, injection defence, output encoding, credential verification |
| Partial | 4 | KDF cost, enumeration resistance, response minimization |
| Absent | 17 | Session/token/MFA/throttling, all RBAC and ownership, all audit, at-rest and in-transit encryption, headers, least privilege, limits, dependency scanning |

The distribution is the shape of the architecture rather than a list of unrelated omissions: the six implemented controls are exactly those that need no identity, and the seventeen absent ones are exactly those that need one. ADR-09 records that trade explicitly.

#### 6.4.8.3 Remediation Priority

**Table 6.4-30 — Controls to add, ordered by risk reduction per unit of change.**

| Priority | Gap | Control to add | Location |
|---|---|---|---|
| 1 | Cleartext credentials | TLS termination ≥1.2 with redirect and HSTS | Upstream proxy; no code change |
| 1 | Any caller reads any order | Ownership predicate on `GET /orders/{id}` plus a verifiable caller identity | `app.py:60-64`, new authentication dependency |
| 2 | Identity asserted in body | Authenticated principal resolved from a token or session, replacing `payload.user_id` | `app.py:49-57` |
| 2 | Unlimited credential guessing | Per-address and per-IP attempt throttling with backoff | Middleware; none exists today |
| 2 | Anonymous catalogue writes | Privileged role required on `POST /products` | `models.py` role column plus a dependency in `app.py:43` |
| 3 | KDF at one fifth of guidance | Raise iterations to 600,000 with a stored count and rehash-on-login | `security.py:5-12` |
| 3 | No authentication audit trail | Structured log of login success and failure with the attempted email | New `logging` configuration |
| 3 | World-readable data file | Non-root `USER`, restrictive mode, or encryption at rest | `Dockerfile`, `database.py:4` |
| 4 | Enumeration oracles | Constant-time login path and a generic registration response | `app.py:26-27,34-37` |
| 4 | Unbounded response shapes | `response_model` per route to pin disclosed fields | `app.py` route decorators |


### 6.4.9 Compliance Requirements and Gaps

No compliance regime is declared anywhere in this repository. `README.md` is the ten-character heading `# PIT_7651`, there is no licence file, no security policy, no `SECURITY.md`, no `security.txt`, no privacy notice, no data-processing record and no control statement. The assessment below therefore does not claim conformance for any standard; it records, for each external requirement an adopter is likely to be held to, what the code does today.

#### 6.4.9.1 Applicability

**Table 6.4-31 — Regimes and whether this system's data would bring them into scope.**

| Regime | Triggering data or function | In scope if deployed as-is | Basis |
|---|---|---|---|
| OWASP ASVS / Top 10 | Any web application handling credentials | Yes — a baseline applies regardless of regime | `app.py:24-37` |
| NIST SP 800-63B-4 | Password-based authentication of subscribers | Yes — the only authentication mechanism is a password | `app.py:32-37` |
| PCI DSS v4.0.1 | Storage or transmission of cardholder data | No — no payment instrument, card field or processor integration exists | `models.py:4-24`, `requirements.txt:1-7` |
| FIPS 140-3 | A contractual or government requirement for validated cryptography | No by default; would apply only if imposed | `security.py:1` uses the standard library only |
| GDPR / comparable privacy law | Processing of name, email and purchase history of identifiable people | Yes — `users` and `orders` are personal data | `models.py:4-24` |
| SOC 2 / ISO 27001 | Service-organisation assurance over security and availability | Only if operated as a service for third parties | Absence of any control documentation |

The two regimes worth naming explicitly are those the system is *closest* to and furthest from. It is close to NIST 800-63B-4 because it does exactly the thing that guidance governs — salted, iterated password hashing with constant-time comparison — and it fails that guidance on three specific counts: password length, work factor and attempt limiting. It is furthest from PCI DSS simply because no card data exists, so the schedule that would otherwise dominate does not apply.

#### 6.4.9.2 Requirement Mapping

**Table 6.4-32 — Requirements mapped to the system's observed state.**

| Requirement source | Requirement | System state | Result |
|---|---|---|---|
| NIST SP 800-63B-4 §3.1.1.2 | 15-character minimum for a password used as a single factor | 8-character minimum, single factor only | Fails |
| NIST SP 800-63B-4 §3.1.1.2 | Salt of at least 32 bits, unique per credential | 128-bit `os.urandom` salt per hash | Satisfies |
| NIST SP 800-63B-4 §5.2.2 | Limit consecutive failed authentication attempts | No counter, lockout or delay | Fails |
| OWASP Password Storage | PBKDF2-HMAC-SHA256 at 600,000 iterations, or Argon2id | 120,000 PBKDF2-SHA256; no Argon2id available | Fails |
| OWASP Password Storage | Store the algorithm and parameters with the digest | Format is `salt$digest` with no algorithm or count | Fails |
| OWASP ASVS V4 | Access control enforced server-side on every request | No authorization check on any route | Fails |
| OWASP Top 10 A01 | Broken access control prevented | Order read and catalogue write are unrestricted | Fails — measured |
| OWASP Top 10 A02 | Cryptography protects data in transit and at rest | Plain HTTP; unencrypted SQLite file | Fails |
| OWASP Top 10 A03 | Injection prevented | Bound parameters throughout | Satisfies |
| OWASP Top 10 A05 | No default credentials, hardened deployment | Runs as root; `/docs` and `/redoc` publicly exposed; no headers | Fails |
| OWASP Top 10 A07 | Identification and authentication failures prevented | No session, no lockout, enumeration oracles | Fails |
| OWASP Top 10 A09 | Security logging and monitoring in place | No log statement in any tracked file | Fails |
| OWASP TLS Cheat Sheet | TLS 1.3 default, 1.2 floor, 1.0/1.1 disabled | No TLS at all in the image | Fails — deployment obligation |
| PCI DSS 8.3.6 | 12-character minimum where passwords are an authentication factor | 8-character minimum | Not applicable, would fail if scoped in |
| PCI DSS 4.2.1 | Strong cryptography for transmission over open networks | Cleartext HTTP | Not applicable, would fail if scoped in |
| FIPS 140-3 | Validated cryptographic module in FIPS mode | CPython `hashlib` over OpenSSL, not validated or FIPS-enabled | Not applicable by default |
| GDPR Art. 32 | Appropriate technical measures for confidentiality and integrity | No transport or at-rest encryption; no audit trail | Fails |
| GDPR Art. 17 | Erasure of personal data on request | No delete route, no anonymisation, no cascade | Fails |

#### 6.4.9.3 Evidence Artefacts an Assessment Would Require

**Table 6.4-33 — Documentation and artefact gaps.**

| Artefact | Present | Consequence |
|---|---|---|
| Software bill of materials | No — seven direct pins, 23-package transitive closure unpinned (ADR-13) | Supply-chain review cannot be completed from the repository |
| Dependency vulnerability scan | No — no scanner in the manifest, no CI configuration in the tree | No record that pinned versions were checked against advisories |
| Security test coverage | No — the two test modules assert one 422 and one happy-path login; the login credential is a literal in the test | No test would fail if authentication or authorization regressed (see `tests/test_api.py:6-11`, `tests/test_e2e.py:7-19`) |
| Incident-response or breach procedure | No | Nothing describes detection, notification or containment |
| Data-retention schedule | No | Retention is indefinite by construction (6.2.5.1) |
| Change-management record | No — git history is two commits, "Initial commit" and "Add files via upload" | No reviewable record of security-relevant change |
| Security headers and TLS configuration | No | Both are deployment-side and undocumented, so each environment may differ |

#### 6.4.9.4 Conformance Statement

**Table 6.4-34 — What can and cannot be asserted about this system.**

| Assertion | Supportable | Basis |
|---|---|---|
| Credentials are never stored or returned in plaintext | Yes | `app.py:30`, `security.py:3-14`; measured rows contain 97-character digests only |
| SQL injection is not possible through the API | Yes | Bound parameters on every query; measured injection payload stored verbatim as data |
| Reflected or stored XSS is not introduced by the bundled front end | Yes | `static/app.js` writes only through `textContent`; measured |
| The system authenticates callers | No | Login issues nothing; no route verifies identity |
| The system enforces access control | No | No role, ownership or privilege check exists |
| The system provides confidentiality in transit or at rest | No | No TLS, no encryption, world-readable data file |
| The system is GDPR- or ASVS-conformant | No | 15 of the 18 mapped requirements above fail or are unsupported |

The honest summary for a compliance reader is that this stack satisfies the *storage* half of credential protection and the *injection* class of application defects, and satisfies nothing in the identity, authorization, transport, audit or erasure areas — all of which are recorded as deployment obligations in 6.4.8.3 rather than as properties of the code.


### 6.4.10 Control Coverage by Domain

Table 6.4-28 enumerates the controls individually; this table aggregates them by domain and is the authoritative count. It supersedes the distribution row in Table 6.4-29, which overstates the total: the enumeration contains **26** controls — 5 implemented, 3 partial, 17 absent and 1 not applicable.

**Table 6.4-35 — Control coverage aggregated by domain.**

| Domain | Implemented | Partial | Absent (incl. not applicable) |
|---|---|---|---|
| Credential storage | 1 | 1 | 1 |
| Input validation | 1 | 0 | 1 |
| Injection defence and output encoding | 2 | 0 | 0 |
| Authentication mechanism | 1 | 1 | 3 |
| Authorization | 0 | 0 | 4 |
| Audit | 0 | 0 | 2 |
| Data protection | 0 | 1 | 4 |
| Operations and supply chain | 0 | 0 | 3 |
| **Total** | **5** | **3** | **18** |

Coverage is concentrated exactly where identity is not required. Credential storage, validation, parameterised access and output encoding account for all five implemented controls; the eight controls that would need a caller identity — session or token issuance, MFA, throttling, all four authorization controls and authentication audit — are absent without exception. That split, rather than any individual row, is the security architecture this repository implements.


### 6.4.11 References

Every claim in this section rests on a tracked file, or on a request issued to the application on its pinned stack. Timings are development-host values and are meaningful only in comparison with one another in the same run; the files are the authority for behaviour, and no dependency version differs from `requirements.txt`.

**Repository files.**

- `security.py` — the entire cryptographic surface: `os.urandom(16)` salt, PBKDF2-HMAC-SHA256 at 120,000 iterations on lines 5 and 11, the `salt_hex$digest_hex` format on line 6, `hmac.compare_digest` on line 12, and the `except (ValueError, TypeError)` fail-closed contract on lines 13-14.
- `app.py` — the eight routes and the full request path: `POST /users` with its 409 enumeration oracle (lines 24-30), `POST /login` issuing nothing (32-37), the anonymous catalogue write (43-47), the body-asserted `user_id` on order creation (49-57), and the ownership-free order read (60-64). Also the absence of CORS, exception middleware, logging and any security dependency.
- `models.py` — the three tables whose columns define what identity can be represented: no role, status, timestamp or actor column anywhere; `password_hash` as `String(256)` on line 9.
- `schemas.py` — `UserCreate` bounds `min_length=8` and `max_length=128` on the password (line 6) and `EmailStr` on line 5; `OrderCreate` carrying the asserted `user_id` (lines 13-16). The only enforceable gate in the request path.
- `database.py` — `create_engine("sqlite:///./shop.db", ...)` on line 4, establishing an unencrypted file store with no credential and no pool hardening, and the `get_db` generator on lines 8-13.
- `Dockerfile` — `python:3.12-slim` base, no `USER` (root), `EXPOSE 8000`, and the plain-HTTP `CMD` on line 7 with no certificate, no worker count and no health check; the source of every transport and privilege finding.
- `requirements.txt` — the seven exact pins, and the absence of any cryptography, authentication, JWT or rate-limiting package.
- `README.md` — the ten-character heading `# PIT_7651`, establishing that no security policy, licence or compliance statement exists.
- `templates/index.html` — the single page served by `GET /`, including the "Proactive Insights Testing validation" description on line 3 and the one same-origin script reference on line 4.
- `static/app.js` — the only browser-side interaction: `fetch("/products")` with no headers or credentials on line 5, and DOM writes through `textContent` only on lines 3, 7 and 8, which is why no XSS sink exists.
- `tests/test_api.py` — the sole validation assertion (422 on a negative price, lines 9-11) and the health-body assertion; the whole of the automated evidence that input rejection works.
- `tests/test_e2e.py` — the happy-path login on lines 12-13 with a literal password, and the order read-back on line 19; the demonstration that no test would fail if authentication or authorization regressed.

**Folders.**

- `static/` — the asset surface mounted at `/static`; contains only `app.js`.
- `templates/` — the presentation surface; contains only `index.html`, with no Jinja2 expression and therefore no template-injection surface.
- `tests/` — two self-contained pytest modules with no `conftest.py`, fixture, temporary database or teardown; the reason test runs write into the same store the service uses.

**Cross-referenced sections of this specification.**

- 5.3 Technical Decisions — ADR-08 (standard-library PBKDF2 instead of a hashing library) and ADR-09 (credential check without session state), which record the two omissions this section assesses; ADR-13 for the unpinned transitive dependency closure.
- 5.4 Cross-Cutting Concerns — 5.4.2 for the absence of application logging, 5.4.4 for the summary of the authentication position this section expands, and 5.4.7 for the absent configuration seam that rules out injecting a secret or a signing key.
- 6.1 Core Services Architecture — the measured PBKDF2 cost, the 40-slot thread limiter and the 15-connection pool that bound credential-guessing throughput.
- 6.2 Database Design — 6.2.5.3 for the privacy assessment of `users` and `orders`, 6.2.5.4 for the absent audit trail, and 6.2.5.5 for filesystem-only access control to the store.
- 6.3 Integration Architecture — 6.3.2.2 and 6.3.2.3 for the same authentication and authorization conclusions seen from the API contract, 6.3.2.4 for the absence of rate limiting, and 6.3.4.3 for the gateway obligations that substitute for the missing edge zone.

**External standards consulted.**

- [web] OWASP Password Storage Cheat Sheet — PBKDF2-HMAC-SHA256 requires 600,000 iterations; Argon2id is the preferred algorithm (m=19456, t=2, p=1); bcrypt only for legacy systems; a pepper is defence in depth only. Basis for the cost assessment in Table 6.4-10 and the requirement rows in Table 6.4-32.
- [web] OWASP ASVS Appendix C (approved hash functions for password storage) — confirms PBKDF2-HMAC-SHA256 at 600,000 iterations and the Argon2id parameter set as approved, status A.
- [web] OWASP Authentication Cheat Sheet — passwords under 8 characters are weak with MFA and under 15 without; maximum length should be at least 64. Basis for the password-length finding.
- [web] NIST SP 800-63B-4 (July 2025), §3.1.1.2 — 15-character minimum for a single-factor password, 8 where MFA is present, maximum of at least 64, and a salt of at least 32 bits stored with each hash; §5.2.2 requires failed attempts to be limited, which the system does not do.
- [web] NIST SP 800-132, §5.1 — the randomly generated portion of a PBKDF salt shall be at least 128 bits. This is the figure behind the salt row of Table 6.4-10; RFC 8018 alternatively recommends at least 64 bits, so the 128-bit `os.urandom(16)` salt meets both the operative NIST minimum and the SP 800-63B floor.
- [web] OWASP Transport Layer Security Cheat Sheet — TLS 1.3 by default, TLS 1.2 as the compatibility floor, TLS 1.0/1.1 deprecated by RFC 8996. Basis for the transport findings in Table 6.4-21 and 6.4.9.2.
- [web] NIST SP 800-52 Rev. 2 — TLS 1.2 with FIPS-based cipher suites and TLS 1.3 support for government TLS endpoints; the configuration an adopter in a regulated environment would have to reproduce upstream.
- [web] PCI Security Standards Council FAQ on TLS versions, and the PCI DSS v3.2.1→v4.0 change summary — PCI DSS does not name a TLS version but does not treat early TLS as strong cryptography (so Requirement 4.2.1 is met only at 1.2+), and Requirement 8.3.6 requires 12-character passwords where passwords are an authentication factor. Both used only to scope applicability in Table 6.4-31.
- [web] NIST FIPS 140-3 transition and CMVP pages — FIPS 140-2 certificates are being moved to the historical list, and a claim of validated cryptography requires a module in FIPS mode, which the CPython `hashlib`/OpenSSL build used here does not assert.
- [web] OWASP Top 10 (2021) category definitions — the A01, A02, A03, A05, A07 and A09 rows of Table 6.4-32 are stated against those category definitions.
- [web] RFC 9106 (Argon2) — the memory-hard alternative an adopter would migrate to, and the reason the repository's PBKDF2 choice is described as approved rather than preferred.


## 6.5 Monitoring and Observability

### 6.5.1 Applicability Determination and Baseline Practice

**Determination.** Detailed Monitoring Architecture is not applicable for this system.

**Why the determination holds.** The repository implements no component of a monitoring stack. No metrics client, tracing exporter, log configuration, alert rule, dashboard definition or image-level health check exists: a case-insensitive search of all twelve tracked files for thirty observability terms (`prometheus`, `statsd`, `opentelemetry`, `sentry`, `datadog`, `grafana`, `jaeger`, `zipkin`, `metric`, `monitor`, `alert`, `dashboard`, `tracing`, `trace_id`, `correlation`, `request_id`, `logging`, `logger`, `log_level`, `healthcheck`, `uptime`, `readiness`, `liveness`, `elapsed`, `duration` and their variants) returns zero matches, and `requirements.txt:1-7` pins nothing beyond the seven-line application stack. The system is one image, one process, one application object and one SQLite file (6.1.1), it declares no service-level target anywhere (4.8), and it describes itself as a validation harness (`templates/index.html:3`; `README.md` is the ten-character heading `# PIT_7651`). Time-series collection with retention, trace propagation, dashboards and an on-call rotation have no workload to protect, no consumer and no operator in this repository.

**What monitoring therefore consists of.** Two framework loggers and one constant route. Everything an operator can observe is produced by uvicorn's own logging and by the HTTP response itself; the application contributes `GET /health` (`app.py:20-22`) and nothing else.

**Table 6.5-1 — Complete signal inventory, measured on the pinned stack.**

| Signal | Producer | Observed contract | Evidence |
|---|---|---|---|
| Liveness route | The application | `GET /health` → `200`, body exactly `{"status":"ok"}` (15 bytes), no session and no dependency resolved | `app.py:20-22`; asserted at `tests/test_api.py:7` |
| Per-request access line | `uvicorn.access`, to **stdout** | One line per request: `INFO:     127.0.0.1:46466 - "GET /health HTTP/1.1" 200 OK` — client ip:port, request line, status, reason phrase | `Dockerfile:7`; measured |
| Lifecycle line | `uvicorn.error`, to **stderr** | Four at start-up (pid, waiting for startup, startup complete, running-on URL) and four at shutdown (shutting down, waiting, complete, finished pid) | measured |
| Unhandled-exception trace | Starlette server-error middleware, to **stderr** | `ERROR:    Exception in ASGI application` plus a traceback of roughly 118 lines, including the failing SQL text and its bound parameters | measured; 5.4.3 |
| Transport-level liveness | The kernel | TCP connect on port 8000 succeeds while the process holds the port | `Dockerfile:6-7` |
| Build identity | Nothing | No commit, build or deploy identifier is exposed; `/openapi.json` reports the source literals `title="Shop Demo API"` and `version="1.0.0"` only | `app.py:12`; measured |

Three properties of that inventory bound what any monitoring practice can achieve without new code: the access line carries **no duration**, so latency cannot be derived from any artefact the system emits; the access line carries **no caller identity or correlation id**, so a failure cannot be attributed to a request a client reports; and the lifecycle and error streams are **separate descriptors from the access stream**, a split that matters for every collection decision in 6.5.2.2.

**Basic practices that apply instead.** The practices below are the ones the system actually supports, stated so that a deployer can adopt them without adding instrumentation.

**Table 6.5-2 — Baseline monitoring practice for this system.**

| Practice | How it is performed with the signals that exist | Cadence |
|---|---|---|
| Liveness probing | Poll `GET /health` from the platform and treat a non-`200` or a connection refusal as "process down"; this is the one contract the test suite pins (`tests/test_api.py:7`) | 30–60 s |
| Traffic-light readiness | Do **not** gate traffic on `GET /health`: it returned `200` while a corrupted store made `GET /products` return `500`. Probe a data route such as `GET /products` when readiness matters | 30–60 s, if a gate is needed |
| Error-rate watch | Count `500` reasons in the access stream and `Exception in ASGI application` lines in the error stream; both are per-request facts the framework already prints | On incident, or hourly by script |
| Latency measurement | Measure from outside the process (a prober timing the request), because no emitted line contains a duration | Continuous, external |
| Log review | Read both descriptors: `docker logs <container>` merges them, but a pipeline that reads only one sees only half the picture | On incident |

Everything else this section normally documents is addressed below in the form the repository allows: 6.5.2 records the infrastructure that exists and the alerting and dashboard specification that can be built from these signals without touching the code, 6.5.3 records the health, performance, business, SLA and capacity patterns those signals can and cannot support, and 6.5.4 records the incident procedure for the failure modes the code actually has.


### 6.5.2 Monitoring Infrastructure

Monitoring infrastructure in this system is the framework's two loggers and one route; there is no collection tier, no storage tier and no presentation tier. This sub-section records each of the five infrastructure areas the specification asks about — metrics, logs, tracing, alerts and dashboards — as the mechanism that exists, the mechanism that is absent, and the exact narrowing that absence imposes on any monitoring built on top.

#### 6.5.2.1 Metrics Collection

No metric is collected, exported or exposed. There is no metrics endpoint (`/metrics` returned `404` when measured, as did `/ready`, `/readyz`, `/healthz`, `/livez`, `/status` and `/version`), no instrumentation library in `requirements.txt:1-7`, and no counter, gauge, timer or histogram in any tracked file.

**Table 6.5-3 — Metric collection mechanisms and their status.**

| Mechanism | Present | What exists instead | Evidence |
|---|---|---|---|
| Metrics endpoint or scrape target | No | `GET /health` returns a constant body; there is nothing to scrape | `app.py:20-22`; measured `404` on `/metrics` |
| In-process counters and timers | No | Nothing is counted or timed; the access line's status field is the only quantity recorded | no instrumentation in any file |
| Structured event emission | No | No event, audit row or usage record is written for registration, login or ordering | `app.py:16-64` |
| Push to a collector | No | No statsd, OTLP or vendor client exists; the only outbound-capable package is absent | `requirements.txt:1-7` |
| Server-side latency measurement | No | No middleware and no `Server-Timing` header; the access line has no duration field | measured response headers; `Dockerfile:7` |

What *is* recoverable is whatever the access stream implies, parsed after the fact. Every derived metric below can be produced by a log processor reading **stdout** only; none requires a code change.

**Table 6.5-4 — Metrics derivable from the access stream, with their limits.**

| Derived metric | Derivation from the printed line | Limit that applies |
|---|---|---|
| Request count by route and status | Count lines, grouped by the quoted request line and the status token | No timestamp in the line, so bucketing uses the collector's arrival time |
| `5xx` error rate | `5xx` status count ÷ total line count | Cannot separate a transient lock from a corrupted store; both are `500` |
| Anonymous-write indicator | Count of `POST /products` and `POST /orders` lines | Today every such line is anonymous, so this measures all writes rather than suspicious ones (6.4.3) |
| Restart indicator | Count of `"Started server process"` lines and the pid each carries | Emitted on **stderr**, so a stdout-only pipeline misses it |
| Exception burst rate | Count of `"Exception in ASGI application"` lines | On **stderr**; one exception emits ~118 further lines that must not be counted as events |

Two of the most operationally useful signals cannot be derived at all and must come from outside: **request latency**, because no emitted line contains a duration, and **saturation**, because the 40-slot thread limiter and the 15-connection pool are internal and unpublished, so a saturated pool is visible only as a 30-second stall ending in a `500` (6.1.3.2).

**Figure 6.5-1 — Monitoring architecture.** The whole signal path the repository defines: one process that produces two log streams and one HTTP response, the consumers that exist by default, and the collection, alerting and presentation tiers that are absent.

```mermaid
flowchart LR
    subgraph ProcessTier["Single uvicorn process, one image, port 8000"]
        Handlers["Eight sync handlers<br/>app.py:16-64"]
        HealthRoute["GET /health, constant body<br/>app.py:20-22"]
        ServerErrorMw["Starlette server-error middleware<br/>converts exceptions to 500"]
        AccessLogger["uvicorn.access formatter"]
        ErrorLogger["uvicorn.error logger"]
    end
    subgraph EmittedTier["Signals actually emitted"]
        AccessLines["Access lines on stdout<br/>client, request line, status, reason"]
        ErrorLines["Lifecycle lines and tracebacks on stderr"]
        HttpResponse["HTTP status and headers<br/>date, server, content-length, content-type"]
    end
    subgraph ExistingConsumers["Consumers present by default"]
        RuntimeCapture["Container runtime log capture"]
        HumanOperator["Operator reading docker logs"]
        ExternalProber["External HTTP prober"]
    end
    subgraph AbsentTier["Tiers not present in the repository"]
        Collector["Metrics collector and time-series store"]
        Aggregator["Log parser, index and retention policy"]
        Tracer["Trace collector and span store"]
        AlertEngine["Alert rules and notification router"]
        DashboardTier["Dashboards and visualisation"]
    end

    Handlers --> AccessLogger
    Handlers --> ServerErrorMw
    ServerErrorMw --> ErrorLogger
    HealthRoute --> HttpResponse
    Handlers --> HttpResponse
    AccessLogger --> AccessLines
    ErrorLogger --> ErrorLines
    AccessLines --> RuntimeCapture
    ErrorLines --> RuntimeCapture
    RuntimeCapture --> HumanOperator
    HttpResponse --> ExternalProber
    RuntimeCapture -.->|"no pipeline defined here"| Aggregator
    RuntimeCapture -.->|"no pipeline defined here"| Collector
    ExternalProber -.->|"only source of latency"| DashboardTier
    Collector -.-> AlertEngine
    Aggregator -.-> AlertEngine
    AlertEngine -.-> DashboardTier
```

#### 6.5.2.2 Log Aggregation

Logging exists only as framework output, split across two descriptors by logger name. There is no `logging` import in any tracked file, no `dictConfig`, no JSON formatter and no log-related flag in the start command.

**Table 6.5-5 — The two output streams and what each carries.**

| Stream and logger | Content | Format | Evidence |
|---|---|---|---|
| **stdout**, `uvicorn.access` | One line per HTTP request, including `404` and `500` | `INFO:     <ip>:<port> - "<METHOD> <path> HTTP/1.1" <status> <reason>` | `Dockerfile:7`; measured |
| **stderr**, `uvicorn.error` | Start-up and shutdown lifecycle, plus one traceback per unhandled exception | `INFO:     <message>` and `ERROR:    Exception in ASGI application` + traceback | measured |

Five properties of that output determine what an aggregator can do with it.

- **No event timestamp.** Neither stream prints a time; the measured access line contains only the client address, request line and status. Every aggregator must therefore stamp arrival time at ingest, and clock skew between host and collector is the only accuracy available.
- **No structure.** Lines are plain text with no field delimiter contract, no severity vocabulary beyond `INFO` and `ERROR`, and no key-value pairs. Any parser is positional or regular-expression based, and depends on the access-line shape above staying stable.
- **No correlation.** No request id, trace id or session id appears in any line, and none is returned to the client, so a complaint cannot be joined to a log record.
- **Severe volume asymmetry.** In one measured session, 10 unhandled exceptions produced **1,178 stderr lines** (about 118 per exception) against **29 access lines** on stdout. Unfiltered retention is therefore dominated by tracebacks, and line-count-based alerting on stderr would fire on the traceback body rather than on the fault.
- **Credential-derived material in tracebacks.** SQLAlchemy prints the failing statement and its bound parameters, so a failed `INSERT INTO users` wrote the row's `email` and full PBKDF2 digest into stderr — measured value `669a7bd6…$caf17ee4…`. The plaintext password never appears, because hashing happens before the row is built (`app.py:28`), but the digest does. No redaction, filter or parser exists to strip it.

**Table 6.5-6 — Log aggregation capabilities and their status.**

| Capability | Present | What happens instead |
|---|---|---|
| Central aggregation and indexing | No | Both descriptors go to the container runtime; retrieval is `docker logs` or the platform's equivalent |
| Retention and rotation | No | No driver, sidecar or rotation setting is declared in `Dockerfile:1-7`; retention is whatever the host or platform provides |
| Structured or JSON output | No | Plain text from uvicorn's default formatters; the image passes no `--log-config` |
| Redaction of stored parameters | No | Tracebacks carry SQL text and bound parameters verbatim |
| Application events (writes, logins, orders) | No | A `401`, `404`, `409` or `422` produces no error-stream line at all — only its access line — so failed logins are invisible beyond a status token |
| Log level control | No | uvicorn defaults apply: access log on, error log at INFO and above (`Dockerfile:7` declares no `--log-level`, `--no-access-log` or `--log-config`) |

The practical consequence is that aggregation today means "read both streams before concluding anything": a stdout-only pipeline sees traffic and status but no lifecycle or fault detail, and a stderr-only pipeline sees faults but no request volume.

#### 6.5.2.3 Distributed Tracing

Distributed tracing is not applicable in the structural sense and is absent in the mechanical sense. There is exactly one process, one application object and no outbound call of any kind (`requirements.txt:1-7` contains no HTTP client, and 6.1.2.2 records the same conclusion), so a trace through this system would consist of a single span covering the whole request — no client leg, no downstream leg, no fan-out.

**Table 6.5-7 — Tracing capabilities and their status.**

| Capability | Present | Consequence |
|---|---|---|
| Trace or span creation | No | No OpenTelemetry, OpenTracing, Jaeger or Zipkin dependency; no span is created anywhere |
| Trace-context propagation | No | No `traceparent`, `X-Request-ID` or equivalent header is read, echoed or generated |
| Request id in responses | No | Measured response headers are `date`, `server: uvicorn`, `content-length` and `content-type` only |
| Span attributes (route, status, duration) | No | The access line carries route and status but no duration; nothing links them to an exception trace |
| Error linking | No | A `500` is the plain-text body `Internal Server Error` with no code, id or timestamp, and the matching traceback has no request identifier |
| Sampling and export | Not applicable | There is no collector to export to and no span to sample |

The single-process topology removes the problem tracing solves — no inter-service latency, no partial failure, no version skew (6.1.2.2) — and the absence of a request identifier leaves the narrower problem it would have solved: with concurrent traffic, a client-reported failure cannot be matched to one of the tracebacks on stderr.

#### 6.5.2.4 Alert Management

No alerting component exists: no rules file, no threshold, no evaluator, no notifier, no paging integration and no webhook. The nearest substitute is a human reading a terminal, and the only notification channel the system can reach is the container's stderr.

The threshold matrix below is a specification an adopter can implement against the signals in Table 6.5-1 without changing the application. Every condition is stated in terms of an emitted artefact; every threshold except the last two comes from a measured bound of this stack rather than from a preference, and none is defined in the repository itself (4.8).

**Table 6.5-8 — Alert threshold matrix for conditions observable today.**

| Alert | Trigger condition | Threshold | Severity |
|---|---|---|---|
| Process not accepting connections | External probe of `GET /health` fails or connection refused | 3 consecutive failures at 30 s | Critical |
| Data routes failing | `500` responses on `GET /products`, `POST /users`, `POST /orders`, `GET /orders/{id}` | ≥ 3 in 5 min, or any 5 consecutive | Critical |
| Store lock contention | `500` on a data route preceded by a wait at the driver budget | Any occurrence (5 s `busy_timeout` bound) | High |
| Connection pool exhausted | stderr traceback containing `QueuePool limit of size 5 overflow 10 reached` | Any occurrence (30 s checkout bound) | High |
| Unhandled exception burst | Count of `Exception in ASGI application` lines, excluding traceback body lines | > 5 in 5 min | High |
| Restart loop | `Started server process` lines with changing pids | > 2 in 15 min | High |
| Latency regression | External-prober p95 per route against the measured baseline | > 3× baseline for 10 min | Medium |
| Start-up failure | Container exit non-zero with a stderr traceback and no `Application startup complete` | Any occurrence | Critical |

Two thresholds deserve their rationale recorded. **Store lock contention** is set to "any occurrence" because the driver's `busy_timeout` is 5 s: a request that reaches that bound has already lost 5 s of a client's time and returned a `500`, which is a user-visible failure rather than a warning. **Latency regression** is the only alert that depends on data the system cannot produce, which is why it is expressed against an external prober and marked Medium — nothing in the process would fire it.

The gap that no threshold can close is the one measured in 6.1.2.3: `GET /health` returned `200` while every data route returned `500`, so an availability alert built only on the liveness route stays green through a total storage failure.

#### 6.5.2.5 Dashboard Design

No dashboard definition, query or export exists in the repository — no Grafana JSON, no Superset or Metabase artefact, no static HTML summary. The layout below is therefore a specification for the minimum dashboard the existing signals support, drawn so that each panel names the artefact it reads and marks the panels that cannot be filled without an external prober.

**Table 6.5-9 — Dashboard panels, ordered by the question each answers.**

| Panel | Signal and derivation | Threshold band shown | Available today |
|---|---|---|---|
| 1 — Liveness | `GET /health` status from the external prober, or the process's own start/shutdown lifecycle lines | Green on `200`; red on 3 misses | Yes |
| 2 — Readiness proxy | Status of a data route (`GET /products`), which is the only signal that reflects the store | Green `200`; amber any `5xx` | Yes |
| 3 — Request rate by route | Access lines grouped by request line, bucketed by collector arrival time | Baseline from the route mix in use | Yes |
| 4 — Error rate | `5xx` share of access lines, with `4xx` on a separate series so client faults are not counted | Red above 1 % of requests | Yes |
| 5 — Exception volume | `Exception in ASGI application` count, with traceback body lines excluded | Red above 5 per 5 min | Yes |
| 6 — Restart and identity | `Started`/`Finished server process` lines and the pid they carry | Red on pid change within 15 min | Yes |
| 7 — Latency p50/p95 | External-prober timing per route; **no emitted line contains a duration** | 3× baseline | External prober only |
| 8 — Saturation | Not instrumented: 40 thread slots and 15 pooled connections are internal to the process | n/a | No |
| 9 — Business volume | `POST /orders` and `POST /users` `201` counts as a proxy for orders and registrations | Informational | Yes, as a proxy |

**Figure 6.5-2 — Dashboard layout.** Nine panels in three rows: the availability and health row that can be filled from the liveness route and the lifecycle stream, the traffic and error row derived from access lines, and the latency, capacity and business row that is partly unfillable.

```mermaid
flowchart TB
    subgraph RowOne["Row 1 — Availability, filled from /health and the lifecycle stream"]
        P1["Panel 1 — Liveness<br/>probe of GET /health"]
        P2["Panel 2 — Readiness proxy<br/>status of GET /products"]
        P3["Panel 3 — Process identity<br/>Started and Finished pid lines"]
    end
    subgraph RowTwo["Row 2 — Traffic and errors, filled from access lines on stdout"]
        P4["Panel 4 — Request rate<br/>grouped by request line"]
        P5["Panel 5 — Error rate<br/>5xx share, 4xx separate"]
        P6["Panel 6 — Exception volume<br/>ASGI exception count"]
    end
    subgraph RowThree["Row 3 — Latency, capacity, business"]
        P7["Panel 7 — Latency p50 and p95<br/>external prober only"]
        P8["Panel 8 — Saturation<br/>not instrumented, leave blank"]
        P9["Panel 9 — Orders and registrations<br/>201 counts by route"]
    end

    P1 --> P4
    P4 --> P7
```

Panel 8 is drawn deliberately: the thread limiter and the connection pool are the two mechanisms that actually bound this service (6.1.3.4), and neither publishes an occupancy figure, so a dashboard that showed them would be reporting an assumption rather than a measurement.


### 6.5.3 Observability Patterns

The five patterns below are the ones the specification asks about, each recorded against the signal that carries it. Two are partially supportable (health checks, performance metrics measured externally), one is recoverable only as a proxy (business metrics), and two are unsupportable as defined (SLA monitoring and capacity tracking) because neither a service-level target nor a saturation figure exists anywhere in the system.

#### 6.5.3.1 Health Checks

The system has one health contract and no readiness contract.

**Table 6.5-10 — Probe surfaces and what each proves.**

| Probe | Contract observed | What it proves | What it cannot prove |
|---|---|---|---|
| `GET /health` | `200` with body `{"status":"ok"}`, 15 bytes, `content-type: application/json` | The process is running and the event loop is serving | Nothing about the store: it returned `200` while a corrupted `shop.db` made `GET /products` return `500` |
| `GET /products` | `200` with a JSON array, or `500` on a store fault | The store is reachable and readable through the pool | Nothing about write capacity, since SQLite admits one writer and reads do not test it |
| TCP connect on 8000 | Connection accepted while the process holds the port | The listener bound successfully | Nothing beyond socket-level liveness |
| Start-up completion | `Application startup complete` on stderr | The import-time schema bootstrap succeeded (`app.py:11`) | Nothing after start-up has finished |

`GET /health` resolves no dependency by construction (`app.py:20-22`), which is exactly what makes it a valid liveness probe and an invalid readiness probe. Its body is a constant: no version, no build identifier, no uptime, no dependency status, no store check. The only machine-checked assertion of the contract in the repository is `tests/test_api.py:7`, which asserts the body equals `{"status": "ok"}`.

Two structural gaps sit around the probe rather than in it. The image declares **no `HEALTHCHECK`** (`Dockerfile:1-7`), so the container platform has no instruction to run the probe it would otherwise run, and a hung process is indistinguishable from an idle one. And **start-up is all-or-nothing**: because the schema bootstrap runs at import (`app.py:11`), a corrupt store aborts the process before the port binds — measured as exit code `1`, an empty stdout and a stderr traceback ending in `PRAGMA main.table_info("users")`. That failure is the only one the system reports unambiguously, and it reports it as an exit code rather than as an unhealthy probe.

**Figure 6.5-3 — Health-check interpretation.** The sequence an operator or probe runs, and the three distinct states it separates. The first two steps are the ones a `HEALTHCHECK` would automate, and the image defines none.

```mermaid
flowchart TD
    Start(["Operator or platform begins a check"]) --> Port{"TCP connect to port 8000 succeeds?"}
    Port -->|"no"| Down["Process not running or start-up aborted<br/>look for exit code 1 and a stderr traceback"]
    Port -->|"yes"| Health{"GET /health returns 200 with status ok?"}
    Health -->|"no"| Hung["Process alive but not serving<br/>inspect stderr for the last lifecycle line"]
    Health -->|"yes"| Data{"GET /products returns 200?"}
    Data -->|"no"| StoreFault["Store fault: liveness green, data routes failing<br/>read the SQL traceback on stderr"]
    Data -->|"yes"| Serving["Liveness and store both responding"]
```

#### 6.5.3.2 Performance Metrics

No performance metric is produced by the system. The definition table below states, for each metric an operator would want, how it would have to be computed and where the data has to come from; only the first two are computable from an artefact the process emits.

**Table 6.5-11 — Performance metric definitions and their source.**

| Metric | Definition | Source available | Status |
|---|---|---|---|
| Request rate | Access lines per second, grouped by route | stdout, bucketed on collector arrival time | Derivable |
| Error rate | `5xx` access lines ÷ all access lines | stdout | Derivable |
| Latency p50 / p95 / p99 | Elapsed time per request | None — no emitted line carries a duration | External measurement only |
| Exception rate | `Exception in ASGI application` lines per interval | stderr, traceback body excluded | Derivable |
| Store lock wait | Time a request spends waiting on the SQLite file lock | None; observable only as a 5 s stall ending in `500` | Not measured |
| Pool checkout wait | Time a request waits for a connection | None; observable only as a 30 s stall ending in `500` | Not measured |
| Saturation | Occupancy of the 40 thread slots and 15 connections | None; both are internal to the process | Not measured |

The missing latency is the consequential one, and it is measurable only from outside. A 50-sample loopback prober against an unfaulted instance measured `/health` at 0.53 ms median and 0.76 ms p95, `/products` at 1.28 ms and 1.63 ms, and `/orders/1` at 1.23 ms and 1.81 ms. Those figures describe the transport-plus-handler cost; the per-route cost profile inside the process is tabulated in 4.8.1 and is dominated by the credential paths, where 120,000 PBKDF2 iterations put `POST /users` at roughly 43 ms and `POST /login` at roughly 26 ms against roughly 2.5 ms for a catalogue read. Any performance monitoring for this service must therefore be an external prober or an upstream proxy's access log; the application cannot report its own latency.

#### 6.5.3.3 Business Metrics

No business metric is emitted. Nothing writes an event, counter or audit row for a registration, a login attempt or an order, and no table carries a timestamp, so the store cannot be turned into a time series either.

**Table 6.5-12 — Business metrics, derivability and the gap that applies.**

| Business metric | From the store | From the emitted logs | Gap that applies |
|---|---|---|---|
| Registrations | `SELECT count(*) FROM users` | `POST /users` `201` count | No timestamp column, so no rate; duplicate races produce `500`s that are counted as neither |
| Logins, successful | Impossible — nothing is persisted | `POST /login` `200` count | No account attribution; the access line carries no email and no user id |
| Logins, failed | Impossible | `POST /login` `401` count | The same gap, and no error-stream line exists for a deliberate `401` (6.5.2.2) |
| Orders placed | `SELECT count(*), sum(total) FROM orders` | `POST /orders` `201` count | No timestamp; no status, cancellation or fulfilment column |
| Revenue | `sum(orders.total)` | Not derivable | Amounts are server-computed from the catalogue price (`app.py:55-56`) so the figure is trustworthy, but there is no currency, no period and no reversal column |
| Catalogue size | `SELECT count(*) FROM products` | `GET /products` request count | Coarse: every page load and every client polling reads the same endpoint |
| Inventory position | `products.stock` exists but is never decremented or validated by `POST /orders` | None | The column is not a usable business metric; stock is written once at creation and never updated |

The last row is a metrics-specific consequence of a functional gap recorded in 4.3 and 6.2: because order creation neither checks nor decrements `stock` (`app.py:49-58`), any inventory dashboard built on the column would report a number that order traffic never changes. The broader limitation is that the system has no funnel: with no session, no token and no timestamp, nothing links a registration, a login and an order into one journey, so the only business figures available are totals of rows and totals of access lines.

#### 6.5.3.4 SLA Monitoring

No service-level objective, indicator or error budget is defined in the repository (4.8.1), and the system cannot measure its own conformance to any that an adopter sets. The only service-level commitment the code makes is that `GET /health` returns `{"status": "ok"}`, asserted at `tests/test_api.py:7`.

**Table 6.5-13 — Candidate service-level indicators and how each must be measured.**

| Indicator | Measurement method | What exists today | Verdict |
|---|---|---|---|
| Availability | Successful probes ÷ total probes against a data route | Nothing inside the process; an external prober or proxy log is required | Measurable externally only |
| Request latency | p50/p95/p99 per route against a stated target | No duration is emitted anywhere | Measurable externally only |
| Error rate | `5xx` share of requests | Derivable from access lines after the fact | Measurable by post-processing |
| Correctness of order totals | Server-computed total equals price × quantity | Enforced in code (`app.py:55-56`); one assertion in `tests/test_e2e.py:18` | Verifiable by test, not monitored in production |
| Durability / loss | Rows surviving a container replacement | No volume, no backup, no replica (6.1.4.2) | Not measurable; the outcome is total loss |
| Throughput | Requests per second sustained under load | Measured once for this document: ~98 req/s on one process, ~164 across two (6.1.3.4) | Measurable by load test only |

**SLA requirements as the repository stands.** The deployment inherits four hard bounds that any target must be written against, and none of them is negotiable in configuration because no configuration layer exists (5.4.7): a 40-slot thread limiter per process, at most 15 pooled connections, exactly one concurrent writer on `shop.db`, and a 5-second driver lock budget that converts to a `500`. Above those bounds the observable behaviour degrades from latency into errors, which is why an availability target expressed over an external prober is the only honest form for this service. An error budget cannot be computed inside the system at all: it requires a metrics store, and there is none.

#### 6.5.3.5 Capacity Tracking

Nothing tracks capacity. No occupancy figure, queue depth, connection count, thread count, row count or store size is published or logged, so every bound in the table below is discoverable only from the source, from the framework default, or by measuring the host.

**Table 6.5-14 — Capacity bounds and how each can be tracked today.**

| Bound | Current value | Tracking mechanism available | Headroom guidance |
|---|---|---|---|
| In-flight requests per process | 40 worker threads (AnyIO default, not configured) | None; visible only as rising latency beyond 40 concurrent requests | Keep concurrency well under 40; credential flows hold a thread for ~25 ms each |
| Pooled connections | 5 kept plus 10 overflow = 15, 30 s checkout | None; visible only as a 30 s stall ending in `500` with `QueuePool limit` in the traceback | Treat any pool-timeout traceback as saturation, not as a database fault |
| Concurrent writers | 1, enforced by SQLite | None; visible as 5 s lock waits then `500`s | Write capacity is a property of the file, not of the deployment (6.1.3.1) |
| Credential throughput | ~22.5 ms per PBKDF2 hash, so ~44 per second per saturating core | None; derivable from the constant iteration count only | Size the deployment for `POST /users` and `POST /login`, not for reads |
| Memory per instance | ~91–96 MB resident measured per process instance | Host or container runtime only | Plan roughly 100 MB per replica before any host limit |
| Store growth | Unbounded; no retention, no purge route, no timestamp to expire on | Filesystem size of `shop.db` | Growth is monotonic; only row deletion out of band reduces it |
| Response payload | `GET /products` returned 10,235 bytes for 200 rows and grows linearly | None; no byte count in the access line | Catalogue size is a capacity input; there is no pagination (6.1.3.3) |
| Durable storage | Container writable layer, no `VOLUME` | Nothing inside the system | Capacity and retention are the host's, and a replacement discards the data |

The practical consequence for tracking is that the only two figures an operator can obtain without instrumenting the code are the size of `shop.db` on the filesystem and the process's resident memory from the container runtime. Everything else in the table is a fixed property that must be reasoned about in advance rather than observed: the service gives no warning before a bound, only a `500` after it.


### 6.5.4 Incident Response

Incident response in this system is entirely manual and undocumented: no notification, no severity model, no runbook, no incident record and no review process exists in the repository. What follows records each element as absent, and supplies the procedure that the code and its measured failure modes actually determine — because the recovery actions are fixed by `app.py`, `database.py` and `Dockerfile`, even though nothing in the repository states them.

#### 6.5.4.1 Alert Routing

There is no router. Nothing evaluates a condition, nothing selects a destination and nothing transmits a notification: no alerting dependency, no webhook, no mail or SMS client, no paging integration (6.5.2.4). `httpx==0.28.1` is installed because `TestClient` needs it (`tests/test_api.py:1`, `tests/test_e2e.py:1`), but no application module imports it, so no code path exists that could emit a notification even if a destination were configured.

**Table 6.5-15 — Alert routing elements and their status.**

| Routing element | Present | Substitution available today |
|---|---|---|
| Condition evaluation | No | An external log or probe processor reading both streams |
| Severity assignment | No | HTTP status is the only classification the system makes |
| Destination and transport | No | The container's stderr, read by a human or captured by the runtime |
| Deduplication and grouping | No | A `500` storm produces one access line and ~118 traceback lines per request, so grouping is mandatory for any processor |
| Acknowledgement and ownership | No | No on-call, role or owner exists anywhere in the repository |
| Notification latency | Undefined | Detection waits for a person to look |

**Figure 6.5-4 — Alert flow, as built.** The path from an emitted signal to a resolved incident, with every step that would normally be automated marked as manual or absent.

```mermaid
flowchart TD
    subgraph SignalSources["Signal sources in the running system"]
        S1["Access line with a 500 status on stdout"]
        S2["ASGI exception traceback on stderr"]
        S3["Absent or failed GET /health probe"]
        S4["Process exit with code 1 and no startup line"]
    end
    subgraph DetectionTier["Detection — nothing automated exists"]
        D1["No metrics rule, no log matcher,<br/>no notification transport"]
        D2["A human must read both streams<br/>or an external prober must be watched"]
    end
    subgraph TriageTier["Triage — manual"]
        T1{"Which fault class does the<br/>traceback name?"}
        T2["Store lock or pool timeout"]
        T3["Corrupt or missing store"]
        T4["Start-up abort"]
    end
    subgraph ActionTier["Action — runbook steps in 6.5.4.3"]
        A1["Release the writer or restart the process"]
        A2["Restore or rebuild shop.db, accepting row loss"]
        A3["Fix the cause of the import failure and redeploy"]
    end
    subgraph VerifyTier["Verification and record"]
        V1["GET /products returns 200 and GET /health returns 200"]
        V2["No incident record is written anywhere"]
    end

    S1 --> D1
    S2 --> D1
    S3 --> D2
    S4 --> D2
    D1 --> T1
    D2 --> T1
    T1 -->|"locked, busy or pool limit"| T2
    T1 -->|"file is not a database"| T3
    T1 -->|"no listener, import traceback"| T4
    T2 --> A1
    T3 --> A2
    T4 --> A3
    A1 --> V1
    A2 --> V1
    A3 --> V1
    V1 --> V2
```

The flow makes the central weakness explicit: the two signals most likely to indicate a real incident — the exception traceback and the absent probe answer — both reach a human only if someone is watching, because no component converts either into a notification.

#### 6.5.4.2 Escalation Procedures

No escalation procedure exists: no severity definitions, no response-time targets, no tiers, no named owner and no handover. The system classifies nothing beyond an HTTP status code, so severity must be assigned by whoever notices the fault.

**Table 6.5-16 — Escalation triggers and the decision each forces.**

| Observable trigger | First action | Escalation condition | Decision that must be reached |
|---|---|---|---|
| `500` on a data route with a lock or pool traceback | Apply runbook 1 or 3 in 6.5.4.3 | Fault recurs within 15 min, or restarts accumulate | Reduce concurrency, or move to a real database tier |
| Traceback containing `file is not a database` | Apply runbook 2 | Store cannot be restored from a host copy | Accept row loss and rebuild, or stop service |
| Container exits `1` with no `Application startup complete` | Read the stderr traceback | Cause is not a known start-up path | Revert the last change; there is no build identifier to confirm which |
| Probe failures with the port open | Apply runbook 4 | Process responds to nothing | Restart, since no `HEALTHCHECK` will do it |
| Container replaced and `shop.db` gone | Apply runbook 6 | Any row was created since the last copy | The deployment has no recovery path; escalate as data loss |
| Burst of `401` access lines | Apply runbook 8 | Sustained for minutes | Block at the proxy; the code has no throttle |

Two properties of the system make escalation harder than the table suggests. Detection latency is bounded by human attention rather than by a probe interval, because nothing pages. And the evidence needed to escalate is fragile: stderr lives with the container, so a restart or replacement destroys the only fault record, and an operator who escalates without capturing it first loses the traceback that named the cause.

#### 6.5.4.3 Runbooks

No runbook, wiki page or operational document exists — `README.md` is the ten-character heading `# PIT_7651`, no file in the repository contains a comment, and no `TODO`, `FIXME` or `HACK` marker appears anywhere. The procedures below are therefore derived from the code and from the measured fault behaviour in 6.1.4.1, and each is stated so that it can be executed from a terminal with no further documentation.

**Table 6.5-17 — Runbooks for the failure modes this system actually produces.**

| Runbook and trigger | Procedure | Verification |
|---|---|---|
| 1. Write lock contention — `500`s after roughly 5 s, traceback `database is locked` | Find the connection holding the file lock; stop it. Restarting the process drops its pooled connections and releases the lock (`database.py:8-13`) | `GET /products` returns `200`; no further lock tracebacks on stderr |
| 2. Corrupt store — traceback `file is not a database` at query or at `PRAGMA main.table_info` | Restore `shop.db` from a host copy if one exists. Otherwise stop the process, delete `shop.db` and restart: `create_all` rebuilds three empty tables (`app.py:11`) and **all rows are lost** | Start-up logs `Application startup complete`; `GET /products` returns `[]` |
| 3. Pool exhaustion — traceback `QueuePool limit of size 5 overflow 10 reached` after 30 s | Reduce concurrency at the caller or the proxy; restart to reset pool state. This is a capacity fault, not a database fault | Latency returns to the prober baseline; traceback stops recurring |
| 4. Hung or unreachable process — port open, `GET /health` failing | Restart the container. No `HEALTHCHECK` exists, so no platform will do this automatically (`Dockerfile:1-7`) | Lifecycle lines reappear and `GET /health` returns `200` |
| 5. Start-up abort — exit code `1`, empty stdout, traceback on stderr | Read the traceback. The two known causes are a corrupt `shop.db` at import (`app.py:11`) and a missing `static/` directory, which raises `RuntimeError: Directory 'static' does not exist` at the mount (`app.py:13`) | Port 8000 binds and `Application startup complete` is printed |
| 6. Data loss after container replacement — `shop.db` missing, users and orders gone | Nothing inside the system recovers it: no `VOLUME`, no backup, no export route (6.1.4.2). Restore by copying a `shop.db` into a declared volume before traffic resumes | `GET /products` returns the expected catalogue, not `[]` |
| 7. Duplicate-email `500` storm — traceback `UNIQUE constraint failed: users.email` | The registration pre-check at `app.py:26` is not atomic with the insert at `app.py:29`, so concurrent requests for one address fail with `500`. Have the caller retry with an existing account; treat as a defect, not an outage | `POST /users` with a fresh address returns `201` |
| 8. Credential guessing — a burst of `401` lines on `POST /login` with no account attribution | Block or throttle at the proxy. The application has no rate limit, no lockout and no delay (6.4.2.7); each attempt costs one ~27 ms hash on a worker thread | Attempt rate falls; the thread pool stops saturating on credential work |

Every procedure above shares one verification step the system cannot automate: after the fix, confirm `GET /products` returns `200` **and** `GET /health` returns `200`, because `GET /health` alone returns `200` through a total storage failure and would confirm nothing.

#### 6.5.4.4 Post-Mortem Processes

No post-mortem process, template, review record or incident log exists. The table below takes the questions a post-mortem must answer and records which of them the system can support.

**Table 6.5-18 — Post-mortem questions against available evidence.**

| Question a post-mortem must answer | Answerable | Why, and what is missing |
|---|---|---|
| What happened, in what order? | Partially | No log line carries a timestamp, so the timeline is the collector's arrival order; if the container was replaced the logs are gone |
| Who was affected? | No | The access line carries no account, session or request identifier, and no session exists to identify a caller (6.4.2.3) |
| How many requests or users were impacted? | Partially | Request and status counts are derivable from access lines in the window; affected-user counts are not |
| What was the root cause? | Yes, if stderr was captured | The traceback names the exception, the SQL and the bound parameters — the best evidence the system produces, at the cost of embedding row data (6.5.2.2) |
| Was data lost? | No | `shop.db` shows only its current state: no history, no timestamps, no replica to compare against |
| Did a change cause it? | No | No deploy or build identifier is logged, and `/openapi.json` reports the source literal `version="1.0.0"` rather than a release; git history is two commits with no tags |
| What would have detected it sooner? | Yes, analytically | Section 6.5.2.4 specifies the alert that would have fired for each fault class |

A defensible post-mortem for this service therefore requires three artefacts the deployment must supply before an incident: retained logs from **both** streams, a probe history from an external prober, and a deployment log. Without them the review can reconstruct the mechanism from a captured traceback and nothing else.

#### 6.5.4.5 Improvement Tracking

No improvement tracking exists. There is no issue tracker configuration, no backlog file, no `TODO` or `FIXME` marker in any tracked file, no comment in any source file, no CI configuration to attach a follow-up to, and no metric or alert that would surface a regression in the first place (3.6.4, 6.5.2.4).

**Table 6.5-19 — Improvements this section identifies, and what would track each.**

| Improvement | Signal that would show it is still needed | Tracking artefact present |
|---|---|---|
| Readiness route that touches the store | `GET /health` returning `200` while data routes return `500` | None |
| `HEALTHCHECK` in the image | Container alive with a hung process and no restart | None |
| Metrics endpoint or structured event stream | Latency and saturation absent from every emitted artefact | None |
| Request identifier in responses and logs | Client-reported failures that cannot be matched to a traceback | None |
| Timestamps in log output | Post-mortem timelines built from collector arrival order | None |
| Redaction of bound parameters in tracebacks | PBKDF2 digests written to stderr on a failed insert | None |
| Retention and aggregation configuration | Fault evidence destroyed by container replacement | None |
| Alert rules and a notification destination | Faults discovered only when someone looks | None |

The pattern is the section's conclusion in one table: every improvement is stated by this document rather than by the repository, and the absence of any tracking artefact — no marker, no issue, no test, no alert, no CI gate — means none of them is discoverable from the code and none would be noticed if it silently regressed.


### 6.5.5 Diagram Inventory

Four diagrams belong to this section, one per required view plus the health-check interpretation that makes the liveness limitation concrete. Each is embedded in the sub-section it explains and is listed here with the claim it supports.

**Table 6.5-20 — Diagram inventory.**

| Figure | Appears in | What the diagram establishes |
|---|---|---|
| Figure 6.5-1 — Monitoring architecture | 6.5.2.1 | The complete signal path the repository defines: one process emitting two log streams and one HTTP response, the two consumers that exist by default (container log capture and an external prober), and the collection, aggregation, tracing, alerting and dashboard tiers that are absent; the only edge into a latency view comes from outside the process |
| Figure 6.5-2 — Dashboard layout | 6.5.2.5 | The nine-panel minimum dashboard the existing signals support, arranged in three rows, with Panel 8 deliberately blank because thread-slot and connection-pool occupancy are not instrumented |
| Figure 6.5-3 — Health-check interpretation | 6.5.3.1 | The three states a check must separate — process not listening, process listening but not serving, and store fault with liveness green — and the fact that the image defines no `HEALTHCHECK` to run the first steps automatically |
| Figure 6.5-4 — Alert flow | 6.5.4.1 | The path from each emitted signal to a resolved incident, with detection, notification, triage and record all marked manual or absent, and the fault-class split that selects a runbook |

Structured detail that would otherwise be diagrammed is carried by the tables instead: the signal inventory in Table 6.5-1, the two-stream log contract in Table 6.5-5, the alert threshold matrix in Table 6.5-8 and the runbook set in Table 6.5-17. Related flows are diagrammed elsewhere and are not repeated here: the request pipeline and its error terminals in 4.7, the build and run pipeline in 3.6.3, the service interaction paths in 6.1.2.2 and the security zone model in 6.4.7.


### 6.5.6 References

Every claim in this section rests on one of the twelve tracked files, or on a request issued to the application on its pinned stack (`fastapi==0.115.12`, `uvicorn==0.34.0`, `sqlalchemy==2.0.38`, `pydantic==2.10.6`, `jinja2==3.1.5`, Python 3.12) from a scratch copy of the repository. Log formats, stream destinations, line counts, response headers and timings are measurements of that instance; the files are the authority for behaviour.

**Repository files.**

- `app.py` — the entire observable surface: `GET /health` returning the constant body with no dependency (`app.py:20-22`), the eight synchronous handlers whose status codes are the only classification the system makes (`app.py:16-64`), the import-time schema bootstrap that turns a corrupt store into an exit-code-1 start-up failure (`app.py:11`), the `/static` mount whose absence raises `RuntimeError` at import (`app.py:13`), the source literals `title="Shop Demo API"` and `version="1.0.0"` that are the only build identity exposed (`app.py:12`), the four `HTTPException` literals that produce no log line (`app.py:27,36,53,54,63`), the non-atomic duplicate-email pre-check whose race surfaces as a `500` (`app.py:26,29`), and the absent inventory rule that makes `products.stock` unusable as a business metric (`app.py:49-58`).
- `database.py` — `create_engine("sqlite:///./shop.db", ...)` on line 4 (the single store, the implicit `QueuePool` of 5 with 10 overflow and its 30-second checkout), `SessionLocal` on line 5, and the `get_db` generator on lines 8-13 that releases the session on both paths and whose restart is the only way to drop a held file lock.
- `models.py` — the three tables whose absent timestamp columns are why no business metric can be reconstructed as a time series (`models.py:4-24`), and `products.stock` with `default=0` on line 16, written once and never updated.
- `schemas.py` — the Pydantic request models (`schemas.py:3-16`) that reject malformed input before a session opens, which is why a `422` never reaches the error stream or the store.
- `security.py` — PBKDF2-HMAC-SHA256 at 120,000 iterations on lines 5 and 11, the source of the ~22.5 ms credential cost that dominates capacity planning and of the digest that appears in a failed-insert traceback (`security.py:3-14`).
- `Dockerfile` — seven instructions with no `USER`, no `HEALTHCHECK`, no `VOLUME`, no `ENV` and no log flag, and the exec-form command `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]` on line 7 that fixes the framework's default loggers, the single worker and the plain-HTTP listener.
- `requirements.txt` — the seven exact pins that bound the runtime, and the absence of any metrics, tracing, alerting or structured-logging dependency; `httpx==0.28.1` is present for `TestClient` only and is imported by no application module.
- `README.md` — the ten-character heading `# PIT_7651`, establishing that no operational, runbook or incident documentation exists in the repository.
- `templates/index.html` — the single page, including the "Sample application for Proactive Insights Testing validation" description on line 3 that scopes the workload, and the `#load` button and `#output` region the browser flow depends on (line 4).
- `static/app.js` — the only browser-side interaction: `fetch("/products")` with no headers, timeout, retry or abort signal on line 5, and the DOM writes through `textContent` on lines 3, 7 and 8, which mean a failed load surfaces as one sentence with no telemetry.
- `tests/test_api.py` — the sole machine-checked assertion of the liveness contract on line 7 (`{"status": "ok"}`) and the `422` assertion on lines 9-11; the whole of the automated evidence about the probe.
- `tests/test_e2e.py` — the purchase journey on lines 7-19, used to establish that no load, concurrency or failure-path test exists and that nothing exercises monitoring behaviour.

**Folders.**

- `static/` — the asset directory mounted at `/static`; its absence at import is a start-up failure, which is what makes runbook 5's second known cause a start-up abort rather than a degraded page.
- `templates/` — the template directory whose absence during traffic fails only `GET /` while `GET /health` and the data routes keep answering.
- `tests/` — the two-module suite with no fixtures, no isolation and no teardown; it drives the same in-process app against the same `shop.db`, so no test observes a running server, a log stream or a probe.

**Cross-referenced sections of this specification.**

- 3.6 Development & Deployment — the single-stage image, the absent CI configuration and the absence of any observability gate in a build pipeline.
- 4.7 Error Handling Flows — the request pipeline and its error terminals, which explain why a `500` is shapeless and why deliberate `HTTPException`s raise no log line.
- 4.8 Timing and SLA Considerations — the measured per-route cost profile, the absent service-level objectives and the concurrency bounds used in 6.5.3.2, 6.5.3.4 and 6.5.3.5.
- 5.4 Cross-Cutting Concerns — 5.4.1 and 5.4.2 for the original inventory of absent monitoring and logging, which this section expands with measured formats, stream destinations and alert specifications.
- 6.1 Core Services Architecture — the 40-slot thread limiter, the 15-connection pool, the single-writer bound, the throughput measurements and the fault behaviour that the alert matrix and capacity table are written against.
- 6.4 Security Architecture — the absence of authentication audit, of caller identity and of rate limiting, which is why failed logins are indistinguishable in the access stream and why no alert can attribute traffic.
- 4.3 Core Business Processes — the flows whose measured medians and the observation that `stock` never moves inform 6.5.3.2 and 6.5.3.3.

**Measurements relied on.** Recorded against a scratch copy of the repository: the access-line format and its missing duration; the lifecycle lines on start-up and shutdown; one exception producing ~118 stderr lines, ten exceptions producing 1,178 lines against 29 access lines; a failed `INSERT` printing the PBKDF2 digest in its bound parameters; `404` on `/metrics`, `/ready`, `/readyz`, `/healthz`, `/livez`, `/status` and `/version`; `GET /health` returning `200` while `GET /products` returned `500` against a corrupted store; exit code `1` with a `PRAGMA main.table_info("users")` traceback when the store is not a database at import; response headers limited to `date`, `server`, `content-length` and `content-type`; and a 50-sample loopback prober giving `/health` 0.53 ms median and 0.76 ms p95, `/products` 1.28 ms and 1.63 ms, `/orders/1` 1.23 ms and 1.81 ms.

**External sources.** No web source was consulted for this section. The framework logging behaviour described in 6.5.2.2 and the probe semantics in 6.5.3.1 were established by running the pinned stack and reading its output, not by reference to uvicorn or Starlette documentation, and no statement here depends on a version later than the pins in `requirements.txt`.


## 6.6 Testing Strategy

### 6.6.1 Applicability and Current Test Baseline

#### 6.6.1.1 Applicability Determination

A testing strategy applies to this system. `app.py` exposes eight HTTP operations over seven paths, every write operation persists to a real SQLite file through SQLAlchemy (`app.py:24-64`, `database.py:4-13`), and `security.py:3-14` implements the credential-derivation function that decides whether a login succeeds. Each of those is an executable contract that a test can hold, and the repository already holds three of them in `tests/`.

What is *not* applicable is the enterprise-scale portion of a testing strategy, and the reason is structural rather than a matter of maturity:

| Layer of a full strategy | Applicable here? | Why |
|---|---|---|
| Service integration testing across services | No | One process, one ASGI application, one database file; there is no second service to integrate with (`requirements.txt:1-7`, `Dockerfile:7`) |
| External service mocking | No | No application module makes an outbound call — no `httpx`, `requests`, `urllib` or `socket` import exists outside the tests' `TestClient` transport |
| Message-queue or event-contract testing | No | No broker, producer, consumer, scheduler or background task exists anywhere in the repository |
| Browser automation at scale | Marginal | The UI is one static page and one 9-line script (`templates/index.html`, `static/app.js`); a single smoke specification covers everything a browser can reach |
| Unit, API-contract, database-integration and security testing | **Yes** | Each has a concrete target in this repository, and each has a measurable gap today |

The strategy below therefore documents two things side by side: the baseline that exists in the repository, measured by running it, and the load-bearing additions that its own code structure implies. Every recommendation is tied to a file, line or measured value rather than to a general convention.

#### 6.6.1.2 Test Inventory and Execution Baseline

Three test functions exist in two modules, and there is no other automated verification of any kind in the repository.

| Test | Location | Operation exercised | Assertion |
|---|---|---|---|
| `test_health` | `tests/test_api.py:6-7` | `GET /health` | Exact body equality with `{"status": "ok"}` |
| `test_product_validation` | `tests/test_api.py:9-11` | `POST /products` | Status `422` for payload `{"name": "Bad", "price": -1, "stock": 2}` |
| `test_customer_purchase_workflow` | `tests/test_e2e.py:7-19` | `POST /users`, `POST /login`, `POST /products`, `POST /orders`, `GET /orders/{order_id}` | `201`, `200`, `201`, `201`, `total == 99.98`, read-back `200` |

Executed against a virtual environment built from `requirements.txt`, the suite reports `3 passed, 1 warning in 0.65s`. The warning is a `DeprecationWarning` emitted from `starlette/testclient.py:37` about the `anyio.abc.BlockingPortal` alias, not from repository code. Measured durations: `test_customer_purchase_workflow` 0.13 s (dominated by the two PBKDF2 derivations), `test_health` and `test_product_validation` each under 0.005 s. The only pytest plugin loaded from the pinned manifest is `anyio` 4.16.0, pulled in transitively by Starlette.

The invocation is load-bearing and undocumented in the repository. `tests/` contains no `__init__.py`, no `conftest.py`, and no `pytest.ini`, `tox.ini` or `pyproject.toml` sets a `pythonpath`, so the repository root reaches `sys.path` only because `python -m pytest` inserts the current directory. Run as `pytest` from the root, the suite fails during collection with `ModuleNotFoundError: No module named 'app'` for both modules; run from any other working directory, it fails the same way. Because importing `app.py` executes `Base.metadata.create_all(bind=engine)` (`app.py:11`), even `pytest --collect-only` creates `shop.db` (32,768 bytes) in the working directory.

**Figure 6.6-1** — Test execution flow as it exists today. The precondition branch is the reason the suite cannot be invoked from an arbitrary environment.

```mermaid
flowchart TB
    Invoke(["Developer runs the suite manually"]) --> Cwd{"Working directory is the repository root<br/>and interpreter is python -m pytest?"}
    Cwd -->|"no"| CollErr["Collection error for both modules<br/>ModuleNotFoundError: No module named 'app'<br/>0 tests run, exit status 1"]
    Cwd -->|"yes"| Collect["Collection imports app.py<br/>create_all executes, shop.db created"]
    Collect --> ClientA["client = TestClient(app)<br/>tests/test_api.py:4"]
    Collect --> ClientB["client = TestClient(app)<br/>tests/test_e2e.py:5"]
    ClientA --> THealth["test_health<br/>exact body assertion"]
    ClientA --> TValid["test_product_validation<br/>422 on negative price"]
    ClientB --> TFlow["test_customer_purchase_workflow<br/>register, login, product, order, read-back"]
    TValid --> Report["Terminal output only<br/>no junit xml, no coverage, no artefact"]
    THealth --> Report
    TFlow --> Rows[("Rows persist in shop.db<br/>no fixture, no teardown")]
    Rows --> Report
    Report --> Verdict{"Any failure?"}
    Verdict -->|"yes"| Fail["Exit status 1<br/>rows from the failing run stay behind"]
    Verdict -->|"no"| Pass["Exit status 0<br/>0.65 s wall clock"]
```

#### 6.6.1.3 Coverage Baseline and Untested Surface

No coverage tool is declared in the repository — `requirements.txt:1-7` carries no `coverage`, `pytest-cov` or `pytest-xdist`, and no `.coveragerc` exists. Installing `pytest-cov` in an isolated probe environment and running the unchanged suite measures the baseline precisely.

| Module | Statements | Uncovered lines | Coverage (statement / branch) |
|---|---|---|---|
| `app.py` | 54 | 18, 27, 36, 41 | 93% / 86% |
| `security.py` | 12 | 13-14 | 83% / 83% |
| `database.py`, `models.py`, `schemas.py` | 10 / 21 / 13 | none | 100% / 100% |
| **Total (measured files)** | **135** | **6** | **96% / 92%** |

That 96% overstates behavioural coverage, and the reason is visible in the source: three of the four error responses sit on a single physical line with their guard (`if not user: raise HTTPException(404, "User not found")` at `app.py:53`, `app.py:54` and `app.py:63`), so line coverage records them as executed although no test ever takes that branch. Branch coverage exposes them as partial branches `53->exit`, `54->exit` and `63->exit`. The genuinely uncovered lines are the HTML render (`app.py:18`), the duplicate-email rejection (`app.py:27`), the credential rejection (`app.py:36`), the catalogue query (`app.py:41`), and the malformed-hash guard in `verify_password` (`security.py:13-14`).

| Operation | Behaviour no test asserts | Why it matters |
|---|---|---|
| `GET /` | Template renders; `/static/app.js` is served under the mount | The only browser entry point is unverified end to end (`app.py:13-18`) |
| `GET /products` | Success path, ordering by `id`, empty catalogue, unpaginated body | The one read path the browser uses on every click (`app.py:39-41`, `static/app.js:5`) |
| `POST /users` | `409 "Email already registered"` on a duplicate | Uniqueness is the only constraint with a correctness role (`app.py:26-27`) |
| `POST /login` | `401 "Invalid credentials"` for unknown email and for wrong password | The credential decision itself is untested (`app.py:35-36`) |
| `POST /orders` | `404 "User not found"`, `404 "Product not found"` | The only referential-integrity check in the system (`app.py:51-54`) |
| `GET /orders/{order_id}` | `404 "Order not found"`; absence of any ownership check | Sequential ids make the gap enumerable (`app.py:60-64`) |
| `POST /orders` | `stock` is neither checked nor decremented | A test asserting current behaviour would pin a known defect |
| `GET /openapi.json` | Published schema (OpenAPI 3.1.0, `Shop Demo API` 1.0.0, `securitySchemes` null) | The only machine-readable contract, and it documents no response schemas |

The resulting strategy matrix names what each layer must add, and the gate that should hold it:

| Layer | Present in the repository | Gap to close | Proposed gate |
|---|---|---|---|
| Unit (pure functions: `security.py`, `schemas.py`) | None directly — no test imports either module | Hash format, salt uniqueness, malformed-hash rejection, every Pydantic bound | Required on every change |
| API contract (`TestClient` over the ASGI app) | 6 of 8 operations touched, success paths only | All error statuses, `GET /products` body, `GET /` HTML | Required on every change |
| Database integration | Incidental — the e2e test writes through the real engine | Constraint behaviour, isolation, foreign-key blindness | Required on every change |
| End-to-end (browser) | None | One click-through smoke on `#load` | Nightly |
| Performance | None | Latency ceiling per operation with the PBKDF2 cost accounted for | Nightly |
| Security | None | Oracle, authorisation, injection, secret-exposure cases | Required on every change |


### 6.6.2 Unit Testing

#### 6.6.2.1 Testing Frameworks and Tools

The only test framework in the project is pytest, pinned exactly at `requirements.txt:6`, and nothing complements it. There is no `unittest` subclass anywhere, no `nose`, no `tox` or `nox` matrix, and no plugin beyond what Starlette pulls in transitively.

| Tool | Version and source | Role in the test stack | Declared in the repository? |
|---|---|---|---|
| pytest | `8.3.4` (`requirements.txt:6`) | Runner, assertion rewriting, collection, terminal reporting | Yes |
| httpx | `0.28.1` (`requirements.txt:7`) | Transport beneath `fastapi.testclient.TestClient` | Yes |
| anyio | `4.16.0`, transitive via Starlette `0.46.2` | The only plugin loaded at runtime; supplies the blocking portal `TestClient` uses | No — resolved from the dependency closure |
| pytest-cov / coverage | Absent from the manifest | Line and branch measurement | No (installed in a probe environment only to produce Table 6.6-2) |
| pytest-xdist | Absent | Distributed execution | No |
| hypothesis / schemathesis | Absent | Property-based and OpenAPI-driven contract testing | No |
| ruff / black / mypy / bandit | Absent | Style, typing and security static analysis that would usually gate a unit layer | No (`3.6.1` records the same absences) |

Because `pytest` and `httpx` sit in the single production manifest rather than in a separate development requirements file, the shipped image installs the test runner and `Dockerfile:5` copies `tests/` into it (`COPY . .`, with no `.dockerignore`). The unit layer therefore has no dependency cost to adopt — the runner is already present in every environment that can run the application.

The two modules unit tests must target are pure and dependency-free: `security.py:3-14` imports only `hashlib`, `hmac` and `os`, and `schemas.py:3-16` imports only Pydantic. Illustrative patterns in the style the existing suite already uses:

```python
def test_hash_password_uses_a_fresh_salt():
    assert hash_password("StrongPass123") != hash_password("StrongPass123")
```

```python
@pytest.mark.parametrize("stored", ["", "no-separator", "zz$zz", "$"])
def test_verify_password_rejects_malformed_hash(stored):
    assert verify_password("StrongPass123", stored) is False
```

The second pattern covers `security.py:13-14`, the only branch in the codebase that converts a malformed stored value into `False` rather than an exception — and the only uncovered branch in that module today.

#### 6.6.2.2 Test Organization Structure

`tests/` is flat: two modules, no sub-folders, no `__init__.py`, no shared module.

| Structural element | Current state | Consequence |
|---|---|---|
| Layout | `tests/test_api.py`, `tests/test_e2e.py` only | Every layer shares one namespace; a unit test would sit beside an end-to-end test with no boundary |
| Shared fixtures | None — no `conftest.py` anywhere in the repository | Each module constructs its own client: `client = TestClient(app)` at `tests/test_api.py:4` and again at `tests/test_e2e.py:5` |
| Test classes / grouping | None; three module-level functions | No grouping, parametrisation or fixture scoping is expressed |
| Markers | None registered | No way to select or exclude a layer, so "run the unit layer" is not expressible today |
| Collection root | Implicit — pytest finds `tests/` by convention, and `app` is importable only from the repository root | See `6.6.1.2`; the layout is coupled to the working directory |
| Shared client lifetime | Module-level, created at import | Two `TestClient` instances per run, both bound to the same engine and the same `shop.db` |

The structure that keeps the current naming and adds the missing boundaries without touching application code:

```text
tests/
  conftest.py                 # session fixture: isolated DB, client, factories
  unit/test_security.py       # pure functions in security.py
  unit/test_schemas.py        # Pydantic bounds in schemas.py
  integration/test_routes.py  # TestClient over the ASGI app
  e2e/test_purchase_flow.py   # the existing workflow, promoted
```

`conftest.py` is the single highest-value addition: it is the only place where a per-session database, a client fixture and a data factory can be installed once, and it removes the working-directory coupling by making the root importable via configuration rather than by `python -m pytest` semantics.

#### 6.6.2.3 Mocking Strategy

Nothing is mocked anywhere in the suite. There is no `unittest.mock` import, no `monkeypatch` usage, no `app.dependency_overrides` assignment, and no fixture of any kind — the tests call the real application against the real engine and the real `shop.db`.

That is a defensible choice for the two pure-function modules and an indefensible one for the database boundary, because two properties of the code make a naive mock attempt fail:

- `database.py:4` hardcodes `create_engine("sqlite:///./shop.db", ...)`, and `app.py:11` runs `Base.metadata.create_all(bind=engine)` at import time. Importing `app` therefore *creates* the file before any fixture could run.
- `get_db` (`database.py:8-13`) is a plain generator used through `Depends`, which is the one seam FastAPI provides for substitution without touching handler code.

| Component | Should it be mocked? | Mechanism | Rationale |
|---|---|---|---|
| SQLAlchemy session (`get_db`) | Yes | `app.dependency_overrides[get_db]` returning a session bound to a per-test engine | The only injection point; leaves all eight handlers untouched (`app.py:25-61`) |
| Database file | Yes — replace, not mock | In-memory SQLite with `StaticPool`, or a `tmp_path` file, installed before `app` is imported or via the override | `shop.db` is cwd-relative and shared by every run (`database.py:4`) |
| `hash_password` / `verify_password` | No | Call the real functions | A hash stub would make the login and registration tests vacuous; the real cost is ~24 ms per call |
| `os.urandom` | No | Use the real source of randomness | Salt-uniqueness assertions are the point of the test |
| HTTP transport | No | `TestClient` dispatches ASGI in-process | No socket, no port, no network — nothing to stub |
| Time / clock | Not needed | No code path reads the clock | No timestamp column exists on any table (`models.py:4-24`) |

The canonical override, expressed in the shape the codebase would need:

```python
def override_get_db():
    yield test_session          # generator override, mirroring database.py:8-13
app.dependency_overrides[get_db] = override_get_db
```

Because `get_db` is a generator dependency, the substitution must itself yield. A plain callable that returns a session is treated as an ordinary dependency whose return value *is* the session argument, so the handlers keep working; but a callable that returns an iterator such as `iter([session])` would hand that iterator to every handler expecting a `Session`, breaking all eight of them.

#### 6.6.2.4 Coverage Requirements

The repository states no coverage requirement and cannot measure one without adding a dependency: there is no `.coveragerc`, no `--cov` flag in any configuration file, and no `coverage` package in `requirements.txt:1-7`. The measured baseline in Table 6.6-2 is therefore the only reference point, and it is misleading in the direction described in `6.6.1.3`.

| Module | Measured today | Target | Basis for the target |
|---|---|---|---|
| `security.py` | 83% statement | 100% statement and branch | Every branch in the module is a security decision; the uncovered `except` at `13-14` is exactly the malformed-hash path an attacker controls |
| `schemas.py` | 100% statement | 100% of declared bounds asserted | Every bound is a one-line contract (`min_length`, `max_length`, `gt`, `ge`) that a parametrised table covers cheaply |
| `app.py` | 93% statement / 86% branch | 100% of the eight operations, both success and declared error status | The uncovered lines are four distinct behaviours, three of them error responses |
| `database.py`, `models.py` | 100% | 100% | Reached by every data-bearing test |

Enforcement, once `pytest-cov` is added to a development manifest:

```bash
python -m pytest --cov=. --cov-branch --cov-report=term-missing --cov-fail-under=95
```

A 95% floor passes today (96% statement), which is why the gate must be paired with the branch flag and a per-operation checklist — `--cov-branch` already fails the three 404 guards. The more honest gate is the operation checklist in Table 6.6-3, because no percentage threshold distinguishes "the 409 path was executed" from "the 409 body was asserted".

#### 6.6.2.5 Test Naming Conventions

The three existing names establish a convention worth keeping: a `test_` prefix followed by the subject and the behaviour, with no class grouping and no prefixes marking the layer.

| Test name | What it communicates | Gap in the name |
|---|---|---|
| `test_health` | Subject only | No behaviour or expectation; the assertion (`{"status": "ok"}`) is invisible in the name |
| `test_product_validation` | Subject plus concern | Which rule, which status, which payload — all invisible |
| `test_customer_purchase_workflow` | Subject, behaviour, scope | Good; the only name that describes a journey rather than an endpoint |

The refinement, applied without renaming the existing three until they are next edited: `test_<operation_or_unit>__<condition>__<expected>`, for example `test_create_user__duplicate_email__returns_409`, `test_login__unknown_email__returns_401_without_hash_work`, `test_verify_password__malformed_stored_value__returns_false`. A test that pins a known gap should say so in its name (`test_get_order__without_ownership_check__returns_200_today`), so that the day authorisation lands the failure is self-explanatory rather than mysterious.

Test IDs in a parametrised table should carry the field and the bound, since `schemas.py` declares five numeric bounds: `id="password-min-8"`, `id="password-max-128"`, `id="price-gt-0"`, `id="stock-ge-0"`, `id="quantity-ge-1"`.

#### 6.6.2.6 Test Data Management

All test data is inline in the test body. There are no fixtures, factories, seed scripts or golden files.

| Data item | Current value and origin | Constraint it must respect |
|---|---|---|
| Buyer email | `f"buyer-{uuid.uuid4().hex[:8]}@example.com"` (`tests/test_e2e.py:8`) | `users.email` is `UNIQUE` (`models.py:8`), so a fixed address would fail the second run |
| Plaintext password | Literal `"StrongPass123"` in both the registration and login calls (`tests/test_e2e.py:9,12`) | Satisfies `min_length=8, max_length=128` (`schemas.py:6`); identical literals in both calls are required because login re-validates the same body model |
| Buyer name | Literal `"Test Buyer"` | `min_length=2, max_length=80` (`schemas.py:4`) |
| Product | Literal `{"name": "Test Keyboard", "price": 49.99, "stock": 10}` (`tests/test_e2e.py:14`) | `price > 0`, `stock >= 0` (`schemas.py:10-11`); the name is **not** unique, so repeats accumulate silently |
| Expected total | Literal `99.98` (`tests/test_e2e.py:18`) | Derived as `round(49.99 * 2, 2)` in the handler (`app.py:56`), so the constant is a genuine arithmetic assertion |
| Invalid payload | Literal `{"name": "Bad", "price": -1, "stock": 2}` (`tests/test_api.py:10`) | Exercises exactly one bound; the negative price is the intended violation |

Three properties of this data set matter for any extension:

- **Only the email is self-uniquifying.** Every other value repeats across runs, which is safe only because no assertion counts rows. The moment a test asserts a collection size, the accumulated data breaks it — demonstrated in `6.6.4.3`.
- **Passwords are real inputs to a 24 ms derivation.** Each registration and each successful login costs one PBKDF2 computation at 120,000 iterations (`security.py:5,11`); a data set that registers twenty users costs roughly half a second before any assertion runs.
- **Assertion strength is deliberately uneven.** `test_health` pins an exact body, `test_product_validation` ignores the validation-error body so it survives Pydantic message changes, and the e2e test checks a numeric total rather than a status code alone. That mix is the right instinct and should be codified: pin response bodies where the body is the contract, pin status codes where only the decision matters.


### 6.6.3 Integration Testing

#### 6.6.3.1 Service Integration Test Approach

All integration testing in this repository happens inside one process. `TestClient(app)` accepts an ASGI application and dispatches a request scope directly into it, so a test request never opens a socket, never binds a port and never involves uvicorn — `tests/test_api.py:1-4` and `tests/test_e2e.py:1-5` import the application object and wrap it, and nothing else.

Five boundaries are crossed on the way to an assertion, and each of them is real rather than simulated:

| Boundary | Real component exercised | Notes that shape the test |
|---|---|---|
| ASGI routing and request parsing | Starlette `0.46.2` under FastAPI `0.115.12` | In-process dispatch through a blocking portal; no HTTP/1.1 parsing and no headers beyond those the test sets |
| Request-body validation | Pydantic `2.10.6` models in `schemas.py:3-16` | Runs before the handler, so a `422` test proves no database contact happened |
| Handler logic | Eight synchronous `def` handlers in `app.py:16-64` | FastAPI runs each in an anyio worker thread, so the test thread and the handler thread differ |
| Session lifecycle | `get_db` generator in `database.py:8-13` | A session per request, closed in `finally`; the test cannot inject a session today |
| Persistence | SQLAlchemy `2.0.38` over the SQLite driver, file `shop.db` | `check_same_thread=False` (`database.py:4`) is what makes the thread hand-off legal |

The thread hand-off is the subtlest part of the integration and the reason the tests pass at all: the `TestClient` call blocks on a portal while the handler runs on an anyio worker thread, and the pooled SQLite connection created on one thread is then used on another. Any future test that replaces the engine must carry the same `check_same_thread=False` argument, or the substitution will raise `ProgrammingError` the moment FastAPI dispatches to a worker thread.

Multiple `TestClient` instances do not isolate anything — the two module-level clients (`tests/test_api.py:4`, `tests/test_e2e.py:5`) share one engine object, one connection pool and one database file, so state written through one is visible through the other.

#### 6.6.3.2 API Testing Strategy

The machine-readable contract is the framework-generated OpenAPI document at `GET /openapi.json`. Measured on the pinned stack, it reports `openapi: 3.1.0`, `info.title: "Shop Demo API"`, `info.version: "1.0.0"`, seven paths and eight operations — `GET /`, `GET /health`, `POST /users`, `POST /login`, `GET /products`, `POST /products`, `POST /orders`, `GET /orders/{order_id}` — with `components.securitySchemes` absent or null.

The document describes requests but not responses: every success response carries `content: {"application/json": {"schema": {}}}`, because no handler declares a `response_model`. Schema-driven tools can therefore validate request shapes, path parameters and status codes, but cannot validate a response body — which makes hand-written body assertions the only way to pin the response contract.

| Operation | Success asserted today | Error asserted today | Behaviour left unpinned |
|---|---|---|---|
| `GET /` | No | n/a | `200 text/html` and the rendered `Shop Demo` page |
| `GET /health` | Yes — exact body | n/a | Nothing; this contract is fully pinned |
| `POST /users` | Yes — `201` and returned `id` | No | `409` body, and that `password_hash` is never returned |
| `POST /login` | Yes — `200` | No | Both `401` paths; the response carries `user_id` and no token |
| `GET /products` | No | n/a | `200`, list shape, ordering by `id`, empty-catalogue case |
| `POST /products` | Yes — `201` | Yes — `422` on negative price | `422` for the other four bounds; response row shape |
| `POST /orders` | Yes — `201` and `total == 99.98` | No | `404` for unknown user and unknown product; `422` for `quantity < 1` |
| `GET /orders/{order_id}` | Yes — `200` | No | `404` for a missing id; `422` for a non-integer path parameter |

The pattern to extend, following the style already in `tests/test_api.py`, is a parametrised table over the validation bounds declared in `schemas.py:4-16`:

```python
@pytest.mark.parametrize("field,value", [("name", "A"), ("password", "short"), ("email", "not-an-email")])
def test_create_user__invalid_field__returns_422(field, value):
    assert client.post("/users", json={**VALID_USER, field: value}).status_code == 422
```

Two conventions keep these assertions durable. Assert the status code and the `detail` string only where the detail is part of the contract (`"Email already registered"`, `"Invalid credentials"`, `"User not found"`, `"Product not found"`, `"Order not found"` — all literals in `app.py:27,36,53,54,63`); for Pydantic validation errors assert `422` alone and let the message structure move, exactly as `test_product_validation` already does.

#### 6.6.3.3 Database Integration Testing

The suite already performs genuine database integration without naming it: `test_customer_purchase_workflow` posts an order and then reads it back by identifier (`tests/test_e2e.py:16-19`), which can only succeed if the row was committed to the SQLite file and re-queried.

What the database actually enforces differs from what the models declare, and that difference is where integration tests earn their place:

| Constraint | Declared in | Enforced by the database? | Test approach |
|---|---|---|---|
| `NOT NULL` on all 13 columns | `models.py:6-24` | Yes — SQLite rejects a null | Assert through the API; a null cannot arrive because Pydantic already requires every field |
| `UNIQUE` on `users.email` | `models.py:8` | Yes — `ix_users_email` | Assert the `409` sequentially; the concurrent case is a documented race (`6.6.6.6`) |
| `FOREIGN KEY` on `orders.user_id`, `orders.product_id` | `models.py:21-22` | **No** — `PRAGMA foreign_keys = 0` because nothing enables it | Assert that an order with an unknown parent is rejected by the handler's pre-checks (`app.py:51-54`); assert separately that a raw insert bypassing the handler is *accepted*, so a future pragma change is detected |
| `VARCHAR` lengths | `models.py:7-9,14` | **No** — SQLite applies `TEXT` affinity and ignores the length | Assert the Pydantic bounds instead; a length test through the API proves validation, not storage |
| Timestamps | Not declared | Not applicable | No temporal assertion is possible; no table carries a time column |

Practical rules for the database layer, each derived from an observed property of the code:

- **One ephemeral database per session.** `shop.db` is a literal cwd-relative URL (`database.py:4`) that every run appends to; a session-scoped temporary directory, or a substituted engine, is the only way to make a run reproducible.
- **Never assert a global row count.** Accumulated rows already break count-based assertions (`6.6.4.3`); assert on the identifier the test itself created.
- **Treat the append-only store as a fixture, not a resource to clean up.** No handler issues `UPDATE` or `DELETE`, so there is no application path a teardown could use; cleanup must be filesystem-level or engine-level.
- **Expect the second transaction.** Each write handler commits and then calls `db.refresh(...)` (`app.py:29,46,57`), which opens a second short transaction; a test that traces statements must expect both.

#### 6.6.3.4 External Service Mocking

No external service mocking is required, because there is no external service. No application module imports an HTTP client, a message broker, a mail library or a cloud SDK; `httpx==0.28.1` exists in the manifest solely as the transport beneath `TestClient` and is never imported by `app.py`, `database.py`, `models.py`, `schemas.py` or `security.py`.

| External dependency | Used by | Test treatment |
|---|---|---|
| SQLite library (bundled in the base image) | `database.py:4` through the pysqlite driver | Real, never mocked; it is the integration target itself |
| Swagger UI and ReDoc CDN assets (`cdn.jsdelivr.net`) | The `/docs` and `/redoc` pages rendered by FastAPI, in a browser only | Not exercised by pytest; if a browser test ever asserts those pages it requires network access (see `3.4`) |
| Google Fonts stylesheet | `/redoc` page, browser only | Same as above |
| Email validation DNS lookups | `pydantic[email]` | Not a network dependency: `email-validator` is called with deliverability checking disabled, so `EmailStr` validation is offline |

The consequence for the strategy is that the test environment needs no stub server, no recorded fixtures and no contract files, and a suite run needs no network access at all.

#### 6.6.3.5 Test Environment Management

The test environment is the working directory. Every path the application uses is a literal resolved relative to the process: the database URL `sqlite:///./shop.db` (`database.py:4`), `StaticFiles(directory="static")` and `Jinja2Templates(directory="templates")` (`app.py:13-14`). Nothing reads an environment variable — there is no `os.environ` or `getenv` call in any tracked file, and no settings class — so a test environment cannot be pointed elsewhere without changing code or substituting the engine.

**Figure 6.6-2** — Test environment architecture. The left side is the only environment the suite actually runs in; the right side is the shipping image, which also carries the runner and the tests.

```mermaid
flowchart TB
    subgraph HostEnv["Host — developer machine or CI runner"]
        subgraph Venv["Python virtualenv built from requirements.txt"]
            PytestPkg["pytest 8.3.4<br/>anyio 4.16.0 plugin"]
            HttpxPkg["httpx 0.28.1<br/>TestClient transport"]
        end
        subgraph RepoRoot["Repository root used as the working directory"]
            TestModules["tests/test_api.py<br/>tests/test_e2e.py"]
            AppModules["app.py · database.py · models.py<br/>schemas.py · security.py"]
            Assets["templates/index.html<br/>static/app.js"]
            SqliteFile[("shop.db — cwd-relative<br/>created at import, never removed")]
        end
        PytestPkg --> TestModules
        TestModules --> HttpxPkg
        HttpxPkg -->|"ASGI scope, in-process, no socket"| AppModules
        AppModules -->|"session from get_db"| SqliteFile
        AppModules --> Assets
    end
    subgraph Container["Image python:3.12-slim — WORKDIR /app"]
        UvicornProc["uvicorn app:app on :8000<br/>single worker, runs as root"]
        ImageDb[("shop.db in the writable layer<br/>no VOLUME, discarded on replace")]
        ImageTests["tests/ copied by COPY . .<br/>pytest installed from the manifest"]
        UvicornProc --> ImageDb
        ImageTests -.->|"runnable, never run by the image"| UvicornProc
    end
    Absent["Absent from both environments: staging deployment, external service stub,<br/>browser driver, load generator, CI workflow definition"]
    SqliteFile -.-> Absent
    ImageDb -.-> Absent
```

| Environment requirement | Value in this repository | Why it is required |
|---|---|---|
| Interpreter | CPython 3.12 (`python:3.12-slim`; 3.12.3 measured); Starlette `0.46.2` sets the floor at 3.9 | The pinned wheels for `httptools`, `uvloop` and `greenlet` are platform-specific |
| Working directory | Repository root, writable | `app` is importable only from the root, and `shop.db`, `static/` and `templates/` resolve from it |
| Invocation | `python -m pytest` | Bare `pytest` fails collection (`6.6.1.2`) |
| Dependencies | Fresh virtualenv from `requirements.txt` (30 packages resolved) | The manifest pins 7 direct dependencies exactly; transitives float |
| Runtime of one run | 0.65 s for three tests; roughly 1 s including interpreter start | Sets the cost of adding the suite to every commit |
| Network access | Not needed | No outbound call exists in application or test code |
| Disk | One 32,768-byte `shop.db` per working directory, growing per run | The file is never removed by the suite |


### 6.6.4 End-to-End Testing

#### 6.6.4.1 End-to-End Test Scenarios

One end-to-end scenario exists, and it is the strongest test in the repository because it asserts a business outcome rather than a status code: it registers a buyer, logs in, creates a product, orders two units, checks the server-computed total against `99.98`, and reads the order back.

| ID | Scenario | Requests issued | Expected outcome |
|---|---|---|---|
| E2E-01 | Customer purchase journey (existing, `tests/test_e2e.py:7-19`) | `POST /users` → `POST /login` → `POST /products` → `POST /orders` → `GET /orders/{id}` | `201`, `200`, `201`, `201`, `200`; body `total == 99.98` |
| E2E-02 | Duplicate registration is refused | `POST /users` twice with one email | `201` then `409` with `detail: "Email already registered"` |
| E2E-03 | Credential rejection, both branches | `POST /login` with an unknown email, then with a wrong password | `401` with `detail: "Invalid credentials"` in both cases |
| E2E-04 | Order against missing parents | `POST /orders` with an unknown `user_id`, then with an unknown `product_id` | `404 "User not found"`, `404 "Product not found"` |
| E2E-05 | Catalogue browse in a browser | `GET /`, click `#load`, `GET /products` | `200` HTML, then the product JSON rendered into `#output` |
| E2E-06 | Order read-back by an unrelated caller | `POST /orders`, then `GET /orders/{id}` with no credentials | `200` today — the assertion that documents the missing ownership check rather than endorsing it |
| E2E-07 | Order exceeds available stock | `POST /products` with `stock: 1`, then `POST /orders` with `quantity: 2` | `201` today, with `stock` unchanged — pins current behaviour so the change of a fix is visible |

Only E2E-01 is run-repeatable as written, and only because of its unique email (`tests/test_e2e.py:8`). Every other scenario in the table can be written to be repeatable in the same way — generate the identity, then assert only on rows the test itself created.

A scenario worth adding for its diagnostic value rather than its coverage is a health check alongside a failing data route: `GET /health` returns `{"status": "ok"}` with no dependency (`app.py:20-22`), so an end-to-end check that treats `/health` as readiness will pass while every data route fails (recorded in `6.5`).

#### 6.6.4.2 UI Automation Approach

The user interface is too small to justify a framework, and the repository contains none: no `package.json`, no Playwright, Selenium, Cypress, Jest or Vitest configuration, and no test file in JavaScript anywhere.

| UI element | Source | What an automated check can assert |
|---|---|---|
| Page shell | `templates/index.html:1-4` — static HTML5, no Jinja2 expressions, no CSS | `200` with `text/html`, the `<h1>Shop Demo</h1>` heading, the `#load` button and the `#output` element |
| Catalogue action | `static/app.js:1-9` — click handler, `fetch("/products")`, `JSON.stringify` into `#output.textContent` | After a click, `#output` contains the product JSON rather than the initial "Click to load products." |
| Failure path | `static/app.js:6-8` — `if (!response.ok) throw`, caught and written as `Unable to load products: <message>` | Force a `500` on `/products` and assert the error string replaces the placeholder |
| Styling and layout | None | Nothing: there is no stylesheet, so no visual or responsive assertion is meaningful |

The script is classic, non-module JavaScript using `async`/`await`, template literals and `fetch`, so a browser driver needs an engine that supports ES2017 — every current headless browser does. It writes through `textContent` and never `innerHTML`, so no injected script can execute through that path; a browser test asserting that a product named `<img src=x onerror=alert(1)>` renders as literal text is a cheap, meaningful regression guard for the one DOM sink in the system.

The single specification to add, if browser coverage is wanted: start uvicorn on the pinned stack, navigate to `/`, seed one product through the API, click `#load`, assert the JSON appears, then stop the server. It is one test, and it is nightly rather than per-commit because it needs a process, a port and a browser download.

#### 6.6.4.3 Test Data Setup and Teardown

There is no setup and no teardown. No fixture, no `tmp_path`, no `drop_all`, no dependency override, no `try`/`finally` in either module. The suite imports the application, which creates the schema, and leaves every row it writes in place.

**Figure 6.6-3** — Test data flow through the only end-to-end scenario. Registration and login each pay a full PBKDF2 derivation, and every write lands in the same file the next run will read.

```mermaid
flowchart LR
    TestFn["test_customer_purchase_workflow<br/>tests/test_e2e.py:7-19"] --> Email["email = buyer-{uuid4.hex[:8]}@example.com"]
    Email --> Reg["POST /users → 201"]
    Reg --> Hash["hash_password<br/>PBKDF2-SHA256, 120 000 iterations<br/>≈24 ms"]
    Hash --> InsUser["INSERT INTO users<br/>salt$digest, 97 characters"]
    Reg --> Login["POST /login → 200<br/>same plaintext password"]
    Login --> Verify["verify_password<br/>hmac.compare_digest<br/>≈24 ms"]
    InsUser --> Verify
    Login --> Prod["POST /products → 201<br/>49.99, stock 10"]
    Prod --> InsProd["INSERT INTO products"]
    InsProd --> Order["POST /orders → 201<br/>quantity 2"]
    Order --> Total["total = round(49.99 × 2, 2) → 99.98<br/>asserted"]
    Total --> InsOrder["INSERT INTO orders"]
    InsUser --> Db[("shop.db")]
    InsProd --> Db
    InsOrder --> Db
    InsOrder --> Read["GET /orders/{id} → 200<br/>asserted"]
    Read --> Carry[("Rows remain for the next run<br/>no fixture, no teardown")]
    Db --> Carry
```

The consequences are measurable rather than theoretical. After two consecutive suite runs the database contains 2 users, 2 products and 2 orders. A probe module that creates one product and then asserts the catalogue holds exactly one item passes on a fresh database and fails on the second run with `assert 2 == 1`. Any future test written in that style is broken by design.

| Lifecycle phase | Today | Required |
|---|---|---|
| Schema creation | Import side effect of `app.py:11`; no fixture controls it | Explicit fixture that creates the schema on a substituted engine |
| Data creation | Inline literals inside each test | Factory functions with a unique suffix on every unique column (`users.email`) |
| Assertion scope | Endpoint-by-endpoint, mostly by identifier | Keep identifier scope; never assert a global count or the first row of a table |
| Failure diagnosis | Only the assertion diff | Preserve the SQLite file or a row dump on failure for triage |
| Cleanup | None; `shop.db` and its rows survive the run | Delete the database file after the session, or run against an in-memory engine |
| Parallel safety | Not safe — one `shop.db` per working directory | One database per worker (`6.6.6.3`) |

#### 6.6.4.4 Performance Testing Requirements

No performance test, benchmark harness, threshold or load generator exists: there is no `locustfile.py`, no k6 script, no `pytest-benchmark` and no timing assertion anywhere. What the repository does have is a measurable baseline from the same interpreter and the same data path the tests use.

| Measurement | Value | How it was obtained |
|---|---|---|
| `hash_password` | ≈24.5 ms per call | Five timed calls at 120,000 PBKDF2-SHA256 iterations (`security.py:5`) |
| `verify_password` | ≈24.0 ms per call | One timed call against a stored digest (`security.py:11`) |
| `test_customer_purchase_workflow` | 0.13 s | Two derivations plus five in-process requests |
| Full suite | 0.65 s | Three tests, collected and run from the repository root |

The dominant cost is deliberate cryptographic work, not the HTTP layer, which fixes the shape of any performance gate: a `POST /users` or a successful `POST /login` cannot be cheaper than one PBKDF2 derivation, so a threshold tighter than ~30 ms on those operations would fail on a healthy system. Latency figures per route are recorded in `4.8`, and the write-path concurrency limits — SQLite's `busy_timeout` of 5,000 ms, the `QueuePool` of 5 with 10 overflow connections — are recorded in `6.2.6.3` and `6.2.6.4`.

| Check to add | Threshold | Basis |
|---|---|---|
| `GET /health` and `GET /products` latency | p95 ≤ 50 ms at the test corpus size | Data-free and single-index paths; measured in single-digit milliseconds |
| `POST /users` and `POST /login` latency | p95 ≤ 200 ms | One PBKDF2 derivation dominates; leaves headroom for a loaded CI host without inviting flakiness |
| Suite wall clock | ≤ 10 s for the full set | 0.65 s today; a threshold that catches an accidental per-test database rebuild without failing on slow runners |
| Concurrent duplicate registration | 1 × `201`, remainder `409` after the fix; currently `1 × 201`, remainder `500` | The race measured in `6.6.6.6`; a load test is the only way to keep it visible |
| Write throughput under 10 concurrent writers | No 5-second `SQLITE_BUSY` stalls | `busy_timeout = 5000 ms` with `journal_mode = delete`, so a stalled writer surfaces as a 5 s latency spike |

Performance assertions belong in a nightly job rather than the per-commit gate; a wall-clock threshold on a shared CI runner produces exactly the flakiness this suite currently avoids.

#### 6.6.4.5 Cross-Browser Testing Strategy

Cross-browser coverage is not warranted, and the reason is stated by the code rather than by preference. The single page carries no stylesheet, no framework, no bundler and no polyfill (`templates/index.html:1-4`), and the single script uses four constructs — `const`, an arrow function, `async`/`await` and a template literal — that are supported by every browser released since 2017.

| Browser dimension | Risk in this system | Treatment |
|---|---|---|
| Rendering differences | None — no CSS, no fonts, no layout | No visual or screenshot testing |
| JavaScript engine differences | Low — only `const`, arrow functions, `async`/`await` and `fetch` are used; no optional chaining or newer syntax | One automated smoke on a headless Chromium build; no matrix |
| `fetch` and JSON behaviour | Same-origin `GET /products` only, no headers, no credentials, no streaming | Identical in all engines; the failure path (`static/app.js:6-8`) is covered by forcing a `500` |
| Mobile and viewport | The template sets a viewport meta tag and nothing else | Manual check on one mobile viewport, once |
| Absence of transpilation | No toolchain exists to compile beyond ES2017 | Any future syntax newer than ES2017 becomes a real compatibility risk and would require adding a build step, which the repository deliberately does not have |

The practical rule is that browser coverage should grow only when the browser surface does. One Chromium smoke test is proportionate to one page and one script; a Safari, Firefox and Edge matrix against a static page with no styling would consume CI minutes without detecting anything.


### 6.6.5 Security Testing Requirements

#### 6.6.5.1 Security Test Surface

No security test exists, and no security tooling is installed: there is no bandit, pip-audit, safety, OWASP ZAP, DAST scanner or dependency-scanning step anywhere, and no CI in which to run one. The surface to test is nevertheless small, enumerable and entirely inside this repository — a 14-line hashing module, three request models, eight unauthenticated routes and one SQLite file.

| Area | Code under test | Why it belongs in the test suite |
|---|---|---|
| Credential derivation | `security.py:3-14` | The only cryptographic code in the system; a regression silently weakens every stored password |
| Credential decision | `app.py:32-37` | Returns `401` for both failure modes, but at measurably different cost (`≈3 ms` vs `≈27 ms`) |
| Authorisation | `app.py:43-64` | `POST /products`, `POST /orders` and `GET /orders/{order_id}` accept anonymous callers |
| Input handling | `schemas.py:3-16`, all `db.query` predicates | Bound parameters are the only thing preventing SQL injection |
| Output minimisation | `app.py:30,47,58,64` | A `User` returned directly would expose `password_hash` |
| Static mount | `app.py:13`, `static/app.js` | The only filesystem-served path, and the only DOM sink |
| Transport and headers | uvicorn defaults (`Dockerfile:7`) | No security header, no CORS policy, no TLS is configured |

#### 6.6.5.2 Security Test Cases

Each case below is written as an assertion with a stated expectation for the current code, so that it either locks in existing behaviour or fails the day it changes. Results in the last column are measured on the pinned stack.

| ID | Security property | Method | Result on current code |
|---|---|---|---|
| SEC-01 | Hash format and salt freshness | Unit: `hash_password` twice on one password; assert 97-char `salt$digest`, 32-hex salt, differing salts | Holds — format `<32 hex>$<64 hex>`, salts differ per call |
| SEC-02 | Malformed stored hash never raises | Unit: `verify_password(pw, "garbage")`, `"$"`, `"zz$zz"` | Holds — returns `False` via `security.py:13-14`, the module's only uncovered branch |
| SEC-03 | Credential-failure cost is uniform | Integration: time N unknown-email and N wrong-password logins; assert ratio within 1.5× | **Fails** — measured 3.1 ms vs 27.3 ms, an 8.9× enumeration oracle |
| SEC-04 | Registration does not reveal account existence | Integration: assert duplicate email answer matches the login answer's cost profile | **Fails** — the `409` is an immediate answer with no derivation, and duplicates are distinguishable from fresh registrations in time and status |
| SEC-05 | Anonymous writes are rejected | Integration: `POST /products`, `POST /orders` with no credentials, assert `401`/`403` | **Fails** — both return `201` today; the test should assert the intended contract and be marked as a known gap |
| SEC-06 | Orders are not readable by other callers | Integration: create an order as one user, read it with another identity, assert `403` | **Fails** — `GET /orders/1` returns `200` anonymously, and sequential ids make every order enumerable |
| SEC-07 | SQL injection cannot alter schema or data | Integration: post a product named `Robert'); DROP TABLE users;--`, assert `201` and that `users` still answers | Holds — the name is stored verbatim and the table survives, because every predicate is a bound parameter |
| SEC-08 | Path traversal cannot read the database | Integration: `GET /static/../shop.db` | Holds — `404`; `StaticFiles` normalises the path |
| SEC-09 | Credentials never appear in a response | Integration: assert `POST /users` body has exactly `id`, `name`, `email`; assert `/openapi.json` carries no `securitySchemes` | Holds — the handler builds a three-field dict (`app.py:30`) and `securitySchemes` is null |
| SEC-10 | Credentials never appear in an error path | Integration: trigger an unhandled `500` and inspect the response and stderr | Partially holds — the body is plain `Internal Server Error`, but the uvicorn traceback prints the failing statement with bound parameters, which for `users` includes the PBKDF2 digest, never the plaintext (see `6.5`) |
| SEC-11 | No security headers are missing silently | Integration: assert response headers include the intended policy set | **Fails** — `/health` carries only `content-length` and `content-type`; no HSTS, CSP, `X-Content-Type-Options` or `X-Frame-Options` is set |
| SEC-12 | DOM sink cannot execute script | Browser: render a product named `<img src=x onerror=alert(1)>`, assert literal text in `#output` | Holds by construction — `static/app.js:7` assigns `textContent`, never `innerHTML` |
| SEC-13 | Login has no lockout or rate limit | Integration: issue 20 wrong-password attempts, assert the intended throttling response | **Fails** — unlimited attempts are accepted, with a `≈27 ms` derivation paid per attempt |
| SEC-14 | Dependency and image vulnerabilities are known | Tooling: `pip-audit` on `requirements.txt`, image scan on `python:3.12-slim` | Not measurable today — neither tool is installed and no scan has been run |

Cases SEC-03, SEC-04, SEC-05, SEC-06, SEC-11 and SEC-13 fail against the current code by design of the exercise: they encode the contract the system *should* satisfy and mark where it does not. Writing them as normal assertions would make the suite red permanently, so they belong in a quarantine directory with an explicit `xfail(strict=True)` marker and an owner, so that fixing the defect turns the test red until the marker is removed.

#### 6.6.5.3 Handling Test Credentials and Secrets

The suite carries one literal credential — `"StrongPass123"` in `tests/test_e2e.py:9,12` — and no secret material of any kind. The value satisfies the `min_length=8` policy in `schemas.py:6` and is not a production credential; the risk it creates is different and worth stating plainly: a hardcoded password in a test is a pattern that invites copying into a fixture that later points at a real environment, and it appears verbatim in any failure output that echoes a request body.

| Practice | Rule for this repository |
|---|---|
| Credential source | Keep the literal in one module-level constant (or in `conftest.py`) with a comment marking it as test-only, never repeated per test |
| Production secrets | None exist to leak — the repository reads no environment variable and holds no key, token or certificate (`security.py` uses only `os.urandom`) |
| Log exposure | A failing assertion must not print the request body containing the password; assert on status codes and identifiers rather than echoing payloads |
| Generated data | Every registration should use a generated email, as `tests/test_e2e.py:8` already does, so that repeated runs never accumulate a real-looking identity |
| Database artefacts | A `shop.db` retained for triage contains real password digests and email addresses from the run; it must be deleted, never committed, and the repository has no `.gitignore` to enforce that |


### 6.6.6 Test Automation

#### 6.6.6.1 CI/CD Integration

There is no CI/CD of any kind. No `.github/` directory, no workflow file, no `Jenkinsfile`, no `.gitlab-ci.yml`, no `azure-pipelines.yml`, no `Makefile` and no version tag exists in the repository; the git history is two commits. Nothing runs the three tests automatically, and the passing result quoted throughout this section came from a hand-typed `python -m pytest`.

The integration a pipeline needs is small, and each stage below is dictated by an observed property of the code rather than by convention:

| Stage | Command | Required because | Gate |
|---|---|---|---|
| Prepare interpreter | `pip install --no-cache-dir -r requirements.txt` into a virtualenv on CPython 3.12 | Seven exact pins define the stack; transitives float, so the closure is only reproducible per run | Install failure blocks |
| Isolate state | Fresh workspace, or delete `shop.db` before the run | The database is cwd-relative and never cleaned (`database.py:4`, `app.py:11`) | Stale state invalidates results |
| Run the suite | `python -m pytest` executed with the repository root as the working directory | Bare `pytest` fails collection (`6.6.1.2`) | Non-zero exit blocks |
| Measure coverage | `python -m pytest --cov=. --cov-branch --cov-report=xml` once `pytest-cov` is added | The only way to detect the untaken branches listed in `6.6.1.3` | Threshold from `6.6.2.4` |
| Publish results | `--junitxml=reports/junit.xml` plus the coverage XML | Today only terminal output exists; a pipeline has nothing to parse | Retained as build artefact |
| Build the image | `docker build -t shop-demo .` | The image is the only deployable artefact (`Dockerfile:1-7`) | Build failure blocks |
| Smoke the image | `curl -fsS http://localhost:8000/health` after `docker run` | `/health` exists (`app.py:20-22`) but the image declares no `HEALTHCHECK` | Non-`{"status": "ok"}` blocks |

A container-based job can run the suite inside the built image without adding anything: the image already installs pytest from the single manifest and `COPY . .` already places `tests/` under `/app`, which is also the working directory the relative database path and the `static`/`templates` directories resolve from.

#### 6.6.6.2 Automated Test Triggers

No trigger exists today; the suite is invoked by hand, and only from the repository root. The trigger set that matches the cost profile — 0.65 s for the suite, one dependency manifest, one runtime artefact — is:

| Trigger | Suite to run | Rationale |
|---|---|---|
| Pull request or commit to `main` | Full suite plus coverage and the security cases in quarantine | The entire suite costs under a second, so there is no reason to run a subset |
| Change to `requirements.txt` | Full suite, plus resolution of the transitive closure and a dependency audit | Only seven of thirty resolved packages are pinned; a manifest change re-resolves everything |
| Change to `Dockerfile` | Image build, then `/health` smoke | No `HEALTHCHECK` exists, so only a smoke test proves the image starts |
| Nightly schedule | Full suite, browser smoke, performance thresholds, dependency and image scans | Browser and load tests need a process, a port and downloads that do not belong in a per-commit gate |
| Pre-release tag | Everything above plus a manual exploratory pass over the seven paths | No version tag has ever been created, so this is the moment the contract is frozen |

Two trigger conditions must be treated as mandatory rather than optional: a change to `schemas.py` or `app.py` (the API contract), and a change to `security.py` (the credential derivation). Neither is distinguishable today because there is no path-based filtering to hang it on.

#### 6.6.6.3 Parallel Test Execution

The suite is not parallel today, and adding parallelism without a code change would be unsafe rather than merely unnecessary.

| Concern | Today | Required before parallelism |
|---|---|---|
| Runner support | `pytest-xdist` is absent from `requirements.txt` and from the resolved closure | Add the plugin to a development manifest |
| Database isolation | One `shop.db` per working directory, shared by every process (`database.py:4`) | A per-worker database, which requires the hardcoded URL to become configurable or the engine to be substituted |
| Client sharing | One module-level `TestClient` per module, all bound to the same engine and pool | A client fixture scoped per worker |
| Write contention | SQLite serialises writers under `journal_mode = delete`; a blocked writer waits up to 5,000 ms before failing | Either keep writes in one worker or accept a per-worker file |
| Test count | Three tests, 0.65 s total; the slowest is 0.13 s | No performance reason to parallelise at this size |

Parallelism becomes worthwhile only when the operation checklist in `6.6.1.3` is filled in — roughly thirty tests once every status code and every Pydantic bound has a case. At that point `-n auto --dist loadscope` keeps each module's client within one worker, and the per-worker database is the only structural change required.

#### 6.6.6.4 Test Reporting Requirements

Reporting is the terminal summary and nothing else: no JUnit XML, no coverage file, no HTML report, no history retention, and no artefact a machine can consume.

| Artefact | Flag or tool | Consumer | Status today |
|---|---|---|---|
| Terminal summary | default pytest output | Developer reading the console | Present |
| JUnit XML | `--junitxml=reports/junit.xml` | CI UI, trend tracking | Absent |
| Coverage report | `--cov-report=term-missing` and `--cov-report=xml` | Reviewer, threshold gate | Absent — `pytest-cov` not installed |
| Warning summary | default warning summary | Detects dependency drift | Present; one `DeprecationWarning` from `starlette/testclient.py:37` is reported |
| Failure diagnostics | `-ra`, `--tb=short` | Triage | Absent |
| Retained database on failure | manual copy of `shop.db` | Reproducing the failing state | Absent |

One reporting decision follows from the measurement itself: the suite currently emits exactly one warning, from a third-party module. Filtering it to a known baseline (`filterwarnings` in a pytest configuration file) and then adding `-W error::DeprecationWarning` makes any *new* deprecation a failure, which is the only way a two-commit repository with floating transitives notices that `starlette` or `anyio` changed behaviour beneath it.

#### 6.6.6.5 Failed Test Handling

| Failure mode | Behaviour today | Required behaviour |
|---|---|---|
| Assertion failure | Traceback with the diff, exit status 1; rows written by the failing test stay in `shop.db` | Same output plus the JUnit record and the retained database for triage |
| Collection error | The whole run aborts before any test executes — the exact outcome of invoking bare `pytest` (`6.6.1.2`) | Treated as a blocking pipeline failure, never bypassed with `--continue-on-collection-errors` |
| Error inside a handler | The unhandled exception surfaces as a `500` body or, under `TestClient`'s default, as a raised exception in the test | Asserted explicitly: the three error responses in `app.py:27,36,53,54,63` are contract, and anything else reaching the server-error middleware is a defect |
| Server-startup failure | Import of `app.py` raises before collection completes (`StaticFiles` fails if `static/` is missing) | Same, and it must remain a hard failure — a silent skip would hide a broken deployment |
| Flake | No retry, no quarantine, no marker | Quarantine marker with an owner (`6.6.6.6`), never an automatic retry |

The fast-feedback setting for a pull request is `python -m pytest -x -ra --tb=short`, which stops at the first failure and prints a one-line reason per failure; the nightly job drops `-x` so that one broken test does not hide the state of the other layers.

#### 6.6.6.6 Flaky Test Management

No test is currently marked flaky, no retry logic exists, and none of the three tests has been observed to flake when run sequentially. Two real flake sources are nevertheless present in the code and the data design, and both were reproduced.

| Flake source | Symptom | Mitigation |
|---|---|---|
| Cumulative database state | A count-based probe (`assert len(products) == 1`) passes on a fresh database and fails on the second run with `assert 2 == 1` | Assert on identifiers the test created; never assert global counts; wipe the database per session |
| Duplicate-registration race | Eight concurrent identical `POST /users` produced one `201` and seven unhandled `sqlalchemy.exc.IntegrityError` at `app.py:29` (a `500` in HTTP terms) although the sequential second call correctly returns `409` | Keep the `409` assertion sequential; test the race explicitly as a known defect (`6.6.5.2`) rather than allowing it into a general-purpose test |
| Generated-email collision | `uuid.uuid4().hex[:8]` gives 32 bits of entropy per run, so a collision between two runs is possible in principle | Increase to the full hex when the suite grows; retain a unique index assertion so a collision fails loudly |
| Timing assertions | Wall-clock thresholds on a shared runner jitter, and a `≈24 ms` PBKDF2 derivation dominates the authentication paths | Run performance checks nightly with generous margins (`6.6.4.4`), never in the per-commit gate |
| Shared file under parallelism | Two workers writing one `shop.db` contend on SQLite's write lock and can exceed `busy_timeout` | Per-worker database before enabling `pytest-xdist` (`6.6.6.3`) |

The policy that follows: no automatic retries anywhere, because a retry hides exactly the state leakage that already exists in this suite; a quarantine directory for known defects with a strict `xfail` so that a fix is announced by a failure; and the rule that every new test must be run twice in a row successfully before it is merged — the cheapest possible reproduction of the accumulation problem.


### 6.6.7 Quality Metrics and Quality Gates

#### 6.6.7.1 Code Coverage Targets

Coverage is measured nowhere in the repository today; the baseline in `6.6.1.3` exists only because a probe environment added `pytest-cov`. The targets below are expressed per module rather than as a single number, because a single number cannot distinguish the module that holds every security decision from the module that only declares tables.

| Scope | Measured | Target | Failure that the target catches |
|---|---|---|---|
| Statement coverage, all measured modules | 96% | ≥ 95% | Whole-function or whole-handler regressions |
| Branch coverage, all measured modules | 92% | ≥ 95% | The three untaken 404 guards (`app.py:53,54,63`) and the malformed-hash guard (`security.py:13-14`) |
| `security.py` | 83% statement | 100% statement and branch | Any change to hashing or verification that leaves a path unexercised |
| `app.py` operation coverage | 6 of 8 operations touched | 8 of 8, each with success and declared error status | An operation that no test addresses at all — today `GET /` and the `GET /products` success path |
| Error-response coverage | 1 of 4 raised `HTTPException`s asserted | 4 of 4 (`409`, `401`, three `404`s) | An error path silently changing status or detail |

Two coverage anti-goals belong here because the baseline demonstrates both. A high statement number is not evidence: 96% coexists with four genuinely unexercised behaviours. And coverage measured over `tests/` inflates the total — the probe run reported `tests/test_api.py` and `tests/test_e2e.py` at 100%, which says nothing about the application, so any report must scope to the application modules (`--cov=app --cov=security --cov=schemas --cov=database --cov=models`).

#### 6.6.7.2 Test Success Rate Requirements

| Requirement | Value | Current position |
|---|---|---|
| Pass rate for the per-commit gate | 100% of collected tests, zero retries | 3 of 3 pass sequentially on a fresh database |
| Retry allowance | None | No retry mechanism exists |
| Quarantined tests in the gate | At most 5, each with an owner and ≤ 14-day expiry | None quarantined; the known-gap security cases would be the first |
| Collection health | Every module must collect; a collection error fails the build | Bare `pytest` produces two collection errors and runs zero tests |
| Run-to-run determinism | Two consecutive runs must both pass | Holds today only because no test asserts a count (`6.6.4.3`) |
| Repeatability across a fresh workspace | A clean checkout must pass without manual steps | Holds — but only with `python -m pytest` from the root |

The success rate is not the whole signal: the duplicate-registration path is deterministic when called sequentially and produces a `500` under concurrency (`6.6.6.6`), so a 100% pass rate today coexists with a defect that no current test can see.

#### 6.6.7.3 Performance Test Thresholds

Thresholds and their derivation are in `6.6.4.4`; the table here records only the gates and where they are enforced.

| Check | Threshold | Where enforced |
|---|---|---|
| Suite wall clock | ≤ 10 s | Per-commit gate |
| `GET /health`, `GET /products` p95 | ≤ 50 ms | Nightly |
| `POST /users`, `POST /login` p95 | ≤ 200 ms | Nightly |
| Concurrent duplicate registration | Exactly one `201`; no `500` after the fix | Nightly until the race is fixed, then per-commit |
| Per-test cost of a PBKDF2 derivation | ≈24 ms, treated as a floor and never asserted below 20 ms | Test-design rule, not a gate |

#### 6.6.7.4 Quality Gates

| Gate | Criterion | Enforced today | Enforced by (proposed) |
|---|---|---|---|
| Suite passes | `python -m pytest` exits 0 from the repository root | No | CI job |
| Every operation addressed | Eight of eight operations have a success and an error case | No — six touched, error cases largely missing | Review checklist from `6.6.3.2` |
| Coverage floor | ≥ 95% statement and branch over application modules | No | `--cov-fail-under` with `--cov-branch` |
| No new warnings | Zero warnings beyond the recorded Starlette baseline | No | `filterwarnings` plus `-W error::DeprecationWarning` |
| Determinism | Two consecutive runs both pass on a fresh workspace | No | Local rule and CI job that runs the suite twice |
| No new secrets or credentials | No credential literal outside the single documented test constant | No — a literal exists in `tests/test_e2e.py:9,12` | Review plus a secret scanner |
| Image starts | Container serves `/health` with `{"status": "ok"}` | No | Post-build smoke step |
| Known defects quarantined | Each failing security case carries a strict `xfail` with owner and expiry | No | `xfail(strict=True)` in a quarantine module |

The ordering matters: the first gate is free (the suite already passes and costs under a second), the second and third require new tests, and the last requires decisions about behaviour the repository does not currently implement.

#### 6.6.7.5 Documentation Requirements

The repository's documentation of testing is a single line: `README.md` contains only `# PIT_7651` (10 characters). Neither the test command, the working-directory requirement, nor the fact that a bare `pytest` invocation fails is written down anywhere, and no test function in either module carries a docstring — there is not one comment in any Python file in the repository.

| Document | Required content | Where it belongs |
|---|---|---|
| Run instructions | `python -m pytest` from the repository root, the CPython version, and the warning that a bare `pytest` fails collection | `README.md` |
| Layer separation | Which tests are unit, integration, end-to-end and security, and how to select each by marker | `README.md` plus a pytest configuration file |
| Operation traceability | One row per operation of the eight, naming the tests that cover success and error | `README.md` or this section's matrices |
| Known gaps | The quarantined security cases, the stock-increment defect, the duplicate-registration race, with owners | Quarantine module docstrings |
| Test-data policy | Generated identities, one documented credential constant, no committed `shop.db` | `conftest.py` module docstring |
| Environment contract | Working directory, writable filesystem, no network, no environment variables read | `README.md` |

The traceability row is the one that keeps this section honest as the code changes: it is the only artefact that makes "every operation has a test" checkable by a reviewer without reading the suite.


### 6.6.8 Diagram and Table Inventory

#### 6.6.8.1 Required Views and Where They Appear

The three views a testing strategy requires exist in this section, each grounded in measured behaviour rather than in an intended design.

| Required view | Figure | Location | What it establishes |
|---|---|---|---|
| Test execution flow | Figure 6.6-1 | `6.6.1.2` | Why a bare `pytest` or a foreign working directory yields zero tests, what collection creates, and where rows are left behind |
| Test environment architecture | Figure 6.6-2 | `6.6.3.5` | The single host, virtualenv and working directory the suite needs, plus the shipping image that also carries the runner |
| Test data flow | Figure 6.6-3 | `6.6.4.3` | Each write in the only end-to-end scenario, the two PBKDF2 derivations it pays for, and the rows it leaves for the next run |

#### 6.6.8.2 Table and Cross-Reference Index

Two matrices are referenced by number from later sub-sections; both sit in `6.6.1.3`, and the rest of the section's tables are identified by their sub-section.

| Reference used in text | Sub-section | Contents |
|---|---|---|
| Table 6.6-2 | `6.6.1.3` | Measured statement and branch coverage per module, and the uncovered line numbers |
| Table 6.6-3 | `6.6.1.3` | The eight operations and the behaviour that no test asserts for each |
| Test strategy matrix | `6.6.1.3` | Layer, what exists, what is missing, and the gate that should hold it |

#### 6.6.8.3 Prompt Coverage Map

Every element the testing strategy requires is answered in one place, which keeps the section auditable against its own scope.

| Requirement | Answered in |
|---|---|
| Testing frameworks, tools and versions | `6.6.2.1` |
| Test organization, mocking, coverage requirements, naming, test data | `6.6.2.2` – `6.6.2.6` |
| Service integration, API strategy, database integration, external mocking, environment | `6.6.3.1` – `6.6.3.5` |
| E2E scenarios, UI automation, setup/teardown, performance, cross-browser | `6.6.4.1` – `6.6.4.5` |
| Security testing requirements and test credentials | `6.6.5.1` – `6.6.5.3` |
| CI/CD, triggers, parallel execution, reporting, failures, flakes | `6.6.6.1` – `6.6.6.6` |
| Coverage targets, success rate, performance thresholds, gates, documentation | `6.6.7.1` – `6.6.7.5` |


### 6.6.9 References

- `tests/test_api.py` — the two module-level tests (`test_health`, `test_product_validation`), the module-level `client = TestClient(app)` at line 4, the exact-body health assertion at lines 6-7, and the status-only `422` assertion at lines 9-11 that deliberately ignores the validation-error body.
- `tests/test_e2e.py` — `test_customer_purchase_workflow` at lines 7-19: the generated buyer email, the register/login/product/order/read-back sequence, the `total == 99.98` assertion, and the absence of any fixture or teardown.
- `tests/` — the folder contained exactly two test modules and no `conftest.py`, `__init__.py`, pytest configuration, fixtures or shared helpers; the basis for the organization and isolation findings in `6.6.2.2` and `6.6.4.3`.
- `app.py` — the eight handlers exercised by the suite, the import-time `create_all` at line 11 that makes collection a side effect, the `StaticFiles` and `Jinja2Templates` paths at lines 13-14, the raised `HTTPException`s at lines 27, 36, 53, 54 and 63 that define the untested error contract, and the `add`/`commit`/`refresh` writes at lines 29, 46 and 57.
- `database.py` — the literal `sqlite:///./shop.db` URL and `check_same_thread=False` at line 4, and the `get_db` generator at lines 8-13 that is the only dependency-injection seam available to a test.
- `models.py` — the `UNIQUE` email index at line 8 and the declared-but-unenforced foreign keys at lines 21-22, which determine what database integration tests can and cannot assert.
- `schemas.py` — every validation bound (`min_length`, `max_length`, `gt`, `ge`) that a parametrised unit or API test must cover.
- `security.py` — `hash_password` and `verify_password` at lines 3-14, the 120,000-iteration PBKDF2 derivation that sets the authentication latency floor, and the `except (ValueError, TypeError)` at lines 13-14 that is the module's only uncovered branch.
- `requirements.txt` — `pytest==8.3.4` and `httpx==0.28.1` in the single production manifest, and the absence of `pytest-cov`, `pytest-xdist`, `hypothesis`, `schemathesis` and any scanner.
- `Dockerfile` — `python:3.12-slim`, the pip layer at line 4 that installs the runner, and `COPY . .` at line 5 which places `tests/` in the shipped image with no `.dockerignore`.
- `README.md` — the entire documentation of the project (`# PIT_7651`), establishing the documentation gap in `6.6.7.5`.
- `static/app.js` — the single click handler, the same-origin `fetch("/products")`, the `textContent` sink and the `Unable to load products:` failure path that a browser smoke test would assert.
- `templates/index.html` — the four-line page with `#load` and `#output`, no stylesheet and no Jinja2 expressions, which bounds what UI automation can check.
- `static/` — the mounted asset directory (`app.py:13`) containing one script and nothing else.
- Technical Specification section `3.4` Third-Party Services — the browser-side CDN assets referenced by `/docs` and `/redoc`, cited in `6.6.3.4` as the only external network dependency and the reason it stays out of the suite.
- Technical Specification section `3.6` Development & Deployment — the documented absence of CI, linters, type checkers and coverage tooling, and the manifest ordering in the `Dockerfile`, referenced rather than restated.
- Technical Specification section `4.8` Timing and SLA Considerations — per-route latency figures, used as the reference point for the thresholds in `6.6.4.4`.
- Technical Specification section `6.2` Database Design — the measured SQLite settings (`journal_mode`, `foreign_keys`, `busy_timeout`, pool sizing) that explain the write-contention and constraint findings in `6.6.3.3` and `6.6.6.3`.
- Technical Specification section `6.5` Monitoring and Observability — the recorded behaviour that a unified `500` is the only failure signal and that uvicorn tracebacks print bound parameters but never plaintext passwords, cited in `6.6.5.2`.

All quantitative statements in this section were established by executing the repository's own code: the suite was run in an isolated copy under a virtual environment built from `requirements.txt` on CPython 3.12.3, coverage was measured by adding `pytest-cov` to that probe environment only, and the security and concurrency probes were driven through the same `TestClient` the suite uses. No web sources were consulted; every claim rests on the files and folders listed above.


# 7. User Interface Design

## 7.1 Core UI Technologies

The repository does define a user interface, so this section applies. That interface is a single static HTML page with one button and one output region, driven by one vanilla-JavaScript file. It is delivered by the same FastAPI process that serves the JSON API, with no CSS, no build step and no client framework. Two files constitute the entire UI: `templates/index.html` (5 lines) and `static/app.js` (9 lines).

**Table 7.1-1 — Technologies the UI is built from.**

| Technology | Version / level | Role in the UI | Evidence |
|---|---|---|---|
| HTML5 | Living standard markup, static document | The page shell: title, heading, description, one button, one `<pre>` output region | `templates/index.html:1-4` |
| Vanilla JavaScript | Classic (non-module) script, ES2017 features (`async`/`await`, template literals) | The only client-side behaviour: one click handler that fetches `/products` and writes the response into the page | `static/app.js:1-9` |
| Jinja2 | 3.1.5 (pinned) | Template environment registered at startup; loads `index.html` for `GET /` | `app.py:14,18`; `requirements.txt:5` |
| FastAPI `Jinja2Templates` | fastapi 0.115.12 | Wraps Jinja2 into a Starlette `TemplateResponse` renderer | `app.py:4,14` |
| Starlette `StaticFiles` | starlette 0.46.2 (transitive of fastapi 0.115.12) | Mounts `static/` at `/static` so the browser can load `app.js` | `app.py:13` |
| `HTMLResponse` | fastapi 0.115.12 | Declares the media type of the page route | `app.py:16` |
| uvicorn | 0.34.0 (pinned) | Serves both the page and the asset over HTTP on port 8000 | `Dockerfile:7` |
| Browser user-agent styles | Browser default | The only styling in effect — the project ships no stylesheet | absence of any `.css` file or `class=`/`style=` attribute anywhere in the repository |

**Rendering model.** The page is server-rendered once and never hydrated. `GET /` (`app.py:16-18`) reads `templates/index.html` through the Jinja2 environment and returns it as `text/html`. The template contains no Jinja expression, block, filter or comment — no `{{ }}` and no `{% %}` — so the engine performs file loading only: the response body is byte-identical to the file on disk (measured at 390 bytes, compared byte-for-byte with `templates/index.html`). The `{"request": request}` context passed at `app.py:18` is therefore unused by the markup and exists solely to satisfy `TemplateResponse`.

All product data reaches the browser through a second, separate request issued by the script after the page has loaded (`static/app.js:5`). There is no server-side data binding, no template loop over products, and no inline JSON embedded in the page.

```mermaid
flowchart LR
    subgraph Browser["Browser"]
        PageN["index.html document"]
        ScriptN["app.js classic script"]
        DomN["DOM: #load button, #output pre"]
    end
    subgraph Process["uvicorn app:app on port 8000"]
        RouteN["GET / handler<br/>app.py:16-18"]
        JinjaN["Jinja2Templates<br/>directory=templates"]
        MountN["StaticFiles mount<br/>path /static"]
        ApiN["GET /products handler<br/>app.py:39-41"]
        DbN[("shop.db")]
    end

    PageN -->|"GET / on first navigation"| RouteN
    RouteN -->|"reads index.html"| JinjaN
    JinjaN -->|"text/html, 390 bytes, no substitution"| PageN
    PageN -->|"script src=/static/app.js"| MountN
    MountN -->|"text/javascript plus ETag"| ScriptN
    ScriptN -->|"binds click listener at load"| DomN
    ScriptN -->|"fetch GET /products same origin"| ApiN
    ApiN -->|"SELECT products ORDER BY id"| DbN
    ApiN -->|"application/json array"| ScriptN
```

**Response characteristics of the two UI resources.** Measured against the pinned stack in-process.

**Table 7.1-2 — What the browser receives for each UI resource.**

| Resource | Status and media type | Validators and caching | Applies to |
|---|---|---|---|
| `GET /` | `200 text/html; charset=utf-8`, 390 bytes | `content-length` and `content-type` only — no `Cache-Control`, no `ETag`, no `Last-Modified` | `templates/index.html` via `app.py:16-18` |
| `GET /static/app.js` | `200 text/javascript; charset=utf-8` | `ETag` (`"d9a2e0ec1e3f1bc899b499040c512043"` for the current file) and `Last-Modified` supplied by `StaticFiles`; no `Cache-Control` | `static/app.js` via the mount at `app.py:13` |

**Deliberately absent from the client stack.** Each absence below is established by searching every file in the repository, not by sampling:

- **No stylesheet and no styling framework.** No `.css` file exists, `templates/index.html` contains no `<style>` element and no `<link>` element, and no element carries `class` or `style`. No Tailwind, Bootstrap, Pico, normalize or CSS-in-JS package appears in `requirements.txt`.
- **No client framework and no build step.** No `package.json`, lockfile, bundler, transpiler, minifier or module system exists; `static/app.js` is served to the browser exactly as committed, with no `import` or `export`.
- **No third-party JavaScript library for the application page.** The only external script reference in the repository is the framework-generated Swagger UI bundle on FastAPI's own `/docs` page, which the project does not author and does not link from `index.html`.
- **No image, icon, font or favicon asset.** The repository contains no binary or font file, and the page declares no icon link; a browser's automatic `GET /favicon.ico` returns `404` (measured).
- **No client-side state or persistence.** `static/app.js` never touches `localStorage`, `sessionStorage`, `document.cookie`, IndexedDB or `XMLHttpRequest`; the page's only state is the text content of one `<pre>` element.
- **No client-side templating or rendering library.** Output is produced by `JSON.stringify(payload, null, 2)` (`static/app.js:7`), so the rendered markup is a single preformatted text node rather than DOM built from a template.
- **No UI test coverage.** Neither test module requests `GET /` or exercises the script; `tests/test_api.py` and `tests/test_e2e.py` call only `/health`, `/products`, `/users`, `/login`, `/orders` and `/orders/{id}`. The UI has no automated verification of any kind.


## 7.2 UI Use Cases

The UI supports exactly one use case: viewing the product catalogue as raw JSON. Every other capability in the system — registration, login, product creation, order placement, order lookup — exists only as an HTTP endpoint with no UI affordance. That asymmetry is the defining property of the interface and is documented below as two lists: what the page does, and what the API offers without a screen.

### 7.2.1 Implemented UI Use Case

**Table 7.2-1 — UC-UI-1, load and display the product catalogue.**

| Attribute | Detail |
|---|---|
| Identifier | UC-UI-1 |
| Name | Load and display the product catalogue |
| Primary actor | Any visitor with a browser; no identity, account or credential is involved |
| Goal | See the current contents of the `products` table |
| Trigger | A click on the button labelled "Load products" (`templates/index.html:4`, `static/app.js:1`) |
| Preconditions | `GET /` returned the page and `GET /static/app.js` returned the script; the process is reachable at the same origin |
| Main success flow | The handler writes `Loading...` into `#output`; issues `fetch("/products")`; receives `200` with a JSON array; writes `JSON.stringify(payload, null, 2)` into `#output` (`static/app.js:2-7`) |
| Alternative flow — empty catalogue | `GET /products` returns `200` with the literal body `[]`, so the output region displays `[]` with no explanatory text (measured) |
| Alternative flow — failure | A non-2xx status throws `Error("HTTP <status>")`, and the output region displays `Unable to load products: HTTP <status>` (`static/app.js:6,8`); a network or JSON-parse failure displays the same prefix with the runtime message |
| Postconditions | The output region holds indented JSON text; no server row is created, changed or deleted; no client state is retained beyond that text |
| Repeatability | Idempotent and unlimited: the button stays enabled during and after the request, so a second click re-issues the same read |
| Evidence | `templates/index.html:4`, `static/app.js:1-9`, `app.py:39-41` |

### 7.2.2 Flow of the Implemented Use Case

```mermaid
flowchart TD
    Land(["Visitor opens /"]) --> Shell["Page renders: h1, description,<br/>button, pre placeholder"]
    Shell --> Click{"Button clicked?"}
    Click -->|"no"| Idle["pre keeps initial text<br/>Click to load products."]
    Click -->|"yes"| Loading["pre textContent = Loading..."]
    Loading --> Fetch["fetch GET /products, same origin,<br/>no headers, no credentials"]
    Fetch --> Ok{"response.ok"}
    Ok -->|"false"| Fail["pre textContent =<br/>Unable to load products: HTTP status"]
    Ok -->|"true"| Parse["await response.json"]
    Parse -->|"parse error"| Fail
    Parse -->|"array of products"| Render["pre textContent =<br/>JSON.stringify payload, null, 2"]
    Render --> Done(["Catalogue visible as JSON text"])
    Fail --> Done
    Done -.->|"button still enabled"| Click
```

### 7.2.3 Capabilities Without a UI Use Case

Each row of the table below is a working capability that a user can reach only with an HTTP client, an interactive API console or a script. None of them appears in `templates/index.html`, and none is called from `static/app.js`.

**Table 7.2-2 — Backend capabilities and their UI exposure.**

| Capability | Route | UI affordance | Why it matters to the interface |
|---|---|---|---|
| Register an account | `POST /users` (`app.py:24-30`) | None | No form, no field, no navigation path exists; registration is API-only |
| Log in | `POST /login` (`app.py:32-37`) | None | The page has no credential input and stores nothing, consistent with the server issuing no session |
| Create a product | `POST /products` (`app.py:43-47`) | None | The catalogue the page displays cannot be populated from the page |
| Place an order | `POST /orders` (`app.py:49-58`) | None | There is no cart, quantity control, product picker or submit action |
| Read an order | `GET /orders/{order_id}` (`app.py:60-64`) | None | No order lookup field and no order view |
| Health probe | `GET /health` (`app.py:20-22`) | Not applicable | Operation surface, reached by monitoring rather than by a person |
| Browse the API contract | `/docs`, `/redoc`, `/openapi.json` | Unlinked | Framework-generated screens exist and respond `200` (measured), but `index.html` never links to them |

The practical consequence is that the only interactive path a person can take without an HTTP client is the read in UC-UI-1. Every write in the system is performed outside the UI, which is why the interface requires no authentication, no CSRF handling and no optimistic-update or conflict handling.

### 7.2.4 Out-of-Scope Use Cases Implied by the Domain

The following use cases are conventional for a shop interface and are absent by construction rather than by oversight of detail: sign-up and sign-in screens, product detail, search and filtering, cart and quantity selection, checkout and order confirmation, order history, and any administrative catalogue screen. No route, template, script function or DOM element exists for any of them, and no placeholder text in `templates/index.html` anticipates them — the page's descriptive paragraph (`templates/index.html:3`, "Sample application for Proactive Insights Testing validation.") states the harness purpose instead.


## 7.3 UI / Backend Interaction Boundaries

The UI and the backend are separated by a strict, narrow boundary: the server delivers a fixed document and a fixed script, and the browser thereafter makes exactly one kind of data request — a same-origin, unparameterised, credential-free `GET /products`. The boundary is read-only in the browser-to-server direction, so it carries none of the concerns a state-changing UI would carry.

### 7.3.1 Boundary Crossings

**Table 7.3-1 — Every request the UI makes, and every response it consumes.**

| # | Request | Initiated by | Sent with | Response consumed | Failure handling |
|---|---|---|---|---|---|
| 1 | `GET /` | Browser navigation | Default browser headers; no credentials | Full HTML document (`templates/index.html`) | No UI path — a non-2xx or 500 shows the browser's own error page, because the script is delivered by a separate request |
| 2 | `GET /static/app.js` | `<script src="/static/app.js">` (`templates/index.html:4`) | `If-None-Match` / `If-Modified-Since` once cached | Classic script, executed immediately | No UI path — if the asset fails, the button remains inert because no listener is ever bound |
| 3 | `GET /products` | Click on `#load` (`static/app.js:1,5`) | No headers, no `credentials`, no abort signal, no timeout, no query string | JSON array of product rows | Caught in a single `catch`; the message replaces the output text (`static/app.js:8`) |
| 4 | `GET /favicon.ico` | Browser's automatic page-decoration request | Browser defaults | `404` (measured) | None — the failure is invisible outside the developer console |

No other request originates from the UI. There is no form submission, no `POST`, `PUT`, `PATCH` or `DELETE`, no `XMLHttpRequest`, no WebSocket, no server-sent event, no beacon, and no navigation initiated from script.

### 7.3.2 Contract Properties of the Boundary

**Table 7.3-2 — Properties the boundary holds, with their effect on the UI.**

| Property | Reality in the code | Effect on the interface |
|---|---|---|
| Origin | `fetch("/products")` uses a root-relative URL (`static/app.js:5`), so the call always targets the origin that served the page | No CORS configuration is needed; the request never triggers a preflight (`OPTIONS /products` answers `405` with `Allow: GET`, measured) |
| Authentication | No `Authorization` header, no cookie, no token; the request carries no `credentials` option | The page can neither act as nor identify a user; it can only read public data, consistent with the server issuing no session |
| CSRF exposure | No cookie is set by any route and no state-changing request is made from the browser | No CSRF token, `SameSite` policy or double-submit mechanism is required for this boundary |
| Payload direction | Requests carry no body at all | No serialisation contract exists on the outbound side; the UI never constructs JSON |
| Pagination and filtering | No query parameters are appended (`static/app.js:5`) | The UI always receives the entire catalogue from an unpaginated `GET /products` (`app.py:39-41`); response size grows with table size and the page has no control to narrow it |
| Content negotiation | The script accepts whatever `content-type` returns and calls `response.json()` unconditionally (`static/app.js:7`) | An intermediary or proxy that answers with HTML (for example a login portal or error page) surfaces as a JSON-parse failure rendered as `Unable to load products: <parse message>` |
| Error transport | Data-route failures arrive as non-2xx statuses with FastAPI's JSON `{"detail": ...}` body | The UI reads only `response.status`; the server's `detail` text is never displayed, so the user never sees the server's wording |
| Missing resources | Unknown paths return `404 application/json {"detail":"Not Found"}` (measured) | There is no HTML 404 screen; a mistyped URL leaves the application's interface entirely |
| Cache semantics | Neither resource sets `Cache-Control`; the asset carries `ETag`/`Last-Modified` | The script may be revalidated on each load; the page itself is re-fetched in full each navigation |

### 7.3.3 Rendering Boundary

The server and the script never share a rendering responsibility for the same node. The server owns the document; the script owns only the text of `#output`.

- **Server → DOM.** The only markup the browser parses is the delivered document. No server response other than the document is inserted into the DOM: the JSON payload is never assigned to `innerHTML`, never used to build elements, and never placed in an attribute.
- **Script → DOM.** All three writes go through `textContent` (`static/app.js:3,7,8`): the literal `Loading...`, the stringified payload, and the failure message. Because `textContent` produces text nodes, product names or error strings containing `<`, `>` or `&` are displayed literally and cannot execute or restyle the page.
- **Data → display.** The transformation is mechanical: `JSON.stringify(payload, null, 2)` indents by two spaces and preserves the server's field order. The UI applies no formatting, no locale, no currency symbol, no sorting beyond the server's `ORDER BY id`, and no field selection.

### 7.3.4 Interaction Sequence Across the Boundary

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as app.py routes
    participant T as templates/index.html
    participant M as /static mount
    participant D as shop.db

    B->>A: GET /
    A->>T: read document
    T-->>A: 390 bytes, no Jinja substitution
    A-->>B: 200 text/html, no Cache-Control
    B->>M: GET /static/app.js
    M-->>B: 200 text/javascript with ETag
    B->>B: bind click listener to #load, no other work at load time
    Note over B: nothing is fetched until the visitor clicks
    B->>A: click, then fetch GET /products, no headers or credentials
    A->>D: SELECT products ORDER BY id
    D-->>A: rows or empty result
    A-->>B: 200 application/json array, no envelope and no metadata
    alt response.ok
        B->>B: #output.textContent = indented JSON
    else non-2xx or parse failure
        B->>B: #output.textContent = Unable to load products: message
    end
    Note over B,A: no POST, no cookie, no token and no client-side state is involved
```

### 7.3.5 Boundary Limits Worth Recording

- **No request cancellation or timeout.** If the server stalls, the output region stays on `Loading...` indefinitely; nothing aborts the request or reports elapsed time.
- **No retry and no deduplication.** Repeated clicks dispatch independent concurrent requests, and whichever completes last determines the text shown.
- **No offline or degraded mode.** No service worker, no cached payload and no fallback content exist; the initial placeholder text ("Click to load products.") is the only pre-interaction content.
- **No observability on the client.** The `catch` block neither logs to the console nor reports anywhere (`static/app.js:8`), so a failed load leaves no trace beyond the on-screen sentence.
- **No capability discovery.** The page never requests `/openapi.json` and never mentions `/docs`, so the API's other operations are undiscoverable from the interface.


## 7.4 UI Schemas

Two schemas govern this interface: the DOM contract that binds the document to the script, and the JSON payload schema that the script renders. Neither is declared in a formal schema language — the DOM contract exists as two matching string literals, and the payload schema is whatever SQLAlchemy's ORM serialisation produces for the `Product` model.

### 7.4.1 DOM Contract Schema

The page and the script are coupled by exactly two element identifiers. They are the whole interface between `templates/index.html` and `static/app.js`, and neither is validated or asserted anywhere at runtime.

**Table 7.4-1 — The DOM contract.**

| Identifier | Element | Declared at | Consumed at | Initial content | Writes performed by the script |
|---|---|---|---|---|---|
| `load` | `<button>` | `templates/index.html:4` | `static/app.js:1` (`addEventListener("click", ...)`) | Label text "Load products" | None — the script attaches a listener and never changes the element |
| `output` | `<pre>` | `templates/index.html:4` | `static/app.js:2` (`getElementById`), written at lines 3, 7, 8 | "Click to load products." | `Loading...`; indented JSON of the catalogue; `Unable to load products: <message>` |

```text
document
└── html[lang="en"]
    ├── head
    │   ├── meta[charset="utf-8"]
    │   ├── meta[name="viewport"][content="width=device-width,initial-scale=1"]
    │   └── title .................. "Shop Demo"
    └── body
        ├── h1 ...................... "Shop Demo"
        ├── p ....................... "Sample application for Proactive Insights Testing validation."
        ├── button#load ............. "Load products"   <- interaction trigger
        ├── pre#output .............. "Click to load products."  <- render target
        └── script[src="/static/app.js"]
```

The contract is unguarded: `static/app.js:1` calls `addEventListener` on the result of `getElementById("load")` without a null check, so if the markup were changed to omit or rename that id, the script would throw during page load and the handler would never be bound. Likewise, `output` is resolved inside the handler (`static/app.js:2`), so a missing id fails at click time with a `TypeError` that the handler's own `catch` never sees, because the lookup precedes the `try` block.

### 7.4.2 Catalogue Payload Schema

The script consumes one shape and no other: a top-level JSON array of product objects. There is no envelope object, no pagination block, no total count, no metadata and no error schema on the success path.

**Measured payload** after two products were created through `POST /products`:

```json
[{"name":"Test Keyboard","price":49.99,"stock":10,"id":1},{"name":"Desk Mat","price":12.5,"stock":0,"id":2}]
```

**Table 7.4-2 — Fields the UI renders, as delivered by `GET /products`.**

| Field | JSON type | Source column | Constraint enforced on write | How the UI presents it |
|---|---|---|---|---|
| `name` | string | `products.name` (`String(120)`, not null) | 2–120 characters (`schemas.py:9`) | Verbatim, inside the JSON text |
| `price` | number | `products.price` (`Float`, not null) | Greater than 0 (`schemas.py:10`) | Raw JSON number — `12.5` renders as `12.5`, with no currency symbol and no fixed two-decimal formatting |
| `stock` | number | `products.stock` (`Integer`, not null, default 0) | Greater than or equal to 0 (`schemas.py:11`) | Verbatim; no availability label or low-stock indication |
| `id` | number | `products.id` (primary key, indexed) | Assigned by the database | Verbatim, though it means nothing to a shopper |

The field order shown above is the serialisation order the browser receives: `name`, `price`, `stock`, then `id`. `JSON.stringify` preserves that order, so the rendered text repeats it for every row.

**Empty result.** An empty catalogue serialises as the literal `[]` (measured), which the page displays as the two characters `[]`. There is no empty-state message, illustration or call to action.

**Schema governance.** Because `GET /products` declares no `response_model` (`app.py:39-41`), the payload is the ORM instance's attribute dictionary rather than a declared contract. The UI is therefore implicitly coupled to the `Product` column set in `models.py`: adding a column to that model changes what the page displays with no change to `templates/index.html` or `static/app.js`, and removing or renaming one breaks nothing visibly because the script treats the payload as opaque JSON. This is the same whole-row serialisation that section 6.4.4.3 records as a latent disclosure risk on the order routes; here it carries no sensitive data because the catalogue is public.

### 7.4.3 State and Message Schema

The output region is the only mutable UI surface, and its entire value is drawn from a three-branch text schema. Each branch is a plain string, with no markup, no iconography and no styling distinction.

**Table 7.4-3 — Possible contents of `#output`.**

| State | Text written | Produced at | Reversible by |
|---|---|---|---|
| Initial | `Click to load products.` | Static markup, `templates/index.html:4` | First click only; never restored |
| Loading | `Loading...` | `static/app.js:3` | Completion of the in-flight request |
| Success | `JSON.stringify(payload, null, 2)` — `[]` when empty | `static/app.js:7` | A subsequent click |
| Failure | `Unable to load products: <error.message>`, where the message is `HTTP <status>` for a non-2xx response or the runtime message for a network or parse error | `static/app.js:6,8` | A subsequent click, because the button stays enabled |

```mermaid
stateDiagram-v2
    [*] --> Initial: page rendered
    Initial --> Loading: click, listener writes Loading...
    Loading --> Success: response.ok and JSON parsed
    Loading --> Failure: non-2xx, network error or parse error
    Success --> Loading: click again
    Failure --> Loading: click again
    note right of Failure
        Message is the only signal: no colour, icon,
        console log or server detail text
    end note
```

### 7.4.4 Absent Schemas

For completeness, the interface declares none of the following, and no file in the repository defines them: a stylesheet or design-token schema, a component or layout schema, a route or client-side router schema, a form or field-validation schema, an accessibility annotation schema (`aria-*`, `role`), and a client-side state or store schema. The document is a flat succession of six visible elements with no nesting beyond `body`, which is why no structural schema beyond the tree in 7.4.1 is needed.


## 7.5 Screens Required

The system requires one screen. It is served at the application root, it is the only document the repository authors, and it doubles as the landing page and the only working view.

### 7.5.1 Screen Inventory

**Table 7.5-1 — Screens and their implementation.**

| Screen ID | Name | Route | Source | Purpose | States implemented | Evidence |
|---|---|---|---|---|---|---|
| SCR-01 | Shop Demo — catalogue probe | `GET /` | `templates/index.html`, driven by `static/app.js` | Present the product catalogue as indented JSON on demand | Initial, loading, success, failure (all inside one `<pre>`) | `app.py:16-18`, `templates/index.html:1-4`, `static/app.js:1-9` |

There are no other screens: no secondary pages, no modals, no drawers, no wizards, no error page, no loading skeleton page and no print or export view. A request for an unknown path returns JSON rather than a page (`404 application/json {"detail":"Not Found"}`, measured), and a missing template directory produces a plain-text `500` at render time rather than an error screen.

### 7.5.2 Layout of SCR-01

The document is a single vertical flow of six visible elements with no wrapper, grid, column or navigation region. The wireframe below reflects the element order in `templates/index.html:2-4`.

```text
+----------------------------------------------------------------+
| <title> Shop Demo                                   (tab label) |
+----------------------------------------------------------------+
|                                                                |
|  Shop Demo                                  <- h1              |
|                                                                |
|  Sample application for Proactive Insights Testing             |
|  validation.                                <- p               |
|                                                                |
|  [ Load products ]                          <- button#load      |
|                                                                |
|  +----------------------------------------------------------+  |
|  | Click to load products.                  <- pre#output    |  |
|  |  (replaced by "Loading...", then by the indented JSON,    |  |
|  |   or by "Unable to load products: <message>")             |  |
|  +----------------------------------------------------------+  |
|                                                                |
+----------------------------------------------------------------+
```

The output region is the dominant element after the first click, because it holds the entire payload. No element constrains its height, scrolls independently or wraps the JSON; there is no footer, sidebar, header bar or breadcrumb.

### 7.5.3 Screen States

**Table 7.5-2 — The four states of SCR-01, as a reviewer would see them.**

| State | What the visitor sees | What caused it | Server interaction involved |
|---|---|---|---|
| Initial | Heading, description, enabled button, `<pre>` reading `Click to load products.` | Page load; the script has bound its listener but issued no request | `GET /` and `GET /static/app.js` only |
| Loading | Same page with `<pre>` reading `Loading...` | Click; the write at `static/app.js:3` happens before the fetch resolves | `GET /products` in flight |
| Success | `<pre>` filled with two-space-indented JSON, or `[]` for an empty catalogue | `response.ok` true and the body parsed | `GET /products` returned 200 |
| Failure | `<pre>` reading `Unable to load products: HTTP 500` (or another message) | Non-2xx status, network error or JSON-parse failure | `GET /products` failed |

All four states share one visual treatment: plain text in a monospaced block, with no colour, badge, spinner or icon distinguishing success from failure.

### 7.5.4 Framework-Provided Screens

FastAPI registers three documentation surfaces automatically on the `app` object created at `app.py:12`. They are reachable and return `200` (measured), but the repository neither authors, styles nor links them, and `templates/index.html` contains no reference to any of them.

**Table 7.5-3 — Screens the framework adds, outside the project's UI.**

| Screen | Route | Notes |
|---|---|---|
| Swagger UI | `GET /docs` | Framework-generated HTML (937 bytes measured) that loads `swagger-ui-dist@5` from `cdn.jsdelivr.net`; performs no API call from the page itself |
| ReDoc | `GET /redoc` | Framework-generated alternative renderer of the same contract |
| OpenAPI description | `GET /openapi.json` | Machine-readable contract listing the seven paths: `/`, `/health`, `/users`, `/login`, `/products`, `/orders`, `/orders/{order_id}` |

These are the only screens through which a person can exercise the write operations, and they are discovery-driven: nothing in the authored UI points a visitor to them.

### 7.5.5 Screens the Endpoints Imply but Do Not Have

If the interface were to reflect the operations the service already exposes, five screens would be required. None exists; the list is recorded so the gap is explicit and traceable to the routes that motivate it.

**Table 7.5-4 — Missing screens mapped to the operations they would serve.**

| Missing screen | Would serve | Currently reachable only via |
|---|---|---|
| Registration form | `POST /users` — `name`, `email`, `password` with the bounds in `schemas.py:3-6` | HTTP client or `/docs` |
| Login form | `POST /login` | HTTP client or `/docs` |
| Product administration form | `POST /products` — `name`, `price`, `stock` | HTTP client or `/docs` |
| Order form | `POST /orders` — `user_id`, `product_id`, `quantity` | HTTP client or `/docs` |
| Order confirmation / lookup | `GET /orders/{order_id}` | HTTP client or `/docs` |

Building any of them would cross a boundary this UI deliberately does not cross: every one of those routes is anonymous (no route resolves a caller identity — see 6.4.2 and 6.4.3), so a form that submitted to them would present a write capability to any visitor. The absence of auth screens is therefore consistent with the server, not an incomplete corner of it.


## 7.6 User Interactions

One interaction exists. The page binds a single click listener at load (`static/app.js:1`) and performs no other work until that listener fires, so the interface is inert until the visitor acts.

### 7.6.1 The Interaction

**Table 7.6-1 — INT-01, activate "Load products".**

| Aspect | Detail |
|---|---|
| Control | `<button id="load">Load products</button>` (`templates/index.html:4`) — a native button element |
| Trigger | Primary mouse click; keyboard activation with <kbd>Enter</kbd> or <kbd>Space</kbd> while the button has focus; assistive-technology activation, because the native element exposes a button role and an accessible name from its label text ("Load products") |
| Handler | Anonymous `async` arrow function registered once per page load (`static/app.js:1-9`) |
| Immediate feedback | `#output` text set to `Loading...` synchronously, before the network call (`static/app.js:3`) |
| Network effect | One `fetch("/products")` with no headers, body, query string or credentials (`static/app.js:5`) |
| Success effect | `#output` text replaced with `JSON.stringify(payload, null, 2)` (`static/app.js:7`) |
| Failure effect | `#output` text replaced with `Unable to load products: <error.message>` (`static/app.js:8`) |
| Control state during request | Unchanged — the button is never disabled, so further clicks are accepted at any time |
| Repeatability | Unlimited; each click issues a fresh request and overwrites the output text |
| Persistence | None — nothing is written to server rows, cookies, storage or the URL; reloading the page restores the initial placeholder |
| Evidence | `templates/index.html:4`, `static/app.js:1-9` |

### 7.6.2 Interaction Lifecycle

```mermaid
flowchart TD
    Bind["Script loads: addEventListener('click') on #load"] --> Idle["Idle: no request in flight"]
    Idle -->|"click or Enter or Space"| Write["#output.textContent = 'Loading...'"]
    Write --> Req["await fetch('/products')"]
    Req --> Check{"response.ok"}
    Check -->|"false"| Throw["throw Error('HTTP ' + status)"]
    Check -->|"true"| Parse["await response.json()"]
    Parse -->|"throws"| Catch["catch: #output = Unable to load products: message"]
    Throw --> Catch
    Parse -->|"array"| Show["#output = JSON.stringify(payload, null, 2)"]
    Catch --> Idle
    Show --> Idle
    Idle -.->|"button never disabled, so a second click runs a second request"| Write
```

Because the button is never disabled and the request carries no abort signal, two rapid clicks produce two concurrent `GET /products` calls whose responses race. Whichever resolves last writes the output text; the earlier write is discarded without notice. The payload does not change between the calls, so the practical effect is limited to a doubled request volume rather than an inconsistent display.

### 7.6.3 Keyboard and Focus Behaviour

- The document contains exactly one focusable element, the `#load` button; `<h1>`, `<p>` and `<pre>` are not focusable and hold no interactive content.
- Tab order is therefore trivial: the first <kbd>Tab</kbd> focuses the button, and the button is also the default click target for <kbd>Enter</kbd>/<kbd>Space</kbd> activation.
- Focus indication is the browser default focus ring; the project defines no `:focus`, `:focus-visible`, `:hover` or `:active` styling, because it ships no stylesheet.
- No keyboard shortcut, access key, hotkey or focus management exists: the script never calls `focus()`, never moves focus after a request completes, and never traps or restores it.
- The output text change is not announced to assistive technology. `#output` carries no `aria-live`, `role="status"` or `aria-busy`, so a screen-reader user receives no notification that loading started, succeeded or failed unless they navigate back to the region.

### 7.6.4 Interactions That Do Not Exist

Each absence below is confirmed by the markup vocabulary of `templates/index.html` (ten elements, all listed in 7.4.1) and the script vocabulary of `static/app.js` (`addEventListener`, `fetch`, `JSON.stringify`, `textContent` only):

- **No data entry.** No `<form>`, `<input>`, `<select>`, `<textarea>` or `contenteditable` exists, so the UI performs no client-side validation and produces no 422-triggering request.
- **No navigation.** No `<a>` element, no client-side router, no `history` API call and no script-driven `location` change; the page is the only destination.
- **No catalogue manipulation.** No sort control, filter, search field, page-size selector or refresh timer; ordering is fixed by the server's `ORDER BY id` (`app.py:41`).
- **No selection or drill-down.** Individual rows are not addressable — the payload is rendered as one text node, so a visitor cannot select, expand or open a single product.
- **No explicit copy or export affordance.** The JSON text can be selected with the browser's own text selection, but the UI offers no copy button, download link or file export.
- **No confirmation, alert or dialog.** The script calls neither `alert`, `confirm` nor `prompt`, and no `<dialog>` element exists.
- **No error recovery control.** Recovery is the same button, clicked again; there is no retry button, no back-off notice and no indication of what failed beyond the message text.


## 7.7 Visual Design Considerations

The interface has no visual design of its own: there is no stylesheet, no design token, no colour, no typography choice, no spacing scale and no component library. What a visitor sees is the browser's user-agent rendering of ten plain elements. The observations below describe that rendering and the consequences of its constraints.

### 7.7.1 What Defines the Appearance

**Table 7.7-1 — Visual properties and where they come from.**

| Property | Source | Project-defined? |
|---|---|---|
| Typeface, size, leading | Browser default body font (typically a 16 px serif); `h1` rendered at the default heading scale; `pre` in the default monospace family | No |
| Colour and contrast | Browser defaults — black text on white, with UA button chrome | No |
| Spacing and rhythm | UA default margins on `body`, `h1`, `p`, `button` and `pre`; no padding, gap or margin is declared | No |
| Width and layout | Block flow only: each element occupies the full available width, stacked vertically; no container, max-width, grid or flex declaration | No |
| Borders and radius | UA defaults — the `button` keeps its native border and radius, the `pre` has none | No |
| Icons, imagery, logo | None; no image, icon font or inline SVG exists in the repository | No |
| Theming, dark mode, print | None; no `prefers-color-scheme` or `@media print` rule exists, because no CSS exists | No |

The consequence is a page that is legible and unstyled rather than designed: it inherits the operating system's and browser's typography, so its appearance differs between Chrome, Safari, Firefox and mobile browsers, and between light and dark system themes according to each browser's defaults.

### 7.7.2 Layout Behaviour and Responsiveness

- **Declared viewport, undeclared layout.** `templates/index.html:2` supplies `<meta name="viewport" content="width=device-width,initial-scale=1">`, so the page scales correctly to device width as a starting point, but no responsive rule follows: there is no breakpoint, no fluid type and no column collapse, because there is no stylesheet at all.
- **Long lines do not wrap.** The catalogue is written into a `<pre>`, whose browser default `white-space: pre` preserves whitespace and prevents wrapping. A product name near the 120-character model limit, or a wide viewport-held line, therefore produces horizontal overflow that pushes the whole document wider and makes the page scroll sideways.
- **No measure constraint.** No `max-width` or padding exists, so text line length equals the viewport width; on a wide desktop display the description paragraph and the JSON both span the full window.
- **Output region growth.** The `<pre>` has no height, scroll container or truncation rule, so a large catalogue extends the page indefinitely; the button and heading scroll out of view above it.

### 7.7.3 Information Presentation

The output is machine-formatted JSON rather than a designed catalogue view, which shapes every aspect of how the data reads.

**Table 7.7-2 — Presentation of catalogue data in SCR-01.**

| Aspect | What the visitor sees | Consequence |
|---|---|---|
| Format | Two-space-indented JSON with braces, brackets, quoted keys and commas (`static/app.js:7`) | Syntactic characters occupy more lines than the values; a single product spans roughly six to eight lines |
| Numbers | Raw JSON numbers — a price of 12.5 renders as `12.5`, not `12.50` or `$12.50` (measured) | No currency, locale, rounding or thousands grouping is applied by the UI; money is displayed with the float representation the API returned |
| Labels | Object keys, repeated for every record (`name`, `price`, `stock`, `id`) | No column header, table alignment or per-field labelling; scanning by field requires reading the pattern |
| Ordering | Server order, `ORDER BY id` (`app.py:41`) | The visible sequence is insertion order; no sort indicator or control exists |
| Field selection | Every serialised column, including `id` and `stock` | Internal identifiers and inventory counts are presented as prominently as the product name and price |
| Empty state | The literal `[]` (measured) | No "no products yet" message, illustration or next-step guidance |
| Failure state | `Unable to load products: HTTP 500` as plain text | No colour, icon or retry control distinguishes an error from a successful read at a glance |

### 7.7.4 Accessibility Characteristics

**Table 7.7-3 — Accessibility properties present and absent.**

| Property | Status | Evidence |
|---|---|---|
| Document language | Declared `lang="en"` | `templates/index.html:2` |
| Page title | Declared `Shop Demo`, matching the `h1` | `templates/index.html:2-3` |
| Heading structure | One `h1`, no skipped levels | `templates/index.html:3` |
| Native interactive control | The only control is a real `<button>` with a visible text label, so it is keyboard reachable, has an accessible name and exposes a button role without ARIA | `templates/index.html:4` |
| Landmark regions | Absent — no `<main>`, `<header>`, `<nav>` or `<footer>` element | markup vocabulary of `templates/index.html` |
| Live-region announcement of output changes | Absent — `#output` has no `aria-live`, `role="status"` or `aria-busy` | `templates/index.html:4`, `static/app.js:3,7,8` |
| Text resizing and zoom | Works: no fixed pixel layout, so browser zoom reflows the block flow; the `<pre>` still overflows rather than wrapping | no CSS rule exists |
| Motion, animation or autoplay | None | `static/app.js` contains no timer, transition or animation |
| Contrast | Inherited from UA defaults, which meet baseline contrast; no branded palette to assess | no CSS |
| Form-labelling concerns | Not applicable — no form control other than one button with text content | `templates/index.html:4` |

### 7.7.5 Consistency and Identity

- The tab title "Shop Demo" and the page heading "Shop Demo" are identical, and the substantive description sits directly beneath the heading (`templates/index.html:2-3`). The framework's own title for the same application is "Shop Demo API" (`app.py:12`), so the human-facing name and the contract name differ by one word.
- The page states its own purpose in prose — "Sample application for Proactive Insights Testing validation." — rather than presenting itself as a storefront. That sentence is the only governance signal in the interface about what the screen is for.
- No logo, wordmark, favicon, footer, copyright line, version string or link to documentation appears. The repository's own identity is a ten-character README heading (`# PIT_7651`), and none of it reaches the browser.
- Visual language does not extend to the framework screens: `/docs` and `/redoc` use Swagger UI's and ReDoc's own theming, drawn from a CDN, so the documentation screens and the authored page share no stylistic properties.

### 7.7.6 Delivery Footprint

The visual simplicity has a measurable cost profile: the whole interface is two files totalling 838 bytes on disk, delivered as two uncompressed responses with no build-time optimisation.

**Table 7.7-4 — Sizes of the delivered UI resources.**

| Resource | On disk | Delivered | Notes |
|---|---|---|---|
| `templates/index.html` | 391 bytes, 4 lines | 390 bytes | One byte less than the file: Jinja2's default `keep_trailing_newline=False` drops the template's final newline; the rest of the document is returned unmodified | 
| `static/app.js` | 447 bytes, 9 lines | 447 bytes | Served verbatim by `StaticFiles` with an `ETag`; no minification exists and none is applied |

### 7.7.7 Visual Design Debt and Forward Considerations

The current appearance is coherent for its stated purpose — a validation harness — and becomes insufficient as soon as the interface is expected to serve a shopper. Four items follow directly from the evidence above:

1. **No presentational layer to extend.** Any visual work starts by introducing the first stylesheet and container rules, since neither exists; the ten-element document offers no class hooks to target.
2. **No structured catalogue view.** Replacing the JSON dump with a readable catalogue requires DOM construction or server-side rendering in the template, because the script only ever writes one text node — and any such change must keep writing through `textContent` or an equivalent encoder to preserve the current no-XSS property (6.4.4.1 records that property as implemented today).
3. **No designed states.** Loading, empty and failure would each need a distinct visual treatment; today they differ only in wording inside the same monospaced block.
4. **No accessibility annotations to build on.** Adding a live region for the output, a landmark structure, or status messaging for assistive technology means adding attributes the markup does not currently carry — the only accessibility affordances present are the ones a native `<button>`, a `lang` attribute and a single `h1` provide for free.


## 7.8 References

Every statement in this section rests on a tracked file, on a search of all tracked files that establishes an absence, or on a request issued to the application on its pinned stack (fastapi 0.115.12, starlette 0.46.2, jinja2 3.1.5) in a throwaway copy of the repository. No external source was consulted for this section.

**Repository files cited as evidence.**

- `templates/index.html` — the whole authored screen: `lang="en"`, charset and viewport metas and the `Shop Demo` title on line 2; the `h1` and the "Proactive Insights Testing validation" description on line 3; `button#load`, `pre#output` with its placeholder text, and the `/static/app.js` script reference on line 4. Establishes 391 bytes on disk, no Jinja expression, no CSS, no form control, no ARIA attribute.
- `static/app.js` — the entire client behaviour in nine lines: listener binding and the unguarded `#load` lookup on line 1, `#output` resolution on line 2, the `Loading...` write on line 3, the try block on line 4, the header-free same-origin `fetch("/products")` on line 5, the `HTTP <status>` throw on line 6, the `JSON.stringify(..., null, 2)` render on line 7, and the single `catch` that writes `Unable to load products: <message>` on line 8.
- `app.py` — the UI's server side: `HTMLResponse` and `Jinja2Templates` imports (lines 2–4), the `/static` mount (line 13), the template environment (line 14), the `GET /` renderer passing an unused `{"request": request}` context (lines 16–18), the unpaginated `GET /products` whose ORM serialisation the page displays (lines 39–41), and the FastAPI title `Shop Demo API` (line 12).
- `schemas.py` — the write-side constraints that shape what can reach the catalogue the UI displays: `ProductCreate` name 2–120 characters, price greater than 0, stock at least 0 (lines 8–11), plus `UserCreate` and `OrderCreate` for the operations that have no screen.
- `models.py` — the `Product` column set (`name`, `price` as `Float`, `stock` as `Integer`, `id` primary key) that determines the payload fields and their serialisation order, and the `users`/`orders` tables behind the five missing screens.
- `database.py` — the `shop.db` SQLite store behind the catalogue read (line 4) and the `get_db` session generator (lines 8–13).
- `requirements.txt` — the seven exact pins that fix the UI's delivery stack (fastapi 0.115.12, jinja2 3.1.5, uvicorn 0.34.0) and the absence of any client framework, bundler or CSS tooling.
- `Dockerfile` — how both UI assets reach the browser: `COPY . .` ships `templates/` and `static/`, `EXPOSE 8000`, and the `uvicorn app:app` command on line 7.
- `tests/test_api.py` — the two API tests that confirm the UI has no automated coverage: only `/health` and a 422 on `POST /products` are exercised (lines 6–11).
- `tests/test_e2e.py` — the purchase-journey test that drives five operations with no UI involvement (lines 7–19), establishing that every write path is API-only.
- `README.md` — the ten-character heading `# PIT_7651`, establishing that the repository carries no design documentation, style guide or brand asset.

**Folders cited as evidence.**

- `templates/` — the presentation surface; contains exactly one file and no partials, layouts, macros or error templates.
- `static/` — the asset surface mounted at `/static`; contains exactly one file, with no CSS, image, font or third-party bundle.

**Cross-referenced sections of this specification.**

- 5.2 Component Details — 5.2.6 records the presentation layer at component level (technologies, interfaces, data requirements, scaling) and 5.2.10 carries the browser catalogue-load sequence this section expands into interaction and design detail.
- 6.4 Security Architecture — 6.4.2.3 for the browser making credential-free calls, 6.4.4.1 for the `textContent` output-encoding control that 7.3.3 and 7.7.7 depend on, and 6.4.4.4 for the absent security and cache headers observed on the page and asset responses.
- 6.3 Integration Architecture — the API contract the UI consumes, seen from the integration side rather than the browser side.

**Measured facts and how they were obtained.**

- `GET /` → `200 text/html; charset=utf-8`, 390 bytes, headers limited to `content-length` and `content-type`; the body equals the template file with its trailing newline removed by Jinja2's default `keep_trailing_newline=False`.
- `GET /static/app.js` → `200 text/javascript; charset=utf-8` with `ETag` and `Last-Modified`, no `Cache-Control`; body identical to the file (447 bytes).
- `GET /products` → `200 application/json`, body `[]` for an empty catalogue and `[{"name":"Test Keyboard","price":49.99,"stock":10,"id":1},{"name":"Desk Mat","price":12.5,"stock":0,"id":2}]` after two creations, confirming field order and unformatted numeric prices.
- `GET /nope` → `404 application/json {"detail":"Not Found"}`; `GET /favicon.ico` → `404`; `GET /static/` → `404`; `GET /static/../shop.db` → `404`; `OPTIONS /products` → `405` with `Allow: GET`.
- `GET /docs` → `200` (937 bytes, loading `swagger-ui-dist@5` from `cdn.jsdelivr.net`), `GET /redoc` → `200`, `GET /openapi.json` → `200` listing the seven paths.


# 8. Infrastructure

## 8.1 Infrastructure Applicability and Topology

**Determination.** Detailed Infrastructure Architecture is not applicable for this system. What the repository defines is one build artifact — a seven-instruction OCI image in `Dockerfile` — and a single-host runtime for it; nothing else about hosting exists in the tree. A filename scan of every file (patterns for compose, Kubernetes, Helm, Terraform, CloudFormation, CI workflows, `Makefile`, shell scripts, `Procfile`, systemd units and `.env`) returns exactly one match, `Dockerfile`, and a full-text grep for `os.environ`, `getenv`, `HEALTHCHECK`, `VOLUME`, `prometheus`, `logging` and the names of the major cloud providers returns zero matches in any tracked file. There is no infrastructure as code, no cloud resource, no orchestrator manifest, no image registry, no declared volume, no backup job and no monitoring agent.

**Why the determination holds.** The system is one image containing one process, `uvicorn app:app` on `0.0.0.0:8000` (`Dockerfile:7`), whose entire state is one SQLite file created relative to the working directory (`database.py:4`). Three structural facts remove the concerns the template exists to address:

- **No distribution problem.** There is no tier to place, no service to discover and no hop between components: eight handlers in `app.py:16-64` answer every route in the same process that serves the static asset and renders the page. There is no load balancer, message broker, cache or object store in the request path, and no outbound network call in any runtime module — `httpx==0.28.1` in `requirements.txt` is imported only by the tests through `TestClient`.
- **No scaling dimension.** Horizontal scaling is precluded by construction, not by configuration: additional replicas would each hold their own `shop.db` in their own writable layer, and any shared file would reintroduce the single-writer lock the store already imposes (5.4.5).
- **No environment contract.** With no `ENV`, no build arguments and no `os.environ` read anywhere (5.4.7), there is nothing for an environment to vary except the working directory, so a promotion strategy would have no parameter to promote.

What *is* applicable is documented in the rest of this section: the container build and its hardening gaps (8.4), the single-host runtime the image requires (8.2), and the CI/CD and monitoring stages an adopter must supply (8.6, 8.7). Cloud services (8.3) and orchestration (8.5) are recorded as not applicable with their reasons.

**Typology.** The as-built infrastructure has four tiers, two of which are empty:

| Tier | As built | Evidence |
|---|---|---|
| Build | A container build on any Docker-capable host; no CI runner, no reproducible image pipeline | `Dockerfile:1-7`; no CI configuration in the tree |
| Registry / artifact store | Absent — the image is built where it runs and is not tagged beyond a local identifier | no registry reference, no image tag, no release artefact anywhere |
| Runtime | One container on one host, publishing `0.0.0.0:8000` plain HTTP, running as root, with no cgroup limits and no health-based restart | `Dockerfile:1-7`; no compose, pod spec or service definition exists to add limits |
| Client edge | Absent — no TLS terminator, ingress, WAF or rate limiter exists inside or alongside the image | `Dockerfile:6-7`; measured responses carry no security headers (6.4.4.4) |

**Figure 8.1-1 — Infrastructure architecture as built.** The complete path from build context to served request, with the three host-side controls (limits, restart policy, volume) and the four infrastructure tiers the repository does not define shown as absent.

```mermaid
flowchart LR
    subgraph BuildTier["Build tier - one Docker-capable host"]
        CtxNode["Build context: 7,605 bytes of source<br/>plus 356 KB .git, no .dockerignore"]
        BuildNode["docker build<br/>single stage, no build args"]
    end
    subgraph RegistryTier["Registry tier - absent"]
        NoReg["No push, no pull, no tag<br/>image exists only where it was built"]
    end
    subgraph HostTier["Container host - one node, provider unnamed"]
        NoLimits["No cgroup limits, no restart policy<br/>no health-based restart"]
        subgraph AppTier["Container from python:3.12-slim, runs as root"]
            Listener["uvicorn app:app<br/>0.0.0.0:8000, one worker"]
            HandlersNode["8 route handlers<br/>app.py:16-64"]
            StaticNode["/app/static and /app/templates<br/>baked into the image"]
            StoreNode[("shop.db at /app/shop.db<br/>writable layer, no volume")]
        end
    end
    subgraph ClientTier["Client tier"]
        BrowserNode["Browser: index.html plus app.js"]
        ApiNode["API client or script"]
        ProbeNode["External prober<br/>only source of latency data"]
    end
    subgraph AbsentTier["Absent from the repository"]
        EdgeNode["TLS terminator, ingress<br/>and rate limiting"]
        ReplicaNode["Second replica or replica set"]
        VolumeNode["Declared volume and backup job"]
        ObserveNode["Metrics, log and alert pipeline"]
    end

    CtxNode --> BuildNode
    BuildNode --> NoReg
    NoReg -->|"image copied by hand"| NoLimits
    NoLimits --> Listener
    Listener --> HandlersNode
    HandlersNode --> StoreNode
    HandlersNode --> StaticNode
    BrowserNode -->|"HTTP 8000"| Listener
    ApiNode -->|"HTTP 8000"| Listener
    ProbeNode -->|"HTTP 8000"| Listener
    Listener -.->|"no such component"| EdgeNode
    Listener -.->|"state is local, so none"| ReplicaNode
    StoreNode -.->|"no such component"| VolumeNode
    Listener -.->|"no such component"| ObserveNode
```

**Table 8.1-1 — Infrastructure elements and their presence.**

| Element | State in this repository | Evidence |
|---|---|---|
| Build definition | Present: one 7-instruction, single-stage `Dockerfile` | `Dockerfile:1-7` |
| Image registry, tags, digests | Absent: no registry reference, no image tag, no release artefact; the base image is tag-referenced, not digest-pinned | `Dockerfile:1` |
| Runtime configuration | Absent: no `ENV`, no `ARG`, no entrypoint script, no `os.environ` read | `Dockerfile:1-7`; 5.4.7 |
| Orchestration or compose | Absent: no compose file, pod spec, Helm chart, ECS task definition or service unit | filename scan of the whole tree |
| Infrastructure as code | Absent: no Terraform, CloudFormation, Pulumi or Ansible content | filename scan of the whole tree |
| CI/CD | Absent: no workflow, pipeline, `Jenkinsfile`, build script or version tag | filename scan; 3.6.4 |
| Persistent storage | Absent: no `VOLUME`, no bind mount, no storage class; state lives in the container's writable layer | `Dockerfile:1-7`, `database.py:4` |
| Backup and disaster recovery | Absent: no snapshot policy, no off-host copy, no export route | 5.4.6; 6.5.4.3 |
| Edge, TLS and admission control | Absent: plain HTTP on 8000, no certificate, no redirect, no rate limit, no WAF | `Dockerfile:6-7`; 6.4.3.4 |
| Monitoring and log collection | Absent: framework loggers to stdout and stderr only; no agent, collector or exporter | 6.5.2 |
| Secrets management | Not applicable: no credential, key or token exists to manage | 6.4.4.2 |
| Service discovery, DNS, mesh | Not applicable: one process, no inter-service call | `app.py:1-14` |

**Topology summary.** All client traffic terminates in a single process on a single node, so availability, throughput and data durability are all properties of that one container. The image is provider-neutral — it would run unchanged on a laptop, a virtual machine, a bare-metal host or a managed container service — but nothing in the repository selects or constrains that choice, which is why the runtime obligations in 8.2 are stated as requirements on the host rather than as a chosen platform.


## 8.2 Deployment Environment

The image is provider-neutral and carries no environment contract, so the target environment is described here as a set of requirements on the host rather than as a chosen platform. One Linux host running an OCI-compatible container runtime satisfies all of them; nothing in the repository selects a provider, a region, a node count or a network topology.

### 8.2.1 Target Environment Assessment

**Environment type.** Single node, single container, single process. The repository declares no cloud provider, no on-premises requirement and no hybrid or multi-cloud arrangement, and no orchestration manifest exists in which such a choice would be recorded. `Dockerfile:1-7` is the entire environmental statement: Debian-based CPython 3.12 slim, working directory `/app`, one exposed port, one exec-form command. The image is therefore portable across any container host, and the choice of host is left entirely to the deployer.

**Table 8.2-1 — Environment dimensions and the as-built position.**

| Dimension | As-built position | Evidence |
|---|---|---|
| Environment type | Provider-neutral container host; no cloud, on-premises, hybrid or multi-cloud requirement expressed | `Dockerfile:1-7`; no IaC or orchestrator file in the tree |
| Node and instance count | One node, one container, one process; no replica definition exists | `Dockerfile:7` sets no `--workers`; no compose or pod spec |
| Geographic distribution | None: no replication, no CDN, no geo-routing, no failover region. Data residency is whatever the chosen host provides | one local file store, `database.py:4` |
| Multi-tenancy | Undefined: the image assumes nothing about co-located containers, and its state is a private file in its own writable layer | `database.py:4`, `Dockerfile:2` |
| Host privilege | The server runs as root inside the container; the host's own posture is unconstrained | `Dockerfile:1-7` declares no `USER` |

**Resource requirements.** The only measured figures are the ones recorded in 6.5.3.5 and 5.4.5: roughly 91–96 MB resident per process, forty AnyIO worker-thread slots, a fifteen-connection SQLAlchemy pool with a thirty-second checkout, and a five-second SQLite lock budget that converts to a `500`.

**Table 8.2-2 — Resource sizing basis.**

| Resource | Requirement | Basis |
|---|---|---|
| CPU | 1 vCPU is sufficient for demonstration traffic; credential routes dominate cost at ~27 ms of PBKDF2 work per call | `security.py:5,11`; 6.4.2.6 |
| Memory | Plan ~128 MiB per container for headroom over a measured 91–96 MB resident set; no limit is declared anywhere | measured in 6.5.3.5; no memory flag in `Dockerfile` |
| Storage — image | `python:3.12-slim` plus 7 pinned distributions and their 23 transitive packages; no multi-stage build trims build tooling | `Dockerfile:1-4`; 3.6.3 |
| Storage — data | `shop.db` on the container's writable layer, growing monotonically; no retention, purge route or timestamp to expire on | `database.py:4`, `models.py:4-24` |
| Network — ingress | TCP 8000, plain HTTP, published on all interfaces; `EXPOSE 8000` matches the `--port 8000` in the command | `Dockerfile:6-7` |
| Network — egress | None required at runtime: no HTTP client, cache, queue or object store is imported by any application module | `app.py:1-9`; `httpx` is used only by `TestClient` in `tests/` |

Two consequences follow directly from that table. Memory is the only resource with a measured value, so a host limit of 128 MiB is the first defensible boundary; below it the process is killed by the kernel rather than degraded. And because the store shares the container's writable layer, disk sizing is inseparable from data durability: the space that holds the only copy of every row is the space that a container replacement discards.

**Compliance and regulatory requirements.** No regime is declared: there is no licence file, no `SECURITY.md`, no privacy notice, no data-processing record and no control statement (`README.md` is the ten-character heading `# PIT_7651`). The environment assessment therefore records obligations that a deployer's own scope would attach to this workload, and their state in the code, without claiming conformance.

**Table 8.2-3 — Compliance-relevant environment obligations.**

| Obligation area | State in this system | Evidence |
|---|---|---|
| Declared regulatory regime | None — no compliance statement, licence or policy of any kind | `README.md`; 6.4.9.1 |
| Personal-data protection (GDPR-equivalent) | In scope the moment real users register: `users` and `orders` hold names, addresses and purchase history, with no encryption at rest, no erasure route and no audit trail | `models.py:4-24`; 6.4.4.5 |
| Cardholder data (PCI DSS) | Out of scope: no payment instrument, card field or processor integration exists | `models.py:4-24`, `requirements.txt:1-7` |
| Encryption in transit | Not provided and not configurable: the listener is plain HTTP, so TLS 1.2+ termination is an obligation on the host or an upstream proxy | `Dockerfile:7`; 6.4.4.4 |
| Data residency | Not enforceable by the application: the only state is a file on whichever node runs the container | `database.py:4` |
| Auditability of access to personal data | Absent: no application log, no timestamp column, no caller identity | 6.4.3.5 |
| Software bill of materials | Absent: 7 direct pins with the 23-package transitive closure unresolved | `requirements.txt:1-7`; 6.4.9.3 |

### 8.2.2 Environment Management

No environment management layer exists. There is no provisioning code, no configuration management, no secrets store, no promotion mechanism and no backup automation; the image is the sole artefact and every environment is that artefact started in a different working directory.

**Infrastructure as Code.** Absent at every layer. The one declarative artefact is `Dockerfile`, which describes the container filesystem and the start command but says nothing about the host, the network, the volume or the lifecycle.

**Table 8.2-4 — IaC and configuration layers.**

| Layer | State | Evidence |
|---|---|---|
| Host and network provisioning | Absent — no Terraform, CloudFormation, Pulumi or Ansible content | filename scan of the whole tree returns only `Dockerfile` |
| Container build | Present — 7 instructions, single stage, no build arguments | `Dockerfile:1-7` |
| Runtime configuration | Absent — no `ENV`, no `ARG`, no entrypoint script, no `os.environ` or `getenv` call in any tracked file | `Dockerfile:1-7`; 5.4.7 |
| Secrets management | Not applicable — no credential, token or signing key exists to inject | 6.4.4.2 |
| Host tuning (cgroup limits, restart policy, log driver) | Absent — must be supplied on the `docker run` command line or by the platform | `Dockerfile:1-7` |
| Upgrade and rollback record | Absent — no image tag, no digest pin, no release note, no deploy log | git has 2 commits and 0 tags |

**Configuration management strategy.** The strategy is source literals. The store URL is the string `sqlite:///./shop.db` (`database.py:4`), the asset and template directories are the relative strings `"static"` and `"templates"` (`app.py:13-14`), and the identity strings `title="Shop Demo API"` and `version="1.0.0"` are literals (`app.py:12`). Because `engine` and `templates` are module-level singletons, no deployment can redirect them without editing source. Three practical consequences follow: development, test and production are the same code with the same paths; the test suite writes into the same `shop.db` the service uses, since nothing can isolate it (6.6); and any per-environment value an adopter needs first requires a configuration seam that does not exist.

**Environment promotion strategy.** There is none, and the artefact carries nothing to promote: one untagged image is built from one commit and serves every environment, the version reported by `/openapi.json` is the source literal `1.0.0` rather than a release identifier, and no environment-specific parameter exists to differ between stages. The promotion flow that would have to replace this, and the single-stage flow that exists, are diagrammed in 8.6.2.

**Backup and disaster recovery.** No backup, snapshot, replica or export path exists. `shop.db` lives in the container's writable layer because the image declares no `VOLUME` and the repository defines no bind mount, so replacing or redeploying the container discards every row. Recovery point and recovery time objectives are undefined, and the best available recovery is "restart", or "delete the file and let `create_all` rebuild three empty tables" (`app.py:11`).

**Table 8.2-5 — Recovery scenarios the environment supports.**

| Scenario | Recovery available | Data consequence |
|---|---|---|
| Process crash or hang | Restart the container by hand; no `HEALTHCHECK` exists for the platform to act on | Rows survive only if the writable layer survives |
| Container replaced or image redeployed | Nothing recoverable from inside the system | Total loss of users, products and orders |
| Store corrupted | Delete `shop.db` and restart; the import-time `create_all` recreates three empty tables | Total loss of rows; no migration or repair path |
| Store locked or disk full | Restart to drop pooled connections and release the file lock; fix the filesystem | None if the file is intact |
| Host lost | Nothing: no off-host copy, no snapshot policy, no replication | Total loss |
| Missing `static/` directory | Rebuild and redeploy; the mount raises at import | None, but total unavailability until redeployed |

**Table 8.2-6 — Runtime obligations the host must satisfy.**

| Setting | Required value | Reason |
|---|---|---|
| Published port | TCP 8000 | The only listener; `EXPOSE 8000` matches `--port 8000` (`Dockerfile:6-7`) |
| Working directory | `/app` | `shop.db`, `static/` and `templates/` all resolve relative to it (`database.py:4`, `app.py:13-14`) |
| Filesystem writability | `/app` writable, or a volume mounted there | The store file is created at import; a read-only root filesystem aborts start-up (`app.py:11`) |
| Supervision | Host-supplied restart policy; only exit-code failures are detectable | No `HEALTHCHECK`, so a hung process looks idle (`Dockerfile:1-7`; 6.5.3.1) |
| Memory limit | At least 128 MiB per container | Measured 91–96 MB resident set (6.5.3.5) |
| Log capture | Both stdout **and** stderr | Access lines go to stdout, lifecycle and tracebacks to stderr (6.5.2.2) |
| TLS | Terminated upstream of the container | The image serves plain HTTP and holds no certificate (`Dockerfile:7`) |
| User override | If `--user` is supplied, `/app` must be writable by that UID | Otherwise the import-time `create_all` fails and the container exits non-zero |


## 8.3 Cloud Services

**Determination.** The system uses no cloud services. This is not an omission of documentation but a property of the code: nothing in the repository provisions, authenticates to, or calls a managed service.

**Why the determination holds.** Four facts establish it, each verifiable in the tree:

- **No cloud dependency or SDK.** `requirements.txt:1-7` pins seven distributions — FastAPI, uvicorn, SQLAlchemy, Pydantic, Jinja2, pytest and httpx — and none is a cloud client. No AWS, Azure, Google Cloud, object-storage, queue, cache or managed-database library appears anywhere.
- **No credential to authenticate with.** No `os.environ` or `getenv` call exists in any tracked file and no `ENV` or `ARG` instruction exists in the image (5.4.7), so no key, connection string or role could be supplied even if a service were intended.
- **All state is a local file.** The store is `sqlite:///./shop.db` (`database.py:4`), a single SQLite file inside the container's writable layer. There is no managed database, no object store, no bucket and no network storage of any kind.
- **No runtime egress.** No application module imports an HTTP client; `app.py:1-9` imports only the framework, SQLAlchemy and local modules. The only network access the system ever requires is `pip install` against the package index during the image build (`Dockerfile:4`).

**Table 8.3-1 — Cloud capabilities and what the system uses instead.**

| Capability | Cloud service normally used | What this system uses | Evidence |
|---|---|---|---|
| Relational persistence | Managed database instance (RDS, Cloud SQL, Azure SQL) | A SQLite file in the container filesystem | `database.py:4` |
| Object or blob storage | S3, GCS, Blob Storage | None — no upload, download or asset store exists | `requirements.txt:1-7` |
| Secret management | Secrets Manager, Key Vault, Secret Manager | None — no secret exists to manage | 6.4.4.2 |
| Message queue or event bus | SQS, Pub/Sub, Service Bus | None — all work is synchronous inside one request | `app.py:16-64` |
| Cache or session store | ElastiCache, Memorystore, Redis | None — no session, no cache layer | 6.4.2.3 |
| Identity provider | Cognito, Entra ID, Identity Platform | A local password check that issues no credential | `app.py:32-37` |
| CDN and edge | CloudFront, Cloud CDN, Front Door | None — static assets served by `StaticFiles` from the container | `app.py:13` |
| Metrics, logs, tracing | CloudWatch, Cloud Monitoring, Application Insights | uvicorn's own loggers to stdout and stderr | 6.5.2.2 |

**What a provider relationship would and would not change.** A deployer is free to run the image on a cloud compute service, and doing so is the ordinary way to satisfy the host obligations in Table 8.2-6 — managed restart supervision in place of a missing `HEALTHCHECK`, TLS termination at a load balancer, and a persistent disk for `shop.db`. None of that is expressed in the repository, and none of it changes what the application does. Two limits apply to any such arrangement:

- **A managed container runtime does not make the service horizontally scalable.** Replicas each hold their own writable layer and therefore their own copy of `shop.db`; sharing one file across replicas reintroduces the single-writer lock that already bounds write throughput (5.4.5). Multi-replica operation requires an external database, which is a code change (8.5).
- **A managed runtime cannot detect a hung process.** Because the image declares no `HEALTHCHECK` (`Dockerfile:1-7`), a platform restart policy reacts to exit codes only; only an external probe of `GET /health` produces the signal a health-based replacement would need (6.5.3.1).

Because no cloud service is consumed, the provider-selection, high-availability, cost-optimisation and cloud-security subsections of the template have nothing to assess. The hosting cost of the single container is estimated in 8.8; the security controls a cloud edge would normally supply are recorded as deployment obligations in 6.4.8.3.


## 8.4 Containerization

Containerization is the one infrastructure concern this repository implements, and it implements it in seven instructions. `Dockerfile:1-7` is reproduced in full below because every statement in this sub-section refers to one of its lines.

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 8.4.1 Container Platform and Base Image Strategy

**Platform.** The artefact is a standard OCI container image, so any Docker-compatible runtime can execute it; the repository references no platform-specific feature, no orchestrator annotation and no registry. The command is written in exec form (`Dockerfile:7`), which makes `uvicorn` PID 1 and lets it receive termination signals directly rather than through a shell.

**Base image.** `python:3.12-slim` is Debian-based CPython referenced by tag only (`Dockerfile:1`). Three properties of that choice matter operationally:

- **The tag moves.** Because no digest is pinned, the OS packages, the CPython patch level and the bundled SQLite library all change with the tag. SQLite is not incidental here: the application's only store is opened by CPython's `sqlite3` module through the engine at `database.py:4`, so a base-image update silently changes a runtime dependency.
- **`slim` is the only size decision.** There is no Alpine variant, no distroless stage and no multi-stage build, so pip and its metadata remain in the final image even though `--no-cache-dir` keeps the wheel cache out.
- **No virtual environment.** Dependencies are installed as root into the system interpreter (`Dockerfile:4`), which is why the server also runs as root at runtime.

**Table 8.4-1 — Build decisions and their operational consequence.**

| Decision | As built | Consequence |
|---|---|---|
| Base image reference | `python:3.12-slim`, tag only | Two builds of one commit can differ in OS, CPython patch and SQLite version |
| Stage count | One stage | Build tooling and pip metadata ship in the runtime image; nothing is trimmed by a build stage |
| Interpreter installation | System `site-packages`, as root, no virtualenv | The process and its dependencies share the root identity |
| Process command | Exec form, single worker, no `--proxy-headers`, no `--log-level` | uvicorn is PID 1 and handles signals; one worker bounds throughput; client IPs behind a proxy are not trusted |
| Port | `EXPOSE 8000` and `--port 8000`, host `0.0.0.0` | All interfaces, plain HTTP, no certificate |
| Context filter | No `.dockerignore` | `.git`, `tests/`, `__pycache__/` and any local `shop.db` enter the image |

### 8.4.2 Image Versioning

No image versioning scheme exists. Git carries two commits and zero tags; the image receives no tag, digest, OCI label or annotation when it is built; and no build argument exposes a revision. The only version string in the system is the source literal `version="1.0.0"` at `app.py:12`, which `/openapi.json` reports as API metadata and which is not tied to any commit.

**Table 8.4-2 — Versioning elements and their absence.**

| Element | Present | Consequence |
|---|---|---|
| Image tag or digest recorded per deploy | No | A running container cannot be traced to a build, and two hosts may run different images under the same name |
| Commit revision baked into the image | No | A post-mortem cannot identify which source produced the running process (6.5.4.4) |
| Source or licence labels (`org.opencontainers.image.*`) | No | No provenance metadata, no licence declaration, no SBOM attachment point |
| Base-image digest pin | No | The build is not reproducible even for an unchanged commit |
| Release notes or deploy log | No | No record of what changed between two running containers |

The practical effect is that rollback is a rebuild, not a reference: an operator must identify the previous commit by memory or by `git log`, rebuild, and rebuild again if the base tag has meanwhile moved. Tagging the image with the commit SHA and labelling it with the source revision are the two additions that make the deployment workflow in 8.6.2 auditable.

### 8.4.3 Build Optimization

One optimisation exists and it is deliberate: the manifest is copied and installed before the source is copied (`Dockerfile:3-5`), so a source-only change reuses the cached dependency layer instead of re-resolving `requirements.txt`. Everything else in the build is unoptimised.

**Table 8.4-3 — Optimisation techniques and their status.**

| Technique | Status | Effect |
|---|---|---|
| Cache-friendly layer ordering (manifest before source) | Present | Source-only changes skip `pip install` entirely |
| `pip install --no-cache-dir` | Present | No wheel cache in the image layer; the install re-resolves on every manifest change |
| `.dockerignore` | Absent | `.git` alone is 356 KB against 7,605 bytes of tracked source, so history exceeds the application ~48×; `COPY . .` also invalidates its layer on any context change, including a local `shop.db` or `__pycache__/` |
| Multi-stage build | Absent | Nothing to trim in a pure-wheel stack, but pip and installation metadata remain |
| Reproducible resolution (lock or constraint file) | Absent | 7 direct pins leave the 23-package transitive closure unpinned; an unchanged manifest can install a different closure |
| Runtime-only dependency set | Absent | `pytest` and `httpx` ship in the runtime image because the single manifest serves both runtime and tests |
| Layer squashing or `--no-compile` | Absent | Bytecode compilation artefacts remain in the image |

The two changes with the largest effect per line are a `.dockerignore` that excludes `.git`, `tests/`, `__pycache__/` and `*.db`, and a second requirements file for runtime-only dependencies; both reduce the image without touching application code, and neither can be inferred from the repository as an intended outcome.

### 8.4.4 Security Scanning and Image Hardening

No scanning, signing, provenance or hardening control exists. There is no dependency scanner, no image scanner, no admission policy, no signing step, no SBOM generation and no CI configuration in which any of them would run; the image is built and started by hand.

**Table 8.4-4 — Container security controls and their status.**

| Control | Present | Consequence |
|---|---|---|
| Dependency vulnerability scanning | No | 7 exact pins sit behind current upstream releases with no advisory check (6.4.9.3) |
| Image scanning and signing | No | No record that the image was scanned, and no signature for admission to verify |
| SBOM or provenance attestation | No | Supply-chain review cannot be completed from the repository |
| Non-root `USER` | No | The server runs as root; a compromise inherits the container filesystem and reads every stored digest |
| `HEALTHCHECK` | No | The platform cannot detect a hung process even though `GET /health` exists for exactly that purpose |
| Persistent volume declaration | No | The only copy of all data sits in the writable layer and dies with the container |
| Read-only root filesystem, dropped capabilities | No | Neither is possible without a volume for `shop.db`, because the store must be writable |
| Digest-pinned base image | No | The build inputs are mutable |

**Table 8.4-5 — Minimum hardening changes and where each belongs.**

| Change | Location | Effect |
|---|---|---|
| Create a non-root user and `chown /app` | `Dockerfile` before the `CMD` | Removes root from the runtime path while keeping the store writable |
| Add `HEALTHCHECK CMD` probing `GET /health` | `Dockerfile` | Gives the runtime a liveness signal it currently lacks (6.5.3.1) |
| Declare `VOLUME /app` or mount a volume there | `Dockerfile` and the run command | Makes `shop.db` survive container replacement |
| Pin the base image by digest | `Dockerfile:1` | Freezes OS, CPython patch and SQLite version for a given commit |
| Add `.dockerignore` covering `.git`, `tests/`, `__pycache__/`, `*.db` | repository root | Shrinks the context and the image, and stops history entering layers |
| Scan and sign the built image, attach an SBOM | build step | Produces the evidence an assessment requires (6.4.9.3) |

Two of these — the `HEALTHCHECK` and the volume — change the failure behaviour described in 8.2.2 rather than the application's behaviour, and both are additive: neither requires a code change, only an image change.


## 8.5 Orchestration

**Determination.** The system does not require orchestration, and orchestration is not applicable as the system stands. There is no Kubernetes manifest, Helm chart, ECS task definition, Nomad job, Docker Swarm service or compose file anywhere in the tree, and the deployment unit is a single container started by hand.

**Why the determination holds.** Orchestration exists to place, replicate, discover, heal and update multiple instances of a workload. Four properties of this system make each of those functions either meaningless or impossible without an architecture change:

- **Nothing to place or discover.** One container, one process, one port, no inter-service call: every route is served by the same `uvicorn` instance (`app.py:16-64`), so there is no second component to schedule or address.
- **Replication is unsound.** State is `sqlite:///./shop.db` inside the container's writable layer (`database.py:4`). Two replicas would hold two divergent databases; pointing them at one shared file would put SQLite's single-writer lock across a network filesystem, which is neither the locking model SQLite supports nor faster than the single instance it replaced (5.4.5).
- **No health contract for a controller to act on.** The image declares no `HEALTHCHECK` (`Dockerfile:1-7`), and `GET /health` returns a constant body without touching the store, so it returned `200` through a total storage failure (6.5.3.1). An orchestrator's readiness gate built on that endpoint would route traffic to a container whose data routes are failing.
- **No injected configuration or image supply.** An orchestrator supplies configuration through environment variables and secrets; no `os.environ` read exists in any tracked file (5.4.7). It also pulls a tagged image from a registry; no registry, tag or digest exists (8.4.2).

**Table 8.5-1 — Orchestration capabilities and the substitute in place.**

| Capability | Status | Substitute available today |
|---|---|---|
| Scheduling and placement | Not applicable — one container on one node | The operator chooses the host |
| Service discovery and load balancing | Not applicable — no second service | None needed; direct connection to port 8000 |
| Replica management and auto-scaling | Absent and unsound — replicas would fragment the store | Vertical sizing only (Table 8.5-2) |
| Rolling or blue-green updates | Absent | Stop the container, start the new one; rows are lost unless a volume exists |
| Health-based self-healing | Absent | Host restart policy reacting to exit codes only |
| Resource quotas and requests | Absent | Runtime flags (`--memory`, `--cpus`) on the run command |
| Config maps and secret injection | Absent and unusable | Source literals; no environment seam exists |
| Persistent volume claims | Absent | Host-supplied volume mounted at `/app` |
| Ingress and TLS | Absent | Upstream proxy, entirely a deployment obligation |

**Scaling ceiling.** The service scales vertically and not horizontally, and each bound below is fixed by the code rather than by a deployment setting.

**Table 8.5-2 — Scaling dimensions and their hard ceiling.**

| Dimension | Ceiling | Basis |
|---|---|---|
| Concurrent requests per process | 40 worker threads | AnyIO default, not configured; handlers are synchronous `def` |
| Database connections | 15 pooled (5 kept, 10 overflow), 30 s checkout then a `500` | SQLAlchemy `QueuePool` defaults over `database.py:4` |
| Concurrent writers | Exactly 1, enforced by the SQLite file | `database.py:4`; 5 s busy timeout then a `500` |
| Credential throughput | ~44 hashes/s per saturating core at 120,000 PBKDF2 iterations | `security.py:5,11`; 6.4.2.6 |
| Measured throughput | ~98 req/s on one process, ~164 across two | measured in 6.1.3.4 |

**Table 8.5-3 — Prerequisites before an orchestrator would add value.**

| Prerequisite | Why it is required | Where it belongs |
|---|---|---|
| External database (PostgreSQL or equivalent) | Replicas cannot share a SQLite file; the single-writer lock caps writes regardless of replica count | `database.py:4` plus a migration path for `app.py:11` |
| Configuration seam (`os.environ` or settings model) | Orchestrators inject the database URL, secrets and log level through the environment | new settings module; no such read exists today |
| Liveness and readiness contracts | A controller must be able to distinguish a hung process from an idle one and a broken store from a healthy one | `Dockerfile` `HEALTHCHECK` plus a readiness route that queries the store |
| Registry with immutable tags and digests | Pull-based scheduling requires a published, identifiable artefact | build pipeline (8.6.1) |
| Stateless process contract | Rolling updates assume any instance can serve any request; the current instance owns its data file | follows from the external database change |

Until those five exist, the appropriate substitute for an orchestrator is a single supervised container: one instance, one published port, a host restart policy, and — most importantly — a volume mounted at `/app` so `shop.db` outlives the container (8.2.2). Orchestrating the current architecture would add operational surface without adding a single capability the system can use.


## 8.6 CI/CD Pipeline

No CI/CD pipeline exists. There is no `.github/` directory, workflow file, `Jenkinsfile`, `.gitlab-ci.yml`, `azure-pipelines.yml`, build script or task runner anywhere in the tree, and git carries two commits on two branches (`main`, `Dec09_PIT`) with zero tags. The second commit is titled "Add files via upload", which records that the code arrived through the hosting UI rather than through an automated build. Every step from source to running container is a hand-typed command.

### 8.6.1 Build Pipeline

**Source control triggers.** None. The repository is hosted on GitHub and pushes land on `main` or `Dec09_PIT`, but nothing subscribes to those events: no workflow, no webhook consumer, no branch protection and no status check exists, so a push produces no build, no test run and no artefact.

**Build environment requirements.** Whatever machine the operator uses, and nothing more is specified: a container runtime that can execute `Dockerfile:1-7`, outbound access to the package index at `Dockerfile:4`, and — if the tests are to be run — CPython 3.12 with `pytest` and `httpx` from the same manifest. The repository pins no build image, no runner version and no toolchain beyond `python:3.12-slim` itself.

**Dependency management.** `pip install --no-cache-dir -r requirements.txt` (`Dockerfile:4`) against seven exact `==` pins with no hashes, no index URL, no environment markers and no lockfile. The 23-package transitive closure is unresolved, so an unchanged manifest can install a different closure on different days; there is also no runtime-only manifest, which is why `pytest` and `httpx` are installed into the runtime image.

**Artifact generation and storage.** The image is the only artefact. It is built locally, left untagged beyond its local identifier, never pushed to a registry, and carries no SBOM, checksum or signature (8.4.2). Nothing in the repository records which artefact is running where.

**Quality gates.** None are automated. Three tests exist — `tests/test_api.py` asserting the exact `/health` body and a `422` on a negative price, and `tests/test_e2e.py` asserting an order total of `99.98` — and they pass when run by hand, but no pipeline runs them, there is no lint, format, type-check, coverage or security gate, and nothing prevents a failing change from being deployed. Two further obstacles face any automated gate that is added: the tests drive the real engine and write to the relative `shop.db`, so a clean runneeds a clean working directory (no fixture, `conftest.py` or injectable database URL exists); and the absence of a registry means there is no artefact for a deploy job to promote.

**Figure 8.6-1 — Deployment workflow as built.** The manual path from edit to running container, with the automated stages a pipeline would place alongside it shown as absent.

```mermaid
flowchart TD
    subgraph Authoring["Authoring - developer machine"]
        EditNode["Edit source in the flat repository"]
        CommitNode["git commit and git push"]
    end
    subgraph HostControl["Source control - GitHub"]
        RemoteNode["origin main and Dec09_PIT<br/>2 commits, 0 tags"]
        NoCiNode["No workflow, no runner,<br/>no webhook consumer"]
    end
    subgraph ManualBuild["Manual build - operator action"]
        BuildNode["docker build .<br/>single stage, untagged image"]
        TestNode["pytest by hand, optional<br/>3 tests against shop.db"]
    end
    subgraph ManualDeploy["Manual deploy - operator action"]
        StopNode["Stop the running container<br/>rows in shop.db go with it"]
        StartNode["docker run -p 8000:8000<br/>root user, no volume"]
    end
    subgraph ManualVerify["Verification - manual"]
        HealthNode["curl GET /health<br/>expect status ok"]
        DataNode["curl GET /products<br/>expect 200"]
        NoHistoryNode["No image history,<br/>so rollback means rebuilding"]
    end

    EditNode --> CommitNode
    CommitNode --> RemoteNode
    RemoteNode -.->|"nothing triggers"| NoCiNode
    NoCiNode -.->|"no automated stage exists"| BuildNode
    CommitNode -->|"operator pulls by hand"| BuildNode
    BuildNode --> TestNode
    TestNode --> StopNode
    StopNode --> StartNode
    StartNode --> HealthNode
    HealthNode --> DataNode
    DataNode --> NoHistoryNode
```

**Minimum build pipeline.** The stages below are the smallest set the existing stack can support, each tied to a fact in the repository rather than to a preference. None requires an application code change.

| Stage | Command or check | Gate criterion |
|---|---|---|
| Install and test | `pip install -r requirements.txt` then `pytest -q` in a clean working directory | All 3 tests pass; the directory is clean so no pre-existing `shop.db` is used |
| Build | `docker build -t shop-api:$(git rev-parse --short HEAD) .` | Build succeeds on a digest-pinned base |
| Scan | Dependency audit plus image scan of the built tag | No unresolved HIGH or CRITICAL finding; all 7 pins confirmed against advisories |
| Publish | Push the tagged image to a registry, with an SBOM and provenance attached | Image addressable by immutable digest |
| Smoke test | Run the container, poll `GET /health`, then `GET /products` | `/health` returns exactly `{"status":"ok"}` and `/products` returns `200` — the second check is required because the first stays green during a storage failure (6.5.3.1) |

### 8.6.2 Deployment Pipeline

**Deployment strategy.** Only the recreate strategy is available. The container is stopped and started, which means a gap in service on every deployment; and because `shop.db` sits in the writable layer with no declared volume (8.2.2), a plain replacement also destroys every user, product and order. Blue-green is unavailable because two containers would hold two divergent databases; canary and rolling strategies are unavailable because there is one instance and nothing to route traffic between.

**Environment promotion workflow.** There is no promotion mechanism, and there is nothing to promote differently: one untagged image serves every environment, and with no `ENV`, no build arguments and no `os.environ` read anywhere (5.4.7), two environments can differ only in the working directory the process starts in. There are no separate development, staging or production definitions, no approval step and no environment-scoped secrets.

**Figure 8.6-2 — Environment promotion flow: as built, and the path the artefacts would require.** The upper lane is what the repository supports today; the lower lane is the same build artefact promoted through gates, each gate naming the check that supplies it.

```mermaid
flowchart LR
    subgraph AsBuilt["As built - one stage, no promotion"]
        CommitA["Commit on main or Dec09_PIT"]
        ImageA["docker build<br/>no tag, no digest"]
        EnvA["Every environment is the same image<br/>no per-stage value exists"]
        VerifyA["Manual GET /health,<br/>then declared deployed"]
    end
    subgraph Required["Promotion path the artefacts would require"]
        CommitB["Commit tagged with a release identifier"]
        ImageB["Image tagged by commit SHA,<br/>pushed to a registry"]
        DevB["Dev - volume mounted at /app"]
        GateB["Tests pass, image scan clean"]
        StagingB["Staging - same digest,<br/>TLS terminated at the proxy"]
        GateC["Post-deploy probe of GET /products"]
        ProdB["Production - same digest,<br/>supervised restart policy"]
    end

    CommitA --> ImageA --> EnvA --> VerifyA
    CommitB --> ImageB --> DevB --> GateB --> StagingB --> GateC --> ProdB
```

**Rollback procedures.** Rollback exists only for the image, and only by rebuilding.

| Asset | Rollback possible | Procedure |
|---|---|---|
| Container image | Yes, by rebuild | Check out the previous commit and rebuild; no image history or tag exists to redeploy directly |
| Application configuration | Not applicable | No environment or configuration value exists to roll back |
| Database schema and rows | No | The schema is created by `create_all` at import (`app.py:11`); there are no migrations, so a rollback leaves any data written by the new version in place, and deleting the file discards all of it |
| Deployed artefacts metadata | No | No deploy record, tag or digest is retained, so a rollback cannot be proven complete |

**Post-deployment validation.** Verification is manual and, in practice, one request. The checks that are meaningful with the existing signals are listed below; the store-aware check is not optional, because the liveness route cannot distinguish a healthy store from a corrupt one.

| Check | Command | Pass criterion |
|---|---|---|
| Liveness | `GET /health` | `200` with body exactly `{"status":"ok"}` |
| Store reachability | `GET /products` | `200` with a JSON array — the only check that fails when the store is broken |
| Start-up completion | container logs on stderr | `Application startup complete` appears; absent means the import aborted before binding |
| Data survival, when a volume is mounted | `GET /products` after replacement | Previously created catalogue rows are still present |
| Failed-start diagnosis | container exit code | Non-zero exit with a stderr traceback, which is how a corrupt store or a missing `static/` directory surfaces |

**Release management.** No release process exists: no changelog, no version-bump step, no approval, no release branch beyond `main` and `Dec09_PIT`, and no tag. The version reported by `/openapi.json` is the source literal `1.0.0` (`app.py:12`), which changes only if a developer edits it, so it identifies a code state rather than a release. Until artefacts are tagged with the commit they were built from (8.4.2), a deployment cannot be recorded, audited or reversed with confidence even by the operator who performed it.


## 8.7 Infrastructure Monitoring

Section 6.5 established that detailed monitoring architecture is not applicable to the application: no metrics client, tracing exporter, log configuration, alert rule or dashboard definition exists in the repository. This sub-section records the infrastructure side of the same determination — what a host or container runtime can observe about this container, what it cannot, and which five monitoring disciplines the template asks about have any counterpart at all. Throughout, the distinction is between signals the deployment can collect from outside the process and signals the process would have to emit, which it does not.

### 8.7.1 Resource Monitoring

The container exposes the standard resource surface of any Linux process, and nothing more: CPU time, resident memory, network counters, filesystem usage of the writable layer, and the exit code that distinguishes a crash from a clean stop. No cgroup limit is declared in the image, so there is no throttling signal to watch; and no `HEALTHCHECK` exists, so the runtime reports `running` for a hung process exactly as it does for a healthy one.

**Table 8.7-1 — Resource signals and where they come from.**

| Resource | Observable from | Signal available |
|---|---|---|
| Memory | Container runtime or host `cgroup` counters | Resident set; measured 91–96 MB per process (6.5.3.5) |
| CPU | Container runtime or host | CPU time and throttling — but no limit is set, so throttling cannot occur |
| Disk | Host filesystem | Size of the writable layer, dominated by `shop.db`; growth is monotonic with no retention (6.5.3.5) |
| Network | Container runtime or host | Ingress bytes on port 8000; no egress of interest, since no application module makes an outbound call |
| Process health | Container runtime | Exit code only; `GET /health` must be probed externally because no `HEALTHCHECK` exists |
| Restarts | Host or runtime restart counter | Rising counts are the only saturation or crash evidence the deployment produces on its own |

Two operational consequences dominate. First, the only measured capacity figure available to a sizing decision is memory, so a host memory limit is the one bound that can be set from evidence rather than from guesswork. Second, disk monitoring is not a housekeeping concern but a durability one: `shop.db` lives in the writable layer, so the filesystem filling up is both an outage and, if the container is then replaced, a data-loss event.

### 8.7.2 Performance Metrics Collection

No performance metric is collected by the system. The process emits two text streams — access lines on stdout and lifecycle lines with tracebacks on stderr (6.5.2.2) — and neither carries a duration. Collection is therefore a host-side exercise: parse what is printed, and measure latency from outside.

**Table 8.7-2 — Performance metrics by source.**

| Metric | Source available | Status |
|---|---|---|
| Request rate by route and status | Access lines on stdout, grouped by the quoted request line and status token | Derivable post hoc; no timestamp in the line, so buckets use collector arrival time |
| Error rate | `5xx` share of access lines | Derivable post hoc |
| Restart and crash rate | `Started server process` and `Finished server process` lines on stderr, plus the runtime restart counter | Derivable, provided both descriptors are captured |
| Latency p50 and p95 | External prober only — no emitted line contains a duration | Measured baseline: `/health` 0.53 ms median, `/products` 1.28 ms, `/orders/1` 1.23 ms (6.5.3.2) |
| Saturation (thread slots, pool occupancy) | None — the 40-slot limiter and 15-connection pool are internal and unpublished | Not measurable; visible only as a 30 s stall ending in a `500` |
| Store lock wait | None | Not measurable; visible only as a 5 s stall ending in a `500` |

The minimum collection set an operator can configure without touching the application is therefore: an external HTTP prober timing a data route, a log shipper reading **both** stdout and stderr, and the runtime's own restart counter. Anything richer requires application instrumentation (6.5.2.1).

### 8.7.3 Cost Monitoring and Optimization

No cost telemetry exists. The image carries no OCI labels, the deployment carries no resource tags, and the repository names no provider account, so there is no billing dimension to attribute spend to. Because the whole system is one container with one process, cost attribution is trivial — total spend *is* the container's spend — but nothing measures or reports it.

**Table 8.7-3 — Cost-relevant levers and their effect.**

| Lever | Effect | Effort |
|---|---|---|
| Right-size the host to the measured footprint | 1 vCPU and ~128 MiB of headroom covers measured behaviour; larger hosts buy nothing because the store, not the CPU, bounds throughput | Host selection |
| Trim the image with a `.dockerignore` and a runtime-only manifest | Smaller registry storage and faster pulls; removes `.git` (356 KB against 7,605 bytes of source) and two test-only distributions | Image change only |
| Use a scale-to-zero runtime for demonstration traffic | Pay near zero at idle; matched workload must tolerate cold start and a single instance | Hosting choice |
| Avoid paying for replicas | A second replica fragments the store and adds cost without adding capacity (8.5) | None — simply not done |
| Move the store to a managed database before scaling out | The only change that converts added compute into added throughput | Code and migration work |

Two cost caveats belong in any plan built on this table. Per-request serverless pricing turns against this workload quickly at its measured peak: sustained 100 req/s is roughly 259 million requests a month, far past the request allowances bundled with serverless container offerings, so request charges dominate at that rate. And no cost optimisation can substitute for the missing volume — the cheapest host still loses every row when the container is replaced (8.2.2).

### 8.7.4 Security Monitoring

No security monitoring exists: no audit log, no failed-login counter, no anomaly detection, no file-integrity monitoring, no admission control and no dependency or image scanner (6.4.8.1, 8.4.4). What can be observed is limited to what the framework prints and what the host can inspect.

**Table 8.7-4 — Security-relevant signals available to a deployment.**

| Signal | Source | What it can detect |
|---|---|---|
| Burst of `401` access lines on `POST /login` | Access lines on stdout | Credential guessing — but with no account attribution, because no email or caller identity is logged (6.4.3.5) |
| Traceback containing `UNIQUE constraint failed` or lock errors | stderr | Registration races and store contention — and it embeds row data, including password digests, in the bound parameters (6.5.2.2) |
| Container running as root, store file mode `0644` | Host inspection | An exposure that is present from the first request, not an event to alert on |
| Any change to files under `/app` other than `shop.db` | Host file-integrity monitoring, if configured | Image tampering — nothing in the repository provides this |
| Absence of image signature or scan record | Registry or pipeline | Cannot be detected because no such artefact exists |

The first row is the sharpest limitation: the system records that *some* login failed, never *which account* was targeted, so an attack against one address is indistinguishable from ordinary traffic at the same volume.

### 8.7.5 Compliance Auditing

No compliance artefact exists to audit against: no SBOM, no scan record, no deploy log, no access log carrying identity, no retention schedule, no change-management record and no data-processing document (`README.md` is the ten-character heading `# PIT_7651`).

**Table 8.7-5 — Audit artefacts and their presence.**

| Artefact an auditor would request | Present | What its absence blocks |
|---|---|---|
| Software bill of materials | No | Supply-chain review: 7 direct pins, 23 transitive packages unresolved (6.4.9.3) |
| Vulnerability scan record | No | Evidence that pinned versions were checked against advisories |
| Deployment record tied to a commit | No | Change attribution: images are untagged and the reported version is a source literal (`app.py:12`) |
| Access log with caller identity | No | Attribution of any request to a person or account |
| Retention and erasure evidence | No | A data-subject erasure request cannot be satisfied or evidenced through the application (6.4.4.5) |
| Backup and restoration evidence | No | Any recovery-point assertion: no backup exists to test |

The three artefacts a deployment can supply without code changes are the two log streams held beyond the container's life, an external probe history, and a deploy log the operator writes; without them a review can reconstruct a failure mechanism from a captured traceback and nothing else (6.5.4.4).


## 8.8 Resource Sizing, Cost Estimates, Maintenance and Scalability

This sub-section turns the measured behaviour and the absent controls into the three figures a deployment decision needs — how much host to buy, what it costs, and what must be done to keep it running — and closes with the scalability limits that no hosting choice can lift.

### 8.8.1 Resource Sizing Guidelines

The measurements that matter are few: a resident set of roughly 91–96 MB per process (6.5.3.5), 40 AnyIO worker threads, a 15-connection pool, one SQLite writer, and a credential cost of ~27 ms of PBKDF2 work per registration or login (6.4.2.6). CPU therefore helps only credential-heavy traffic; everything else is bounded by the store.

**Table 8.8-1 — Sizing profiles.**

| Profile | vCPU | Memory | Disk |
|---|---|---|---|
| Demonstration or single developer | 1 | 128 MiB floor, 256 MiB comfortable | 1–2 GiB plus store growth |
| Small always-on service, low traffic | 1 | 256 MiB | 5 GiB, plus a backup target |
| Heaviest useful single-node profile | 2 | 512 MiB | 10 GiB, plus a backup target |

Two rules make the table actionable. Memory below the measured resident set causes the kernel to kill the process, not to degrade it, and since no limit is declared in the image every limit is a host decision. Adding vCPU above the heaviest profile buys nothing measurable: the single writer on `shop.db` and the 15-connection pool are reached long before CPU is exhausted, so further capacity requires the architectural changes in 8.8.4 rather than a bigger host.

### 8.8.2 Infrastructure Cost Estimates

The system consumes no cloud service (8.3), so its cost is exactly the cost of the host that runs one container. The figures below are vendor list prices, USD, on-demand, Linux, at a 730-hour month, as published at the time of writing; they are planning figures for the deployment, not properties of the repository, and regional, tax, currency and discount differences apply.

**Table 8.8-2 — Monthly cost of the single container by hosting option.**

| Option | Basis of charge | Estimated monthly |
|---|---|---|
| DigitalOcean Basic Droplet, 1 vCPU / 1 GiB / 25 GiB | Flat monthly, billed per second up to a 672-hour cap | $6.00 |
| AWS EC2 `t4g.micro`, 2 vCPU / 1 GiB | $0.0084/hour plus EBS at $0.08/GB-month | ≈$6.13 plus ≈$0.80 for 10 GiB |
| AWS EC2 `t4g.small`, 2 vCPU / 2 GiB | $0.0168/hour plus EBS | ≈$12.26 plus ≈$0.80 for 10 GiB |
| AWS Fargate, minimum task 0.25 vCPU / 0.5 GB | $0.04048/vCPU-hour and $0.004446/GB-hour (x86) | ≈$9.01 (≈$7.21 on ARM) |
| Google Cloud Run, always-on minimum instance | $0.000024/vCPU-second, $0.0000025/GiB-second, $0.40 per million requests | Free grant 180,000 vCPU-s, 360,000 GiB-s and 2 M requests; ≈$19/month once a 0.25 vCPU / 0.5 GiB instance runs continuously |
| Azure Container Apps, Consumption with a minimum replica | Active $0.000024/vCPU-s and $0.000003/GiB-s, idle rates for the always-on replica, $0.40 per million requests | Same free grant; idle meters make an always-on replica cost roughly the same order as Cloud Run |

**Table 8.8-3 — Recommended baseline for a single-node deployment.**

| Item | Estimated monthly | Note |
|---|---|---|
| Container host sized to the small profile | $6–$7 | One instance is the correct count: replicas fragment the store (8.5) |
| Persistent disk for `shop.db` | $0–$1 | Included in most droplet tiers; a separate volume on a cloud VM |
| Automated host backups | $1–$2 | About 20–30 % of the host price where backups are sold as an add-on |
| TLS-terminating proxy or load balancer (optional) | $0–$12 | Required to satisfy the transport obligation in 6.4.4.4; $12 is a node-priced provider example |
| **Total, single node** | **≈$8–$10 without a proxy, ≈$20–$22 with one** | Excludes registry and egress charges, which are negligible at this image size and request volume |

Two cost traps are worth stating plainly. Serverless per-request pricing inverts at this workload's measured peak: sustained 100 req/s is about 259 million requests a month, more than a hundred times the 2-million-request allowance on both Cloud Run and Container Apps, so request fees alone would exceed $100 a month. And the cheapest possible host is the most expensive choice in practice while the store has no volume, because the first container replacement destroys all data — the $1–$2 spent on persistent storage and backups is what makes every other line of the estimate meaningful.

### 8.8.3 Maintenance Procedures

No maintenance procedure exists in the repository — no runbook, no schedule, no script, no automation. The procedures below are derived from what the code actually requires, and each is stated with the cadence its failure mode justifies. Those marked *prerequisite* cannot be performed at all until the deployment adds something the image does not have.

**Table 8.8-4 — Routine maintenance for a deployed instance.**

| Task | Cadence | Detail and current state |
|---|---|---|
| Process supervision | Continuous | A host restart policy is the only automatic recovery; no `HEALTHCHECK` exists, so a hang is never detected (`Dockerfile:1-7`) |
| Log capture from both streams | Continuous | Access lines are stdout, lifecycle and tracebacks stderr; retention is a host decision, and container replacement destroys the evidence (6.5.2.2) |
| Store backup | Daily, and before every deployment | *Prerequisite:* requires a volume mounted at `/app`; copy `shop.db` while the process is stopped, or use SQLite's online backup |
| Store integrity check | Weekly | `python -c "import sqlite3;print(sqlite3.connect('shop.db').execute('PRAGMA integrity_check').fetchone())"`; `sqlite3` ships with CPython, so no extra tool is needed in the image |
| Disk capacity review | Weekly | The store grows monotonically: no retention, no purge route and no timestamp to expire on (6.5.3.5) |
| Base image refresh | Monthly | The base tag moves, so rebuilding picks up OS, CPython patch and SQLite changes; rebuild, run the three tests, smoke-test `/products`, redeploy |
| Dependency review and scan | Monthly, and on any advisory | Seven exact pins sit behind current upstream releases and nothing scans them (6.4.9.3) |
| TLS certificate renewal | Within the certificate lifetime, ≤90 days | Only applies where a proxy terminates TLS; the image holds no certificate |
| Credential cost review | On guidance change | Blocked by design: the iteration count is a literal in `security.py:5,11` and no per-row parameter is stored, so a cost increase invalidates every stored digest (6.4.2.6) |
| Incident procedure rehearsal | Quarterly | Runbooks exist only as the derived procedures in 6.5.4.3; nothing in the repository documents them |

### 8.8.4 Scalability Requirements

No scalability requirement is stated anywhere in the repository, and no deployment setting raises any of the ceilings below. Each is fixed by the code, so each row names the change class that would move it rather than a host configuration.

**Table 8.8-5 — Scalability limits and what lifts them.**

| Dimension | Current ceiling | What raises it | Change class |
|---|---|---|---|
| Concurrent in-flight requests | 40 worker threads per process | An external database plus multiple processes or replicas; more threads only defer the store bottleneck | Code |
| Write throughput | One concurrent writer, 5 s lock budget then a `500` | A client-server database with row-level concurrency | Code and migration |
| Read throughput | One process, unpaginated full-table reads | Replicas behind a proxy, with pagination to bound payloads | Code |
| Store size | Unbounded growth, container-layer disk | Retention or archival, which requires a timestamp column that no table has | Code and schema |
| Response payload | Whole catalogue per request — 10,235 bytes for 200 rows and linear beyond | Pagination, filtering or a `response_model` that pins the shape | Code |
| Availability | Single instance, service gap on every deployment | Multiple instances behind a proxy, which first requires a stateless process | Code plus deployment |
| Credential throughput | ~44 hashes/s per saturating core at 120,000 iterations | More cores, or a lower iteration cost | Host, or code |
| Geographic distribution | None | Multi-region operation, which requires a shared store and a stateless process | Code plus deployment |

The deployment-side levers are therefore exactly two: buy a faster core, and mount a volume so the data outlives the container. Everything else in the table is an application change, which is why a scalability requirement for this system must be written against the store and the process model rather than against the host.


## 8.9 Network Architecture

**Determination.** The system's network architecture reduces to a single ingress hop, so there is no internal topology to document: no service mesh, no internal segmentation, no sidecar, no VPN or peering, and no egress path. The one listening socket is `0.0.0.0:8000` created by `uvicorn` from the exec-form command in `Dockerfile:7`; the only other network flow in the system's lifetime is the package-index fetch during `docker build` (`Dockerfile:4`).

**Figure 8.9-1 — Network topology.** One ingress flow into the container, one build-time egress flow, and the two flows a deployment would normally carry that do not exist here.

```mermaid
flowchart LR
    subgraph InternetZone["Untrusted network"]
        ClientNet["Browser and API clients"]
        BuildNet["Package index<br/>reachable at build time only"]
    end
    subgraph EdgeZone["Edge - not defined in the repository"]
        ProxyNet["Proxy or load balancer<br/>TLS termination and rate limiting"]
    end
    subgraph HostZone["Container host"]
        PublishNet["Published TCP 8000<br/>plain HTTP, all interfaces"]
        subgraph ProcessZone["Single process"]
            ListenNet["uvicorn listener"]
            FileNet[("shop.db<br/>filesystem, not a network service")]
        end
    end
    BuildHostNet["Build host"]
    NoEgressNet["No application egress:<br/>no HTTP client, no cloud SDK"]
    NoScrapeNet["No metrics endpoint to scrape"]
    NoStoreNet["No database network hop"]

    ClientNet --> ProxyNet
    ProxyNet -->|"HTTP forwarded"| PublishNet
    PublishNet --> ListenNet
    ListenNet --> FileNet
    BuildHostNet -->|"HTTPS to the package index"| BuildNet
    ListenNet -.->|"absent"| NoEgressNet
    ListenNet -.->|"absent"| NoScrapeNet
    FileNet -.->|"local file"| NoStoreNet
```

**Table 8.9-1 — Network flows and controls.**

| Flow | Endpoints and protocol | Control at the boundary |
|---|---|---|
| Client to container | Any client → host, TCP 8000, HTTP/1.1 in cleartext | None from the application: no TLS, no authentication on any route, no rate limit (6.4.4.4) |
| Container to store | Process → local SQLite file, no socket | Filesystem permission only, with the same identity that runs the server (`database.py:4`) |
| Build to package index | Build host → package index, HTTPS, build time only | None: no hash verification, no lock file, no index allow-list (`Dockerfile:4`) |
| Container egress | None | No outbound client exists; proxy headers are trusted only from loopback by framework default (6.3.4.3) |
| Scrape or probe traffic | External prober → `GET /health` over port 8000 | The probe must be external, because no `HEALTHCHECK` and no metrics endpoint exist |

**Deployment implication.** Because there is exactly one ingress port and no egress requirement, the network policy a deployer needs is correspondingly small: publish port 8000 only to the proxy or ingress, block direct access from untrusted networks, and allow egress only if the container must reach something the application does not currently use. Two obligations cannot be met inside the container at all and must be placed at the edge: TLS 1.2 or higher with a redirect and HSTS, and per-caller rate limiting, since neither a certificate nor a limiter exists in the image (6.4.7.3).


## 8.10 References

Every statement in this section rests on one of the twelve tracked files, on a structural search of the whole tree, or on a vendor list price. No Docker daemon was available while this document was written, so image size, image digest and layer contents are not reported; the build behaviour described in 8.4 is read from `Dockerfile` itself. Memory, throughput and latency figures are the measurements recorded in 6.1.3.4 and 6.5.3.5 and are cited as such rather than re-measured here.

**Repository files.**

- `Dockerfile` — the only infrastructure artefact in the repository and the source of everything in 8.1, 8.4 and 8.6: `FROM python:3.12-slim` tag-referenced on line 1, `WORKDIR /app` on line 2, the cache-ordered manifest copy and `pip install --no-cache-dir` on lines 3-4, the unfiltered `COPY . .` on line 5, `EXPOSE 8000` on line 6, and the exec-form single-worker plain-HTTP command on line 7; it declares no `USER`, `HEALTHCHECK`, `VOLUME`, `ENV` or `ARG`.
- `requirements.txt` — the seven exact `==` pins that define the image's dependency closure and establish that no cloud, monitoring, scanning or migration library is present; `httpx==0.28.1` is the only distribution capable of outbound calls and is imported only by the tests.
- `database.py` — `create_engine("sqlite:///./shop.db", ...)` on line 4, which makes the store a file relative to the working directory, fixes the single-writer and 15-connection bounds used in 8.5 and 8.8, and is why no volume and no network database hop exist; the `get_db` generator on lines 8-13.
- `app.py` — the import-time `Base.metadata.create_all` on line 11, which turns a corrupt store into a non-zero-exit start-up failure and makes a read-only filesystem fatal; the `StaticFiles` mount and `Jinja2Templates` directory literals on lines 13-14, which require `static/` and `templates/` inside the working directory; the identity literals `title="Shop Demo API"` and `version="1.0.0"` on line 12, the only version string in the system; `GET /health` returning a constant body on lines 20-22; and the eight synchronous handlers on lines 16-64 that make the process the entire service.
- `models.py` — the three tables whose absent timestamp columns rule out retention, expiry and time-series reconstruction (lines 4-24), and whose unbounded row growth drives the disk sizing in 8.8.1.
- `schemas.py` — the Pydantic request models (lines 3-16) that reject malformed bodies before a session opens, which is why a `422` never reaches the store or the error stream.
- `security.py` — PBKDF2-HMAC-SHA256 at 120,000 iterations on lines 5 and 11, the source of the ~27 ms credential cost that makes CPU relevant only to registration and login traffic, and the hardcoded iteration count that blocks a credential-cost change without invalidating stored digests.
- `README.md` — the ten-character heading `# PIT_7651`, establishing that no run, deploy, backup or incident documentation exists.
- `static/app.js` and `templates/index.html` — the single page and its same-origin `fetch("/products")`, which are the only client-side inputs to the topology in 8.9 and the reason no CORS, CDN or asset pipeline is needed.
- `tests/test_api.py` and `tests/test_e2e.py` — the three tests that constitute the only executable contract a build gate could enforce, and the absence of fixtures, `conftest.py` or an injectable database URL that makes a clean CI working directory a prerequisite.

**Folders.**

- `static/` — asset directory mounted at `/static`; its absence raises at import, which makes a missing directory a start-up abort rather than a degraded page.
- `templates/` — template directory holding the single page; its absence affects only `GET /`.
- `tests/` — two self-contained pytest modules with no configuration, isolation or teardown; they write to the same `shop.db` the service uses, which is why an automated test gate must control the working directory.
- Repository root as build context — 7,605 bytes of tracked source against 356 KB of `.git` history and no `.dockerignore`, the basis of the image-size findings in 8.4.3.

**Cross-referenced sections of this specification.**

- 3.3.4 — the dependency posture showing the pinned versions behind current upstream releases, which underpins the scanning obligations in 8.4.4 and 8.6.1.
- 3.6 Development & Deployment — 3.6.3 for the instruction-by-instruction image analysis that 8.4 builds on, and 3.6.4 for the required CI stages that 8.6.1 turns into a concrete pipeline with gate criteria.
- 5.4 Cross-Cutting Concerns — 5.4.5 for the concurrency, pool and lock bounds used in 8.5.2 and 8.8.4, 5.4.6 for the disaster-recovery scenarios restated as host obligations in 8.2.2, and 5.4.7 for the absent configuration seam that governs 8.2.2 and 8.5.
- 6.1 Core Services Architecture — the measured throughput (~98 req/s on one process, ~164 across two) used in 8.5 and 8.8.2.
- 6.3 Integration Architecture — 6.3.4.3 for the framework's proxy-header trust default cited in 8.9.
- 6.4 Security Architecture — 6.4.4.2 and 6.4.4.4 for the absent key material and transport security, 6.4.7.3 for the controls that must be placed at the edge, 6.4.8.3 for the remediation priority order, and 6.4.9 for the compliance determination summarised in 8.2.1 and 8.7.5.
- 6.5 Monitoring and Observability — the whole determination that detailed monitoring architecture is not applicable, the two-stream log contract, the health-check limitations, the measured resident set and per-route latency, and the runbooks that 8.7 and 8.8.3 reference rather than repeat.
- 6.6 Testing Strategy — the suite that a build gate would run and its lack of isolation.

**External sources consulted.**

- [web] AWS EC2 On-Demand pricing (US East, Linux) and the AWS price-list endpoint — `t4g.micro` $0.0084/hour and `t4g.small` $0.0168/hour, used in Table 8.8-2.
- [web] AWS Fargate pricing — $0.000011244/vCPU-second and $0.000001235/GB-second for x86, $0.0000089944 and $0.0000009889 for ARM, and the 0.25 vCPU / 0.5 GB minimum task, which fixes the $9.01 and $7.21 monthly figures.
- [web] AWS ECS and EKS Fargate documentation on task CPU and memory combinations — confirmation that 0.25 vCPU is the smallest orderable size.
- [web] Amazon EBS pricing (gp3, $0.08/GB-month) — the disk line in Table 8.8-3.
- [web] Google Cloud Run pricing — $0.000024/vCPU-second, $0.0000025/GiB-second, $0.40 per million requests, and the monthly free grant of 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests.
- [web] Microsoft Azure Container Apps pricing and the Azure Retail Prices API (eastus, USD) — the active and idle per-second rates and the identical monthly free grant, including the fact that idle meters apply to always-on minimum replicas.
- [web] DigitalOcean Droplet pricing — $6.00/month for 1 vCPU / 1 GiB / 25 GiB with per-second billing capped at 672 hours, $12.00 for 2 GiB, backup add-ons at roughly 20–30 %, and a node-priced load balancer at $12.
- [web] Secondary pricing guides for Cloud Run, Fargate-versus-EC2 break-even and DigitalOcean billing — used only to corroborate the vendor rates above; no figure in this section depends on a secondary source alone.

**Basis of the cost figures.** All prices are USD list rates, Linux, on-demand, at a 730-hour month, as published when this document was written; they exclude tax, currency conversion, committed-use discounts, registry storage and egress. The Cloud Run and Container Apps rows of Table 8.8-2 quote the gross always-on cost of a 0.25 vCPU / 0.5 GiB instance (≈$19/month before allowances); applying each provider's monthly free grant to a single always-on instance reduces that to roughly $14/month, and both figures rise sharply with request volume because the measured peak of ~98 req/s exceeds the 2-million-request allowance by two orders of magnitude. Table 8.8-3 is the recommended baseline and is stated as a range for that reason.

**Scope of the hosting claims.** Every statement about the source-control and hosting setup is limited to what the checkout and its git metadata show: two commits, the branches `main` and `Dec09_PIT`, zero tags, the remote URL, and the absence of any workflow, webhook consumer, pipeline definition or infrastructure-as-code file in the tree. Repository settings held by the hosting service — branch protection, required checks, access control — were not inspected and are not asserted.


# 9. Appendices

## 9.1 Supplemental Technical Reference

This sub-section consolidates reference material that supports the preceding eight sections but does not belong to any one of them: the documentation conventions this specification uses, every behaviour-determining constant in the twelve tracked files, one side-by-side card for each operation, the record of how the pinned manifest actually resolved, the repository's own identity and provenance strings, the procedure that reproduces the verified behaviour, and a map from each artifact to the section that governs it. Values are read from the files named beside them; values marked *measured* were observed at runtime on the pinned stack (`fastapi 0.115.12`, `sqlalchemy 2.0.38`, `pydantic 2.10.6`, `starlette 0.46.2`, `uvicorn 0.34.0`, `jinja2 3.1.5`, `pytest 8.3.4`, `httpx 0.28.1`, Python 3.12.3, `sqlite3` 3.45.1). Nothing here introduces a component, dependency or framework choice absent from sections 1 through 8.

### 9.1.1 Documentation Conventions and Identifier Schemes

**Table 9.1-1 — Conventions applied throughout this specification.**

| Convention | Form | Example | Established by |
|---|---|---|---|
| Feature identifier | `F-nnn`, three digits, assigned in domain order — identity, catalogue, ordering, presentation, platform | `F-001` Buyer Registration through `F-010` Persistence Bootstrap and Session Management | 2.1, 2.2 |
| Requirement identifier | `<feature-id>-RQ-nnn` | `F-006-RQ-004` — order total derived only from the stored catalogue price | 2.2 |
| Priority grade | Must-Have, Should-Have, Could-Have | `F-007-RQ-004` is Could-Have because it records present behaviour rather than a product goal | 2.2 |
| Table label | `Table <section>-<n>`, numbered within its section | `Table 9.1-1` is this table; `Table 6.4-10` records credential-storage parameters | 2.2 onward |
| Figure label | `Figure <section>-<n>` | `Figure 6.4-1` registration flow | 4.2 onward |
| Source citation | Repository-relative path with line numbers | `app.py:49-58` is the whole order-placement handler | 1.2 onward |
| Evidence qualifier | "Probe" or "measured" marks behaviour confirmed by request against the pinned stack rather than asserted by a test | "probe: duplicate email returns 409" | 2.2, 6.x |
| Architecture decision | `ADR-nn` | `ADR-08` standard-library PBKDF2 and `ADR-09` credential check without session state | 5.3 |
| Absence statement | A claim that a mechanism does not exist is backed by a search of all twelve tracked files, including code embedded in HTML and JS | "no `logging` import in any tracked file" | 1.3, 5.4 |

The two qualifiers carry weight for a reader auditing this document. A statement attributed to a **test** is enforced by the suite in `tests/`; a statement attributed to a **probe** is a measurement that no test protects, and section 2.5 records that distinction per requirement. Timings anywhere in the document are single-host development measurements, meaningful only relative to one another in the same run.

### 9.1.2 Consolidated Constants Register

Every literal that changes how the system behaves, in one place. There is no configuration layer — `database.py:4` and `app.py:12-14` hold the only wiring values, and no `os.environ`, no `getenv` and no Pydantic `BaseSettings` exists in any tracked file (5.4.7) — so these constants are the complete configuration surface.

**Table 9.1-2 — Persistence constants.**

| Constant | Value | Defined in | Behaviour it fixes |
|---|---|---|---|
| Datastore URL | `sqlite:///./shop.db` | `database.py:4` | One SQLite file resolved from the process working directory, so the same image yields a different database per launch directory |
| Thread-sharing flag | `connect_args={"check_same_thread": False}` | `database.py:4` | Lets the pooled connection be used from FastAPI's AnyIO worker threads |
| Session semantics | `autocommit=False`, `autoflush=False` | `database.py:5` | Writes persist only on an explicit `commit()`; nothing is flushed implicitly before a query |
| Schema bootstrap | `Base.metadata.create_all(bind=engine)` at import | `app.py:11` | Three tables and four indexes are created on every process start; the only DDL path, since no migration tool is installed |
| Connection pool | `QueuePool`, size 5, max overflow 10, checkout timeout 30.0 s — *measured* | SQLAlchemy 2.0 default for a file SQLite URL; no pool setting appears in source | At most 15 live connections; the 16th waits 30 s, then raises, which surfaces as a 500 |
| SQLite lock wait | `busy_timeout` 5000 ms — *measured* | `sqlite3` driver default; no `PRAGMA` is issued anywhere | A write lock held elsewhere turns a request into a 500 after 5 s |
| Journal mode | `journal_mode=delete` (rollback journal) — *measured* | `sqlite3` default | Readers block behind a writer; there is no WAL concurrency |
| Foreign-key enforcement | `foreign_keys=0` — *measured* | `sqlite3` default | The `ForeignKey` declarations in `models.py:21-22` are documentation only; `app.py:51-54` is the real referential guard |
| Page cache | `cache_size=-2000` = 2 MiB — *measured* | `sqlite3` default | The only caching tier in the system |

**Table 9.1-3 — Credential and validation constants.**

| Constant | Value | Defined in | Behaviour it fixes |
|---|---|---|---|
| Key derivation | PBKDF2-HMAC-SHA256, 120,000 iterations | `security.py:5`, `security.py:11` | The work factor is a literal in both functions, so the two must change together; ~23 ms per derivation measured in 6.1 dominates registration and login latency |
| Salt | 16 bytes from `os.urandom` | `security.py:4` | A fresh 128-bit salt per hash, so identical passwords store differently |
| Stored format | 32 hex salt + `$` + 64 hex digest = 97 characters | `security.py:6` | Fits `users.password_hash` `String(256)` with headroom; carries no algorithm or iteration metadata |
| Comparison | `hmac.compare_digest` over the hex digests | `security.py:12` | Constant-time verification |
| Malformed-stored behaviour | `except (ValueError, TypeError): return False` | `security.py:13-14` | Fail-closed: a corrupted row can never authenticate any password |
| `name` bounds | 2 to 80 characters | `schemas.py:4` | Mirrors `users.name` `String(80)` |
| `email` validation | `EmailStr` — syntax and IDNA only, `check_deliverability=False` | `schemas.py:5` | No DNS or mailbox check, and no case folding, so `A@x` and `a@x` are distinct accounts |
| `password` bounds | 8 to 128 characters | `schemas.py:6` | The entire password policy: no complexity, blocklist or breach-corpus rule |
| `price` bound | `gt=0` | `schemas.py:10` | Zero and negative prices rejected before the handler; no upper bound |
| `stock` bound | `ge=0` | `schemas.py:11` | Non-negative, and required in every request even though the column declares `default=0` |
| `quantity` bound | `ge=1` | `schemas.py:16` | Whole units only; no ceiling, and no comparison against `stock` |
| Money arithmetic | `round(product.price * payload.quantity, 2)` | `app.py:56` | The only monetary computation in the system; binary floating point, so totals are exact only where the operands are |

**Table 9.1-4 — Runtime and interface constants.**

| Constant | Value | Defined in | Behaviour it fixes |
|---|---|---|---|
| Listen address | `0.0.0.0:8000`, single `uvicorn` process | `Dockerfile:6-7` | One worker, no `--workers`, `--proxy-headers`, `--log-level` or `--reload` |
| Concurrency ceiling | 40 AnyIO worker-thread tokens — *measured* | AnyIO default; the synchronous handlers are dispatched there | At most 40 handlers execute at once, independent of the 15-connection pool |
| Static mount | `/static` → `static/` | `app.py:13` | Serves `static/app.js` with `ETag` and `Last-Modified`, no `Cache-Control` |
| Template directory | `templates/` | `app.py:14` | `Jinja2Templates` reads `index.html` from the working directory |
| Template context | `{"request": request}` only | `app.py:18` | The template holds no Jinja2 expression, so every request returns identical bytes |
| API identity | `title="Shop Demo API"`, `version="1.0.0"` | `app.py:12` | The strings published in `/openapi.json` (`info.title`, `info.version`) |
| DOM contract | `button#load` and `pre#output` | `templates/index.html:4`, `static/app.js:1-2` | The whole interface between markup and script; removing either id breaks the browser flow |
| Route table | 12 HTTP routes plus one static mount | `app.py:16-64`, framework | 8 application routes on 7 paths, 4 framework documentation routes, 1 mount |

### 9.1.3 Operation Reference Card

The eight application operations with request, success and failure side by side — the form a client implementer needs, complementing the requirement-level detail in 2.2 and the contract analysis in 6.3.

**Table 9.1-5 — Application operations (`app.py:16-64`).**

| Operation | Request contract | Success | Failure responses |
|---|---|---|---|
| `GET /` | None; renders `templates/index.html` with `{"request": request}` | 200 `text/html`, byte-identical on every call | None defined in the handler |
| `GET /health` | None; declares no dependency, so no session opens | 200 `{"status":"ok"}`, asserted by exact-body equality in `tests/test_api.py:7` | None |
| `POST /users` | `UserCreate` — `name` 2–80, `email` `EmailStr`, `password` 8–128 | 201 `{id, name, email}`; `password_hash` never returned | 409 `Email already registered`; 422 validation array; 500 when two registrations race the unique index |
| `POST /login` | `UserCreate` reused, so `name` is required although unused | 200 `{message: "Login successful", user_id}`; no token, cookie or session issued | 401 `Invalid credentials` for both unknown email and wrong password; 422 validation array |
| `GET /products` | None; query parameters are accepted and ignored | 200 JSON array of `{id, name, price, stock}` ordered by `id`, unbounded | None |
| `POST /products` | `ProductCreate` — `name` 2–120, `price` `gt=0`, `stock` `ge=0` | 201 stored product row, whole-row serialised | 422 validation array |
| `POST /orders` | `OrderCreate` — `user_id`, `product_id`, `quantity ge=1`; any `total` field is ignored | 201 order row whose `total` is server-computed | 404 `User not found`; 404 `Product not found`; 422 validation array |
| `GET /orders/{order_id}` | Integer path parameter | 200 order row, served to any caller | 404 `Order not found`; 422 path coercion |

**Table 9.1-6 — Framework-provided routes.**

| Route | Purpose | Notes that affect an integrator |
|---|---|---|
| `/openapi.json` | OpenAPI 3.1.0 document generated from the route table | `info.title` and `info.version` come from `app.py:12`; response bodies are undocumented because no route declares `response_model`; `components.securitySchemes` and `security` are null |
| `/docs` | Swagger UI console | The page loads `swagger-ui-dist@5` from `cdn.jsdelivr.net`, so opening it requires outbound browser access even though no server code makes outbound calls |
| `/redoc` | ReDoc console | Loads `redoc@next` from the same CDN plus Google Fonts |
| `/docs/oauth2-redirect` | OAuth2 redirect helper shipped with FastAPI | Present and unused, because no security scheme is declared |
| `/static/*` | `StaticFiles` mount over `static/` | Path normalisation makes `GET /static/../shop.db` a 404, so the data file is not reachable through the mount |

Failure responses carry no machine-readable code: the four deliberate `HTTPException` literals are prose (`Invalid credentials`, `Email already registered`, `User not found`, `Product not found`, `Order not found`), and anything unhandled becomes the 21-byte plain-text `Internal Server Error` from Starlette's default server-error middleware (4.7, 5.4.3). For that reason a client should branch on status code, never on `detail` text.

### 9.1.4 Dependency Resolution Record

`requirements.txt` declares seven dependencies, each an exact `==` pin with no marker, hash, index override or constraint file anywhere in the repository. The transitive closure is **not** recorded: no lockfile, no `pip.conf`, no `constraints.txt`. The versions below are a record of one resolution of the manifest in a clean virtual environment on Python 3.12.3, which is why they should be read as an observed snapshot rather than as a reproducible lock.

**Table 9.1-7 — Direct declarations and their observed resolution.**

| Declared pin | Resolved with it (observed) | Role in this system |
|---|---|---|
| `fastapi==0.115.12` | `starlette` 0.46.2, `pydantic` 2.10.6, `anyio` 4.16.0, `typing_extensions` 4.16.0 | Routing, request validation, OpenAPI generation, and the `TestClient` the tests drive |
| `uvicorn[standard]==0.34.0` | `uvloop` 0.24.0, `httptools` 0.9.0, `watchfiles` 1.3.0, `websockets` 17.4, `python-dotenv` 1.2.4, `PyYAML` 6.0.4, `click` 8.5.1, `h11` 0.16.0 | The server in the image; the `standard` extra supplies the loop and parser. `websockets` is installed but no WebSocket route exists, and `python-dotenv` is installed but no code reads environment variables |
| `sqlalchemy==2.0.38` | `greenlet` 3.5.6 | Engine, session factory, declarative base and all ORM access; used in 1.x legacy style (`Column`, `declarative_base()`, `db.query(...)`) on the 2.0 library |
| `pydantic[email]==2.10.6` | `pydantic_core` 2.27.2, `annotated-types` 0.8.0, `email-validator` 2.4.0, `dnspython` 2.9.2, `idna` 3.21 | The three request contracts; the `email` extra enables `EmailStr`, called with `check_deliverability=False` so no DNS lookup occurs |
| `jinja2==3.1.5` | `MarkupSafe` 3.0.4 | Template rendering for `GET /`, which supplies no variables |
| `pytest==8.3.4` | `pluggy` 1.7.0, `iniconfig` 2.3.1, `packaging` 26.4 | The test runner only; note that it is a production manifest entry and therefore ships inside the image |
| `httpx==0.28.1` | `httpcore` 1.0.9, `h11` 0.16.0, `certifi` 2026.11.20 | The transport behind `fastapi.testclient`; no application code imports it |

Resolution facts that constrain any reproduction:

- **Closure size.** Seven direct pins plus twenty-three transitive packages resolved to thirty installed distributions. Because the repository records only the seven, two environments built from it on different dates can differ in the other twenty-three.
- **Platform-conditional members.** `uvloop` is excluded on Windows, Cygwin and PyPy; `greenlet` installs only on the architectures SQLAlchemy lists; `pytest` pulls `colorama`, `tomli` and `exceptiongroup` only on win32 or Python below 3.11. The closure is therefore not identical across platforms.
- **Python floor.** `starlette` 0.46.2 requires Python 3.9 or newer and is the binding constraint; the image ships 3.12 (`Dockerfile:1`), which the pinned set and the suite both exercise.
- **Deliberately absent packages.** No `alembic` (no migrations), no `passlib`, `bcrypt` or `argon2-cffi` (so `security.py`'s standard-library PBKDF2 is the only hashing path), no `pyjwt`, `python-jose`, `authlib` or `itsdangerous` (no token can be signed or a session cookie protected), no `python-multipart` (no route can accept a form or file upload), no `gunicorn` (one server process), and no `orjson` or `ujson` (the standard-library JSON serializer is the only one).

### 9.1.5 Repository Identity and Provenance Record

The repository carries three unreconciled labels — a project identifier, an API title and a page title — and this table keeps them separate rather than merging them into a single product name, as 1.2.1 explains.

**Table 9.1-8 — Identity strings and provenance.**

| Item | Observed value | Location |
|---|---|---|
| Project identifier | `PIT_7651` — the entire content of the file, with no trailing newline | `README.md:1` |
| Expansion of `PIT` | "Proactive Insights Testing", the phrase the page's own description supplies | `templates/index.html:3` |
| API title and version | `Shop Demo API`, `1.0.0` — published as `info.title` and `info.version` in `/openapi.json` | `app.py:12` |
| Page title and heading | `Shop Demo` in both `<title>` and `<h1>` | `templates/index.html:2-3` |
| Page description | "Sample application for Proactive Insights Testing validation." | `templates/index.html:3` |
| Tracked inventory | 12 files totalling 188 counted lines: `app.py` 64, `models.py` 24, `tests/test_e2e.py` 19, `schemas.py` 16, `security.py` 14, `database.py` 13, `tests/test_api.py` 11, `static/app.js` 9, `Dockerfile` 7, `requirements.txt` 7, `templates/index.html` 4 | `git ls-files`, `wc -l` |
| Branches | `Dec09_PIT` (checked out), `main`, `origin/main`, `origin/Dec09_PIT` | `git branch -a` |
| History | Two commits: `46f5420` "Initial commit" adding only `README.md`, then `b0296e3` "Add files via upload" adding the other eleven files in one batch | `git log --oneline` |
| Absent governance artifacts | No `LICENSE`, no `SECURITY.md`, no `pyproject.toml` or `setup.py`, no `.gitignore`, no `.dockerignore`, no CI workflow, no version tag | repository root listing |
| Runtime baseline | Python 3.12.3 with `sqlite3` library 3.45.1 — *measured*; the library version comes from the base image, not from any pin | `Dockerfile:1` |

Two consequences follow for anyone citing this system: the version string `1.0.0` is a code literal with no tag or build metadata behind it, so it cannot identify a deployed artifact; and the absence of a distributable packaging file means the modules are importable only from the working directory, which is exactly the constraint the test entry point runs into in 9.1.6.

### 9.1.6 Local Reproduction Procedure

The repository ships no automation for any of these steps — no CI workflow, no `Makefile`, no `docker-compose.yml` — so they reproduce the verified behaviour by hand.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # 7 exact pins; resolves 30 distributions
python -m pytest -q               # 3 passed, 1 warning on Python 3.12.3
```

```bash
uvicorn app:app --host 127.0.0.1 --port 8000
# then: curl -s localhost:8000/health  ->  {"status":"ok"}
#       open  localhost:8000/docs     ->  Swagger UI
```

For the container path the repository supplies only the build definition: `docker build -t shop-demo .` followed by `docker run -p 8000:8000 shop-demo`. No container runtime was available in the environment where this specification was produced, so the image itself is unbuilt and unmeasured here; the application behaviour above was verified by running the pinned stack directly.

**Table 9.1-9 — Reproduction caveats, each observed.**

| Caveat | Detail | Consequence |
|---|---|---|
| Test entry point | Bare `pytest` fails with two collection errors, `ModuleNotFoundError: No module named 'app'`, because `tests/` has no `__init__.py`, no `conftest.py` and no `pythonpath` setting | Run `python -m pytest` from the repository root; invoking the console script or running from another directory fails |
| Import-time side effect | Importing `app` executes `create_all` at `app.py:11` | `shop.db` appears before the first request — `pytest --collect-only` creates it too |
| No test isolation | No fixture, no teardown, no `dependency_overrides`, no temporary database | Each run appends a user, a product and an order to the same `shop.db` the service uses |
| Re-run safety | `tests/test_e2e.py:8` builds the buyer email as `buyer-<uuid4().hex[:8]>@example.com` | The suite passes repeatedly only because of that random suffix; any fixed email would fail on the second run with 409 |
| Shared-state flake | A test asserting the catalogue's size depends on rows left by earlier runs | Such assertions pass on a fresh database and fail on the second run |
| Timings | Per-derivation KDF cost (~23 ms) and per-route latencies recorded in 4.8 and 6.1 are single-host values | Compare them only within one run; the repository defines no latency target |

### 9.1.7 Artifact-to-Specification Map

Which section governs which file, so a reader can move from an artifact to the analysis of it without searching.

**Table 9.1-10 — Documentation map.**

| Artifact | What it contains | Documented in |
|---|---|---|
| `app.py` | Composition root, the import-time schema bootstrap, all 8 handlers | 1.2, 4.2, 5.1, 6.3 |
| `database.py` | Engine, session factory, declarative base, `get_db()` generator | 3.5, 5.2, 6.2 |
| `models.py` | `users`, `products`, `orders` — columns, constraints, indexes | 6.2 |
| `schemas.py` | `UserCreate`, `ProductCreate`, `OrderCreate` and every validation bound | 2.2, 6.3 |
| `security.py` | `hash_password` and `verify_password`; the whole cryptographic surface | 6.4 |
| `templates/index.html`, `static/app.js` | The single screen and its single interaction | 7.5, 7.6 |
| `tests/test_api.py`, `tests/test_e2e.py` | Three tests, no fixtures, no configuration | 6.6 |
| `requirements.txt`, `Dockerfile` | Seven exact pins and the single-stage image | 3.3, 3.6, 8.4, 8.6 |
| `README.md` | The single identifier string `# PIT_7651` | 1.2, 9.1.5 |

**Figure 9.1-1 — Repository artifacts and the sections that govern them.**

```mermaid
flowchart LR
    subgraph Artifacts["Tracked repository artifacts"]
        AppPy["app.py<br/>composition root, 8 operations"]
        DbPy["database.py<br/>engine, session factory, get_db"]
        ModelsPy["models.py<br/>users, products, orders"]
        SchemasPy["schemas.py<br/>3 request contracts"]
        SecurityPy["security.py<br/>PBKDF2 hash and verify"]
        Assets["templates/index.html<br/>static/app.js"]
        TestModules["tests/test_api.py<br/>tests/test_e2e.py"]
        BuildManifest["Dockerfile<br/>requirements.txt"]
    end
    subgraph Sections["Governing specification sections"]
        Sec22["2.2 Functional Requirements"]
        Sec35["3.5 Databases and Storage"]
        Sec42["4.2 High-Level System Workflow"]
        Sec51["5.1 High-Level Architecture"]
        Sec62["6.2 Database Design"]
        Sec64["6.4 Security Architecture"]
        Sec66["6.6 Testing Strategy"]
        Sec76["7.6 User Interactions"]
        Sec86["8.6 CI/CD Pipeline"]
    end
    AppPy --> Sec42
    AppPy --> Sec51
    AppPy --> Sec22
    DbPy --> Sec35
    DbPy --> Sec62
    ModelsPy --> Sec62
    SchemasPy --> Sec22
    SecurityPy --> Sec64
    Assets --> Sec76
    TestModules --> Sec66
    BuildManifest --> Sec86
```


## 9.2 Glossary

Definitions are written for a reader who has the code open, and each term is anchored to the artifact that demonstrates it. Where a term names a mechanism this system does **not** have, the entry says so and points to the evidence of its absence, because several of those absences are load-bearing architectural facts (1.3, 5.4).

**Table 9.2-1 — Glossary of terms used in this specification.**

| Term | Definition | Anchor |
|---|---|---|
| Application route | One of the eight request handlers the repository declares, as distinct from the four documentation routes FastAPI adds by itself. The eight sit on seven paths because `/products` answers both GET and POST. | `app.py:16-64`; route table in 9.1.3 |
| Append-only store | A database in which rows are only ever inserted: no `UPDATE`, `DELETE`, `.update()` or `.delete()` call exists in any tracked file, and no route exposes one | `app.py:16-64`, `models.py:4-24` |
| Bind parameter | A value passed to the database separately from the SQL text, so the driver never parses it as code. Every predicate in the repository uses them, which is why an injection-shaped product name is stored verbatim as data | `app.py:26,34,41,51-52,62` |
| Busy timeout | The interval SQLite waits for a competing lock before returning `SQLITE_BUSY`. Defaults to 5,000 ms here because no `PRAGMA` is issued, and the driver error reaches the client as a plain 500 | measured; `database.py:4` |
| Catalogue | The product domain: the `products` table and the `GET`/`POST /products` operations that read and extend it | `models.py:11-16`, `app.py:39-47` |
| Composition root | The single module that constructs the application and holds every handler. `app.py` builds the schema, the `FastAPI` instance, the static mount and the template environment once, at import time | `app.py:11-14` |
| Concurrency ceiling | The number of handler invocations that can execute at once. Two independent limits apply: 40 AnyIO worker-thread tokens for the synchronous handlers, and 15 pooled database connections | measured; 5.4.5 |
| Connection pool | The reusable set of database connections behind the engine: `QueuePool` with size 5 and max overflow 10, so a sixteenth concurrent checkout waits 30 s before failing | measured; `database.py:4` |
| Constant-time comparison | A comparison whose duration does not depend on where two values first differ, preventing an attacker from recovering a value byte by byte. Used for password verification | `security.py:12` |
| Credential check | The operation `POST /login` performs: it verifies a password against a stored digest and returns a message plus a user id. It is not authentication, because it issues no token, cookie or server-side session | `app.py:32-37`; 6.4.2.3 |
| Declarative base | The SQLAlchemy registry object (`Base`) that the three mapped classes inherit from and that `create_all` reads to emit DDL | `database.py:6`, `models.py:4-24` |
| Dependency injection | FastAPI's mechanism for supplying a handler argument from a callable rather than from the request. The only dependency in the repository is `Depends(get_db)`, which opens the per-request session | `app.py:25,33,40,44,50,61` |
| Digest | The 97-character credential artefact actually stored: 32 hex characters of salt, a `$` separator, and 64 hex characters of PBKDF2 output. It is one-way and carries no algorithm or iteration metadata | `security.py:6` |
| Fail-closed | Behaviour that denies access when its own inputs are unusable. `verify_password` returns `False` — never an exception — for a truncated, non-hex or separator-less stored value | `security.py:9-14` |
| Handler | A synchronous Python function bound to a route with a decorator. FastAPI runs each in an AnyIO worker thread, which is why the application's concurrency is bounded by thread slots as well as by connections | `app.py:16-64` |
| Iteration count (work factor) | The number of PBKDF2 rounds applied per derivation: 120,000 here, written as a literal in both `hash_password` and `verify_password`. It is the dominant cost of registration and login | `security.py:5,11` |
| Liveness and readiness | Two distinct probes. Liveness asks whether the process answers HTTP — `GET /health` does exactly that and touches no dependency. Readiness asks whether the service can serve traffic, which nothing implements, so `/health` stays green during a storage failure | `app.py:20-22`; 6.5.3 |
| Migration | A versioned script that evolves an existing schema. None exists: `create_all` creates missing tables and never alters an existing one, so a model change requires discarding `shop.db` | `app.py:11`; no `alembic` in `requirements.txt` |
| Order | The repository's commercial record: a buyer id, a product id, an integer quantity and a server-computed total. It is a price record, not a financial transaction — no payment, status, shipping or tax field exists | `models.py:18-24`, `app.py:49-58` |
| Probe | This specification's term for a behaviour confirmed by issuing a request against the running pinned stack, as opposed to one asserted by a test in `tests/`. A probe is evidence, not a regression guarantee | convention in 9.1.1; 2.5 |
| Request-scoped session | One SQLAlchemy `Session` per request, created by `get_db()`, yielded to the handler and closed in a `finally`. Closing discards nothing and rolls nothing back explicitly, because no handler opens a multi-statement transaction | `database.py:8-13` |
| Rollback journal | SQLite's default journal mode (`delete`), in which a writer blocks readers and readers block a writer. The alternative, write-ahead logging, is not enabled | measured; 3.5 |
| Schema bootstrap | The import-time side effect that makes deployment provisioning-free: `Base.metadata.create_all(bind=engine)` emits `CREATE TABLE` for anything missing the first time a process starts in a directory | `app.py:11` |
| Single-stage image | A container build with one `FROM` instruction and no intermediate builder stage, so compilers and package caches that produced the artefact remain in the shipped layer | `Dockerfile:1-7` |
| Static mount | A Starlette `StaticFiles` handler mounted at a URL prefix and backed by a directory. Here `/static` serves the repository's `static/` folder, which holds only `app.js` | `app.py:13` |
| Traceability identifier | The stable label that ties a requirement to its feature and to the tests and gaps recorded against it: `F-nnn` for a feature, `F-nnn-RQ-nnn` for a requirement | 2.1, 2.2, 2.5 |
| Trust boundary | A line across which data moves from one level of trust to another. Four exist — browser to HTTP edge, edge to process, process to data store, operator to container — and the repository enforces none of them itself | 6.4.1 |
| Unpaginated collection | A list endpoint with no limit, offset, cursor or filter parameter. `GET /products` returns the entire table on every call, and query parameters are accepted and ignored | `app.py:39-41` |
| Validation envelope | The 422 response body: Pydantic's array of objects carrying `type`, `loc`, `msg`, `input` and `ctx`. Because the text comes from the library, only the status code is a stable contract | `schemas.py:3-16`; `tests/test_api.py:9-11` |
| Whole-row serialization | Returning an ORM instance directly instead of a declared response schema. No route in the repository declares `response_model`, so any column added to a table is published by the existing handler with no code change | `app.py:41,47,58,64` |
| Working-directory-relative path | A filesystem path resolved against the process's current directory rather than the module's location. `shop.db`, `static/` and `templates/` are all relative, so the same code reports different data depending on how it is launched | `database.py:4`, `app.py:13-14` |
| Zero-provisioning datastore | A store that needs no server, credential, schema migration or setup step before first use: the file is created on first connect and its tables on first import | `database.py:4`, `app.py:11` |


## 9.3 Acronyms

Each acronym below is expanded as it is used in this specification, with the specific sense it carries for this repository. Expansions follow the standard cited in the section that introduces the term; where the repository itself supplies the reading, the anchor is given.

**Table 9.3-1 — Acronyms used in this document.**

| Acronym | Expansion | Meaning in this specification |
|---|---|---|
| ADR | Architecture Decision Record | A numbered decision record in 5.3 that states a choice and its consequences; `ADR-08` standard-library PBKDF2, `ADR-09` credential check without session state, `ADR-12` no configuration layer, `ADR-13` unpinned transitive closure |
| API | Application Programming Interface | The eight operations the repository declares over HTTP, returning JSON except for the HTML page at `GET /` |
| ASGI | Asynchronous Server Gateway Interface | The Python server interface the application is written against: `uvicorn` serves it in the image, and `fastapi.testclient` drives it in-process with no socket |
| ASVS | Application Security Verification Standard (OWASP) | The verification baseline whose access-control and password-storage requirements 6.4 assesses the code against |
| AWS | Amazon Web Services | The cloud provider whose published prices and instance types 8.8 uses for cost estimates; no AWS service is used by the code |
| CDN | Content Delivery Network | An external host serving static assets; `cdn.jsdelivr.net` supplies `swagger-ui-dist` and `redoc` to `/docs` and `/redoc`, the only outbound browser fetches in the system |
| CI/CD | Continuous Integration / Continuous Delivery | Automated build, test and release pipelines; none exists in the repository (8.6) |
| CORS | Cross-Origin Resource Sharing | The browser policy expressed by `Access-Control-*` headers. No `CORSMiddleware` is registered, so no such header is emitted, and the bundled page needs none because it calls the same origin |
| CSP | Content Security Policy | The `Content-Security-Policy` response header, which restricts what a page may load; no route emits one |
| CSRF | Cross-Site Request Forgery | Forging a state-changing request with a victim's ambient credentials. No cookie is ever issued, so the classic vector is absent — although every state-changing route is anonymous anyway (6.4.2.3) |
| CSS | Cascading Style Sheets | The styling language; the repository contains no stylesheet, `<style>` block or `class` attribute |
| DDL | Data Definition Language | The `CREATE TABLE` and `CREATE INDEX` statements SQLAlchemy emits from `create_all` at import |
| DOM | Document Object Model | The browser's parse tree of the page. The two element ids `load` and `output` are the whole interface between `templates/index.html` and `static/app.js` |
| EBS | Elastic Block Store | AWS block storage; `gp3` pricing is one input to the storage estimate in 8.8 |
| ERD | Entity-Relationship Diagram | The diagram type 6.2 uses to present the three tables and their key relationships |
| FK | Foreign Key | `orders.user_id` and `orders.product_id`. Declared in the model but not enforced by the driver (`foreign_keys=0`), so the handler's existence checks are the real guard |
| GDPR | General Data Protection Regulation | The EU data-protection regime whose erasure and confidentiality obligations 6.4.9 maps against the `users` and `orders` data |
| GiB | Gibibyte (1,073,741,824 bytes) | The unit for memory and image figures; distinct from GB as used in vendor pricing |
| HMAC | Hash-based Message Authentication Code | The keyed construction inside `PBKDF2-HMAC-SHA256`, and the family `hmac.compare_digest` comes from |
| HSTS | HTTP Strict Transport Security | The `Strict-Transport-Security` header that forces HTTPS on later visits; absent, because the image serves plain HTTP |
| HTML | HyperText Markup Language | The format of the single page served at `GET /`, rendered from `templates/index.html` |
| HTTP, HTTPS | HyperText Transfer Protocol, HTTP Secure | `HTTP/1.1` is the only protocol the pinned server stack can speak (no HTTP/2 library is installed); HTTPS is not terminated anywhere in the image |
| IaC | Infrastructure as Code | Declarative infrastructure definitions such as Terraform or Helm charts; absent — the `Dockerfile` is the only infrastructure artifact in the tree |
| IP | Internet Protocol | The address dimension of rate limiting and of the access log's client field; no per-IP control exists |
| ISO | International Organization for Standardization | As in ISO/IEC 27001, one of the assurance regimes 6.4.9 scopes |
| JS | JavaScript | The language of `static/app.js`, a classic (non-module) browser script with no build step |
| JSON | JavaScript Object Notation | The wire format of every API response except the HTML page, serialised by the standard library since no faster serialiser is pinned |
| JWT | JSON Web Token | A signed bearer token format; none is issued, and no JWT library is pinned |
| KDF | Key Derivation Function | The family `security.py` implements: PBKDF2 over HMAC-SHA-256, used to make a password expensive to guess rather than to encrypt it |
| KMS | Key Management Service | A managed store for cryptographic keys; absent, because no application key or secret exists to store |
| KPI | Key Performance Indicator | A business or operational measure. The repository defines none: no metric endpoint, no dashboard, no benchmark (1.2.3) |
| LDAP | Lightweight Directory Access Protocol | An enterprise directory protocol named among the absent identity-federation options in 6.4.2.1 |
| MFA | Multi-Factor Authentication | Authentication requiring more than one factor class; absent — passwords are the single factor |
| NIST | National Institute of Standards and Technology | The US standards body whose SP 800-63B and SP 800-132 guidance 6.4 applies to the password policy and salt length |
| OIDC | OpenID Connect | The identity layer over OAuth 2.0; no OIDC client, issuer or discovery document exists in the repository |
| ORM | Object-Relational Mapping | SQLAlchemy, which maps the three declarative classes onto tables and produces bound-parameter SQL |
| OTP | One-Time Password | A single-use code; `TOTP` and `HOTP` are its time-based and counter-based variants, neither of which is implemented |
| OWASP | Open Worldwide Application Security Project | The source of the Password Storage, Authentication, TLS and Top 10 guidance invoked in 6.4 and repeated in 9.1.4's note on the KDF cost |
| PBKDF2 | Password-Based Key Derivation Function 2 | The derivation `security.py` applies at 120,000 iterations of HMAC-SHA-256 over a 16-byte salt |
| PCI DSS | Payment Card Industry Data Security Standard | The cardholder-data standard that 6.4.9 scopes out, because no payment instrument or card field exists in the system |
| PIT | Proactive Insights Testing | The phrase behind the repository identifier `PIT_7651`, taken from the page description "Sample application for Proactive Insights Testing validation" (`templates/index.html:3`) |
| PK | Primary Key | The autoincrementing `id` column on `users`, `products` and `orders`, and the lookup key for every read |
| RBAC | Role-Based Access Control | An authorization model of roles and permissions; absent, since `users` has no role column and no route evaluates a policy |
| REST | REpresentational State Transfer | The architectural style of the JSON surface: resource-shaped paths and HTTP verbs. It is conventional rather than conformant — no versioning, no hypermedia, no pagination |
| RSS | Resident Set Size | The physical memory a process holds; used in 6.1 for the ~91–96 MB per `uvicorn` process measurement |
| SAML | Security Assertion Markup Language | An XML federation protocol named among the absent identity options; no SAML library is pinned |
| SHA | Secure Hash Algorithm | As in SHA-256, the hash inside `PBKDF2-HMAC-SHA256` |
| SLA | Service Level Agreement | A committed service target. None is defined by the repository: no latency, throughput or availability figure exists (4.8, 5.4.5) |
| SOC 2 | System and Organization Controls 2 | The service-organisation assurance report 6.4.9 scopes out, as no third-party service is operated |
| SQL | Structured Query Language | The query language SQLAlchemy emits; all statements use bound parameters |
| TLS | Transport Layer Security | The encryption layer for data in transit; not terminated in the image, so every request — including `POST /login` credentials — travels in cleartext |
| UI | User Interface | The single server-rendered screen at `GET /` plus its one interaction, documented in 7.1 through 7.7 |
| URL | Uniform Resource Locator | An address the system resolves. Only one is emitted by the code — `sqlite:///./shop.db` — and no absolute URL is baked into a page or response |
| UUID | Universally Unique Identifier | The random identifier `uuid.uuid4()` used in `tests/test_e2e.py:8` to keep re-runs from colliding on the unique email |
| vCPU | Virtual Central Processing Unit | The unit of compute in container and instance sizing, used throughout the 8.8 estimates |
| WAF | Web Application Firewall | The request-filtering edge control 6.4.7 places in the absent edge zone; none is configured in the repository |
| XSS | Cross-Site Scripting | Injection of executable markup into a page. No DOM sink exists: `static/app.js` writes only through `textContent` |


## 9.4 References

Every value in this appendix comes from a tracked file or from a request issued to the application on its pinned stack; no external source was consulted to produce it. The files are the authority for behaviour, and the measurements are single-host development observations recorded in 4.8, 6.1 and 6.5.

**Repository files.**

- `app.py` — the composition root and the eight application routes: the import-time `create_all` bootstrap and the API title and version (lines 11-12), the static mount and template environment (13-14), the single static page handler and the dependency-free `/health` (16-22), registration with its fixed response projection (24-30), login issuing no session (32-37), the unpaginated catalogue read (39-41), the anonymous catalogue write (43-47), order placement with the server-computed total (49-58) and the ownership-free order read (60-64). Source of Table 9.1-5, and of the route table in Table 9.1-4.
- `database.py` — the datastore URL `sqlite:///./shop.db` with `check_same_thread=False` (line 4), the `autocommit=False`, `autoflush=False` session factory (5), the declarative base (6) and the `get_db()` generator that closes the session in `finally` (8-13). Source of Table 9.1-2.
- `models.py` — the three tables and every column constraint they declare: `users` (4-9), `products` (11-16), `orders` with the two unenforced foreign keys (18-24). Source of the FK and PK glossary entries and of the append-only observation.
- `schemas.py` — all twelve validation bounds in `UserCreate` (3-6), `ProductCreate` (8-11) and `OrderCreate` (13-16). Source of Table 9.1-3 and of the validation-envelope glossary entry.
- `security.py` — the complete cryptographic surface: the 16-byte `os.urandom` salt (line 4), PBKDF2-HMAC-SHA256 at 120,000 iterations (5, 11), the `salt_hex$digest_hex` format (6), `hmac.compare_digest` (12) and the fail-closed `except (ValueError, TypeError)` (13-14). Source of the credential constants and of the measured 97-character digest.
- `requirements.txt` — the seven exact `==` pins, with no marker, hash, index override or constraint file alongside them. Source of Table 9.1-7 and of the deliberately-absent-package list.
- `Dockerfile` — the single-stage `python:3.12-slim` build, `EXPOSE 8000` and the exec-form `uvicorn app:app --host 0.0.0.0 --port 8000` command with no worker, proxy-header or log-level flag. Source of the runtime constants and of the single-stage-image term.
- `README.md` — the entire content `# PIT_7651`, the only project-identifier string in the repository.
- `templates/index.html` — the page title and heading `Shop Demo` (2-3), the description naming "Proactive Insights Testing" (3), and the `button#load` / `pre#output` / `script src="/static/app.js"` markup (4) that defines the DOM contract.
- `static/app.js` — the only client-side behaviour: the click binding on `#load`, the same-origin `fetch("/products")`, the `JSON.stringify` render into `textContent`, and the catch-all error sentence (lines 1-9).
- `tests/test_api.py` — the exact-body health assertion (6-7) and the status-only 422 assertion on a negative price (9-11), which is the pattern 9.1.3 recommends for error handling.
- `tests/test_e2e.py` — the randomised buyer email (8) that makes repeated runs safe, and the full purchase workflow asserting a total of 99.98 (7-19).

**Folders.**

- `static/` — the asset surface mounted at `/static`; contains only `app.js`, and therefore no build step, bundler or third-party client library.
- `templates/` — the presentation surface; contains only `index.html`, which holds no Jinja2 expression.
- `tests/` — two self-contained pytest modules with no `conftest.py`, no package `__init__.py`, no fixture and no teardown, which is why the suite requires the repository root as working directory and writes into the production database file.

**Repository metadata and measurement environment.**

- `git ls-files`, `git branch -a`, `git log --oneline` — the twelve-file inventory, the four branch references, and the two commits (`46f5420` "Initial commit", `b0296e3` "Add files via upload") recorded in Table 9.1-8.
- A clean virtual environment built from `requirements.txt` on Python 3.12.3 with `sqlite3` 3.45.1 — the resolution snapshot in Table 9.1-7, the pool and `PRAGMA` readings in Table 9.1-2, the 40-token thread limiter, the 97-character digest, `python -m pytest` reporting "3 passed, 1 warning", and bare `pytest` failing with `ModuleNotFoundError: No module named 'app'`.

**Cross-referenced sections of this specification.**

- 1.2 System Overview and 1.3 Scope — the project-context reading of the three unreconciled identity strings and the enumerated out-of-scope absences that 9.1.5 and 9.1.4 restate at reference level.
- 2.2 Functional Requirements Table and 2.5 Traceability Matrix — the `F-nnn` and `F-nnn-RQ-nnn` identifier scheme and the test-versus-probe distinction codified in 9.1.1.
- 3.3 Open Source Dependencies, 3.5 Databases and Storage, 3.6 Development & Deployment — the dependency and storage narrative that Table 9.1-7 and Table 9.1-2 summarise rather than replace.
- 4.2 High-Level System Workflow, 4.7 Error Handling Flows, 4.8 Timing and SLA Considerations — the request pipeline, the error terminals and the timings cited for the KDF cost and the absence of service targets.
- 5.3 Technical Decisions and 5.4 Cross-Cutting Concerns — `ADR-08`, `ADR-09`, `ADR-12` and `ADR-13`, and the concurrency, logging, disaster-recovery and configuration facts behind Tables 9.1-2 and 9.1-4.
- 6.2 Database Design and 6.4 Security Architecture — the DDL, index and trust-boundary detail the glossary entries point to, including `Table 6.4-10` for the credential parameters.
- 6.6 Testing Strategy and 7.5/7.6 — the test-layer and interface analysis behind the reproduction caveats in Table 9.1-9 and the artifact map in Table 9.1-10.

**External sources carried forward.** No new external source was consulted for this appendix. The standards named in 9.3 — OWASP Password Storage and Top 10, NIST SP 800-63B-4 and SP 800-132, RFC 8018, and the PCI DSS and ISO/IEC 27001 regimes — are cited with their full references in 6.4.11, where the conformance assessment that uses them appears.


