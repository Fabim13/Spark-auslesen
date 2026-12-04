"""Server-Log von einem entfernten Server holen: FTP, FTPS (explizit TLS) oder SFTP (optional, braucht paramiko).

Adresse z. B.  ftp://host:21/logs/latest.log   ftps://host/logs/latest.log   sftp://host:22/home/mc/logs/latest.log
Es wird nur gelesen (Ende der Datei, max. 20 MB). Klartext-FTP schickt das Passwort unverschluesselt - wenn moeglich ftps/sftp nehmen.
"""
import datetime
import ftplib
import io
import os
import urllib.parse

MAX_TAIL = 20_000_000


class RemoteError(RuntimeError):
    pass


def parse_url(url):
    u = urllib.parse.urlparse(url.strip())
    if u.scheme not in ("ftp", "ftps", "sftp") or not u.hostname:
        raise RemoteError("Adresse muss wie ftp://host/logs/latest.log, ftps://... oder sftp://... aussehen.")
    port = u.port or {"ftp": 21, "ftps": 21, "sftp": 22}[u.scheme]
    return u.scheme, u.hostname, port, urllib.parse.unquote(u.path) or "/logs/latest.log", urllib.parse.unquote(u.username or "")


class RemoteLog:
    """Lesezugriff auf eine entfernte Log-Datei. read(from_pos) -> (bytes, gesamtgroesse, mtime|None)."""

    def __init__(self, url, user="", password="", timeout=20):
        self.scheme, self.host, self.port, self.path, u2 = parse_url(url)
        self.user = user or u2 or "anonymous"
        self.password = password
        self.timeout = timeout
        self.warning = ""

    # ---- FTP/FTPS
    def _ftp(self):
        last = None
        for tls in ((True,) if self.scheme == "ftps" else (True, False)):   # ftp://: erst Verschluesselung versuchen
            f = None
            try:
                f = ftplib.FTP_TLS(timeout=self.timeout) if tls else ftplib.FTP(timeout=self.timeout)
                f.connect(self.host, self.port)
                if tls:
                    f.auth()
                f.login(self.user, self.password)
                if tls:
                    f.prot_p()
                else:
                    self.warning = "Klartext-FTP: Passwort und Log laufen unverschluesselt ueber das Netz - besser ftps:// oder sftp:// verwenden."
                return f
            except ftplib.error_perm as e:
                if "530" in str(e) or "Login" in str(e):
                    raise RemoteError(f"FTP-Anmeldung abgelehnt: {e}")
                last = e
            except (OSError, ftplib.Error) as e:
                last = e
            if f:
                try:
                    f.close()
                except Exception:
                    pass
        raise RemoteError(f"FTP-Verbindung zu {self.host}:{self.port} fehlgeschlagen: {last}")

    def _read_ftp(self, from_pos):
        f = self._ftp()
        try:
            try:
                f.voidcmd("TYPE I")
                size = f.size(self.path)
            except ftplib.error_perm:
                raise RemoteError(f"Datei nicht gefunden/lesbar: {self.path}")
            start = from_pos if from_pos is not None else max(size - MAX_TAIL, 0)
            if start > size:   # Log wurde rotiert
                start = 0
            buf = io.BytesIO()
            if start < size:
                f.retrbinary("RETR " + self.path, buf.write, rest=start or None)
            mtime = None
            try:
                r = f.voidcmd("MDTM " + self.path)[4:].strip()
                mtime = datetime.datetime.strptime(r[:14], "%Y%m%d%H%M%S").replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None)
            except Exception:
                pass
            return buf.getvalue(), size, mtime
        except ftplib.Error as e:
            raise RemoteError(f"FTP-Fehler: {e}")
        finally:
            try:
                f.close()
            except Exception:
                pass

    # ---- SFTP
    def _read_sftp(self, from_pos):
        try:
            import paramiko
        except ImportError:
            raise RemoteError("SFTP braucht das Zusatzpaket 'paramiko' (pip install paramiko) - alternativ ftp:// oder ftps:// nutzen.")
        t = None
        try:
            t = paramiko.Transport((self.host, self.port))
            t.banner_timeout = self.timeout
            t.connect(username=self.user, password=self.password)
            sf = paramiko.SFTPClient.from_transport(t)
            st = sf.stat(self.path)
            size = st.st_size
            start = from_pos if from_pos is not None else max(size - MAX_TAIL, 0)
            if start > size:
                start = 0
            with sf.open(self.path, "rb") as fh:
                fh.seek(start)
                data = fh.read(size - start)
            return data, size, datetime.datetime.fromtimestamp(st.st_mtime)
        except paramiko.AuthenticationException:
            raise RemoteError("SFTP-Anmeldung abgelehnt (Benutzer/Passwort).")
        except FileNotFoundError:
            raise RemoteError(f"Datei nicht gefunden: {self.path}")
        except (OSError, paramiko.SSHException, EOFError) as e:
            raise RemoteError(f"SFTP-Verbindung zu {self.host}:{self.port} fehlgeschlagen: {e}")
        finally:
            if t:
                t.close()

    def read(self, from_pos=None):
        return self._read_sftp(from_pos) if self.scheme == "sftp" else self._read_ftp(from_pos)

    def size(self):
        return _size_only(self)


def _size_only(rl):
    """Groesse ohne Download (FTP: SIZE; SFTP: stat)."""
    if rl.scheme == "sftp":
        return _sftp_size(rl)
    f = rl._ftp()
    try:
        f.voidcmd("TYPE I")
        return f.size(rl.path) or 0
    except ftplib.Error as e:
        raise RemoteError(f"FTP-Fehler: {e}")
    finally:
        try:
            f.close()
        except Exception:
            pass


def _sftp_size(rl):
    try:
        import paramiko
    except ImportError:
        raise RemoteError("SFTP braucht das Zusatzpaket 'paramiko'.")
    t = None
    try:
        t = paramiko.Transport((rl.host, rl.port))
        t.connect(username=rl.user, password=rl.password)
        return paramiko.SFTPClient.from_transport(t).stat(rl.path).st_size
    except Exception as e:
        raise RemoteError(f"SFTP-Fehler: {e}")
    finally:
        if t:
            t.close()


def from_settings(cfg):
    if not cfg.get("log_url") or cfg.get("zugang", "") not in ("", "ftp"):
        return None
    return RemoteLog(cfg["log_url"], cfg.get("log_user", ""), cfg.get("log_pass", ""))


def download_to_cache(rl, cache_dir):
    """Holt das Log-Ende in eine lokale Datei (mtime = Server-mtime) und gibt deren Pfad zurueck."""
    data, size, mtime = rl.read()
    p = os.path.join(cache_dir, "server_latest.log")
    with open(p, "wb") as f:
        f.write(data)
    if mtime:
        ts = mtime.timestamp()
        os.utime(p, (ts, ts))
    return p


def link_from_remote(rl, since_size, wait_s=60, poll=4.0):
    """Wartet auf einen neuen Spark-Link im entfernten Log (ab Byte-Position)."""
    import time
    import spark_rcon
    end = time.time() + wait_s
    while True:
        try:
            data, size, _ = rl.read(from_pos=since_size)
            code = spark_rcon.find_link(data.decode("utf-8", "replace"))
            if code:
                return code
        except RemoteError:
            pass
        if time.time() >= end:
            return None
        time.sleep(poll)


def log_option(cfg):
    """Wert fuer opts["log"]: '@crafty' (Panel-API), '@remote' (FTP/SFTP), lokaler Pfad oder None.
    Mit gewaehlter Methode (cfg["zugang"]) gilt nur diese; ohne Auswahl: Crafty > FTP > lokaler Pfad."""
    z = cfg.get("zugang", "")
    crafty = bool(cfg.get("crafty_url") and (cfg.get("crafty_token") or cfg.get("crafty_user")))
    if z == "crafty":
        return "@crafty" if crafty else None
    if z == "ftp":
        return "@remote" if cfg.get("log_url") else None
    if z in ("rcon", "lokal"):
        return cfg.get("logpfad") or None
    if crafty:
        return "@crafty"
    if cfg.get("log_url"):
        return "@remote"
    return cfg.get("logpfad") or None
