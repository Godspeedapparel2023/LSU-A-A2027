# A and A 2027

A clean Flask starter for the A&A 2027 pageant platform. Includes:
- Role-based accounts: Super Administrator, Master Tabulator, Candidate Content Manager, and Judges.
- Dynamic judge creation, editing, activation/deactivation, deletion, and component assignments.
- Separate workshop and final-night judge assignments.
- Candidate content account for managing candidate details and official photos.
- Candidate publishing controls.
- SQLite local setup and PostgreSQL-ready configuration.
- Optional Gmail SMTP configuration.

## 1. Setup (Windows PowerShell)

```powershell
cd "A and A 2027"
py -3 -m venv venv
.env\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env`. Change the account emails and passwords. At minimum, change:
- `SECRET_KEY`
- `SUPERADMIN_EMAIL` and `SUPERADMIN_PASSWORD`
- `MASTER_EMAIL` and `MASTER_PASSWORD`
- `CONTENT_EMAIL` and `CONTENT_PASSWORD`

Use unique passwords of at least 12 characters. The accounts are created automatically the first time the app starts. If you change a password in `.env` after an account has already been created, update that account's password through a future account-management interface or reset it in the database.

## 2. Run

```powershell
python run.py
```

Open http://127.0.0.1:5000

## 3. Roles

- **Super Administrator:** judge account management, assignments, candidate content, and overall configuration.
- **Master Tabulator:** view judge accounts and assignments; tabulation operations will be added in the next development phase.
- **Candidate Content Manager:** add/edit/publish candidate profiles and upload photos. Cannot manage judges or scoring.
- **Judge:** account is provisioned by the Super Administrator. Judge scoring sheets will be added in the scoring phase.

The content manager account is intentionally separate so the person responsible for candidate details and pictures does not need access to tabulation.

## 4. Gmail settings (optional)

For Gmail notifications, set `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER`, and `ADMIN_EMAIL` in `.env`. `MAIL_PASSWORD` must be a Google App Password (not your normal Gmail password). Do not share or commit `.env`.

## 5. Database

Local default is SQLite. For PostgreSQL, set `DATABASE_URL` in `.env`, for example:

`DATABASE_URL=postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DATABASE`

Use your hosting provider's actual database URL. Keep credentials private.

## 6. Important scope note

This is the first runnable foundation and Judge Management/Candidate Content module. It does not yet include the official score-entry forms, weighted tabulation calculations, final Top 3 computations, deductions, special awards, or result publication. Those must be implemented from the current A&A 2026–2027 mechanics and verified before official use.
