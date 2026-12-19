# Deploying ARCOPY Studio

ARCOPY Studio is the web page of ARCOPY plus a small server that runs ARCOPY for the page.
You can use it in three ways:

| | Where | Who | Login |
|---|---|---|---|
| A | `python main.py --server` on your computer | you | none |
| B | Docker Desktop on your computer (Windows, Mac, Linux) | you | none |
| C | a Linux server (university or cloud) with Docker and Caddy | the people who get an access key | access key |

A and B are the same program. B only saves you from installing Python and the packages.
C is the online mode: the server listens on the network, every user logs in with a personal key, and each user
sees only his or her own runs.

The server is safe by default. Without access keys it listens only on `127.0.0.1` (this computer). If you ask it to
listen on another address (`--host 0.0.0.0`) without access keys, it refuses to start.

---

## B. On your computer with Docker Desktop (Windows)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (it uses WSL 2 on Windows). Start it.
2. Open PowerShell in the folder `ARCOPY Studio` (the folder with `main.py` and `docker-compose.yml`).
3. Build and start (the first time takes a few minutes):

   ```powershell
   docker compose up -d --build
   ```

4. Open <http://127.0.0.1:8765> in your browser. The page is the same as with `python main.py --server`.

Useful commands:

```powershell
docker compose ps          # is it running? "healthy" after about 30 s
docker compose logs -f     # what the server says (Ctrl+C to leave)
docker compose down        # stop it; the runs are kept
docker compose up -d       # start it again
```

The runs are kept in a Docker volume (`arcopy-studio_arcopy-data`), not in a folder you can see. Download a run with
**Download all (zip)** in the page. If you prefer a normal folder, replace the line `- arcopy-data:/data` in
`docker-compose.yml` with `- ./data:/data`: the runs are then in `ARCOPY Studio\data\runs`. On Linux, give that
folder to the user of the container first: `mkdir -p data/runs && sudo chown -R 1000:1000 data`.

Why the port line says `127.0.0.1:8765:8765`: inside the container the server must listen on all addresses
(`0.0.0.0`), otherwise Docker cannot forward the port. The variable `ARCOPY_LOCAL_CONTAINER=1` allows this without
access keys. Then two things keep it private: Docker publishes the port only on `127.0.0.1`, and the server answers
only requests addressed to `localhost` or `127.0.0.1`. Never remove `127.0.0.1` from the port line while
`ARCOPY_LOCAL_CONTAINER` is set.

On a Mac with an Apple chip, Docker emulates an Intel processor (`platform: linux/amd64`), because OpenSeesPy exists
only for x86-64. It works, but runs are slower.

---

## C. Online, on a Linux server with Docker and Caddy

### What you need

- A Linux virtual machine, for example Ubuntu 24.04, with 2 or more processors, 4 to 8 GB of memory and 20 GB of
  disk. One run uses one processor; runs are made one at a time.
- A name for it, for example `arcopy.example.org`, that points to the machine (DNS).
- Ports 80 and 443 open to the users. Caddy uses them to get and renew an HTTPS certificate from Let's Encrypt.

At a university, ask the IT service for the name, the firewall rules and, if the machine is reachable only from the
university network, for a certificate (Let's Encrypt cannot check a machine it cannot reach; see "Other proxies").

### Steps

1. Install Docker Engine with the Compose plugin: follow <https://docs.docker.com/engine/install/ubuntu/>.
   Then let your user use Docker: `sudo usermod -aG docker $USER` and log in again.
2. Copy the folder `ARCOPY Studio` to the machine (`git clone`, `scp` or `rsync`), and go into it.
3. Edit `docker-compose.yml`:
   - in `environment`, delete the line `ARCOPY_LOCAL_CONTAINER: "1"`;
   - remove the `#` in front of `ARCOPY_ACCESS_KEYS` and `ARCOPY_TRUSTED_PROXIES`, and in front of the limits you want
     to change;
   - remove the `#` in front of the whole `caddy:` service and in front of `caddy-data:` at the end.
4. Write the file `Caddyfile` next to `docker-compose.yml`, with your name:

   ```
   arcopy.example.org {
       request_body {
           max_size 25MB
       }
       reverse_proxy arcopy:8765
   }
   ```

5. Build the image and create the first user. The server needs the keys file before it starts.

   ```bash
   docker compose build
   docker compose run --rm arcopy --add-user anna
   ```

   The key of `anna` is printed once. Copy it now.
6. Start everything and check:

   ```bash
   docker compose up -d
   docker compose ps          # arcopy "healthy", caddy "running"
   ```

7. Open `https://arcopy.example.org`. The login page asks for the key. After the login, the page is the usual one.

Caddy gets the certificate by itself and renews it. It forwards the requests to the container `arcopy` inside
Docker's own network, so port 8765 is not open to the outside. Never publish port 8765 on a public address.

### Other proxies

- **Caddy installed on the machine** (not in Docker): keep the port line `127.0.0.1:8765:8765`, and in the Caddyfile
  write `reverse_proxy 127.0.0.1:8765`.
- **A certificate of the university**: in the Caddyfile add `tls /etc/caddy/cert.pem /etc/caddy/key.pem` (and mount
  the two files into the caddy container). For a test inside a closed network, `tls internal` makes Caddy use its own
  certificate (the browsers warn about it).
- **nginx**: forward to `127.0.0.1:8765` and pass the original host and protocol:

  ```nginx
  server {
      listen 443 ssl;
      server_name arcopy.example.org;
      ssl_certificate     /etc/ssl/arcopy/fullchain.pem;
      ssl_certificate_key /etc/ssl/arcopy/privkey.pem;
      client_max_body_size 25m;
      location / {
          proxy_pass http://127.0.0.1:8765;
          proxy_set_header Host $host;
          proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
          proxy_set_header X-Forwarded-Proto $scheme;
          proxy_read_timeout 300s;
      }
  }
  ```

  Redirect port 80 to 443 as well.

### Without Docker

The same works with Python on the machine, behind Caddy or nginx on the same machine:

```bash
python main.py --add-user anna --access-keys /srv/arcopy/access_keys.txt
python main.py --server --access-keys /srv/arcopy/access_keys.txt --runs /srv/arcopy/runs --no-browser
```

With access keys the server is online even on `127.0.0.1` (the default address), which is what the proxy needs.
Start it as a service (systemd) with a user that may write only in `/srv/arcopy`.

---

## Users and access keys

Each line of the keys file is a user: the name and a salted hash of the key. The key itself is never stored. It is
shown once, when you add the user.

```bash
docker compose run --rm arcopy --add-user anna       # a new user, or a new key for anna (her old key stops working)
docker compose run --rm arcopy --remove-user anna    # anna can no longer log in; her open sessions end at once
```

(Without Docker: `python main.py --add-user anna --access-keys FILE`.)

- A user name has 1 to 40 characters: lowercase letters, digits, `.`, `_`, `-`. It is also the name of the folder
  of the user's runs.
- The server reads the file again when it changes: no restart is needed.
- Give each key to one person, in a safe way (in person, by phone, or with a shared password manager; not in a group
  e-mail). A lost key cannot be shown again: give a new one.
- A user logs in once. The session ends after 12 hours without use (`ARCOPY_SESSION_HOURS`) and after 7 days in any
  case. To log out, open `/logout` (for example `https://arcopy.example.org/logout`).
- Removing a user does not delete the runs. Delete them with
  `docker compose exec arcopy rm -r /data/runs/anna` if you want.

---

## Options and variables

Each option can be given on the command line (`python main.py --server ...`) or as a variable (Docker). The command
line wins.

| Option | Variable | Default | Meaning |
|---|---|---|---|
| `--host` | `ARCOPY_HOST` | `127.0.0.1` (image: `0.0.0.0`) | address the server listens on; any address other than this computer's needs access keys |
| `--port` | `ARCOPY_PORT` | `8765` | port |
| `--runs` | `ARCOPY_RUNS` | `runs` next to `main.py` (image: `/data/runs`) | folder of the runs |
| `--access-keys` | `ARCOPY_ACCESS_KEYS` | none | the keys file; with it the server is online (login, users) |
| `--time-limit` | `ARCOPY_TIME_LIMIT_MIN` | online 60, else none | minutes; a longer run is stopped ("stopped (time limit)"); 0 = none |
| `--max-queued-per-user` | `ARCOPY_MAX_QUEUED_PER_USER` | online 3, else none | runs waiting or running, per user |
| `--max-queue` | `ARCOPY_MAX_QUEUE` | online 20, else none | runs waiting or running, in all |
| `--max-upload-mb` | `ARCOPY_MAX_UPLOAD_MB` | 20 | size of one project with its record files |
| `--keep-days` | `ARCOPY_KEEP_DAYS` | 0 (keep) | finished runs older than this are deleted, checked every hour |
| `--session-hours` | `ARCOPY_SESSION_HOURS` | 12 | a session ends after this time without use |
| `--trusted-proxies` | `ARCOPY_TRUSTED_PROXIES` | `127.0.0.1` | addresses whose `X-Forwarded-For` and `X-Forwarded-Proto` are believed; `*` in Docker behind Caddy |
| `--no-browser` | | | do not open the browser (always in Docker) |
| | `ARCOPY_LOCAL_CONTAINER=1` | | in a container published only on `127.0.0.1`: listen on `0.0.0.0` without keys, answer only `localhost` / `127.0.0.1` |

When a limit is reached the page shows the reason (for example "You have 3 runs waiting or running ...").

---

## Where things are

| What | In Docker | Without Docker |
|---|---|---|
| runs (online) | `/data/runs/<user>/<id>/` in the volume | `<runs>/<user>/<id>/` |
| runs (on this computer) | `/data/runs/<id>/` | `runs/<id>/` next to `main.py` |
| access keys | `/data/access_keys.txt` | the file you give |
| sessions (hashes only) | `/data/runs/.server/sessions.json` | `<runs>/.server/sessions.json` |
| server log | `docker compose logs arcopy` | the console |
| log of a run | `run/run.log` in the run folder | same |

Each run folder holds `job.json` (name, status, times), `input/` (the project and the record files sent) and `run/`
(everything ARCOPY wrote: `results.json`, tables, figures, the Word report).

The server log lists logins, wrong keys (with the address), logouts, runs queued, finished, stopped or refused by a
limit. It never contains a key or a session cookie.

---

## Backups

Everything that matters is in the volume: the runs and the keys file. The program is in git.

```bash
# copy of the volume, while the server runs
docker compose exec -T arcopy tar czf - -C /data . > arcopy-data-$(date +%F).tar.gz

# put a copy back (stop first: docker compose down)
docker compose run --rm -T --entrypoint tar arcopy xzf - -C /data < arcopy-data-2026-12-06.tar.gz
```

Keep the copies on another machine. Without Docker, copy the runs folder and the keys file.

---

## Updating

```bash
git pull                        # or copy the new folder ARCOPY Studio over the old one (keep your docker-compose.yml and Caddyfile)
docker compose up -d --build
docker compose ps               # "healthy" again after about 30 s
```

The runs, the keys and the sessions stay in the volume: the users stay logged in. A run that was going on during the
update is shown "interrupted".

---

## Limits of the online mode

- **One run at a time** for all users. The others wait in a queue. A long run makes everybody wait: keep the time
  limit.
- **Trusted users only.** The server keeps the users apart (each sees only his runs, the record files are read only
  from the files sent with the project) and limits what each can send. It is not built for anonymous or hostile
  users: give keys only to people you know.
- **No user page.** Users are managed with the two commands above. There is no password reset: a new key replaces a
  lost one.
- **No disk quota per user.** Watch the disk (`df -h`), or set `ARCOPY_KEEP_DAYS`.
- **Memory.** A run with the retrofit search can use a few GB. You can cap the container with `mem_limit` in
  `docker-compose.yml`.
- **HTTPS comes from the proxy.** The server itself speaks plain HTTP. Never expose its port directly.
- **The page is the same as on your computer.** It says "Run ARCOPY on this computer" and has no logout button
  (open `/logout`). The project being edited is kept in the browser of each user, not on the server.
- **`results.json` names the folders of the server** (`run_folder`), as on your computer.

### What protects the online mode

- Keys of 32 random characters, stored only as salted SHA-256 hashes; each login compares the key with every user in
  constant time.
- After 10 wrong keys in 10 minutes from one address, that address waits (answer 429).
- The session cookie is `HttpOnly`, `SameSite=Strict`, and `Secure` on HTTPS. A request from another site (its
  `Origin`) is refused.
- Security headers on every answer: a Content-Security-Policy made from the page itself (its scripts by hash),
  `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, a referrer policy, `no-store` for the API, HSTS on
  HTTPS. The files of a run are served in a sandbox.
- No API documentation pages online (`/api/docs` and `/openapi.json` exist only on your computer).
- The container runs as a user without rights on the program; it writes only in `/data`.
