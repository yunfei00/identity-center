#!/usr/bin/env bash
# GitHub-hosted Linux runner only. Sensitive diagnostics stay in a disposable directory.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
export PUBLIC_HOST=login.example.invalid ADMIN_HOST=admin.example.invalid
export DB_HOST=db DB_USER=identity_runtime COMPOSE_DISABLE_ENV_FILE=1
export SECRETS_DIR
SECRETS_DIR="$(mktemp -d /tmp/tmp.XXXXXXXXXXXX)"
dir="$SECRETS_DIR"
mkdir "$dir/pg" "$dir/edge"
project="identity-tls-$(openssl rand -hex 8)"
compose=(docker compose -p "$project" -f deploy/compose.https.yaml -f tests/tls.yaml)
cleanup() {
  "${compose[@]}" down --volumes >"$dir/cleanup" 2>&1
  [[ -n "$dir" && "$dir" == /tmp/tmp.* ]] && rm -rf -- "$dir"
}
trap cleanup EXIT
phase=certificates
trap 'echo "FAIL TLS rehearsal during $phase at line $LINENO"' ERR
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=CI-Issuer \
  -keyout "$dir/ca.key" -out "$dir/db_ca.pem" 2>"$dir/openssl"
issue() {
  openssl req -newkey rsa:2048 -nodes -subj "/CN=$2" -addext "subjectAltName=$3" \
    -keyout "$1.key" -out "$1.csr" 2>>"$dir/openssl"
  openssl x509 -req -in "$1.csr" -CA "$dir/db_ca.pem" -CAkey "$dir/ca.key" \
    -CAcreateserial -days 1 -copy_extensions copy -out "$1.pem" 2>>"$dir/openssl"
}
issue "$dir/pg/db" db DNS:db
issue "$dir/upstream" "$PUBLIC_HOST" "DNS:$PUBLIC_HOST,DNS:$ADMIN_HOST"
cp "$dir/upstream.pem" "$dir/tls_chain.pem"
cp "$dir/upstream.key" "$dir/tls_key.pem"
cp "$dir/db_ca.pem" "$dir/edge/upstream-ca.pem"
issue "$dir/edge/public" "$PUBLIC_HOST" "DNS:$PUBLIC_HOST"
issue "$dir/edge/admin" "$ADMIN_HOST" "DNS:$ADMIN_HOST,DNS:$PUBLIC_HOST"
for file in db_password pg/root_password pg/migration_password; do
  openssl rand -hex 32 >"$dir/$file"
done
# Bind-mounted Compose secrets must be readable by the unprivileged container.
# The parent directory is mode 0700 and disappears with the hosted VM.
chmod 644 "$dir/db_password" "$dir/tls_key.pem" "$dir/pg/"*password
cp "$dir/db_password" "$dir/pg/runtime_password"
# Isolate the host-network CI proxy from services on the runner's public TLS port.
# curl keeps the original HTTPS origin and certificate checks via --connect-to.
sed -e 's/listen 192\.0\.2\.10:443/listen 127.0.0.1:19443/' \
    -e 's/listen 10\.20\.0\.10:443/listen 127.0.0.2:19443/' \
    -e 's/allow 10\.20\.0\.0\/24/allow 127.0.0.1\/32/' \
    deploy/nginx.conf.example > "$dir/proxy.conf"
phase=database
"${compose[@]}" up -d --wait db >"$dir/db-start" 2>&1
sql() {
  "${compose[@]}" exec -T db psql -X -qAt -U postgres -d identity -v ON_ERROR_STOP=1
}
sql >"$dir/create" 2>&1 <<'SQL'
SELECT format('CREATE ROLE identity_migration LOGIN PASSWORD %L', trim(pg_read_file('/run/fixture/migration_password'), E'\n')) \gexec
SELECT format('CREATE ROLE identity_runtime LOGIN PASSWORD %L', trim(pg_read_file('/run/fixture/runtime_password'), E'\n')) \gexec
REVOKE ALL ON DATABASE identity FROM PUBLIC;
GRANT CONNECT ON DATABASE identity TO identity_migration, identity_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE,CREATE ON SCHEMA public TO identity_migration;
GRANT USAGE ON SCHEMA public TO identity_runtime;
SQL
phase=migration
echo '{"realm":"work","enabled":true,"registrationAllowed":false}' > "$dir/work-realm.json"
"${compose[@]}" run --rm --no-deps -T --entrypoint /bin/bash \
  -e KC_DB_USERNAME=identity_migration \
  -v "$dir/pg/migration_password:/run/migration:ro" -v "$dir/work-realm.json:/run/work-realm.json:ro" \
  identity -ec 'export KCRAW_DB_PASSWORD="$(< /run/migration)"; exec /opt/keycloak/bin/kc.sh import --file /run/work-realm.json' \
  >"$dir/migration" 2>&1
sql >"$dir/grants" 2>&1 <<'SQL'
ALTER ROLE identity_migration NOLOGIN;
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO identity_runtime;
GRANT USAGE,SELECT,UPDATE ON ALL SEQUENCES IN SCHEMA public TO identity_runtime;
SQL
echo 'PASS migrated isolated database and disabled migration login'
phase=startup
"${compose[@]}" up -d --no-deps identity proxy >"$dir/up" 2>&1
path=/realms/work/.well-known/openid-configuration
public() {
  curl -sS --noproxy '*' --connect-timeout 3 --max-time 10 --cacert "$dir/db_ca.pem" \
    --connect-to "$PUBLIC_HOST:443:127.0.0.1:19443" "$@"
}
ready=false
for attempt in {1..90}; do
  if public -f "https://$PUBLIC_HOST$path" >"$dir/discovery" 2>"$dir/curl"; then
    ready=true
    break
  fi
  # Check actual containers, not Compose's service-name listing, during startup.
  if (( attempt % 10 == 0 )); then
    states="$("${compose[@]}" ps -a --format '{{.Service}} {{.State}} {{.ExitCode}}')"
    if grep -Eq '^(identity|proxy) (exited|dead) ' <<< "$states"; then break; fi
  fi
  sleep 2
done
if [[ "$ready" != true ]]; then
  echo 'FAIL TLS readiness'
  "${compose[@]}" ps -a --format '{{.Service}} {{.State}} {{.ExitCode}}'
  "${compose[@]}" logs identity proxy db >"$dir/logs" 2>&1
  grep -Eio 'bind\(\) .* failed \([0-9]+:|cannot load certificate( key)?|BIO_new_file|key values mismatch|invalid parameter|unknown directive|open\(\) .* failed \([0-9]+:' "$dir/logs" | sed -E 's/\(\) .* failed/() failed/' | sort -u || true
  grep -Eio '([A-Za-z]+Exception|[A-Za-z]+Error|permission denied for [a-z]+|certificate verify failed|connection refused|command not found|address already in use|no such file or directory|password authentication failed|must be owner of [a-z]+|curl: \([0-9]+\)|HTTP [0-9]+)' "$dir/logs" "$dir/curl" | sort -u || true
  exit 1
fi
python3 -c 'import json,sys; assert json.load(sys.stdin)["issuer"] == "https://login.example.invalid/realms/work"' <"$dir/discovery"
phase=privileges
sql <<'SQL' | grep -qx t
SELECT bool_and(s.ssl AND NOT r.rolsuper AND NOT r.rolcreatedb AND NOT r.rolcreaterole
                AND NOT has_schema_privilege(r.rolname,'public','CREATE'))
FROM pg_stat_activity a JOIN pg_stat_ssl s USING(pid) JOIN pg_roles r ON a.usename=r.rolname
WHERE a.usename='identity_runtime';
SQL
echo 'PASS verified public HTTPS, upstream TLS, PostgreSQL TLS and restricted runtime role'
phase=isolation
for blocked in /admin/ /realms/master/.well-known/openid-configuration /health /metrics; do
  [[ "$(public -o /dev/null -w '%{http_code}' "https://$PUBLIC_HOST$blocked")" == 404 ]]
done
admin() {
  curl -sS --noproxy '*' --max-time 10 --cacert "$dir/db_ca.pem" --interface "$1" \
    --connect-to "$ADMIN_HOST:443:127.0.0.2:19443" -o /dev/null -w '%{http_code}' "https://$ADMIN_HOST/admin/realms/work"
}
[[ "$(admin 127.0.0.3)" == 403 ]]
[[ "$(admin 127.0.0.1)" == 401 ]]
echo 'PASS public admin isolation, private ingress allowlist and administrator authentication'
phase=redaction
marker="$(openssl rand -hex 16)"
public -o /dev/null -H "Cookie: test=$marker" -H "Authorization: Bearer $marker" \
  "https://$PUBLIC_HOST$path?code=$marker"
"${compose[@]}" exec -T proxy cat /var/log/nginx/identity-access.log /var/log/nginx/identity-error.log >"$dir/access"
test -s "$dir/access"
"${compose[@]}" logs identity db proxy >"$dir/logs" 2>&1
if grep -Fq "$marker" "$dir/access" "$dir/logs"; then exit 1; fi
echo 'PASS request markers absent from access and service logs'
phase=rotation
serial() {
  openssl s_client -connect 127.0.0.1:19443 -servername "$PUBLIC_HOST" </dev/null 2>/dev/null | openssl x509 -noout -serial
}
before="$(serial)"
issue "$dir/edge/public" "$PUBLIC_HOST" "DNS:$PUBLIC_HOST"
"${compose[@]}" exec -T proxy nginx -s reload
sleep 2
[[ "$before" != "$(serial)" ]]
public -fo /dev/null "https://$PUBLIC_HOST$path"
echo 'PASS edge certificate replaced and verified'
phase=concurrency
export -f public
export dir path
seq 40 | xargs -P 4 -n 1 bash -c 'public -fo /dev/null "https://$PUBLIC_HOST$path"'
echo 'PASS 40 discovery reads with four concurrent workers'
