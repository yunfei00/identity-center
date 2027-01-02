#!/bin/sh
# docker-entrypoint.sh sources this file if it is not executable.
(
  set -eu
  export DB_SECRET="$(cat /run/secrets/db_runtime)"
  psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 <<'SQL'
\getenv password DB_SECRET
CREATE ROLE ic_runtime LOGIN PASSWORD :'password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
REVOKE ALL ON DATABASE identity FROM PUBLIC;
GRANT CONNECT ON DATABASE identity TO ic_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO ic_runtime;
SQL
)
