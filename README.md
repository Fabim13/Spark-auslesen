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
