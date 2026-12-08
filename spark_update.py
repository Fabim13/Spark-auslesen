"""Automatische Update-Pruefung gegen die GitHub-Releases dieses Programms und Installation des neuen Installers."""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

import spark_github

REPO = "Fabim13/Spark-auslesen"
ASSET = "SparkAuslesen-Setup.exe"


def current_version():
    try:
        from version import __version__
        return __version__
    except Exception:
        return "dev"


def parse(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def check(get=None, cur=None, token=""):
    """-> {"neu": bool, "aktuell": str, "neueste": str, "notes": str, "asset": dict|None, "fehler": str}"""
    cur = cur if cur is not None else current_version()
    out = {"neu": False, "aktuell": cur, "neueste": "", "notes": "", "asset": None, "fehler": "", "plugin_version": "", "plugin_url": ""}
    try:
        rel = (get or spark_github._get)(f"repos/{REPO}/releases/latest", token)
    except spark_github.GhError as e:
        out["fehler"] = "Noch kein Release veroeffentlicht." if "nicht gefunden" in str(e) else str(e)
        return out
    out["neueste"] = rel.get("tag_name", "")
    out["notes"] = (rel.get("body") or "")[:800]
    out["asset"] = next((a for a in rel.get("assets", []) if a.get("name") == ASSET), None)
    pa = next((a for a in rel.get("assets", []) if re.fullmatch(r"SparkAuslesenAgent-[\d.]+\.jar", a.get("name") or "")), None)
    if pa:
        out["plugin_version"] = re.search(r"SparkAuslesenAgent-([\d.]+)\.jar", pa["name"]).group(1).rstrip(".")
        out["plugin_url"] = pa.get("browser_download_url") or ""
    out["neu"] = bool(out["asset"]) and cur != "dev" and parse(out["neueste"]) > parse(cur)
    return out


class _StripAuth(urllib.request.HTTPRedirectHandler):
    """Token nie an einen anderen Host weiterreichen (Download-CDN)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlparse(newurl).netloc != urllib.parse.urlparse(req.full_url).netloc:
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        return new


def download(asset, dest_dir=None, token="", opener=None):
    """Laedt den Installer, prueft Groesse und (falls vorhanden) SHA-256. Rueckgabe: Pfad."""
    dest_dir = dest_dir or tempfile.mkdtemp(prefix="sparkupdate_")
    path = os.path.join(dest_dir, ASSET)
    url, headers = asset.get("browser_download_url"), dict(spark_github.UA)
    headers.pop("Accept", None)
    if token and asset.get("url"):                      # privates Repo: API-URL mit Token
        url, headers["Accept"], headers["Authorization"] = asset["url"], "application/octet-stream", "Bearer " + token
    if not url:
        raise spark_github.GhError("Release hat keine Download-Adresse")
    op = opener or urllib.request.build_opener(_StripAuth)
    sha = hashlib.sha256()
    n = 0
    try:
        with op.open(urllib.request.Request(url, headers=headers), timeout=60) as r, open(path, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                sha.update(chunk)
                n += len(chunk)
    except Exception as e:
        raise spark_github.GhError(f"Download fehlgeschlagen: {e}")
    if asset.get("size") and n != asset["size"]:
        raise spark_github.GhError(f"Download unvollstaendig ({n} von {asset['size']} Bytes)")
    dg = (asset.get("digest") or "")
    if dg.startswith("sha256:") and dg[7:].lower() != sha.hexdigest():
        raise spark_github.GhError("Pruefsumme des Downloads stimmt nicht - Update abgebrochen")
    return path


def install_befehl(path):
    """Kommandozeile: kurz warten, bis die App beendet ist, dann den Installer still starten."""
    return f'ping -n 4 127.0.0.1 >nul & "{path}" /SILENT /NORESTART /CLOSEAPPLICATIONS /RESTART=1'


def install_env(env=None):
    """Umgebung fuer den Installer: PyInstaller-Variablen entfernen. Sonst erbt die neu installierte Version den
    temporaeren Entpack-Ordner (_MEI...) der alten Instanz, der beim Beenden geloescht wird -> 'Failed to load Python DLL'."""
    e = dict(os.environ if env is None else env)
    for k in list(e):
        if k.upper().startswith("_PYI") or k.upper() == "_MEIPASS2":
            e.pop(k, None)
    e["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return e


def install(path):
    """Startet den Installer entkoppelt und mit kurzer Wartezeit; die App muss sich danach selbst beenden."""
    env = install_env()
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200 | 0x08000000     # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
        subprocess.Popen(install_befehl(path), shell=True, close_fds=True, creationflags=flags, env=env)
    else:
        subprocess.Popen([path, "/SILENT", "/NORESTART", "/CLOSEAPPLICATIONS", "/RESTART=1"], close_fds=True, env=env)


def status_text(info):
    if info["fehler"]:
        return f"Update-Pruefung: {info['fehler']}"
    if info["aktuell"] == "dev":
        return "Entwicklungsversion (keine Update-Pruefung)."
    if info["neu"]:
        return f"Neue Version {info['neueste']} verfuegbar (installiert: {info['aktuell']})."
    return f"Programm ist aktuell ({info['aktuell']})."


if __name__ == "__main__":
    print(status_text(check()), file=sys.stdout)


def plugin_vergleich(installiert, info):
    """Vergleicht die Plugin-Version auf dem Server mit der im neuesten Release.
    -> {"stand": "aktuell"|"neu"|"unbekannt", "neueste": str, "url": str}"""
    neueste = (info or {}).get("plugin_version") or ""
    out = {"stand": "unbekannt", "neueste": neueste, "url": (info or {}).get("plugin_url") or ""}
    if not installiert or not neueste:
        return out
    try:
        out["stand"] = "neu" if parse(neueste) > parse(installiert) else "aktuell"
    except Exception:
        pass
    return out
