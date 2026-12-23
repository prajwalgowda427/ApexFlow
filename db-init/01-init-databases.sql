-- Idempotent creation of the per-service databases.
-- Run by the postgres entrypoint on a fresh volume and by the `db-init`
-- service on every `docker compose up`, so pre-existing volumes are healed too.
SELECT 'CREATE DATABASE apexflow_auth'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'apexflow_auth')\gexec

SELECT 'CREATE DATABASE apexflow_ticket'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'apexflow_ticket')\gexec

SELECT 'CREATE DATABASE apexflow_project'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'apexflow_project')\gexec

SELECT 'CREATE DATABASE apexflow_notification'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'apexflow_notification')\gexec
