
# EduFintech Backend - Deployment Guide (Railway / Render)

This package contains the backend server and deployment configs for Railway and Render.

## Quick steps (Railway)

1. Create a new project on Railway and connect your GitHub repository (push this code to repo first).
2. Add a PostgreSQL plugin (Railway provides DB credentials). Copy the DATABASE_URL.
3. Set environment variables in Railway project settings:
   - DATABASE_URL (from plugin)
   - SECRET_KEY (strong secret)
   - MIDTRANS_SERVER_KEY (sandbox/production server key)
   - MAILGUN_API_KEY, MAILGUN_DOMAIN (if using Mailgun)
   - TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM, ADMIN_WHATSAPP_TO
4. Deploy — Railway will detect `railway.json` and run the build.
5. Open the service URL and test `/api/health`.

## Quick steps (Render)

1. Create a Web Service on Render, connect to GitHub repo.
2. Use `gunicorn server:app` as start command.
3. Add environment variables as above.
4. Deploy and test the health endpoint.

## Notes
- For Midtrans Snap integration, make sure to use sandbox keys for testing.
- Secure your secrets in Railway/Render environment variables — never commit them to git.
- Consider adding migrations (Alembic) for schema upgrades in production.
