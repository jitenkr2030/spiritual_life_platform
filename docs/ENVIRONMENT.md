# Environment variables
See `.env.example`. Never commit real credentials. `DATABASE_URL` is reserved for a future deployment adapter; this version selects PostgreSQL using DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT, otherwise SQLite.
