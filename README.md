# Spark-auslesen

Liest ein Minecraft-[spark](https://spark.lucko.me)-Profil und zeigt auf Deutsch,
**was los ist** (Befunde) und **was sein soll** (konkrete Empfehlungen).
Als Windows-App mit Installer und als Kommandozeilen-Tool.

## Was ausgewertet wird
| Bereich | Inhalt |
|---|---|
| Befunde | TPS, MSPT (Median/95 %/max), Heap, **GC-Anteil**, CPU, System-RAM, Java-Version, Startparameter, Entities |
| Aktive Zeit | Prozente beziehen sich auf die **aktive Zeit** (Leerlauf/sleep abgezogen) + **Tick-Auslastung** |
| Hotspots | heißeste Methoden mit **Zeilennummer**, **wer sie aufruft**, welches Plugin dahintersteckt |
| Plugins/Mods | Last pro Plugin, Version/Autor, optional **Update-Prüfung** (Modrinth) |
| Zeitverlauf | pro Zeitfenster TPS/MSPT/Spieler/Entities/Chunks, Lagspitzen, **Korrelationen**, Hotspots im schlechtesten Fenster |
| Entity-Hotspots | Chunks mit den meisten Entities inkl. Blockkoordinaten |
| Konfiguration | `server.properties`, `bukkit.yml`, `spigot.yml`, `paper-global/-world-defaults.yml` (+ Welt-Dateien): Konsistenz-Prüfung (simulation-distance ↔ mob-spawn-range/Despawn/Aktivierung, Auto-Save, Proxy/online-mode, unsupported-settings), Optimierungspotenzial mit Wirkung/Risiko (auch bei gesundem Server, plugin-bewusst), Abweichungen vom Standard, Platzhalter-Pfade |
| Tick-Anatomie | Aktive Zeit nach Bereichen (Block-Entities, Hopper, Redstone, Mob-KI, Entities, Chunks, Licht, IO, Netzwerk, Plugins …) mit ms pro Tick, Zuordnung über die Aufrufkette; bereichsspezifische Maßnahmen |
| Top-Maßnahmen | Die fünf wichtigsten Empfehlungen, nach geschätztem Nutzen sortiert (Konflikte/Lecks zuerst, dann Hotspot-Anteil und Wirkung) |
| Plugin-Wissen | ~20 bekannte Plugin-Gruppen (QuickShop, CoreProtect, Pl3xMap, TAB, DiscordSRV …) mit passenden Einstellungen; erkennt Konflikte wie `hopper.disable-move-event` + Shop-/Schutz-Plugins |
| Entities im Detail | Typ-Schwellen (Items, Villager, Armorstands …), je Welt, Cluster-Bereiche mit /tp-Koordinaten |
| Entwicklung | Vergleich mit dem letzten Profil derselben Plattform (Auslastung, MSPT, TPS, Heap) |
| Zeitreihen | Alle spark-Metriken: Tick-Dauer (Median/95 %/Max) mit Diagramm, Lagspitzen, TPS, CPU Prozess vs. System, Heap-Verlauf mit Leck-Erkennung (steigende Minima), Allokationsrate und Young-GC-Takt, Nicht-Heap, Tile-Entity-/Entity-Dichte, Ping, Zusammenhänge (Pearson) |
| Weitere Threads | Last jedes Threads in „Kernen“, teuerste Methoden, Plugin-Zuordnung, Hinweise für Netty/Chunk-/Async-Threads |
| Welt-Regeln | Spielregeln je Welt (random_tick_speed, Cramming, Log-Spam …), Datapacks/Feature-Packs (redstone_experiments), online-mode, Old-Gen-Live-Daten, Netzwerk, JVM-Typ |
| Messgenauigkeit | Stichprobenzahl, Messunsicherheit (95 %-Intervall), konkrete Folge-Befehle (`--thread *`, `--only-ticks-over`, `--alloc`, `heapsummary`, Dauer, Spieler online) |
| Server-Setup | Java-Version passend zur MC-Version, Heap vs. RAM, Aikar's Flags (Xms/Xmx, AlwaysPreTouch, G1-Werte je Heap-Größe), emulierte VM-CPU, Swap, Datenträger, Server-Fork (Spigot → Paper), Plugin-Hinweise (ClearLag, PlugMan, doppeltes Anti-Xray …) |
| Leitfaden | `--leitfaden` bzw. GUI-Button „Optimierungs-Leitfaden“: Checkliste zum Optimieren eines Paper-Servers (messen, Hardware, Java, Welt, Entities, Redstone, Plugins, Netzwerk, Wartung) |
| Paper-Doku offline | `paper_config_kb.json`: ~500 Optionen mit Standardwert und **deutscher** Beschreibung (aus der PaperMC-Doku erzeugt und übersetzt, Übersetzungen in `tools/de_beschreibungen.json`, `tools/build_config_kb.py`). CLI: `--konfig-alles` (alle Werte des Profils), `--konfig-doku hopper` (Suche); GUI: Buttons „Alle Konfig-Infos“ und „Paper-Config-Doku“ |
| Problemmuster | Datenbank/Datei/Netzwerk im Tick, WorldEdit, Reflection, Logging, synchrones Chunk-Laden, … |
| Profil-Qualität | zu kurz, grobes Intervall, Ticked-/Allocation-/Lock-Modus |
| Weitere Typen | **Heap-Summary** und **Health-Report** |
| Extras | **Vergleich** zweier Profile, **Verlauf**, **Export** (HTML/Markdown, HTML → PDF per Drucken), **Deobfuskierung** (Mojang/Yarn) |

## Kommandozeile
```bash
python3 spark_auslesen.py https://spark.lucko.me/AbC123          # Link, Code oder Datei
python3 spark_auslesen.py AbC123 --html bericht.html --md bericht.md
python3 spark_auslesen.py vorher.bin nachher.bin --vergleich
python3 spark_auslesen.py AbC123 --updates --deobf              # braucht Internet
python3 spark_auslesen.py --verlauf
python3 spark_auslesen.py AbC123 --json
```
Nur Python 3, keine Abhängigkeiten. Tests: `python3 test_spark_auslesen.py`.
Der Verlauf liegt unter `%APPDATA%\SparkAuslesen\verlauf.json`.

## Windows-App und Installer
`spark_gui.py` ist die Oberfläche inkl. **eingebettetem Spark-Viewer** (Edge WebView2, bei Windows 10/11
vorhanden): „Seite aus Viewer auswerten“ analysiert das dort geöffnete Profil.

- *Installer holen:* GitHub → **Actions → Windows-Installer** → neuester Lauf → `SparkAuslesen-Setup`.
  Der Workflow baut, installiert still, startet die App und testet sie automatisch (Auswertung, Vergleich,
  Verlauf, Export, Viewer) und deinstalliert wieder.
- *Selbst bauen (Windows):* Python 3.10+ und [Inno Setup 6](https://jrsoftware.org/isdl.php), dann `build.bat`.

Das Icon (`assets/`) lässt sich mit `python assets/make_icon.py` neu erzeugen.

## Eigene Plugins auf GitHub
Das Programm schaut regelmäßig (Standard alle 6 h, solange die App läuft) in deine GitHub-Repos (Standardkonto `Fabim13`)
und wertet sie mit dem Profil aus:
- **Änderungen:** neue Commits, neue/entfernte Repos, Versionswechsel in der `plugin.yml`.
- **Zuordnung Profil ↔ Repo** über Plugin-Name bzw. Klassennamen; heiße Methoden werden mit dem **Quelltext** (Zeile ±2) gezeigt.
- **Server-Version vs. GitHub-HEAD:** Hinweis, wenn im Repo schon eine neuere Version liegt.
- **Statische Prüfung** der Java-Quellen (Thread.sleep, JDBC/HTTP ohne Async, 1-Tick-Tasks, schwere Move-Event-Handler, NMS-Imports, mögliche Speicherlecks). Das ist eine Heuristik, kein Beweis.
- **Private Repos / Rate-Limit:** ohne Token sieht die API nur öffentliche Repos (60 Anfragen/h). Token mit reinem Lesezugriff (fine-grained, „Contents: read“) im Feld der App oder per `--github-token` hinterlegen. Er wird nur an `api.github.com` gesendet.

```bash
python3 spark_auslesen.py --github                      # Repos jetzt prüfen und Bericht zeigen
python3 spark_auslesen.py --github-konto Fabim13,MeineOrg --github-token ghp_...
python3 spark_auslesen.py --github-watch 6              # alle 6 Stunden prüfen (Dauerlauf)
python3 spark_auslesen.py AbC123 --github               # Profil + GitHub-Auswertung
```
**Automatisch ohne offene App:** Im Installer die Option „Meine GitHub-Plugins alle 6 Stunden im Hintergrund prüfen“ anhaken
(legt die Aufgabe `SparkAuslesen GitHub` an, wird beim Deinstallieren entfernt). Sie ruft `SparkAuslesen.exe --github-check` ohne Fenster auf;
Ergebnisse stehen im Banner der App und in `%APPDATA%\SparkAuslesen\github_protokoll.txt`.

**Zuordnung:** Plugins werden automatisch zugeordnet (Name, sonst Klassen). Passt das nicht, im Feld „Zuordnung“ `PluginName=Repo` eintragen
(mehrere mit Komma). Repos mit mehreren `plugin.yml` (Multi-Modul) werden pro Modul ausgewertet.
**Token** wird unter Windows mit der Benutzer-Verschlüsselung (DPAPI) gespeichert, nicht im Klartext.

## Genauere Fehlersuche (Log, RCON, Verlauf, Einstiegspunkte)
- **Server-Log:** Pfad zur `latest.log` (oder `.log.gz`) eintragen – wird bei jeder Auswertung einbezogen (Kästchen „Log einbeziehen“).
  Gefunden werden „Can't keep up“ (mit Spielerzahl), Watchdog, OutOfMemory, Plugin-Exceptions (dem Plugin zugeordnet),
  „Could not pass event“, Datenbank-Pool-Probleme, wiederholte Warnungen – und welche davon **während der Spark-Messung** passierten
  (Uhrzeit des Rechners, auf dem das Programm läuft; bei anderer Zeitzone des Servers kann der Abgleich leer bleiben).
- **Crafty-Panel (empfohlen, wenn du Crafty nutzt):** Adresse (`https://host:8443`) und **API-Schlüssel** eintragen
  (in Crafty: Benutzer → API-Schlüssel anlegen, Rechte „Logs“ und „Befehle“ für deinen Server; alternativ `--crafty-benutzer/--crafty-passwort`).
  Damit holt das Programm das Log **und** startet/stoppt den Profiler über die Crafty-API – **kein FTP und kein RCON nötig**. „Verbindung testen“ prüft alles.
  Crafty nutzt meist ein selbstsigniertes Zertifikat: das Programm merkt sich beim ersten Kontakt den Fingerabdruck und verweigert die Verbindung, falls er sich ändert.
  Kommandozeile: `--crafty URL --crafty-token T [--crafty-server NAME] --crafty-test`. Crafty hat Vorrang vor FTP und RCON.
- **Log vom Root-Server holen (FTP/FTPS/SFTP):** Im Log-Feld statt eines Dateipfads eine Adresse eintragen, z. B.
  `ftps://dein-server/minecraft/logs/latest.log` (oder `sftp://…:22/home/mc/logs/latest.log`), dazu FTP-Benutzer und -Passwort.
  Das Programm lädt nur das Ende der Datei (max. 20 MB), schreibt nichts auf den Server und speichert das Passwort verschlüsselt (Windows).
  Bei `ftp://` versucht es zuerst TLS und warnt, wenn nur Klartext möglich ist. Auf einem Root-Server ist **SFTP (Port 22, derselbe Zugang wie SSH)** meist am einfachsten
  und sicher; ein FTP-Dienst muss sonst erst installiert werden. Kommandozeile: `--log-ftp URL --log-benutzer NAME --log-passwort PW`.
  Nach „Profil abholen“ wird der Spark-Link bei Bedarf aus dem entfernten Log gelesen.
- **Lag-Profil per RCON:** Am Server `enable-rcon=true`, `rcon.port`, `rcon.password` in `server.properties` setzen. Im Programm Adresse und Passwort
  speichern, dann **„Lag-Profil starten“** (zeichnet nur Ticks über 100 ms auf, max. 30 min) und nach dem Lag **„Profil abholen & auswerten“**.
  Den Link liest das Programm aus der RCON-Antwort, sonst aus dem Log. Kommandozeile: `--rcon host:25575 --rcon-passwort …`, `--rcon-start`, `--rcon-stop`.
  RCON ist unverschlüsselt – nur im eigenen Netz/VPN verwenden, Port nicht ins Internet freigeben.
- **Einstiegspunkte:** Zeit je Event-Listener, Befehl und Scheduler-Task eines Plugins (statt nur „Plugin X braucht 12 %“).
- **Normalzustand:** Ab 3 früheren Profilen wird verglichen, ob heute etwas vom üblichen Wert abweicht, und welche Plugins/Methoden **immer wieder** vorne liegen.

## Versionen, Releases und Updates
- **Jede Änderung auf `main` = neue Version.** Der Build vergibt `1.0.<Anzahl der Commits auf main>`, baut den Installer, veröffentlicht ihn
  automatisch als **GitHub-Release** `v1.0.N` (mit Änderungsliste) und trägt die Version in Programm und Installer ein.
- **Automatische Update-Prüfung:** Die App prüft beim Start und danach alle 24 Stunden das neueste Release. Gibt es eine neuere Version,
  erscheint oben ein grüner Balken mit **„Update installieren“** (Download, Prüfsumme, stille Installation, Neustart). Ohne Klick wird nichts installiert.
  Kommandozeile: `--version`, `--update-check`. Entwicklungsstände aus dem Quellcode (`dev`) fragen nicht nach Updates.
- Der Download-Token (GitHub-Token) wird bei Weiterleitungen nie an andere Hosts geschickt.

## Live: Ursache im Alarm, Tagesbericht, gespeicherter Verlauf
- **Mögliche Ursache im Alarm:** Löst ein TPS- oder Tick-Alarm aus, steht im Ereignis und in der Discord-Meldung, woher die Last gerade kommt (größte Plugins mit Anteil an der Tick-Zeit, Anzahl geladener Entities, dichtester Chunk). Mit dem Plugin genau, ohne Plugin aus der Spark-Dauer-Analyse.
- **Tagesbericht:** Live-Überwachung → „Bericht anzeigen“ (die Discord-Funktionen – Versand, Uhrzeit, Webhook-Feld – sind in der Oberfläche ausgeblendet, im Programm aber noch vorhanden). Ursprünglich: „Tagesbericht per Discord um [Uhrzeit]“. Einmal pro Tag kommt eine Zusammenfassung der letzten 24 h (niedrigste TPS mit Uhrzeit, Minuten unter der Grenze, Spielerspitze, größte Plugins, auffälligste Minuten). „Bericht anzeigen“ und „Jetzt per Discord senden“ gehen jederzeit. Er läuft nur, solange das Programm mit Live-Überwachung geöffnet ist, und nur auf PCs mit aktivem „Discord-Meldungen senden“.
- **Gespeicherter Verlauf:** Die Minuten-Daten der Live-Überwachung werden pro Server im Datenordner gespeichert (`live_verlauf_<Server>.json`, nur die letzten 24 h) und beim nächsten Start wieder geladen.

## Grenzen
- Update-Prüfung und Deobfuskierung brauchen Internet und wurden nur mit nachgebauten Daten getestet.
- Update-Prüfung vergleicht Plugin-Namen mit Modrinth; nicht gelistete Plugins werden übersprungen.
- Regeln und Schwellwerte sind Erfahrungswerte, keine Garantie – immer gegen die Server-Realität prüfen.


**Leistung:** Der Parser arbeitet linear (Zustand statt Vorfahren-Listen); ein Profil mit 150 000 Stack-Knoten wird in wenigen Sekunden ausgewertet. GUI-Export: HTML, Markdown, „Text kopieren“.
- Die GitHub-Anbindung wurde nur mit simulierten API-Antworten getestet (kein Netz in der Testumgebung).


## Oberfläche und Einstellungen

Links die Navigation (Auswerten, Vergleichen, Verlauf, Wissen, Einstellungen). Alle Verbindungen
(Server-Zugang per Crafty/FTP/RCON/lokal, GitHub-Konten und Token, Update) stehen auf der Seite
**Einstellungen**, jeweils mit Speichern und Verbindungstest. Ergebnisse erscheinen als Kennzahl-Kacheln,
Gesamturteil, Top-Maßnahmen und einklappbare Abschnitte; „Rohtext“ zeigt die alte Textansicht.

## Weitere Funktionen

- **Einfach- und Experten-Modus** (Schalter in der Seitenleiste): Einfach zeigt Urteil, Kennzahlen und die wichtigsten Probleme in Alltagssprache mit Lösung und Fundort; Experte zeigt alle Tabs, Vergleichen und Wissen. Fachbegriffe sind per Mauszeiger erklärt.
- **Lösungen direkt unter dem Befund** mit Datei und Eintrag („📍 Wo“), „Zeile kopieren“ und „Als erledigt markieren“. Beim nächsten Profil wird geprüft, ob die Änderung umgesetzt wurde und was sie gebracht hat (Server-Configs → Maßnahmen). „Empfehlungen als Datei“ speichert alle Werte zum Einfügen.
- **Server-Configs**: Jede Auswertung speichert die Konfiguration (die letzten 30, nur bei Änderung). Die Seite zeigt Werte, Änderungen zur vorigen Config und die Wirkung auf TPS/MSPT.
- **Verlauf mit Diagrammen** (TPS, MSPT, Heap); violette Linien markieren Config-Änderungen.
- **„Mein Server lagt …“**: geführter Ablauf (Profiler starten → warten → auswerten) für Crafty/RCON.
- **Einrichtungsassistent** beim ersten Start (Crafty).
- **Kurzbericht** (fünf Zeilen) zum Einfügen in Discord; bei Entity-Hotspots ein kopierbarer `/tp`-Befehl.
- **Lag-Wächter** (Einstellungen): fragt regelmäßig `/spark tps` per Crafty oder RCON ab und meldet in der App (optional per Discord-Webhook), wenn die TPS zweimal hintereinander unter der Grenze liegen. Läuft nur, solange die App geöffnet ist.

## Mehrere Server, Diagnose, Berichte

- **Mehrere Server:** Oben in der Seitenleiste den Server wählen oder mit ＋ einen neuen anlegen. Jeder Server hat eigenen Zugang, Verlauf, gespeicherte Configs und Maßnahmen. Der Lag-Wächter prüft den jeweils aktiven Server.
- **Diagnose** (Einstellungen): prüft Datenordner, Server-Zugang, GitHub, spark.lucko.me und Wissensbasis auf einmal. „Fehlerbericht kopieren“ erzeugt einen Text ohne Passwörter, den man bei Problemen weitergeben kann. Das Programmprotokoll liegt im Datenordner (`programm.log`).
- **Wissensbasis** (`wissen.json`): bekannte Plugin-Hinweise. Sie wird mitgeliefert und täglich (oder per „Jetzt aktualisieren“) aus dem Repository nachgeladen – ohne neues Programm-Release. Das Format wird streng geprüft.
- **Bericht:** „HTML speichern“ erzeugt einen druckfertigen Bericht mit Kennzahlen, Diagrammen, Problemen samt Lösungen und allen Details; im Browser „Drucken → Als PDF speichern“.
- **Darstellung:** Dunkel/Hell und Deutsch/English (nur Bedienelemente, die Auswertungstexte bleiben deutsch) unter Einstellungen → Programm. Tastenkürzel: Strg+Enter auswerten, Strg+1…6 Seiten wechseln, Esc Fenster schließen.
- **„Neu in dieser Version“** erscheint einmalig nach einem Update.

## Tests

`python test_spark_auslesen.py` (Logik) und `node tests/ui/ui_test.js` (Oberfläche mit Playwright: alle Seiten, Modi, Themes, zwei Fensterbreiten, JS-Fehler, Überlauf; benötigt `sample_profile.bin` aus dem ersten Test). Beides läuft in GitHub Actions vor dem Windows-Build, dazu der GUI-Selbsttest der installierten App.

## Automatische Veröffentlichung

Jeder Push auf einen `claude/**`-Branch löst den Workflow aus: Python-Tests, UI-Tests, Windows-Build, Installer, Installationstest und GUI-Selbsttest. Sind alle grün, wird `main` per Fast-Forward auf diesen Stand gesetzt und automatisch das Release `v1.0.<Anzahl Commits>` mit `SparkAuslesen-Setup.exe` veröffentlicht (Push auf `main` selbst veröffentlicht ebenfalls). Schlägt ein Test fehl, passiert nichts. Enthält `main` Commits, die der Branch nicht hat, bricht der Fast-Forward mit einer Meldung ab – dann `main` in den Branch mergen.

## Ziel: 25 bis 30 Spieler

In den Einstellungen (Programm) gibt es die optionale **Ziel-Spielerzahl** (Standard: leer, höchstens 50; leer = kein Eignungs-Abschnitt). Die Auswertung enthält dann den Abschnitt *Eignung für N Spieler*:
Hochrechnung des MSPT auf die Zielzahl (Regression über die Zeitfenster des Profils, sonst grobe Skalierung), Chunk-Budget, Heap-Check und strengere
Richtwerte (view-distance 8, simulation-distance 5–6, Mob-Cap 30–40, Entity-Tracking-Reichweiten, Kollisionen, Auto-Save). Das komplette Rezept steht
im Leitfaden (Abschnitt 11, `--leitfaden`).

## Messreihe (Durchschnitt aus mehreren Profilen)

Zuverlässiger als eine Einzelmessung: das Programm nimmt nacheinander mehrere kurze Profile am Server auf (über Crafty oder RCON) und wertet den Durchschnitt aus.

- **Oberfläche:** Auswerten → *Messreihe …* (Standard 5 Profile à 3 Minuten, bis 10 × 30 min).
- **Kommandozeile:** `SparkAuslesen.exe --serie` (= `--serie 5 3`) oder `--serie ANZAHL MINUTEN`.
- Ergebnis: Tabelle je Profil mit Schnitt/Min/Max, Plugin- und Methodenanteile im Durchschnitt, Hinweis zur Streuung. Die Einzelprofile landen im Verlauf.

## Hardware-Angaben

Unter *Einstellungen → Hardware* kannst du Prozessor, Kerne, Einzelkern-Takt, RAM, Datenträger (NVMe/SSD/HDD) und Betrieb (eigener Server, VM, geteilter Host) angeben – alles optional.
Die Auswertung bezieht das ein: eigener Hardware-Abschnitt im Server-Setup, passende Heap-Empfehlung zum RAM, Hinweise zu CPU-Typ, HDD und wenigen Kernen
sowie strengere Richtwerte (Distanzen, Mob-Cap, Chunk-Worker, Auto-Save) bei schwacher Hardware. Lässt sich der CPU-Typ beim Hoster nicht auf „host“ umstellen, kann das angehakt werden: dann wird es nicht mehr als Problem gemeldet und stattdessen mit strengeren Richtwerten ausgeglichen.

## Wo genau ändern? Leitfaden aus der Server-Konfiguration
- **Nach jedem Profil** steht unter jeder Empfehlung, *wo* sie umgesetzt wird: Datei, verschachtelter Abschnitt (z. B. `spigot.yml → world-settings → default → entity-activation-range → animals`), der Schlüssel samt „jetzt → empfohlen“ und der Hinweis, wie man die Datei in Crafty bearbeitet. Für Start-Parameter (Heap, Aikar-Flags), Java, Plugins, Chunky, Datapacks oder Hoster-Einstellungen wird die jeweils richtige Stelle genannt. Das gilt auch in den Exporten (Text, Markdown, HTML).
- **Wissen → „Optimierungs-Leitfaden für deinen Server“:** Das Programm liest zuerst die echte Konfiguration (`server.properties`, `bukkit.yml`, `spigot.yml`, `config/paper-global.yml`, `config/paper-world-defaults.yml`) – live über Crafty, sonst aus der zuletzt gespeicherten Profil-Konfiguration – und schlägt anhand der tatsächlichen Werte Änderungen vor (wichtigste zuerst, mit Zeilennummer, Kopier-Zeile und „Erledigt“-Markierung). Das Feld **„Optimieren für“** setzt die Ziel-Spielerzahl (1–50, leer = allgemeine Empfehlungen); der Wert ist derselbe wie unter Einstellungen.

## Tiefere Auswertung der Spark-Daten
- **Allocation-Profile** (`/spark profiler start --alloc`) werden eigenständig ausgewertet: Allokationsrate (MB/s, KB pro Tick, MB je Spieler), größte Allokatoren mit Zeile und Aufrufer, Anteile je Plugin, Bereich und Thread sowie konkrete Hinweise (Regex, `String.format`, Bukkit-Listenkopien, Item-/NBT-Konvertierung, Komponenten, Pakete …). Die CPU-Auswertung wird dabei bewusst nicht auf Byte-Werte angewendet.
- **Profil-Kontext:** Laufzeit des Servers (Warnung bei < 15 min wegen JIT-Aufwärmphase), Alter des Profils, Ticked-Modus mit Tick-Anzahl, `--combine-all`-Warnung, Thread-Gruppierung/-Muster, Zusatzdaten der Plattform, abweichende Ziel-TPS.
- **Heap-Summary:** Zuordnung großer Einträge zu Plugins (Paketname) und Hinweise zu den größten Typen (Chunks, ItemStacks, Entities, Komponenten, Maps/Caches, Byte-Arrays).

## Live-Überwachung
- **Live** (Seitenleiste): Das Programm fragt den laufenden Server regelmäßig ab – Status über die Crafty-API (läuft/abgestürzt, Spieler, Prozessor, Arbeitsspeicher) und TPS/Tick-Dauer/CPU über `/spark tps` (Antwort wird aus dem Server-Log gelesen; bei reinem RCON-Zugang nur `/spark tps`). Verlauf der letzten 2 Stunden als Diagramme, dazu Ereignisse (Beitritt/Verlassen, Neustart, Lag-Spitzen).
- **Alarme** (rote Leiste im Programm, optional Discord, bei „kritisch“ Signalton unter Windows): Server aus/abgestürzt oder nicht erreichbar, TPS unter der Grenze (Einstellungen → Lag-Wächter, Standard 17), Tick-Dauer im Median über 45 ms, Arbeitsspeicher ≥ 92 %, Prozessor-Last ≥ 90 %. Alarme brauchen mehrere schlechte Messungen in Folge (kein Fehlalarm bei Einzelspitzen), melden sich nicht ständig neu (10 min Pause je Alarmart) und melden „wieder normal“.
- Intervalle (Status 5–60 s, TPS 15 s–2 min) und Autostart beim Programmstart sind auf der Seite einstellbar. Läuft die Live-Überwachung, übernimmt sie die TPS-Prüfung des Lag-Wächters.
- **Dauer-Analyse / Dauerkurve (ohne Chat-Meldungen):** Spark lässt ohnehin einen Hintergrund-Profiler dauerhaft mitlaufen (ab Spark 1.10, auf Paper eingebaut) und teilt die Daten in Fenster von etwa 1 Minute (die letzten ~60 bleiben erhalten). Das Programm holt davon alle paar Minuten einen Schnappschuss mit `/spark profiler open` – es wird **kein Profil gestartet oder gestoppt**. Daraus entstehen: Verlauf der Tick-Auslastung, Tick-Dauer je Minute, Bereiche und größte Plugins im Verlauf, „Auffälligste Minuten und ihre Ursachen“ sowie die Durchschnittsansicht der letzten Stunde (Bereiche, Plugins, heißeste Methoden, Einstiegspunkte). Beim ersten Abruf zeigt sich sofort die letzte Stunde rückwirkend; das Programm sammelt bis zu 24 Stunden.
- **Warum das den Chat nicht flutet:** Spark meldet Start, Stopp und Links an *alle* Admins (`broadcast`). Das lässt sich nur in Spark abschalten: `-Dspark.disableResponseBroadcast=true` im Startbefehl (oder `plugins/spark/config.json` mit `{"disableResponseBroadcast": true}`), danach Server neu starten. Die Live-Seite prüft das über Crafty, zeigt den Status samt Anleitung und Kopier-Knöpfen und startet die Dauer-Analyse erst, wenn die Meldungen abgeschaltet sind (oder du „trotzdem“ wählst). Wer selbst einen Spark-Befehl eingibt, sieht weiter seine eigene Antwort. Die TPS-Abfragen der Live-Überwachung (`/spark tps`) gehen ohnehin nur an die Konsole.

## Optionales Plugin „SparkAuslesenAgent“ (genauere Live-Daten)
Ein kleines, **rein passives** Paper-Plugin (Quelltext in `plugin/`). Es schreibt nichts in den Chat und öffnet keinen Port – es schreibt nur alle 10 s die Datei `plugins/SparkAuslesenAgent/live.json`, die das Programm über Crafty liest. Der einzige Befehl (`/sparkagent lock|unlock`, nur Konsole/OP) ist die interne Profil-Sperre (siehe unten).
- **Liefert:** TPS und Tick-Verteilung (Median/95 %/Maximum), Heap/GC/CPU, Spieler + Ping, pro Welt Chunks/Entities/Tile-Entities, Entity-Hotspots (Typ und Chunk; auf viele Ticks verteilt, höchstens ca. 1 ms pro Tick), **Last pro Plugin** (eigener Stichproben-Messer auf dem Haupt-Thread, ca. alle 20 ms), Einstiegspunkte, heißeste Methoden und einen Verlauf von 30 Minuten.
- **Vorteil:** keine Spark-Chat-Meldungen für Admins, Daten schon nach Sekunden, Dauerkurve ab dem Start. Ohne Plugin funktioniert alles wie bisher über Spark; fällt das Plugin aus, schaltet die App selbst zurück.
- **Installation:** `SparkAuslesenAgent-<Version>.jar` (Version = Programmversion, steigt mit jeder Änderung) aus dem neuesten Release herunterladen, ältere Jar-Datei im Ordner `plugins` löschen, im Crafty-Panel unter Dateien → `plugins` hochladen, Server neu starten. In der App: Live → Plugin-Karte zeigt „liefert Live-Daten“.
- **Einstellungen:** `plugins/SparkAuslesenAgent/config.yml` (Intervall, Sampler-Abstand, Hotspots an/aus).
- **Qualität:** Die CI baut das Plugin mit Java 25 gegen die Paper-API und startet einen echten Paper-Server, der `live.json` erzeugen muss.

## Mehrere Personen gleichzeitig
Jede Person nutzt ihre eigene Programm-Kopie mit eigenen Einstellungen; der Server wird gemeinsam abgefragt.
- **Mit dem Plugin** (empfohlen) lesen alle nur dieselbe `live.json` – kein zusätzlicher Befehl auf dem Server, nichts im Chat, egal wie viele Personen zusehen.
- **Ohne Plugin** fragt jede Kopie Spark selbst ab (`/spark tps` erscheint pro Person in der Konsole).
- **Discord:** Jede Kopie meldet Alarme selbst. Damit sie nicht mehrfach ankommen, unter Live „Discord-Meldungen von diesem PC senden“ nur auf einem PC angekreuzt lassen.
- **Lag-Profile / Messreihe – Profil-Sperre:** Mit dem Plugin vergibt der Server eine Sperre (`/sparkagent lock`, wer zuerst kommt, gewinnt). Startet jemand ein Profil oder eine Messreihe, sehen die anderen „<PC-Name> hat gerade ein Profil gestartet (noch ca. X Min)“ und können nicht starten oder abholen; nach dem Abholen oder spätestens nach Ablauf der Zeit wird die Sperre frei. Ohne Plugin gibt es diese Sperre nicht – aber ein bereits laufender Profiler wird nie mehr automatisch beendet, ein zweiter Start wird mit Hinweis abgelehnt.
- **Profil-Links:** Beim Abholen eines Profils zählt nur ein fertiges Profil – Live-Viewer-, Heap- und Health-Links (z. B. von der Live-Überwachung einer anderen Person) werden nicht mehr verwechselt.
- **Lag-Wächter:** Mit Plugin liest er die TPS aus der `live.json` statt `/spark tps` in die Konsole zu schicken; sein Discord-Alarm folgt demselben Haken wie die Live-Überwachung.
- **Crafty:** Läuft der Login ab (Benutzer/Passwort), meldet sich das Programm selbst neu an; bei Überlastung (mehrere PCs) wird kurz gewartet und wiederholt.
- **Nicht geteilt (pro PC):** Verlauf, Maßnahmen, Messreihen-Ergebnisse, gespeicherte Konfigurationen und Einstellungen liegen lokal auf jedem PC.
- Intern: Dateien werden atomar geschrieben und bei Lesen-Ändern-Schreiben gesperrt; die Live-Daten sind gegen gleichzeitiges Lesen und Schreiben gesichert.
