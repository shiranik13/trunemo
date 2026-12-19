# Security operations

The `security-hardening` branch starts from redesign commit `c47f2fd`.
`backup/pre-security-audit-2026-12-19` preserves that baseline. A Git backup
does not back up the production database. Take a database snapshot before deployment.

## Deploy and enroll administrators

1. Deploy to a staging service with a separate database first.
2. Install `requirements-render.txt`, run `python manage.py migrate --noinput`,
   then `python manage.py collectstatic --noinput`. Render's existing build/start
   commands perform the latter steps; apply migrations before routing traffic.
3. In a trusted server shell, run
   `python manage.py setup_admin_otp YOUR_ADMIN_USERNAME`.
   The printed `otpauth://` URI is a secret. Import it directly into an
   authenticator; never paste it into a website, issue, chat, or Git.
4. Run `python manage.py setup_admin_otp YOUR_ADMIN_USERNAME --confirm`.
   Enter a current authenticator code at the hidden prompt.
5. Sign in through `/admin/login/`. The first step asks for the password;
   the next asks for the device and code. Ordinary website sessions cannot
   enter the admin without successful OTP verification.
6. For recovery, use the trusted server shell:
   `python manage.py addstatictoken YOUR_ADMIN_USERNAME`.
   Store the generated single-use code in an offline password manager.
   Select the static device on the admin login form when using it.
   Do not disable OTP to recover access. Shell and database access must remain
   restricted to authorized operators. Device secrets and recovery tokens
   are sensitive database contents; protect backups and database permissions.

Enforcement begins immediately after deployment, so staff accounts must enroll
before they can enter admin. No real user's account or device was modified
during this audit. Public users keep the existing login flow.

## Environment and database

- Configure real `DJANGO_SECRET_KEY` and `DATABASE_URL` only in Render's
  environment settings. `.env.example` is a template, not an automatically
  loaded configuration file. `.env` and populated variants remain ignored.
- The production settings require `RENDER_EXTERNAL_HOSTNAME`, disable debug,
  allow only that hostname, redirect to HTTPS, and enforce secure cookies.
  Add exact hosts explicitly in settings before attaching a custom domain.
- PostgreSQL TLS is required; existing `verify-ca` / `verify-full` URL options
  are preserved. `sslmode=require` encrypts the connection but does not itself
  guarantee server certificate identity verification. Configure `verify-full`
  and the provider's trusted CA when supported by your database provider.
- Use an application role without superuser, database creation, or role
  creation privileges. If practical, use a separate migration role. Restrict
  network access to the database and test backup restoration.
- There is no Supabase/Firebase browser database client in the runtime.
  Access control is enforced by Django and PostgreSQL privileges. The Neon
  configuration in the repository is development tooling, not user auth.

## Proxy identity and limits

The general limit is 300 dynamic requests per minute per client IP. Login
attempts are limited to 10 per five-minute window per IP and per normalized
account, shared between the public and admin login routes. Signup allows
5 POST requests per hour per IP. Password-reset routes, if introduced, have
a prepared limit of 5 per hour; no password-reset feature exists today.

Counters use conditional database updates, shared across workers and instances.
They store keyed digests rather than raw IP addresses or usernames. The limits
use fixed windows: a client can consume consecutive windows at their boundary.
These quotas reduce abuse; they are not an edge DDoS defense. Account quotas
can temporarily delay legitimate logins targeted by an attacker. Tune them
using staging traffic and place edge protection ahead of the app.

Local settings ignore all forwarded client-IP headers. Render production uses
`CF-Connecting-IP`, relying on Render's Cloudflare ingress overwriting it.
Never copy that trust to a directly reachable Django server or an untrusted
proxy. Check real production request identity before rollout. The socket IP
is used when the trusted header is absent or invalid. Do not trust the leftmost
`X-Forwarded-For` address supplied by a caller.

Database counter failures return 503 rather than silently removing throttling.
`/healthz/` is a basic process check, deliberately independent of the database;
it must not be interpreted as proof that the database is healthy.

Run these commands daily using a scheduler or a trusted maintenance shell:

```sh
python manage.py prune_security_counters
python manage.py clearsessions
```

## Headers, sessions, monitoring

The CSP permits local scripts only, Google Fonts styles/font files, and inline
styles required by GSAP, flatpickr, and Django admin. It blocks inline scripts,
event handlers, eval, plugins, external frames, and cross-origin form targets.
Do not loosen script policy to fix a styling issue. No CORS allowance is added:
the existing application is same-origin and does not expose a public API.

Sessions expire after eight hours and use browser-session cookies. Cookie
HttpOnly / SameSite=Lax are explicit; Secure and one-year HSTS apply in
production. Browser session restoration can preserve session cookies; the
server expiry is the reliable upper bound. Existing sessions are not
retroactively shortened until their next login/session update.

Security events go to the `trunemo.security` logger: failed/successful logins,
failed OTP verification, logout, denied requests, admin writes, rate limits,
and counter-store errors. No passwords, OTP values, setup URIs, submitted
form values, or raw usernames/IPs are included. Django's own admin LogEntry
remains active. Production debug stays off. Avoid external log processors
that indiscriminately capture request bodies or cookies.

Configure a log drain, restricted retention, and alerts for repeated failures,
429/403 spikes, admin writes, and 503/5xx responses. Code logging alone does
not create an alerting or incident-response service.

## Validation and limitations

Run `python manage.py test`, `python manage.py makemigrations --check --dry-run`,
and `python manage.py check --deploy --settings=trunemo.production` using
nonproduction environment values. Run dependency audits regularly. Security
tests cover real password/OTP authentication, authorization, CSRF, quotas,
cookie flags, log redaction, escaping, and spreadsheet formula handling.

The audit did not access production database contents, Render account settings,
administrator devices, infrastructure permissions, or real users. No active
load or penetration tests were performed against the public site. A source
review and a clean dependency scan do not guarantee the absence of vulnerabilities.

References: [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/),
[Django Argon2 support](https://docs.djangoproject.com/en/5.2/topics/auth/passwords/#using-argon2-with-django),
[django-otp administration](https://django-otp-official.readthedocs.io/en/stable/auth.html),
[Django 5.2.20 security release](https://www.djangoproject.com/weblog/2026/dec/02/security-releases/),
[Render proxy headers](https://render.com/articles/host-pocketbase-on-render).
