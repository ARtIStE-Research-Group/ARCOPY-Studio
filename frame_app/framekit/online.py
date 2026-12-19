"""ARCOPY Studio online: access keys, sessions, the login page and the security headers of the server.

The server is online when it has access keys (--access-keys FILE or the variable ARCOPY_ACCESS_KEYS). Then:
  - the page and the API need a session: the login page (/login) asks the access key once and sets a cookie
    (HttpOnly, SameSite=Strict, Secure on HTTPS); /logout ends the session;
  - each user has his own runs folder (runs/<user>/<id>) and sees only his own runs (another user's run: 404);
  - limits: runs waiting or running per user and in all, time limit of a run, size of a request;
  - security headers on every answer, no API documentation pages, wrong keys limited per address.

The access keys file: one user per line, the name and the salted SHA-256 hash of the key. The key itself is never
stored: it is shown once, when the user is added.

    # ARCOPY Studio access keys
    anna  sha256$1f0c...$9b7e...

    python main.py --add-user anna --access-keys keys.txt       prints a new key for anna (her old key stops working)
    python main.py --remove-user anna --access-keys keys.txt    anna's key and sessions stop working at once

The keys are 32 random characters (192 bits): they cannot be guessed, so a fast salted hash is enough, and every
login compares the key with every user in constant time.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

USER_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")
STORED = re.compile(r"sha256\$([0-9a-f]{32})\$([0-9a-f]{64})")
COOKIE = "arcopy_session"
NOT_LOGGED_IN = "Not logged in, or the session has ended: open the page again and log in with your access key."


class AccessKeyError(Exception):
    pass


# ---------------------------------------------------------------- the access keys file
def new_key():
    return "arc_" + secrets.token_urlsafe(24)


def _digest(salt_hex, key):
    return hashlib.sha256(bytes.fromhex(salt_hex) + key.encode("utf-8")).hexdigest()


def hash_key(key):
    salt = secrets.token_hex(16)
    return f"sha256${salt}${_digest(salt, key)}"


def read_keys(path):
    """{user: "sha256$salt$hash"} of the file. A wrong line stops with its number (never its text: it may hold a key)."""
    users = {}
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2 or not USER_NAME.fullmatch(parts[0]) or not STORED.fullmatch(parts[1]):
                raise AccessKeyError(f"{path}, line {n}: not 'name sha256$salt$hash' "
                                     "(add users with: python main.py --add-user NAME --access-keys FILE)")
            if parts[0] in users:
                raise AccessKeyError(f"{path}, line {n}: the user {parts[0]} is listed twice")
            users[parts[0]] = parts[1]
    return users


def _write_keys(path, lines):
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines).rstrip("\n") + "\n")
    os.replace(tmp, path)


def _user_name(name):
    name = str(name or "").strip().lower()
    if not USER_NAME.fullmatch(name):
        raise AccessKeyError(f"'{name}': a user name has 1 to 40 characters, lowercase letters, digits, . _ - "
                             "(it is the name of the user's runs folder)")
    return name


def add_user(path, name):
    """Adds the user (or gives him a new key) and returns (name, key, replaced)."""
    name = _user_name(name)
    lines = []
    if os.path.exists(path):
        read_keys(path)                                  # a broken file is not rewritten
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    else:
        lines = ["# ARCOPY Studio access keys: one user per line, the name and the salted hash of the key.",
                 "# Add a user or give a new key:  python main.py --add-user NAME --access-keys FILE",
                 "# Remove a user:                 python main.py --remove-user NAME --access-keys FILE"]
    key = new_key()
    entry = f"{name}  {hash_key(key)}"
    replaced = False
    for i, line in enumerate(lines):
        parts = line.split()
        if parts and parts[0] == name:
            lines[i], replaced = entry, True
    if not replaced:
        lines.append(entry)
    _write_keys(path, lines)
    return name, key, replaced


def remove_user(path, name):
    name = _user_name(name)
    read_keys(path)
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    kept = [line for line in lines if not (line.split() and line.split()[0] == name)]
    if len(kept) == len(lines):
        return False
    _write_keys(path, kept)
    return True


class AccessKeys:
    """The users of the keys file, read again when the file changes (a user added or removed needs no restart).
    A file that is missing or broken while the server runs lets nobody in until it is corrected."""

    def __init__(self, path, log=None):
        self.path = os.path.abspath(path)
        self.log = log or (lambda *a: None)
        self.lock = threading.Lock()
        self._stamp, self._users = None, {}
        if not os.path.isfile(self.path):
            raise AccessKeyError(f"the access keys file {self.path} does not exist: create it with "
                                 "python main.py --add-user NAME --access-keys FILE")
        self._users = read_keys(self.path)               # a broken file stops the server at the start
        st = os.stat(self.path)
        self._stamp = (st.st_ino, st.st_mtime_ns, st.st_size)

    def users(self):
        try:
            st = os.stat(self.path)
            stamp = (st.st_ino, st.st_mtime_ns, st.st_size)     # a new file (os.replace): a new inode
        except OSError:
            stamp = None
        with self.lock:
            if stamp != self._stamp:
                self._stamp = stamp
                try:
                    self._users = read_keys(self.path) if stamp else {}
                    self.log("access keys read again: %d users", len(self._users))
                except (AccessKeyError, OSError, UnicodeDecodeError) as exc:
                    self._users = {}
                    self.log("access keys file not readable, nobody can log in: %s", exc)
            return dict(self._users)

    def find(self, key):
        """The user of this key, or None. The key is compared with every user, each in constant time."""
        key = str(key or "")
        found = None
        for name, stored in sorted(self.users().items()):
            salt, digest = STORED.fullmatch(stored).groups()
            if hmac.compare_digest(_digest(salt, key), digest) and found is None:
                found = name
        return found

    def fingerprint(self, name):
        """Changes when the user's key changes: the sessions opened with an old key end."""
        stored = self.users().get(name)
        return hashlib.sha256(stored.encode()).hexdigest()[:16] if stored else None


# ---------------------------------------------------------------- sessions and wrong keys
class Sessions:
    """The sessions of the logged-in users. Kept in <runs>/.server/sessions.json (only a hash of each cookie): a
    restart of the server does not log the users out. A session ends after `idle_hours` without any request, and
    after 7 days in any case."""
    ABSOLUTE_S = 7 * 24 * 3600

    def __init__(self, folder, idle_hours=12):
        self.file = os.path.join(folder, "sessions.json")
        os.makedirs(folder, exist_ok=True)
        self.idle_s = max(60.0, float(idle_hours) * 3600)
        self.lock = threading.Lock()
        self.items, self._saved = {}, 0.0
        try:
            with open(self.file, encoding="utf-8") as fh:
                self.items = {k: v for k, v in json.load(fh).items() if isinstance(v, dict)}
        except (OSError, ValueError, AttributeError):
            self.items = {}

    @staticmethod
    def _h(token):
        return hashlib.sha256(str(token).encode("utf-8")).hexdigest()

    def _alive(self, s, now):
        return now - s.get("seen", 0) < self.idle_s and now - s.get("created", 0) < self.ABSOLUTE_S

    def _save(self):
        tmp = self.file + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(self.items, fh)
        os.replace(tmp, self.file)
        self._saved = time.time()

    def new(self, user, fingerprint):
        token, now = secrets.token_urlsafe(32), time.time()
        with self.lock:
            self.items = {k: v for k, v in self.items.items() if self._alive(v, now)}
            self.items[self._h(token)] = {"user": user, "fp": fingerprint, "created": now, "seen": now}
            self._save()
        return token

    def get(self, token):
        if not token:
            return None
        now, h = time.time(), self._h(token)
        with self.lock:
            s = self.items.get(h)
            if s is None:
                return None
            if not self._alive(s, now):
                del self.items[h]
                self._save()
                return None
            s["seen"] = now
            if now - self._saved > 600:                  # the time of the last request, saved now and then
                self._save()
            return dict(s)

    def drop(self, token):
        with self.lock:
            if self.items.pop(self._h(token), None) is not None:
                self._save()


class Throttle:
    """Wrong keys from one address: after `attempts` in `window_s` seconds, that address waits."""

    def __init__(self, attempts=10, window_s=600):
        self.attempts, self.window_s = attempts, window_s
        self.lock = threading.Lock()
        self.fails = {}

    def wait(self, ip):
        now = time.time()
        with self.lock:
            times = [t for t in self.fails.get(ip, []) if now - t < self.window_s]
            return self.window_s - (now - times[-self.attempts]) if len(times) >= self.attempts else 0

    def failed(self, ip):
        now = time.time()
        with self.lock:
            self.fails[ip] = [t for t in self.fails.get(ip, []) if now - t < self.window_s][-50:] + [now]
            if len(self.fails) > 10000:                  # forget the addresses of long ago
                self.fails = {k: v for k, v in self.fails.items() if now - v[-1] < self.window_s}
            return len(self.fails[ip])

    def succeeded(self, ip):
        with self.lock:
            self.fails.pop(ip, None)


# ---------------------------------------------------------------- pages and headers
_LOGIN_CSS = """
:root{color-scheme:light dark;--bg:#f4f5f7;--card:#fff;--ink:#1d2430;--muted:#5b6575;--line:#d5dae2;--acc:#1f5fbf;--bad:#b42318}
@media (prefers-color-scheme:dark){:root{--bg:#14181f;--card:#1d232c;--ink:#e6e9ee;--muted:#9aa4b2;--line:#323a46;--acc:#6fa3ff;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);
font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:16px}
main{width:100%;max-width:420px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:28px}
h1{font-size:22px;margin:0 0 4px}p{margin:8px 0;color:var(--muted)}label{display:block;margin:18px 0 6px;font-weight:600}
input{width:100%;font:inherit;padding:10px 12px;border:1px solid var(--line);border-radius:6px;background:transparent;color:inherit}
button,a.btn{display:inline-block;margin-top:16px;font:inherit;font-weight:600;padding:10px 18px;border:0;border-radius:6px;
background:var(--acc);color:#fff;text-decoration:none;cursor:pointer}a{color:var(--acc)}.bad{color:var(--bad);font-weight:600}
.note{color:var(--ink)}
""".strip()
_LOGIN_CSS_HASH = "'sha256-%s'" % base64.b64encode(hashlib.sha256(_LOGIN_CSS.encode("utf-8")).digest()).decode()
LOGIN_CSP = (f"default-src 'none'; style-src {_LOGIN_CSS_HASH}; img-src 'self' data:; form-action 'self'; "
             "frame-ancestors 'none'; base-uri 'none'")
OTHER_CSP = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; sandbox"


def login_page(user=None, error="", note=""):
    if user:
        body = (f'<p class="note">You are logged in as <b>{html.escape(user)}</b>.</p>'
                '<a class="btn" href="./">Open ARCOPY Studio</a> &nbsp; <a href="logout">Log out</a>')
    else:
        body = ((f'<p class="bad" role="alert">{html.escape(error)}</p>' if error else "")
                + (f'<p class="note">{html.escape(note)}</p>' if note else "")
                + '<form method="post" action="login"><label for="key">Access key</label>'
                '<input id="key" name="key" type="password" autocomplete="current-password" required autofocus '
                'maxlength="200" spellcheck="false"><button type="submit">Log in</button></form>'
                '<p>No key? Ask the person who runs this server.</p>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>ARCOPY Studio - log in</title><style>{_LOGIN_CSS}</style></head><body><main>'
            '<h1>ARCOPY Studio</h1><p>Seismic assessment and retrofit of RC frames. This server is private: '
            f'log in with the access key you received.</p>{body}</main></body></html>')


def page_csp(text):
    """The Content-Security-Policy of the page "ARCOPY Studio.html", made from the page itself: its inline scripts by
    their SHA-256 hash, its external scripts by their exact address, the hosts of its external style sheets."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")      # as the browser reads it
    hashes, scripts, styles = [], [], []
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", text, re.S | re.I):
        src = re.search(r"\bsrc\s*=\s*[\"']?([^\"'\s>]+)", m.group(1), re.I)
        if src is None:
            hashes.append("'sha256-%s'" % base64.b64encode(hashlib.sha256(m.group(2).encode("utf-8")).digest()).decode())
        elif src.group(1).startswith("https://"):
            p = urlsplit(src.group(1))
            scripts.append(f"https://{p.netloc}{p.path}")
    for m in re.finditer(r"<link\b[^>]*>", text, re.I):
        tag = m.group(0)
        href = re.search(r"\bhref\s*=\s*[\"']?([^\"'\s>]+)", tag, re.I)
        if re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I) and href and href.group(1).startswith("https://"):
            styles.append("https://" + urlsplit(href.group(1)).netloc)
    styles = sorted(set(styles))
    fonts = styles + (["https://fonts.gstatic.com"] if "https://fonts.googleapis.com" in styles else [])
    return "; ".join([
        "default-src 'none'",
        "script-src " + " ".join(["'self'"] + hashes + sorted(set(scripts))),
        "style-src " + " ".join(["'self'", "'unsafe-inline'"] + styles),
        "font-src " + " ".join(["'self'", "data:"] + fonts),
        "img-src 'self' data: blob:", "connect-src 'self'", "manifest-src 'self'", "object-src 'none'",
        "base-uri 'none'", "form-action 'self'", "frame-ancestors 'none'"])


class Online:
    """What the server needs in the online mode."""

    def __init__(self, keys_path, state_folder, page_path, session_hours=12, log=None):
        self.log = log or (lambda *a: None)
        self.keys = AccessKeys(keys_path, self.log)
        self.sessions = Sessions(state_folder, session_hours)
        self.throttle = Throttle()
        self.page_path = page_path
        self._csp = (None, "")

    def user_of(self, token):
        s = self.sessions.get(token)
        if not s:
            return None
        if self.keys.fingerprint(s["user"]) != s.get("fp"):    # user removed, or given a new key
            self.sessions.drop(token)
            return None
        return s["user"]

    def page_csp(self):
        try:
            st = os.stat(self.page_path)
            stamp = (st.st_mtime_ns, st.st_size)
            if stamp != self._csp[0]:
                with open(self.page_path, encoding="utf-8") as fh:
                    self._csp = (stamp, page_csp(fh.read()))
        except OSError:
            pass
        return self._csp[1] or OTHER_CSP

    def secure(self, response, path, https):
        h = response.headers
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "same-origin"      # "no-referrer" would make the Origin of the page's own POSTs "null"
        h["X-Frame-Options"] = "DENY"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        h["Cross-Origin-Resource-Policy"] = "same-origin"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        if path == "/" and response.status_code == 200:
            h["Content-Security-Policy"] = self.page_csp()
        elif path in ("/login", "/logout"):
            h["Content-Security-Policy"] = LOGIN_CSP
        else:
            h["Content-Security-Policy"] = OTHER_CSP
        if path.startswith("/api/") or path in ("/", "/login", "/logout"):
            h["Cache-Control"] = "no-store"
        if https:
            h["Strict-Transport-Security"] = "max-age=31536000"
        return response
