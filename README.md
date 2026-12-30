<div align="center">

<img src="events/static/events/trunemo-mark.png" alt="Trunemo monogram" width="100">

# Trunemo

**Keep event guests, gifts and split payments in one place.**

A Django web application with a relational data model, owner-scoped access, multilingual pages and Excel reporting.

[Live application](https://trunemo.onrender.com/) · [Report an issue](https://github.com/shiranik13/trunemo/issues) · [Security operations](docs/security.md)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white)

</div>

## Why I built it

I started Trunemo while studying Information Systems and looking for a practical way to apply what I was learning. A close friend's upcoming wedding gave me a starting point. After asking recently married people how they tracked guests and gifts, I found that many were still relying on Excel.

The interesting part was the data: a family can attend as one group, give several gifts and split a gift across multiple payers. A payment can also cover more than one guest. Trunemo models these relationships explicitly so the guest list, payment records and reports stay connected.

## What you can do

- Create multiple events with dates, venues and notes.
- Organize guests into named groups, with individual guest records.
- Record gifts with multiple payments, payers and covered guests.
- Choose cash, card, bank transfer, check, Bit, PayBox, PayPal or another app; add a payment note.
- Mark payments as received or pending, with separate totals for money still expected.
- Search by guest or payer and filter by group, currency or payment method.
- Review totals by currency and breakdowns by payment method.
- Export a three-sheet gift report: Event summary, Gifts by group and Payment details, with explicit payer-to-guest assignments and formula-linked totals.
- Export guest lists separately, with one group per row, one name per line, an explicit guest count and group notes. Reports follow the selected language, including Hebrew right-to-left layout.
- Use the interface in English, Hebrew with right-to-left layout, or Russian.

**Trunemo records payments entered by users. It does not process payments or convert currencies.** Amounts in different currencies are reported separately. Pending payments are excluded from received totals and shown separately, including in exports.

## Engineering decisions

| Decision | Implementation and reason |
| --- | --- |
| Model gifts separately from payments | One gift can have several payments. Each payment records its payer, currency, method and the guests it covers. |
| Keep monetary values precise | Payment amounts use `DecimalField`; a database check constraint rejects non-positive amounts. |
| Derive totals from payment records | ORM aggregations calculate totals per currency rather than maintaining another editable total that could drift out of sync. |
| Keep search joins from inflating totals | Gift search resolves matching IDs before annotating totals, so matches across related records do not multiply payment sums. |
| Scope records to their owner | Event lookups include the signed-in user. Related records are validated against the event or group being edited. |
| Save related changes together | Multi-record editing workflows use database transactions to avoid partially saved groups, gifts or payments. |
| Load related data deliberately | Query helpers use `select_related`, `prefetch_related` and filtered aggregations for list and reporting views. |
| Use a server-rendered application | Django handles forms, validation, sessions and templates in one codebase. JavaScript adds interface behavior and homepage animation. |

The invitation-inspired interface uses an ivory and sage palette and a T monogram. The homepage includes an interactive example with sample data. Display preferences support larger text, reduced motion and increased contrast.

## Architecture

```mermaid
flowchart LR
    Browser["Browser: HTML, CSS, JavaScript"] --> Django["Django views, forms and templates"]
    Django --> Queries["ORM queries and aggregations"]
    Queries --> Database[("PostgreSQL")]
    Django --> Exports["Excel workbooks via openpyxl"]
```

| Layer | Technology |
| --- | --- |
| Application | Python 3.12, Django 5.2 |
| Database | PostgreSQL in production; SQLite by default locally |
| Interface | Django templates, CSS, JavaScript, GSAP / ScrollTrigger |
| Reports | openpyxl |
| Authentication | Django sessions, Argon2 password hashing, django-otp for admin |
| Localization | Django gettext catalogs for English, Hebrew and Russian |
| Hosting | Render for the application, Neon for PostgreSQL |
| Production server | Gunicorn and WhiteNoise |

### Data model

```mermaid
erDiagram
    User ||--o{ Event : owns
    Event ||--o{ GuestGroup : contains
    GuestGroup ||--o{ Guest : contains
    GuestGroup ||--o{ Gift : receives
    Gift ||--o{ GiftRecipient : links
    Guest ||--o{ GiftRecipient : participates
    Gift ||--o{ Payment : records
    Guest ||--o{ Payment : pays
    Payment }o--o{ Guest : covers
```

A gift links to guests through `GiftRecipient`, with a uniqueness constraint on each gift/guest pair. Payments reference a payer and can cover multiple guests. The `RESTRICT` rule on the payer relationship prevents deleting a guest while their payment records still refer to them.

## Security

The codebase includes:

- Owner-scoped event access and validation of related records.
- CSRF protection, template escaping and session cookie controls.
- Argon2 password hashing, with legacy hashes upgraded during login.
- OTP-protected admin access using django-otp.
- Database-backed rate limits shared across application workers.
- Security event logging and defensive handling of spreadsheet formula input.
- Production settings for HTTPS, secure cookies, trusted hosts and static assets.

Implementation details and operator tasks are documented in [docs/security.md](docs/security.md). These are implemented controls, not a claim of an independent security audit.

## Run locally

Requires **Python 3.12** and **Git**. PostgreSQL is optional for local development.

### Windows / PowerShell

```powershell
git clone https://github.com/shiranik13/trunemo.git
cd trunemo
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

### macOS / Linux

```bash
git clone https://github.com/shiranik13/trunemo.git
cd trunemo
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Open [localhost:8000](http://127.0.0.1:8000/), register an account and create an event.

Development settings use a local `db.sqlite3` file when `POSTGRES_DB` is absent. No production credentials are needed.

### Use PostgreSQL locally

Create an empty database, then set these process environment variables before running `migrate`:

| Variable | Purpose |
| --- | --- |
| `POSTGRES_DB` | Database name; setting this enables the PostgreSQL configuration |
| `POSTGRES_USER` | Database user |
| `POSTGRES_PASSWORD` | Database password |
| `POSTGRES_HOST` | Host, usually `127.0.0.1` locally |
| `POSTGRES_PORT` | Port, default `5432` |

The application does **not** automatically load `.env` files. See [.env.example](.env.example) for the production variable template. Development settings read the `POSTGRES_*` variables; production settings read `DATABASE_URL`.

## Validation

With the virtual environment active:

```bash
python manage.py check
python manage.py test
```

On Windows, use `.\.venv\Scripts\python.exe` in place of `python`.

| Suite | Existing coverage |
| --- | --- |
| [events/tests.py](events/tests.py) | Event workflows, split payments, filtered exports, ownership boundaries, related-record validation and localization |
| [security/tests.py](security/tests.py) | Passwords, sessions, CSRF, admin OTP, rate limits, escaping, spreadsheet formulas and security logging |
| [trunemo/tests.py](trunemo/tests.py) | Localized public pages, display preferences and interface assets |

Tests use Django's test database. When testing with PostgreSQL, the database user needs permission to create the separate test database.

## Project layout

```text
events/
  models.py          Events, guest groups, guests, gifts and payments
  forms.py           Form validation and related-record selection
  views.py           Account and event workflows
  queries.py         Search, filtering and monetary aggregations
  exports.py         Export routes and guest-list workbook
  gift_export.py     Three-sheet gift report, coverage and linked totals
  tests.py           Workflow and data integrity tests
  static/events/     Styles, scripts, fonts and illustrations
security/
  middleware.py      Rate limits and response headers
  management/        Admin OTP setup and counter cleanup commands
  tests.py           Security regression tests
trunemo/
  settings.py        Local development configuration
  production.py      Render-specific production configuration
  urls.py            Application routes
templates/           Server-rendered pages
locale/              Hebrew and Russian translation catalogs
docs/security.md     Security operations guide
render.yaml          Current deployment configuration
```

## Deployment

The current deployment uses **Render + Neon PostgreSQL**. The repository includes a Render blueprint in [render.yaml](render.yaml).

- Build: `pip install -r requirements-render.txt && python manage.py collectstatic --noinput`
- Start: `python manage.py migrate --noinput && gunicorn trunemo.wsgi:application --bind 0.0.0.0:$PORT`
- Settings module: `trunemo.production`
- Required variables: `DJANGO_SECRET_KEY`, `DATABASE_URL` and `RENDER_EXTERNAL_HOSTNAME`
- Health endpoint: `/healthz/`

Production settings disable debug mode, serve static files through WhiteNoise and require an encrypted PostgreSQL connection. Keep secrets in the hosting environment.

The production module currently depends on Render's hostname and proxy configuration. Deploying to another provider requires adapting those settings.

## Current limitations

- Password recovery is not implemented.
- Currency conversion and payment processing are outside the current scope.
- The application is a learning and portfolio project that continues to evolve.
- Production operator/contact details require configuration; see the operations guide.

## Author and development

**Shiran Kidron**
B.Sc. Information Systems student, University of Haifa
[GitHub: @shiranik13](https://github.com/shiranik13)

I use this project to practice relational modeling, Django development, deployment and testing around a concrete use case. Development included AI assistance with OpenAI Codex. I guided the product requirements, interface direction, feature priorities and iterative evaluation.
