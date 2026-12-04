# Spark-auslesen

Liest ein Minecraft-[spark](https://spark.lucko.me)-Profil (`/spark profiler`) und zeigt auf Deutsch,
**was los ist** (TPS, MSPT, RAM, GC, CPU, Plugin-/Mod-Anteile, heißeste Methoden)
und **was sein soll** (konkrete Empfehlungen).

```bash
python3 spark_auslesen.py https://spark.lucko.me/AbC123   # Link
python3 spark_auslesen.py AbC123                          # nur Code
python3 spark_auslesen.py profil.bin                      # lokale Rohdatei
python3 spark_auslesen.py AbC123 --json                   # maschinenlesbar
```

Nur Python 3, keine Abhängigkeiten. Die Rohdaten werden von `spark-usercontent.lucko.me`
geladen und mit einem eingebauten Protobuf-Dekoder gelesen. Test: `python3 test_spark_auslesen.py`.

Unterstützt: Sampler-Profile (CPU). Heap-Dumps werden erkannt, aber nicht ausgewertet.

## Windows-App und Installer

`spark_gui.py` ist die Oberfläche (Link/Code einfügen → „Auswerten“, oder „Datei öffnen…“).
Ein **eingebetteter Browser** (Edge WebView2, bei Windows 10/11 vorhanden) zeigt auf Wunsch den echten
Spark-Viewer; „Seite aus Viewer auswerten“ analysiert das dort geöffnete Profil.
Das Icon (`assets/`) lässt sich mit `python assets/make_icon.py` neu erzeugen.

**Installer bekommen:**
- *Automatisch:* Im GitHub-Reiter **Actions → Windows-Installer** den neuesten Lauf öffnen und
  `SparkAuslesen-Setup` herunterladen (enthält `SparkAuslesen-Setup.exe`).
- *Selbst bauen (Windows):* Python 3.10+ und [Inno Setup 6](https://jrsoftware.org/isdl.php)
  installieren, dann `build.bat` ausführen → `Output\SparkAuslesen-Setup.exe`.

Der Installer legt das Programm unter „Programme“ ab, erstellt Startmenü-/Desktop-Verknüpfung
und einen Deinstaller. Die Kommandozeilenversion `spark_auslesen.py` bleibt erhalten.
