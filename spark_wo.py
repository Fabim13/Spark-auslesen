"""Wo genau muss man etwas aendern? Liefert zu jeder Empfehlung Datei, Abschnitt/Schluessel, Zeile (wenn die Datei gelesen wurde) und Vorgehen."""
import re

import spark_config

DATEI = {"server.properties": "server.properties", "bukkit": "bukkit.yml", "spigot": "spigot.yml",
         "paper-global": "config/paper-global.yml", "paper-world-defaults": "config/paper-world-defaults.yml"}
FID_VON_LABEL = {v: k for k, v in spark_config.FILE_LABEL.items()}
CRAFTY = "Crafty: Server → Dateien (File Browser) → Datei öffnen → ändern → Speichern; danach den Server neu starten."
START = ("Start-Befehl des Servers: Crafty → Server → Config (Zahnrad) → „Execution Command“ (Java-Parameter stehen vor -jar); "
         "ohne Crafty in start.bat bzw. start.sh. Danach Server neu starten.")


def yaml_pfad(fid, pfad):
    """Schluessel-Kette, wie sie in der YAML-Datei verschachtelt steht."""
    teile = pfad.split(".")
    if fid == "spigot" and not pfad.startswith(("world-settings", "settings", "commands", "messages", "stats", "advancements", "players", "config-version")):
        teile = ["world-settings", "default"] + teile
    return teile


def item_ort(it, zeilen=None):
    """Genaue Stelle fuer eine Konfig-Empfehlung (Eintrag aus check_advice). zeilen: {(fid, pfad): zeilennummer} aus der gelesenen Datei."""
    fid, pfad = it["fid"], it["pfad"]
    datei = DATEI.get(fid, fid)
    z = (zeilen or {}).get((fid, pfad))
    zt = f", Zeile {z}" if z else ""
    jetzt = it.get("jetzt")
    bekannt = jetzt not in (None, "?")
    if fid == "server.properties":
        stelle = f"Zeile „{pfad}=…“{zt}"
        wert = f" (jetzt {pfad}={jetzt} → {it['ziel']})" if bekannt else ""
    else:
        kette = " → ".join(yaml_pfad(fid, pfad))
        stelle = f"Abschnitt {kette}{zt}"
        wert = f" (jetzt {jetzt} → {it['ziel']})" if bekannt else ""
    return f"{datei} (Server-Hauptordner) → {stelle}{wert}. {CRAFTY}"


_KONFIG_TIP = re.compile(r"\[Wirkung[^\]]*\]\s+(\S+\.(?:yml|properties))\s+(\S+?):")
_PLUGIN_TIP = re.compile(r"^\s*(?:\d+\.\s*)?Plugin\s+(\S+)\s+\(\d+\s*%\)")
EINZEL = {"view-distance": "server.properties", "simulation-distance": "server.properties", "online-mode": "server.properties",
          "max-players": "server.properties", "network-compression-threshold": "server.properties", "sync-chunk-writes": "server.properties",
          "mob-spawn-range": "spigot", "spawn-limits": "bukkit", "ticks-per": "bukkit", "entity-activation-range": "spigot", "merge-radius": "spigot",
          "hopper.disable-move-event": "paper-world-defaults"}

REGELN = [
    (r"-Xm[sx]|Xms|Xmx|Heap (?:fuer|erhoehen)|RAM zuweisen|Aikar|GC-Flags|GC-Last|Startparameter|Startflags|JVM-Flags|G1", START),
    (r"Java \d+\S* ist zu alt|Java-Version|JDK", "Java neu installieren (Temurin, passend zur Minecraft-Version) und in Crafty → Server → Config → „Execution Command“ den Pfad zur neuen java.exe/java eintragen."),
    (r"spawn-limits|Mob-Cap", "bukkit.yml (Server-Hauptordner) → Abschnitt spawn-limits → monsters / animals / water-animals / water-ambient / ambient. " + CRAFTY),
    (r"view-/simulation-distance|view-distance|simulation-distance", "server.properties (Server-Hauptordner) → Zeilen view-distance und simulation-distance. " + CRAFTY),
    (r"mob-spawn-range", "spigot.yml → world-settings → default → mob-spawn-range. " + CRAFTY),
    (r"entity-activation-range|Aktivierungsreichweite", "spigot.yml → world-settings → default → entity-activation-range → animals / monsters / raiders / misc / water / villagers / flying-monsters. " + CRAFTY),
    (r"Chunky|Vorgenerierung|Chunk-Generierung|Weltgrenze|vorgenerier", "Server-Konsole (Crafty: Konsole) oder im Spiel als OP: /chunky world <Welt>, /chunky radius <Blöcke>, /chunky start; Weltgrenze mit /worldborder set <Blöcke>."),
    (r"Hopper|Trichter", "config/paper-world-defaults.yml → Abschnitt hopper (disable-move-event, cooldown-when-full, ignore-occluding-blocks). " + CRAFTY + " Zusätzlich in der Welt: Trichter-Ketten verkleinern."),
    (r"Entity-Hotspot|hunderten Entities|Entity-Limits|Tierzuchten|Farm", "In der Welt: zu den Koordinaten aus „Entity-Hotspots“ gehen (Button „/tp kopieren“) und dort Tiere/Farm reduzieren. Dauerhaft begrenzen: bukkit.yml → spawn-limits und config/paper-world-defaults.yml → chunks → entity-per-chunk-save-limit."),
    (r"Tile-Entity", "In der Welt: Trichter-/Truhen-Farmen verkleinern; config/paper-world-defaults.yml → Abschnitt hopper."),
    (r"heapsummary|Heap-Minima", "Server-Konsole (Crafty: Konsole) oder im Spiel als OP: /spark heapsummary – das Ergebnis mit diesem Programm bzw. im Spark-Viewer ansehen."),
    (r"--alloc|Allokation", "Server-Konsole oder im Spiel als OP: /spark profiler start --alloc (Dauer abwarten, mit /spark profiler stop beenden)."),
    (r"CPU-Pinning|CPU-Verbraucher|Affinitaet|CPU-Typ|Host-Passthrough|QEMU", "Nicht in Minecraft einstellbar: beim Hoster bzw. im Hypervisor (VM-Einstellungen: CPU-Typ ‚host‘, eigene Kerne zuweisen)."),
    (r"Netty|Netzwerk|Paket-Last|Proxy", "Plugins Via*/ProtocolLib/Anti-Cheat prüfen (plugins/<Name>/config.yml); server.properties → network-compression-threshold; beim Proxy velocity.toml bzw. config.yml."),
    (r"Async-Thread|asynchrone Plugin-Tasks|Hintergrund-Thread|Chunk-IO", "Plugin-Konfiguration des auffälligen Plugins (plugins/<Name>/config.yml, Datenbank/HTTP-Einstellungen); Chunk-Threads: config/paper-global.yml → Abschnitt chunk-system."),
    (r"Tick-Dauer liegt zeitweise", "Keine einzelne Einstellung: die Ursachen stehen im Abschnitt „Wo geht die Zeit hin?“ und bei den Plugin-Anteilen dieses Berichts."),
    (r"redstone_experiments|Feature-Pack", "Server-Konsole: /datapack list und /datapack disable \"<Pack>\"; für neue Welten: server.properties → initial-disabled-packs."),
    (r"Fuer \d+ Spieler|Fur \d+ Spieler|\d+ Spieler reicht", "Einstellungen → Ziel-Spielerzahl; die konkreten Werte stehen unter „Optimierungspotenzial“ (server.properties, bukkit.yml, spigot.yml)."),
    (r"online-mode", "server.properties → Zeile online-mode (bei Proxy: config/paper-global.yml → proxies → velocity). " + CRAFTY),
    (r"Plugin-Update|Updates pruefen|veraltet|Version", "Plugin-Datei im Ordner plugins/ ersetzen (neueste Version vom Hersteller) und Server neu starten."),
]


def tip_ort(text, items=None, zeilen=None):
    """Wo aendert man das? Gibt einen Text zurueck (leer, wenn nichts Sinnvolles bekannt ist)."""
    t = text or ""
    m = _KONFIG_TIP.search(t)
    if m:
        fid = FID_VON_LABEL.get(m.group(1)) or ("server.properties" if m.group(1).endswith(".properties") else None)
        pfad = m.group(2).rstrip(":")
        for it in items or []:
            if it["fid"] == fid and it["pfad"] == pfad:
                return item_ort(it, zeilen)
        if fid:
            return item_ort({"fid": fid, "pfad": pfad, "jetzt": "?", "ziel": "siehe Empfehlung"}, zeilen)
    # Konfig-Schluessel im Text (z. B. hopper.disable-move-event): Datei aus der Doku-Wissensbasis
    for tok in re.findall(r"[a-z0-9][a-z0-9_-]*(?:\.[a-z0-9][a-z0-9_-]*)+", t):
        for fid in ("paper-world-defaults", "paper-global", "spigot", "bukkit"):
            if spark_config.lookup(fid, tok):
                return item_ort({"fid": fid, "pfad": tok, "jetzt": "?", "ziel": "siehe Empfehlung"}, zeilen)
    pm = _PLUGIN_TIP.match(t)
    if pm:
        return f"plugins/{pm.group(1)}/config.yml (Plugin-Ordner im Server-Hauptordner) bzw. die Einstellungen des Plugins; zuerst auf eine neuere Version prüfen."
    for rx, ort in REGELN:
        if re.search(rx, t, re.I):
            return ort
    for key, fid in EINZEL.items():
        if key in t:
            return item_ort({"fid": fid, "pfad": key, "jetzt": "?", "ziel": "siehe Empfehlung"}, zeilen)
    return ""
