# Running Prism on a server

The local desktop launch is password-free and keeps everything forever. **Server
mode** turns on two things suited to a shared/public instance:

- **Login** — admin account + invite codes (no open sign-up).
- **Image cleanup** — generated images and job records are deleted after a TTL
  (default 24h) so the disk does not fill up.

## Start in server mode

```bash
./start.sh --server --comfy-path /opt/ComfyUI
```

`--server` binds `0.0.0.0`, enables auth, and enables cleanup. Equivalent env:
`PRISM_SERVER=1`.

Direct invocation:

```bash
python -m prism.server --server --comfy-path /opt/ComfyUI --start-comfy
```

### Flags / env vars

| Flag | Env | Default | Meaning |
| --- | --- | --- | --- |
| `--server` | `PRISM_SERVER=1` | off | Server mode (auth + cleanup on, listen on all interfaces via start.sh `--server`) |
| `--auth` / `--no-auth` | `PRISM_AUTH` | follows `--server` | Force login on/off |
| `--image-ttl-hours N` | `PRISM_IMAGE_TTL_HOURS` | `24` | Delete images/jobs older than N hours |
| `--no-cleanup` | `PRISM_CLEANUP=0` | follows `--server` | Disable automatic cleanup |
| — | `PRISM_ADMIN_USER` / `PRISM_ADMIN_PASS` | — | Pre-create the admin (skips the setup screen) |

## First run: create the admin

Open the site. With no admin yet you land on **/setup** — pick an admin username
and password. That account can then invite others.

To provision the admin non-interactively (e.g. in Docker), set
`PRISM_ADMIN_USER` and `PRISM_ADMIN_PASS` before first start.

## Inviting users

1. Sign in as admin → click your name (top right) → **Admin panel** (or go to `/admin`).
2. **Generate invite** — you get an 8-character code.
3. Share the code. The person visits the site → **Register** → enters username,
   password, and the code. Codes are single-use.
4. In the admin panel you can revoke unused invites and delete users.

## How auth works (stdlib, no dependencies)

- Passwords are hashed with `scrypt` (salted) and never stored in plain text.
- Sessions are random 32-byte tokens in an `HttpOnly` cookie, valid 7 days.
- Users, sessions, and invites live in `data/users.json`, `data/sessions.json`,
  and `data/invites.json` (all git-ignored — never commit them).

## Image retention

- A background thread runs every 15 minutes and on startup.
- It deletes generated images and their job records once they pass the TTL, and
  clears stale uploads/temp files.
- Admins can trigger it immediately with **Clean up now** in the admin panel.
- Turn it off with `--no-cleanup` (or `PRISM_CLEANUP=0`); change the window with
  `--image-ttl-hours`.

## Service log

Every start and stop appends a line to `logs/service.log`:

```
2026-07-06T12:02:54+00:00 | STARTED | host=0.0.0.0:7860 mode=server device=cuda auth=on cleanup=on ttl_h=24.0 | pid=1234 node=host
```

## Exposing it safely

- Prism speaks plain HTTP. Put it behind a reverse proxy (Caddy/Nginx/Traefik) with
  TLS if it is reachable from the internet; the session cookie upgrades to `Secure`
  when it sees `X-Forwarded-Proto: https`.
- Keep ComfyUI (port 8188) bound to localhost; only expose Prism (7860).
- Auth is gatekeeping, not hardening — don't put an unproxied instance on the open
  internet.
