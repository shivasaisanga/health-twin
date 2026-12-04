# Deploy guide: Neon (PostgreSQL) + Brevo (email) + Render

1. Neon: create a project, copy the *pooled* connection string -> DATABASE_URL.
2. Brevo: verify a sender, create an API key -> BREVO_API_KEY, BREVO_SENDER_EMAIL.
   If emails fail with 401: Brevo -> Settings -> Security -> Authorized IPs -> deactivate blocking for API keys.
3. GitHub: push this folder.
4. Render: New + -> Blueprint (uses render.yaml). Fill in the env vars from .env.example.
5. Open the URL, register, check your inbox for the OTP. Admin login uses ADMIN_EMAIL / ADMIN_PASSWORD.

Render free: sleeps after ~15 min idle; disk is ephemeral (photos live in Neon); SMTP is blocked, hence Brevo's HTTPS API.
