# Hostinger deployment: Ayllin only

This stack is independent of the existing Vital30, Orion, static API, Kafka, Keycloak and PlantUML services. It never publishes PostgreSQL or app ports on the host. Only `ayllin-api` joins the existing `vital30_edge` network. Nginx remains the existing `vital30-nginx-1` container on ports 80/443.

## Order of setup

1. Publish the image after CI passes.
2. From the Hostinger web console, pull that exact image and extract its operator bundle.
3. Generate the private environment and start Ayllin's database/API/worker.
4. Set API DNS, add its HTTP ACME route, obtain a domain certificate interactively, then add its HTTPS route.
5. Deploy `apps/web` on Vercel as Vite and attach the frontend domain.
6. Register the restricted self-hosted runner and enable automatic deployments.
7. Migrate local data only after selecting a cutover window; keep just one mail worker active against the real account.

No inbound SSH connection is needed.

## 1. Extract the bundle

Use the full commit SHA of a successful **Publish and deploy Ayllin** run:

```sh
AYLLIN_RELEASE=FULL_40_CHARACTER_COMMIT_SHA
AYLLIN_IMAGE="ghcr.io/abhishekhumagain/ayllin:$AYLLIN_RELEASE"
docker pull "$AYLLIN_IMAGE"
install -d -m 700 /opt/ayllin
set -o pipefail
docker run --rm --network none --entrypoint tar "$AYLLIN_IMAGE" -C /app/ops/hostinger -cf - . | tar --no-same-owner -C /opt/ayllin -xf -
chown -R root:root /opt/ayllin
```

If pulling the private package is denied, use a temporary Docker config and a GitHub token with package-read access. Enter the token at the terminal prompt, never in chat or a command argument:

```sh
export DOCKER_CONFIG="$(mktemp -d /tmp/ayllin-bootstrap.XXXXXX)"
read -rsp 'GitHub package-read token: ' AYLLIN_REGISTRY_TOKEN
printf '\n'
printf '%s' "$AYLLIN_REGISTRY_TOKEN" | docker login ghcr.io --username AbhishekHumagain --password-stdin
unset AYLLIN_REGISTRY_TOKEN
```

Then retry the pull/extraction and keep this terminal open through the first deployment. The temporary registry configuration is separate from credentials used by existing apps. At the end remove this specific temporary directory and unset `DOCKER_CONFIG`.

## 2. Configure and start

Verify that `uname -m` returns `x86_64` before using the published amd64 image. Check available RAM and disk space against the existing workloads. This stack caps API/worker/database memory at 384/256/512 MiB respectively; optional neural speech is not included.

```sh
python3 /opt/ayllin/configure.py --network vital30_edge --image "$AYLLIN_IMAGE"
/opt/ayllin/deploy.sh "$AYLLIN_RELEASE"
cd /opt/ayllin
docker compose --project-name ayllin --env-file .env -f compose.yaml ps
```

The generator refuses overwriting `.env` and writes it with mode 600. `AYLLIN_PASSWORD` is the new cloud workspace password. Read it privately on the server when you sign in; do not paste `.env` into chat. The PostgreSQL password is generated separately and used only on Ayllin's private database network.

Deployment takes a PostgreSQL dump before updating the application pair. It never runs global `docker compose down`, container pruning, network removal or Docker service restarts. Failed health checks restore the previous app image if one exists. Database state is not automatically rewound. Future schema changes must be backward compatible for image rollback; review migrations before release. Maintain off-server encrypted backups and test restores separately.

## 3. Add DNS and HTTPS through the current proxy

Create this **new** DNS record in the zone serving the domain:

- Type: `A`
- Name: `api.ayllin`
- Value: `2.24.89.83`

Keep existing DNS records and nameservers. Verify DNS points to the VPS before requesting a certificate. Do not add an AAAA record unless IPv6 routing is also verified.

The proxy installer appends only Ayllin blocks to `/opt/vital30/deploy/nginx/prod-ssl.conf`. It backs up the existing file, validates all Nginx configuration before and after the change, preserves the bind-mounted file's inode, and uses a graceful reload. If validation fails, it restores the original content before exiting.

```sh
install -d -m 755 /etc/letsencrypt/ayllin-webroot/.well-known/acme-challenge
python3 /opt/ayllin/install_nginx.py http
```

The existing proxy already mounts `/etc/letsencrypt`, so this ACME webroot needs no additional mount or container recreation. Use the server's existing Certbot installation if present:

```sh
certbot certonly --webroot --webroot-path /etc/letsencrypt/ayllin-webroot --domain api.ayllin.abhishekhumagain.com.np
```

Follow Certbot prompts yourself, including any account or terms confirmation. If Certbot is not installed, run the official container interactively, sharing only its certificate/work directories:

```sh
docker run --rm -it -v /etc/letsencrypt:/etc/letsencrypt -v /var/lib/letsencrypt:/var/lib/letsencrypt certbot/certbot certonly --webroot --webroot-path /etc/letsencrypt/ayllin-webroot --domain api.ayllin.abhishekhumagain.com.np
```

After issuance:

```sh
python3 /opt/ayllin/install_nginx.py https
curl --fail https://api.ayllin.abhishekhumagain.com.np/healthz
```

Arrange renewal for **this certificate** using the existing certificate-management setup, with an Nginx config test and graceful reload after successful renewal. Keep the HTTP ACME block and its webroot. Do not replace another application's certificate or renewal configuration. Verify renewal using Certbot's dry-run option before considering TLS setup complete.

## 4. Vercel frontend

Import `AbhishekHumagain/ayllin`, branch `main`:

- Root directory: `apps/web`
- Framework: `Vite`
- Build: `npm run build`
- Output: `dist`
- Install: use the repository config (`npm ci --ignore-scripts`)

The committed `vercel.json` proxies `/api/*` and `/healthz` to the Hostinger API, keeps SPA routes separate from API errors, and adds browser security headers. Add `ayllin.abhishekhumagain.com.np` in Vercel's Domains settings and use the exact DNS record Vercel supplies. Only the production frontend domain and API domain are allowed by backend origin checks; add a specific preview origin explicitly if needed, without wildcards.

Validate login/logout, dashboard data and a read-only voice text query through the frontend domain. Authentication cookies are Secure, HttpOnly and SameSite=Strict. Keep the password in the backend environment only; no password or token belongs in a `VITE_*` variable. Cloud imports start empty until credentials/data are provisioned.

## 5. CI/CD without SSH

CI runs backend tests against SQLite and isolated PostgreSQL databases, React tests/build/lint and Android build/lint. Only successful `main` push validation publishes `ghcr.io/abhishekhumagain/ayllin:COMMIT_SHA`. Pull-request validation never publishes or deploys. Older validated commits are skipped for deployment when `main` has advanced.

Prepare the dedicated runner account:

```sh
bash /opt/ayllin/install-ci-user.sh
su - ayllin-ci
cd /opt/ayllin-runner
```

Open the private GitHub repository → Settings → Actions → Runners → New self-hosted runner → Linux / x64. Run GitHub's **download and checksum verification** commands in this directory, skipping its example `mkdir`/`cd` commands. Register with the generated command, adding `--name ayllin-hostinger --labels ayllin-production`. Enter GitHub's registration token directly in the VPS console, never in chat. Do not register as root or use `RUNNER_ALLOW_RUNASROOT`.

Leave the runner user shell and install its systemd service as root:

```sh
exit
cd /opt/ayllin-runner
./svc.sh install ayllin-ci
./svc.sh start
./svc.sh status
```

This adds only the new runner service. Do not restart Docker or existing runner services. Confirm `id ayllin-ci` has no `docker` or `sudo` group membership. The root-owned sudo entry allows only `/opt/ayllin/deploy-release.sh`; that script accepts one full commit SHA, pulls from the fixed Ayllin image namespace, and uses a short-lived workflow registry token. Deployment config and private `.env` stay root-owned under `/opt/ayllin`.

When the manual deployment, backup, TLS, frontend and runner are verified, create repository Actions variable `AYLLIN_DEPLOY_ENABLED=true`. Until then images publish but VPS deployment is skipped. No SSH private key or long-lived package token is required for CI/CD. Configure GitHub's `production` environment protections if you want review before each release.

Only the image is updated automatically. Changes to Compose, proxy, deployment scripts or root-level configuration require deliberate operator review and installation from the corresponding bundle. The private repo must remain private while using this runner; restrict repository write access and protect `main`.

## 6. Local data cutover

The cloud and local database are separate. Stop the **local Ayllin worker only**, create an offline SQLite backup, and transfer that snapshot to the VPS through an approved private channel. Provision provider credentials, job profile/snapshots, and resume PDFs separately; paths must reference files available inside `/data`. Nothing in the image or Git includes those private files.

Stop only `ayllin-api` and `ayllin-worker` on the destination. With the environment loaded by Compose, run:

```sh
docker compose --project-name ayllin --env-file .env -f compose.yaml run --rm --no-deps ayllin-api /app/.venv/bin/python -m ayllin.infrastructure.migrate_sqlite /data/import/ayllin.db --source-worker-stopped
```

The destination must contain no application rows. The import is atomic, preserves IDs and timestamps, resets source leases, and marks interrupted Discord deliveries unknown to prevent automatic duplicate sends. Existing destination rows cause refusal instead of overwriting. Start the cloud app pair and verify record counts and provider state before retiring the local copy. Keep backups and never run both mail workers against the same real account during cutover.
