"""Crafty Controller 4 (Panel) per API: Server-Log lesen und Konsolenbefehle senden - ohne FTP/RCON.

API (v2): POST /api/v2/auth/login, GET /api/v2/servers, GET /api/v2/servers/{id}/logs?file=true,
          POST /api/v2/servers/{id}/stdin (text/plain, ohne Schraegstrich).
Anmeldung per API-Schluessel (Crafty: Benutzer > API-Schluessel, Rechte "Logs" und "Befehle") oder Benutzer+Passwort.
Crafty nutzt meist ein selbstsigniertes Zertifikat: Beim ersten Kontakt wird der Fingerabdruck gemerkt und danach geprueft
(Trust-on-first-use); aendert er sich, wird die Verbindung verweigert.
"""
import hashlib
import http.client
import json
import re
import ssl
import time
import urllib.parse
import urllib.request

MAX_LINES = 400_000
LINK = re.compile(r"https://spark\.lucko\.me/([A-Za-z0-9]{6,})")


def _fehler(text, status):
    e = CraftyError(text)
    e.status = status
    return e


class CraftyError(RuntimeError):
    pass


class CraftyClient:
    def __init__(self, url, token="", user="", password="", server="", fingerprint="", timeout=20, on_fingerprint=None):
        u = urllib.parse.urlparse(url.strip() if "://" in url else "https://" + url.strip())
        if not u.hostname:
            raise CraftyError("Crafty-Adresse ungueltig (z. B. https://192.168.1.5:8443).")
        self.https = u.scheme == "https"
        self.host, self.port = u.hostname, u.port or (443 if self.https else 80)
        self.token, self.user, self.password = token, user, password
        self.server_wanted, self.fingerprint = server, fingerprint
        self.timeout, self.on_fp = timeout, on_fingerprint
        self.warning = "" if self.https else "Crafty ueber http: Token und Log laufen unverschluesselt - besser https."
        self._sid = None

    # ---- HTTP
    def _request(self, method, path, body=None, ctype="application/json", auth=True):
        try:
            if self.https:
                ctx = ssl.create_default_context()
                ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE      # Pruefung per Fingerabdruck
                px = urllib.request.getproxies().get("https")
                if px and not urllib.request.proxy_bypass(self.host):     # System-/Firmen-Proxy beachten (CONNECT-Tunnel)
                    pu = urllib.parse.urlparse(px if "://" in px else "http://" + px)
                    conn = http.client.HTTPSConnection(pu.hostname, pu.port or 8080, timeout=self.timeout, context=ctx)
                    conn.set_tunnel(self.host, self.port)
                else:
                    conn = http.client.HTTPSConnection(self.host, self.port, timeout=self.timeout, context=ctx)
            else:
                conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
            conn.connect()
            if self.https:
                fp = hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()
                if self.fingerprint and fp != self.fingerprint:
                    conn.close()
                    raise CraftyError("Das Zertifikat von Crafty hat sich geaendert (Fingerabdruck stimmt nicht mehr). "
                                      "Wenn das gewollt ist (neues Zertifikat), Crafty-Einstellungen neu speichern.")
                if not self.fingerprint:
                    self.fingerprint = fp
                    if self.on_fp:
                        self.on_fp(fp)
            headers = {"Content-Type": ctype, "Accept": "application/json"}
            if auth and self.token:
                headers["Authorization"] = "Bearer " + self.token
            conn.request(method, path, body=body if isinstance(body, (bytes, type(None))) else body.encode("utf-8"), headers=headers)
            r = conn.getresponse()
            raw = r.read()
            conn.close()
        except CraftyError:
            raise
        except (OSError, http.client.HTTPException, ssl.SSLError) as e:
            raise CraftyError(f"Keine Verbindung zu Crafty {self.host}:{self.port} ({e}). Adresse/Port/Firewall pruefen.")
        try:
            data = json.loads(raw.decode("utf-8", "replace")) if raw else {}
        except ValueError:
            data = {}
        if r.status in (401, 403) or (isinstance(data, dict) and data.get("error") in ("NOT_AUTHORIZED", "NOT_LOGGED_IN")):
            raise _fehler("Crafty hat den Zugriff verweigert - API-Schluessel/Login und Rechte (Logs, Befehle) pruefen.", r.status)
        if r.status >= 400 or (isinstance(data, dict) and data.get("status") == "error"):
            raise _fehler(f"Crafty-Fehler {r.status}: {(data.get('error') or data.get('error_data') or raw[:120]) if isinstance(data, dict) else raw[:120]}", r.status)
        return data

    def login(self):
        if not (self.user and self.password):
            raise CraftyError("Weder API-Schluessel noch Benutzer/Passwort fuer Crafty hinterlegt.")
        d = self._request("POST", "/api/v2/auth/login", json.dumps({"username": self.user, "password": self.password}), auth=False)
        self.token = (d.get("data") or {}).get("token") or ""
        if not self.token:
            raise CraftyError("Crafty-Login fehlgeschlagen (kein Token erhalten; 2FA?). API-Schluessel verwenden.")

    def _auth_request(self, *a, **k):
        """Mit Wiederholung: abgelaufener Login (nur bei Benutzer/Passwort) -> neu anmelden; Crafty ueberlastet (429/5xx, z. B. wenn mehrere
        Programme gleichzeitig fragen) -> kurz warten und noch einmal."""
        if not self.token:
            self.login()
        relogin, pausen = False, [2.0, 5.0]
        while True:
            try:
                return self._request(*a, **k)
            except CraftyError as e:
                st = getattr(e, "status", 0)
                if st in (401, 403) and self.user and self.password and not relogin:
                    relogin = True
                    self.token = ""
                    self.login()
                elif st in (429, 502, 503, 504) and pausen:
                    time.sleep(pausen.pop(0))
                else:
                    raise

    # ---- API
    def servers(self):
        return self._auth_request("GET", "/api/v2/servers").get("data") or []

    def server_id(self):
        if self._sid:
            return self._sid
        lst = self.servers()
        if not lst:
            raise CraftyError("Crafty zeigt dir keine Server (Rechte?).")
        want = (self.server_wanted or "").strip().lower()
        if want:
            for s in lst:
                if want in (str(s.get("server_id", "")).lower(), str(s.get("server_name", "")).lower()):
                    self._sid = s["server_id"]
                    return self._sid
            raise CraftyError("Server '%s' nicht gefunden. Vorhanden: %s" % (self.server_wanted, ", ".join(str(s.get("server_name")) for s in lst)))
        if len(lst) > 1:
            raise CraftyError("Mehrere Server in Crafty - Servername oder ID eintragen. Vorhanden: " + ", ".join(str(s.get("server_name")) for s in lst))
        self._sid = lst[0]["server_id"]
        return self._sid

    def log_lines(self, file=True):
        d = self._auth_request("GET", f"/api/v2/servers/{self.server_id()}/logs?file={'true' if file else 'false'}&colors=false&raw=false&html=false")
        lines = d.get("data") or []
        return [str(x) for x in lines][-MAX_LINES:]

    def stats(self):
        """Laufender Zustand: running, cpu, mem_percent, online, max, players, started, crashed."""
        return self._auth_request("GET", f"/api/v2/servers/{self.server_id()}/stats").get("data") or {}

    def server_info(self):
        return self._auth_request("GET", f"/api/v2/servers/{self.server_id()}").get("data") or {}

    def read_file(self, path):
        """Textdatei des Servers lesen (Crafty-Dateimanager)."""
        d = self._auth_request("POST", f"/api/v2/servers/{self.server_id()}/files", json.dumps({"page": "files", "path": path}))
        c = d.get("data")
        if isinstance(c, dict):
            c = c.get("content")
        return c if isinstance(c, str) else ""

    def command(self, cmd):
        """Konsolenbefehl (ohne /). Crafty liefert keine Antwort-Texte zurueck."""
        self._auth_request("POST", f"/api/v2/servers/{self.server_id()}/stdin", cmd.lstrip("/"), ctype="text/plain")
        return ""

    # ---- Log als 'Remote'-Quelle (kompatibel zu spark_remote.RemoteLog)
    def read(self, from_pos=None):
        text = "\n".join(self.log_lines()) + "\n"
        data = text.encode("utf-8")
        return (data if from_pos is None else data[from_pos:]), len(data), None

    def size(self):
        return self.read()[1]

    def snapshot(self, art=None):
        """Alle bisher bekannten Spark-Codes (stdout und Datei). art: None = alle, 'profil' = nur fertige Profile (keine Live-Viewer-,
        Heap- oder Health-Links - die koennen von anderen Personen/Programmen stammen), 'live' = alles ausser Heap/Health (fuer 'profiler open')."""
        codes = set()
        for fl in (True, False):
            try:
                codes |= set(links_in(self.log_lines(fl), art))
            except CraftyError:
                pass
        return codes

    def wait_new_link(self, before, wait_s=60, poll=3.0, art=None):
        end = time.time() + wait_s
        while True:
            now = self.snapshot(art)
            new = now - before
            if new:
                return [c for c in self._order(now) if c in new][-1]
            if time.time() >= end:
                return None
            time.sleep(poll)

    def _order(self, codes):
        text = "\n".join(self.log_lines(True)) + "\n".join(self.log_lines(False))
        pos = {c: text.rfind(c) for c in codes}
        return sorted(codes, key=lambda c: pos[c])


_NICHT_PROFIL = re.compile(r"live viewer|heap|health", re.I)
_HEAP_HEALTH = re.compile(r"heap|health", re.I)


def links_in(zeilen, art=None):
    """Spark-Codes aus Logzeilen; die Art des Links wird an der Zeile und der Zeile davor erkannt."""
    out = []
    for i, z in enumerate(zeilen):
        for code in LINK.findall(z):
            ctx = (zeilen[i - 1] if i else "") + " " + z
            if art == "profil" and _NICHT_PROFIL.search(ctx):
                continue
            if art == "live" and _HEAP_HEALTH.search(ctx):
                continue
            out.append(code)
    return out


def from_settings(cfg):
    if not cfg.get("crafty_url") or cfg.get("zugang", "") not in ("", "crafty"):
        return None
    try:
        import spark_github
        save = lambda fp: spark_github.save_settings(crafty_fp=fp)
    except Exception:
        save = None
    return CraftyClient(cfg["crafty_url"], cfg.get("crafty_token", ""), cfg.get("crafty_user", ""), cfg.get("crafty_pass", ""),
                        cfg.get("crafty_server", ""), cfg.get("crafty_fp", ""), on_fingerprint=save)


def stop_and_fetch(cl, wait_s=90):
    """Profiler beenden, neuen Spark-Link aus dem Server-Log holen. Rueckgabe: (code|None, hinweis)."""
    before = cl.snapshot("profil")
    cl.command("spark profiler stop")
    code = cl.wait_new_link(before, wait_s, art="profil")
    if code:
        return code, ""
    # Profiler lief evtl. schon per --timeout ab: dann steht der Link bereits im Log
    order = cl._order(before) if before else []
    if order:
        return order[-1], "Kein neuer Link - nehme den letzten Spark-Link aus dem Log (Profiler war evtl. schon beendet)."
    return None, ""


def use_crafty(cfg):
    return cfg.get("zugang", "") in ("", "crafty") and bool(cfg.get("crafty_url") and (cfg.get("crafty_token") or cfg.get("crafty_user")))


def test_connection(cl):
    """Kurzer Verbindungstest -> Textzeilen fuer die Anzeige."""
    lst = cl.servers()
    sid = cl.server_id()
    name = next((str(x.get("server_name")) for x in lst if x.get("server_id") == sid), sid)
    n = len(cl.log_lines())
    return [f"Verbindung OK. Server in Crafty: {', '.join(str(x.get('server_name')) for x in lst)}",
            f"Verwendet: {name} - Log lesbar ({n} Zeilen)." + (f" Zertifikat gemerkt: {cl.fingerprint[:16]}..." if cl.https and cl.fingerprint else "")]
