## Spark Auslesen

Windows-Programm, das Minecraft-Spark-Profile (Paper/Spigot) auswertet und **Ist gegen Soll** zeigt – auf Deutsch, mit Installer und eingebettetem Spark-Viewer.

**Installation:** `SparkAuslesen-Setup.exe` unter „Assets“ herunterladen und ausführen. Optional: Hintergrund-Prüfung der GitHub-Repos alle 6 Stunden.

### Funktionen
- Neuer Menüpunkt „Chunks auswerten“: Suche nach Spielern mit Claims aus dem Plugin ChunkClaim, deren geclaimte Chunks mit „Start“ alle auf einmal in kleinen Schüben laden, auswerten und sofort wieder entladen („Stopp“ bricht ab; Tempo passt sich dem Server an, ohne Lag-Spitzen) und die Auslastung des Gebiets sehen (Last je Chunk aus dem Plugin SparkAuslesenAgent, geschätzt; Teleport-Befehl pro Chunk)
- Live (Plugin): Liste „Spieler online und ihre geschätzte Last“ in ms pro Tick (inkl. Trichter und Block-Entities) inkl. Enderperlen-Chunk-Loader mit Besitzer (auch offline) und Teleport-Befehl; Entities ohne Spieler in Reichweite stehen in „Keinem Spieler zuordenbar“
- Live (Plugin): Entity-Chunks als Dropdown mit den Top 10, „Alle kopieren“ (Koordinaten, Anzahl, Last, Teleport-Befehl) und Lastanzeige: gemessene Server-Last pro Entity-Typ, geschätzte Last pro Chunk; Einstiegspunkte ebenfalls Top 10 (Plugin-Update nötig)
- Live: Lag-Alarme (auch per Discord) nennen die mögliche Ursache (größte Plugins, Entity-Menge, dichtester Chunk); Tagesbericht per Discord zur gewählten Uhrzeit (oder per Knopf); der Live-Verlauf wird gespeichert und überlebt einen Programmneustart
- Update-Prüfung direkt beim Start: gibt es eine neue Version, erscheint ein kleines Fenster mit „Jetzt aktualisieren“ / „Später“; in der Live-Anzeige wird die Plugin-Version mit dem neuesten Release auf GitHub verglichen
- Auswertung von Spark-Profilen (Link, Code oder Datei), Vergleich vorher/nachher, Verlauf, Normalzustand
- Paper-Konfig-Wissensdatenbank (deutsch), Konsistenzprüfung, Empfehlungen mit Wirkung/Risiko, Optimierungs-Leitfaden
- Detailanalyse: Zeitreihen, Gamerules, Datapacks, Threads, Entity-Cluster, Messgenauigkeit
- Einstiegspunkte pro Plugin (Event-Listener, Befehle, Tasks)
- Eigene Plugins auf GitHub überwachen (Änderungen, Quelltext-Hotspots, statische Prüfung), private Repos per Token
- Server-Log auswerten (lokal, FTP/FTPS/SFTP oder **Crafty-Panel-API**) und mit der Spark-Messung abgleichen
- Lag-Profile per Crafty-API oder RCON starten und abholen
- Export als HTML und Markdown

**Neu: Plugin `SparkAuslesenAgent-<Version>.jar`** (unter „Assets“, optional): liefert der Live-Ansicht genaue Daten ohne Spark-Chat-Meldungen – Last pro Plugin, Tick-Verteilung, Welten, Entity-Hotspots, 30-Minuten-Verlauf. In `plugins/` des Servers legen (eine ältere `SparkAuslesenAgent-*.jar` dort löschen) und neu starten. Die Version im Dateinamen entspricht der Programmversion und steigt mit jeder Änderung.

### Hinweis
GitHub-, Crafty-, FTP- und RCON-Anbindung wurden gegen simulierte Server getestet, noch nicht gegen einen echten Server. Fehler bitte als Issue melden.
