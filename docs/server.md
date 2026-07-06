# Running Prism on a server

The local desktop launch is password-free and keeps images forever. **Server
mode** turns on two things suited to a shared instance:

- **Login** - admin account plus invite codes, with no open sign-up.
- **Image cleanup** - generated images and job records are deleted after a TTL
  (default 24h) so the disk does not fill up.

## Start in server mode

Windows:

```powershell
powershell.exe -ExecutionPolicy Bypass -NoProfile -File .\start.ps1 -Server
```

Linux:

```bash
./start.sh --server --comfy-path /opt/ComfyUI
```

Direct invocation:

```bash
python -m prism.server --server --comfy-path /opt/ComfyUI --start-comfy
```

`--server` binds `0.0.0.0`, enables auth, and enables cleanup. Equivalent env:
`PRISM_SERVER=1`.

### Flags / env vars

| Flag | Env | Default | Meaning |
| --- | --- | --- | --- |
| `--server` | `PRISM_SERVER=1` | off | Server mode: auth + cleanup on |
| `--auth` / `--no-auth` | `PRISM_AUTH` | follows `--server` | Force login on/off |
| `--image-ttl-hours N` | `PRISM_IMAGE_TTL_HOURS` | `24` | Delete images/jobs older than N hours |
| `--no-cleanup` | `PRISM_CLEANUP=0` | follows `--server` | Disable automatic cleanup |
| - | `PRISM_ADMIN_USER` / `PRISM_ADMIN_PASS` | - | Pre-create the admin account |

## First run

Open the site. If no admin exists yet, Prism sends you to `/setup`. Create the
admin username and password there. That admin can invite everyone else.

To provision the admin non-interactively (for Docker or a cloud VM), set
`PRISM_ADMIN_USER` and `PRISM_ADMIN_PASS` before first start.

## Inviting users

1. Sign in as admin.
2. Click **Admin** in the header, or open `/admin`.
3. Click **Generate invite** to create an 8-character single-use code.
4. Share the code. The other person opens Prism, clicks **Register**, and enters
   username, password, and the invite code.
5. Admins can revoke unused invites and delete non-admin users.

## How auth works

- Passwords are salted and hashed with `scrypt`; plain text passwords are never stored.
- Sessions are random 32-byte tokens in an `HttpOnly` cookie, valid for 7 days.
- Users, sessions, and invites live in `data/users.json`, `data/sessions.json`,
  and `data/invites.json`. They are git-ignored.

## Image retention

- A background thread runs on startup and then every 15 minutes.
- It deletes generated images and their job records once they pass the TTL, and
  clears stale uploads/temp files.
- Admins can trigger it immediately with **Clean up now** in the Admin panel.
- Turn it off with `--no-cleanup` or `PRISM_CLEANUP=0`.
- Change the window with `--image-ttl-hours` or `PRISM_IMAGE_TTL_HOURS`.

## Service log

Every start and stop appends a line to `logs/service.log`:

```text
2026-07-06T12:02:54+00:00 | STARTED | host=0.0.0.0:7860 mode=server device=cuda auth=on cleanup=on ttl_h=24.0 | pid=1234 node=host
```

## Exposing it safely

- Prism speaks plain HTTP. Put it behind a reverse proxy (Caddy/Nginx/Traefik)
  with TLS if it is reachable from the internet.
- The session cookie upgrades to `Secure` when Prism sees
  `X-Forwarded-Proto: https`.
- Keep ComfyUI (port 8188) bound to localhost; only expose Prism (7860).
- Auth is gatekeeping, not hardening. Do not put an unproxied instance on the open
  internet.
