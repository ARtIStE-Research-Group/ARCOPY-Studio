"""ARCOPY Studio server: the web page and ARCOPY, on this computer or online.

    python main.py --server                 http://127.0.0.1:8765 (the browser opens on it)
    python main.py --server --port 8800 --runs D:/arcopy_runs --no-browser

Needs:  pip install fastapi uvicorn

On this computer (the default) it listens only on 127.0.0.1, with no login. A project sent by the page is checked at
once with ARCOPY's own check and preflight (a wrong or incomplete file is answered at once, it never waits in the
queue); the runs are made one at a time with run_project, each in its own folder:

    runs/<id>/job.json      what the server knows of the run (name, status, times)
    runs/<id>/input/        the project file and the record files sent with it
    runs/<id>/run/          everything ARCOPY writes: results.json, progress.jsonl, run.log, tables, figures, report

Online (docs/deployment.md): with access keys the server can listen on other addresses (--host 0.0.0.0), behind a
reverse proxy that gives HTTPS. Every user logs in with his key and has his own runs (runs/<user>/<id>); see
online.py. Without access keys, an address other than this computer's (127.0.0.1) is refused.

    python main.py --add-user anna --access-keys keys.txt          a new user and her key (shown once)
    python main.py --server --host 0.0.0.0 --access-keys keys.txt --no-browser

Options (each one also as a variable, for Docker; the command line wins):
    --host ADDRESS               ARCOPY_HOST                 127.0.0.1
    --port N                     ARCOPY_PORT                 8765
    --runs FOLDER                ARCOPY_RUNS                 runs, next to main.py
    --access-keys FILE           ARCOPY_ACCESS_KEYS          none: on this computer only, no login
    --time-limit MINUTES         ARCOPY_TIME_LIMIT_MIN       online 60, here none (0 = none)
    --max-queued-per-user N      ARCOPY_MAX_QUEUED_PER_USER  online 3 (runs waiting or running), here none
    --max-queue N                ARCOPY_MAX_QUEUE            online 20, here none
    --max-upload-mb MB           ARCOPY_MAX_UPLOAD_MB        20 (one project with its record files)
    --keep-days DAYS             ARCOPY_KEEP_DAYS            0 = finished runs are kept; else deleted after DAYS
    --session-hours HOURS        ARCOPY_SESSION_HOURS        12 (a session ends after this time without requests)
    --trusted-proxies ADDRESSES  ARCOPY_TRUSTED_PROXIES      127.0.0.1 (whose X-Forwarded-For/-Proto are believed)
    --no-browser                 (Docker: always)
    ARCOPY_LOCAL_CONTAINER=1     in a container whose port is published only on 127.0.0.1 of the computer: the
                                 server listens on 0.0.0.0 inside the container with no keys, and answers only to
                                 the addresses localhost / 127.0.0.1 (the Docker Compose file sets it)

API (JSON):
    GET  /api/health                       versions, runs folder, runs waiting
    POST /api/runs                         {"project": {...}, "name": "...", "files": {"record.txt": "text"}}
                                           202 {"id", "status": "queued", "position"} or 422 refused / incomplete
                                           (online: 429 when the limits of the queue are reached)
    GET  /api/runs                         the runs, newest first
    GET  /api/runs/{id}                    status, step, detail
    GET  /api/runs/{id}/progress?after=n   the progress events from n on, and the next n
    GET  /api/runs/{id}/results            results.json
    GET  /api/runs/{id}/files/{path}       one file of the run folder (figures, tables, report)
    GET  /api/runs/{id}/zip                the run folder as a zip (without the saved steps)
    POST /api/runs/{id}/cancel             a waiting run is not made, a running run is stopped
    online only: GET/POST /login, GET /logout; without a session the API answers 401 and / goes to the login page
"""
import contextlib
import copy
import datetime
import io
import ipaddress
import json
import logging
import os
import queue
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import zipfile

SERVER_VERSION = "2"
MAX_BODY = 20 * 1024 * 1024                      # one request: project and record files
SAFE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ ()-]{0,120}$")
RUN_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")
USER_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")
FINAL = {"done", "failed", "refused", "incomplete", "needs_person", "stopped", "cancelled", "interrupted"}
LOG = logging.getLogger("arcopy.server")


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def check_project(project, files):
    """ARCOPY's check of a project sent to the server, before it enters the queue.
    Returns (status, details): ("ok", {...}), ("refused", {"errors", "warnings"}) or ("incomplete", {"missing"})."""
    from framekit import batch
    from framekit.project_read import ProjectFileError, load_project
    from framekit.project_schema import check_against_schema
    errors, warnings = check_against_schema(copy.deepcopy(project), {})
    if errors:
        return "refused", {"errors": errors, "warnings": warnings}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "project.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(project, fh)
        for name, text in files.items():
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        try:
            with _QUIET, contextlib.redirect_stdout(io.StringIO()):
                prj = load_project(path)
                missing, filled = batch.preflight(prj)
        except ProjectFileError as exc:
            return "refused", {"errors": [str(exc)], "warnings": warnings}
    if missing:
        return "incomplete", {"missing": [{"input": k, "places": [p.replace(".", " > ") for p in places]}
                                          for k, places in missing], "warnings": warnings}
    return "ok", {"warnings": warnings, "defaults_used": [{"place": p.replace(".", " > "), "value": v}
                                                          for p, v in filled]}


_QUIET = threading.Lock()                        # the preflight redirects the console: one at a time


def records_as_sent(project):
    """Online: a record file is read only from the files sent with the project. Every `file` of the time-history
    records becomes its plain name (C:/records/elcentro.txt -> elcentro.txt, as the page sends it), so that no path
    of the server can be named in a project."""
    analysis = project.get("analysis")
    th = analysis.get("time_history") if isinstance(analysis, dict) else None
    recs = th.get("records") if isinstance(th, dict) else None
    if isinstance(recs, list):
        for r in recs:
            if isinstance(r, dict) and r.get("file") is not None:
                name = str(r["file"]).strip().strip('"').replace("\\", "/").split("/")[-1]
                r["file"] = name if name not in (".", "..") else ""


class Runs:
    """The runs of the server: folders on the disk, one worker that makes them one after the other.
    A run is named by its id (runs/<id>), or online by "<user>/<id>" (runs/<user>/<id>)."""

    def __init__(self, folder, per_user=False, time_limit_s=None, keep_days=0, log=None):
        self.folder = os.path.abspath(folder)
        self.per_user = per_user
        self.time_limit_s = time_limit_s
        self.keep_days = keep_days
        self.log = log or (lambda *a: None)
        os.makedirs(self.folder, exist_ok=True)
        self.lock = threading.Lock()
        self.submit_lock = threading.Lock()
        self.waiting = queue.Queue()
        self.cancel = {}
        self.current = None
        restart = sorted(self.all_refs(), key=lambda r: r.split("/")[-1]) if per_user else self.ids()
        for ref in restart:                          # after a restart
            job = self.job(ref)
            if job.get("status") == "queued":
                self.waiting.put(ref)
            elif job.get("status") == "running":
                self.update(ref, status="interrupted", finished=_now(),
                            message="the server stopped during the run")
        threading.Thread(target=self._work, daemon=True).start()
        if keep_days:
            threading.Thread(target=self._cleanup_loop, daemon=True).start()

    # ---------------------------------------------------------------- folders
    def path(self, ref, *parts):
        user, _, rid = str(ref).rpartition("/")
        if self.per_user:
            if not USER_NAME.fullmatch(user):
                raise KeyError(ref)
            base = os.path.join(self.folder, user)
        elif user:
            raise KeyError(ref)
        else:
            base = self.folder
        if not RUN_ID.match(rid) or not os.path.isdir(os.path.join(base, rid)):
            raise KeyError(ref)
        return os.path.join(base, rid, *parts)

    def ids(self, user=None):
        base = self.folder if user is None else os.path.join(self.folder, user)
        if not os.path.isdir(base):
            return []
        return sorted((d for d in os.listdir(base) if RUN_ID.match(d)
                       and os.path.isfile(os.path.join(base, d, "job.json"))), reverse=True)

    def users(self):
        return sorted(u for u in os.listdir(self.folder)
                      if USER_NAME.fullmatch(u) and not RUN_ID.match(u) and os.path.isdir(os.path.join(self.folder, u)))

    def all_refs(self):
        return [f"{u}/{rid}" for u in self.users() for rid in self.ids(u)] if self.per_user else self.ids()

    def job(self, ref):
        with open(self.path(ref, "job.json"), encoding="utf-8") as fh:
            job = json.load(fh)
        if job.get("status") == "interrupted":
            # the server stopped during the run, but ARCOPY (its own process) may have finished it
            try:
                with open(self.path(ref, "run", "results.json"), encoding="utf-8") as fh:
                    run = json.load(fh).get("run", {})
            except (OSError, ValueError):
                run = {}
            if run.get("status") in FINAL and (run.get("started") or "") >= (job.get("started") or ""):
                job.update(status=run["status"], message=run.get("message", ""), finished=run.get("finished"))
                tmp = self.path(ref, "job.json.tmp")
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(job, fh, indent=1, ensure_ascii=False)
                os.replace(tmp, self.path(ref, "job.json"))
        return job

    def update(self, ref, **values):
        with self.lock:
            job = self.job(ref)
            job.update(values)
            tmp = self.path(ref, "job.json.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(job, fh, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path(ref, "job.json"))
            return job

    # ---------------------------------------------------------------- a new run
    def submit(self, project, name, files, user=None):
        rid = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        folder = os.path.join(self.folder, rid) if user is None else os.path.join(self.folder, user, rid)
        os.makedirs(os.path.join(folder, "input"))
        with open(os.path.join(folder, "input", "project.json"), "w", encoding="utf-8") as fh:
            json.dump(project, fh, indent=1, ensure_ascii=False)
        for fname, text in files.items():
            with open(os.path.join(folder, "input", fname), "w", encoding="utf-8") as fh:
                fh.write(text)
        job = {"id": rid, "name": name, "status": "queued", "created": _now(), "started": None, "finished": None,
               "message": "", "files": sorted(files)}
        with open(os.path.join(folder, "job.json"), "w", encoding="utf-8") as fh:
            json.dump(job, fh, indent=1, ensure_ascii=False)
        self.waiting.put(rid if user is None else f"{user}/{rid}")
        return rid

    def _queued(self):
        with self.waiting.mutex:
            return list(self.waiting.queue)

    def position(self, ref):
        refs = self._queued()
        return refs.index(ref) + 1 if ref in refs else 0

    def active(self, user=None):
        """Runs waiting or running (of one user, or of all)."""
        refs = set(self._queued()) | ({self.current} if self.current else set())
        n = 0
        for ref in refs:
            if user is not None and not ref.startswith(user + "/"):
                continue
            try:
                n += self.job(ref).get("status") in ("queued", "running")
            except (KeyError, OSError, ValueError):
                pass
        return n

    def _work(self):
        from framekit.run import run_project
        while True:
            ref = self.waiting.get()
            try:
                if self.job(ref).get("status") != "queued":
                    continue                              # cancelled while waiting
                stop = threading.Event()
                self.cancel[ref] = stop
                self.current = ref
                self.update(ref, status="running", started=_now())
                result = run_project(self.path(ref, "input", "project.json"), self.path(ref, "run"), cancel=stop,
                                     name=self.job(ref).get("name") or ref.split("/")[-1], timeout_s=self.time_limit_s)
                run = (result or {}).get("run", {})
                self.update(ref, status=run.get("status", "failed"), finished=_now(), message=run.get("message", ""))
                self.log("run %s: %s", ref, run.get("status", "failed"))
            except Exception as exc:                       # the worker never stops
                try:
                    self.update(ref, status="failed", finished=_now(), message=f"server: {exc}")
                except Exception:
                    pass
            finally:
                self.cancel.pop(ref, None)
                self.current = None

    def stop(self, ref):
        job = self.job(ref)
        if job["status"] == "queued":
            return self.update(ref, status="cancelled", finished=_now(), message="cancelled before it started")
        if job["status"] == "running" and ref in self.cancel:
            self.cancel[ref].set()
        return self.job(ref)

    # ---------------------------------------------------------------- finished runs older than keep_days
    def cleanup(self):
        limit = time.time() - float(self.keep_days) * 86400
        busy = set(self._queued()) | ({self.current} if self.current else set())
        gone = []
        for ref in self.all_refs():
            try:
                job = self.job(ref)
                end = datetime.datetime.fromisoformat(job.get("finished") or "").timestamp()
            except (KeyError, OSError, ValueError, TypeError):
                continue
            if ref not in busy and job.get("status") in FINAL and end < limit:
                shutil.rmtree(self.path(ref), ignore_errors=True)
                gone.append(ref)
        if gone:
            self.log("%d finished runs older than %g days deleted", len(gone), self.keep_days)
        return gone

    def _cleanup_loop(self):
        while True:
            try:
                self.cleanup()
            except Exception as exc:
                self.log("cleanup: %s", exc)
            time.sleep(3600)

    # ---------------------------------------------------------------- what the page reads
    def events(self, ref, after=0):
        path = self.path(ref, "run", "progress.jsonl")
        if not os.path.exists(path):
            return [], after
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")[:-1]           # the last part may still be written
        out = []
        for line in lines[after:]:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
        return out, len(lines)

    def state(self, ref):
        job = self.job(ref)
        events, n = self.events(ref)
        step = next((e for e in reversed(events) if e.get("event") in ("step", "loaded", "done")), None)
        detail = next((e for e in reversed(events) if e.get("event") == "detail"), None)
        if detail and step and detail.get("step") != step.get("step"):
            detail = None
        return {**job, "position": self.position(ref), "events": n,
                "step": step and {k: step.get(k) for k in ("event", "step", "index", "of", "label")},
                "detail": detail and {k: detail.get(k) for k in ("k", "n", "text")},
                "has_results": os.path.exists(self.path(ref, "run", "results.json"))}


def _json_body(raw):
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("the body is not JSON")
    if not isinstance(body, dict) or not isinstance(body.get("project"), dict):
        raise ValueError('send {"project": {...}, "name": "...", "files": {"name": "text"}}')
    files = body.get("files") or {}
    if not isinstance(files, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in files.items()):
        raise ValueError("files: names and texts")
    for k in files:
        if not SAFE_FILE.match(k) or k.lower() == "project.json":
            raise ValueError(f"files: '{k}' is not a plain file name")
    name = str(body.get("name") or (body["project"].get("project") or {}).get("name") or "project")[:120]
    return body["project"], name, files


async def _read_body(request, limit):
    """The body of the request, at most `limit` bytes (413 beyond: what is more is read and dropped, up to 4 times
    the limit, so that the page gets the answer; the connection is closed after that)."""
    from fastapi import HTTPException
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size <= limit:
            chunks.append(chunk)
        elif size > 4 * limit:
            break
    if size > limit:
        raise HTTPException(413, f"at most {limit / (1024 * 1024):g} MB")
    return b"".join(chunks)


def _host_name(host):
    host = (host or "").strip().lower()
    if host.startswith("["):
        return host[1:host.find("]")] if "]" in host else host
    return host.split(":")[0]


def is_loopback(host):
    if str(host).strip().lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(str(host).strip("[]")).is_loopback
    except ValueError:
        return False


class Limits:
    """The limits of the server. On this computer: none but the size of a request (unless given)."""

    def __init__(self, time_limit_min=None, max_queued_per_user=None, max_queue=None, max_upload_mb=20, keep_days=0):
        self.time_limit_s = float(time_limit_min) * 60 if time_limit_min else None
        self.max_queued_per_user = int(max_queued_per_user) if max_queued_per_user else None
        self.max_queue = int(max_queue) if max_queue else None
        self.max_body = int(float(max_upload_mb) * 1024 * 1024) if max_upload_mb else MAX_BODY
        self.keep_days = float(keep_days or 0)

    def as_dict(self):
        return {"time_limit_min": self.time_limit_s and round(self.time_limit_s / 60, 2),
                "max_queued_per_user": self.max_queued_per_user, "max_queue": self.max_queue,
                "max_upload_mb": round(self.max_body / (1024 * 1024), 2), "keep_days": self.keep_days}


def create_app(runs_folder, access_keys=None, limits=None, local_hosts_only=False, session_hours=12):
    """The server. access_keys: the keys file (online mode). local_hosts_only: answer only to localhost/127.0.0.1."""
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
    from starlette.concurrency import run_in_threadpool

    from framekit.run import STUDIO
    try:
        from framekit import __version__ as arcopy_version
    except ImportError:
        arcopy_version = "?"
    limits = limits or Limits()
    online = None
    log = (lambda msg, *a: LOG.info(msg, *a)) if access_keys else None
    if access_keys:
        from framekit.online import COOKIE, NOT_LOGGED_IN, Online, login_page
        online = Online(access_keys, os.path.join(os.path.abspath(runs_folder), ".server"),
                        os.path.join(STUDIO, "ARCOPY Studio.html"), session_hours, log)
    runs = Runs(runs_folder, per_user=online is not None, time_limit_s=limits.time_limit_s, keep_days=limits.keep_days,
                log=log)
    if online is None:
        app = FastAPI(title="ARCOPY Studio server", version=SERVER_VERSION, docs_url="/api/docs", redoc_url=None)
    else:                                        # online: no pages that describe the API
        app = FastAPI(title="ARCOPY Studio server", version=SERVER_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.runs = runs
    app.state.online = online
    app.state.limits = limits

    def user_of(request):
        return getattr(request.state, "user", None) if online is not None else None

    def get(request, rid):
        """The run `rid` of the user who asks (online), as (ref, folder); 404 for any other."""
        user = user_of(request)
        if online is not None and user is None:
            raise HTTPException(401, NOT_LOGGED_IN)
        ref = rid if user is None else f"{user}/{rid}"
        try:
            return ref, runs.path(ref)
        except KeyError:
            raise HTTPException(404, f"no run {rid}")

    if local_hosts_only:
        @app.middleware("http")
        async def local_only(request: Request, call_next):
            if _host_name(request.headers.get("host")) not in ("localhost", "127.0.0.1", "::1"):
                return PlainTextResponse("This ARCOPY Studio server is for the computer that runs it: open "
                                         "http://127.0.0.1:<port>/ there (or give it access keys).", status_code=403)
            return await call_next(request)

    if online is not None:
        @app.middleware("http")
        async def guard(request: Request, call_next):
            path = request.url.path
            proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
            https = request.url.scheme == "https" or proto == "https"
            token = request.cookies.get(COOKIE)
            user = online.user_of(token) if token else None
            request.state.user, request.state.https = user, https
            origin = request.headers.get("origin")
            if request.method not in ("GET", "HEAD", "OPTIONS") and origin and (
                    origin == "null" or origin.split("://", 1)[-1].rstrip("/").lower() != (request.headers.get("host") or "").lower()):
                # a page of another site cannot send runs or log in (the cookie is SameSite=Strict as well)
                return online.secure(JSONResponse({"detail": "A request from another site is refused."}, 403), path, https)
            if user is None and path not in ("/login", "/logout", "/api/health"):
                if path == "/" and request.method in ("GET", "HEAD"):
                    resp = RedirectResponse("login", status_code=303)
                else:
                    resp = JSONResponse({"detail": NOT_LOGGED_IN}, status_code=401)
                return online.secure(resp, path, https)
            return online.secure(await call_next(request), path, https)

        @app.get("/login", include_in_schema=False)
        def login_form(request: Request, out: int = 0):
            return HTMLResponse(login_page(user=user_of(request), note="You are logged out." if out else ""))

        @app.post("/login", include_in_schema=False)
        async def login(request: Request):
            from urllib.parse import parse_qs
            ip = request.client.host if request.client else "?"
            wait = online.throttle.wait(ip)
            if wait:
                LOG.info("login refused from %s: too many wrong keys, waits %d s", ip, wait)
                return HTMLResponse(login_page(error=f"Too many wrong keys from this address: try again in "
                                               f"{int(wait // 60) + 1} minutes."),
                                    status_code=429, headers={"Retry-After": str(int(wait) + 1)})
            raw = await _read_body(request, 4096)
            key = (parse_qs(raw.decode("utf-8", "replace")).get("key") or [""])[0].strip()
            user = online.keys.find(key) if key else None
            if user is None:
                n = online.throttle.failed(ip)
                LOG.info("login refused from %s: wrong key (%d in 10 minutes)", ip, n)
                return HTMLResponse(login_page(error="This access key is not valid."), status_code=401)
            online.throttle.succeeded(ip)
            old = request.cookies.get(COOKIE)
            if old:
                online.sessions.drop(old)
            resp = RedirectResponse("./", status_code=303)
            resp.set_cookie(COOKIE, online.sessions.new(user, online.keys.fingerprint(user)), httponly=True,
                            samesite="strict", secure=request.state.https, path="/")
            LOG.info("login %s from %s", user, ip)
            return resp

        @app.get("/logout", include_in_schema=False)
        @app.post("/logout", include_in_schema=False)
        def logout(request: Request):
            token = request.cookies.get(COOKIE)
            if token:
                if user_of(request):
                    LOG.info("logout %s", user_of(request))
                online.sessions.drop(token)
            resp = RedirectResponse("login?out=1", status_code=303)
            resp.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict", secure=request.state.https)
            return resp

    @app.get("/", include_in_schema=False)
    def page():
        return FileResponse(os.path.join(STUDIO, "ARCOPY Studio.html"), media_type="text/html",
                            headers={"Cache-Control": "no-store"})

    @app.get("/api/health")
    def health(request: Request):
        if online is None:
            return {"server": "arcopy-studio", "server_version": SERVER_VERSION, "arcopy_version": arcopy_version,
                    "program_folder": STUDIO, "runs_folder": runs.folder, "waiting": runs.waiting.qsize()}
        user = user_of(request)
        if user is None:                         # for the health check of Docker: nothing more
            return {"server": "arcopy-studio", "login": "required"}
        return {"server": "arcopy-studio", "server_version": SERVER_VERSION, "arcopy_version": arcopy_version,
                "user": user, "waiting": runs.waiting.qsize(), "yours": runs.active(user), "limits": limits.as_dict()}

    def over_limits(user):
        if limits.max_queued_per_user and user is not None:
            n = runs.active(user)
            if n >= limits.max_queued_per_user:
                return (f"You have {n} runs waiting or running, the most this server takes from one user: "
                        "wait for one to finish, or stop one.")
        if limits.max_queue:
            n = runs.active()
            if n >= limits.max_queue:
                return f"The server has {n} runs waiting or running, the most it takes: try again later."
        return None

    @app.post("/api/runs", status_code=202)
    async def new_run(request: Request):
        user = user_of(request)
        raw = await _read_body(request, limits.max_body)
        try:
            project, name, files = _json_body(raw)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        if online is not None:
            records_as_sent(project)
        full = over_limits(user)
        if full:
            if online is not None:
                LOG.info("run refused for %s: %s", user, full)
            raise HTTPException(429, full)
        status, details = await run_in_threadpool(check_project, project, files)
        if status != "ok":
            return JSONResponse({"status": status, **details}, status_code=422)
        with runs.submit_lock:
            full = over_limits(user)
            if full:
                raise HTTPException(429, full)
            rid = runs.submit(project, name, files, user)
        ref = rid if user is None else f"{user}/{rid}"
        if online is not None:
            LOG.info("run %s queued (%r)", ref, name)
        return {"id": rid, "status": "queued", "position": runs.position(ref), **details}

    @app.get("/api/runs")
    def list_runs(request: Request):
        user = user_of(request)
        out = []
        for rid in runs.ids(user):
            try:
                out.append(runs.job(rid if user is None else f"{user}/{rid}"))
            except (OSError, ValueError, KeyError):
                continue
        return out

    @app.get("/api/runs/{rid}")
    def one_run(rid: str, request: Request):
        ref, _ = get(request, rid)
        return runs.state(ref)

    @app.get("/api/runs/{rid}/progress")
    def progress(rid: str, request: Request, after: int = 0):
        ref, _ = get(request, rid)
        events, n = runs.events(ref, max(0, after))
        return {"events": events, "next": n, "status": runs.job(ref)["status"]}

    @app.get("/api/runs/{rid}/results")
    def results(rid: str, request: Request):
        path = os.path.join(get(request, rid)[1], "run", "results.json")
        if not os.path.exists(path):
            raise HTTPException(404, "no results yet")
        return FileResponse(path, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.get("/api/runs/{rid}/files/{rel:path}")
    def one_file(rid: str, rel: str, request: Request):
        base = os.path.realpath(os.path.join(get(request, rid)[1], "run"))
        path = os.path.realpath(os.path.join(base, rel))
        parts = os.path.relpath(path, base).replace(os.sep, "/").split("/")
        if not path.startswith(base + os.sep) or ".." in parts or "_checkpoints" in parts or not os.path.isfile(path):
            raise HTTPException(404, "no such file in this run")
        inline = path.lower().endswith((".png", ".jpg", ".svg", ".json", ".jsonl", ".log", ".csv", ".txt", ".yaml"))
        return FileResponse(path, filename=None if inline else os.path.basename(path))

    @app.get("/api/runs/{rid}/zip")
    def as_zip(rid: str, request: Request):
        ref, folder = get(request, rid)
        base = os.path.join(folder, "run")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d != "_checkpoints"]
                for f in files:
                    full = os.path.join(root, f)
                    z.write(full, os.path.relpath(full, base))
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", runs.job(ref).get("name") or rid)
        return Response(buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{name}_{rid}.zip"'})

    @app.post("/api/runs/{rid}/cancel")
    def cancel(rid: str, request: Request):
        ref, _ = get(request, rid)
        if online is not None:
            LOG.info("run %s: stop asked", ref)
        return runs.stop(ref)

    return app


def who_answers(host, port, program_folder=None):
    """What already answers on host:port: None (the port is free), "arcopy" (ARCOPY Studio of this program folder,
    e.g. started in another window), ("arcopy-other", its folder) (ARCOPY Studio of another folder) or "other"."""
    import socket
    import urllib.request
    probe = {"0.0.0.0": "127.0.0.1", "": "127.0.0.1", "::": "::1"}.get(str(host).strip("[]"), str(host).strip("[]"))
    try:
        with socket.create_connection((probe, int(port)), timeout=0.5):
            pass
    except OSError:
        return None
    url = f"http://{'[' + probe + ']' if ':' in probe else probe}:{int(port)}/api/health"
    try:                                          # no proxy: the question is for this computer
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return "other"
    if not isinstance(j, dict) or j.get("server") != "arcopy-studio":
        return "other"
    theirs = j.get("program_folder") or (os.path.dirname(j["runs_folder"]) if j.get("runs_folder") else None)
    same = lambda a, b: os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    if program_folder and theirs and not same(theirs, program_folder):
        return ("arcopy-other", theirs)            # an older version gives only its runs folder (default: <folder>/runs)
    return "arcopy"


def serve(port=8765, runs_folder=None, open_browser=True, host="127.0.0.1", access_keys=None, limits=None,
          trusted_proxies="127.0.0.1", local_container=False, session_hours=12):
    try:
        import uvicorn
    except ImportError:
        raise SystemExit("The server needs FastAPI and uvicorn:  pip install fastapi uvicorn")
    from framekit.run import STUDIO
    loopback = is_loopback(host)
    there = who_answers(host, port, STUDIO)
    if isinstance(there, tuple):                  # two Studio folders, one port: say which one runs
        raise SystemExit(f"\nARCOPY Studio of another folder is already running on port {port}:\n    {there[1]}\n"
                         f"Close its window, then start this one again; or start this one on another port:\n"
                         f"    python main.py --server --port {int(port) + 35}\n")
    if there == "arcopy":                         # started twice (a second double-click): open the one that runs
        shown = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
        url = f"http://{'[' + shown + ']' if ':' in shown else shown}:{port}/"
        print(f"\nARCOPY Studio is already running at {url} (started in another window)."
              + (" The page opens in the browser, on a new project." if open_browser else ""), flush=True)
        if open_browser:
            import webbrowser
            webbrowser.open(url + "?start=new")        # every start: a new project (the last one can be restored)
        return
    if there == "other":
        raise SystemExit(f"\nARCOPY Studio server: port {port} is used by another program. Start ARCOPY Studio on "
                         f"another port:\n    python main.py --server --port {int(port) + 35}\n")
    if not access_keys and not loopback and not local_container:
        raise SystemExit(
            f"\nARCOPY Studio server: --host {host} would let other computers reach the server. It starts on such an\n"
            "address only with access keys (every user logs in with his own key):\n"
            "    python main.py --add-user NAME --access-keys keys.txt      (prints the key of NAME)\n"
            f"    python main.py --server --host {host} --access-keys keys.txt --no-browser\n"
            "In Docker: ARCOPY_ACCESS_KEYS, or ARCOPY_LOCAL_CONTAINER=1 with the port published on 127.0.0.1 only\n"
            "(docker-compose.yml). See docs/deployment.md (HTTPS with a reverse proxy). On this computer only: leave out --host.\n")
    runs_folder = runs_folder or os.path.join(STUDIO, "runs")
    if access_keys:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        LOG.handlers[:] = [handler]
        LOG.setLevel(logging.INFO)
        LOG.propagate = False
    try:
        app = create_app(runs_folder, access_keys=access_keys, limits=limits,
                         local_hosts_only=bool(local_container and not access_keys and not loopback),
                         session_hours=session_hours)
    except Exception as exc:
        from framekit.online import AccessKeyError
        if isinstance(exc, AccessKeyError):
            raise SystemExit(f"\nARCOPY Studio server: {exc}\n")
        raise
    shown = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    url = f"http://{'[' + shown + ']' if ':' in shown else shown}:{port}/"
    print(f"\nARCOPY Studio server: {url}" + (f"  (listening on {host})" if shown != host else ""), flush=True)
    print(f"  runs in: {app.state.runs.folder}", flush=True)
    if access_keys:
        lim = app.state.limits.as_dict()
        print(f"  online: {len(app.state.online.keys.users())} users in {app.state.online.keys.path}; "
              "every user logs in with his access key (/login)\n"
              f"  limits: {lim['max_queued_per_user'] or 'no limit'} runs per user, {lim['max_queue'] or 'no limit'} in all, "
              f"{format(lim['time_limit_min'], 'g') if lim['time_limit_min'] else 'no'} minutes per run, {lim['max_upload_mb']:g} MB per project, "
              + (f"finished runs kept {lim['keep_days']:g} days" if lim['keep_days'] else "finished runs kept"), flush=True)
    elif local_container and not loopback:
        print("  in a container, no access keys: it answers only to localhost / 127.0.0.1 (publish the port on "
              "127.0.0.1 only)", flush=True)
    print("  stop with Ctrl+C\n", flush=True)
    if open_browser:                              # every start: a new project (the page keeps the last one to restore)
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(url + "?start=new")).start()
    uvicorn.run(app, host=host, port=int(port), log_level="warning", proxy_headers=True,
                forwarded_allow_ips=trusted_proxies, server_header=not access_keys)


# ---------------------------------------------------------------- the command line (main.py)
OPTIONS = {                                       # option: (variable, kind)
    "--host": ("ARCOPY_HOST", str), "--port": ("ARCOPY_PORT", int), "--runs": ("ARCOPY_RUNS", "path"),
    "--access-keys": ("ARCOPY_ACCESS_KEYS", "path"), "--time-limit": ("ARCOPY_TIME_LIMIT_MIN", float),
    "--max-queued-per-user": ("ARCOPY_MAX_QUEUED_PER_USER", int), "--max-queue": ("ARCOPY_MAX_QUEUE", int),
    "--max-upload-mb": ("ARCOPY_MAX_UPLOAD_MB", float), "--keep-days": ("ARCOPY_KEEP_DAYS", float),
    "--session-hours": ("ARCOPY_SESSION_HOURS", float), "--trusted-proxies": ("ARCOPY_TRUSTED_PROXIES", str),
}


def options(argv, env=None, start_cwd=None):
    """The server options from the command line, else from the variables. Returns {option: value or None}."""
    env = os.environ if env is None else env
    start_cwd = start_cwd or os.getcwd()
    out = {}
    for opt, (var, kind) in OPTIONS.items():
        value = None
        if opt in argv:
            i = argv.index(opt)
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                raise SystemExit(f"{opt}: a value is needed")
            value = argv[i + 1]
        elif env.get(var, "").strip():
            value = env[var].strip()
        if value is not None:
            try:
                value = os.path.join(start_cwd, value) if kind == "path" else kind(value)
            except ValueError:
                raise SystemExit(f"{opt} ({var}): '{value}' is not a {kind.__name__}")
        out[opt] = value
    return out


def main(argv, start_cwd=None):
    """python main.py --server ... | --add-user NAME | --remove-user NAME (with --access-keys FILE)."""
    opt = options(argv, start_cwd=start_cwd)
    for action in ("--add-user", "--remove-user"):
        if action in argv:
            from framekit.online import AccessKeyError, add_user, remove_user
            i = argv.index(action)
            name = argv[i + 1] if i + 1 < len(argv) else ""
            keys = opt["--access-keys"]
            if not keys:
                raise SystemExit(f"{action} NAME needs the keys file: --access-keys FILE (or ARCOPY_ACCESS_KEYS)")
            try:
                if action == "--remove-user":
                    ok = remove_user(keys, name)
                    print(f"{name}: removed from {keys}" if ok else f"{name} is not in {keys}")
                    return 0 if ok else 1
                name, key, replaced = add_user(keys, name)
            except (AccessKeyError, OSError) as exc:
                raise SystemExit(str(exc))
            print(f"{'New key for' if replaced else 'New user'} {name} in {keys}" + (" (the old key no longer works)" if replaced else ""))
            print(f"\n    access key of {name}:  {key}\n")
            print("Give it to the user in a safe way (it is shown only now; the file keeps only a hash of it).")
            return 0
    local_container = os.environ.get("ARCOPY_LOCAL_CONTAINER", "").strip().lower() in ("1", "yes", "true", "on")
    online = bool(opt["--access-keys"])
    limits = Limits(time_limit_min=opt["--time-limit"] if opt["--time-limit"] is not None else (60 if online else None),
                    max_queued_per_user=opt["--max-queued-per-user"] if opt["--max-queued-per-user"] is not None else (3 if online else None),
                    max_queue=opt["--max-queue"] if opt["--max-queue"] is not None else (20 if online else None),
                    max_upload_mb=opt["--max-upload-mb"] or 20, keep_days=opt["--keep-days"] or 0)
    serve(port=opt["--port"] or 8765, runs_folder=opt["--runs"], open_browser="--no-browser" not in argv,
          host=opt["--host"] or "127.0.0.1", access_keys=opt["--access-keys"], limits=limits,
          trusted_proxies=opt["--trusted-proxies"] or "127.0.0.1", local_container=local_container,
          session_hours=opt["--session-hours"] or 12)
    return 0
