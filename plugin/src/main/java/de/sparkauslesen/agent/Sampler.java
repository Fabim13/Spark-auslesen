package de.sparkauslesen.agent;

import java.io.File;
import java.net.URL;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

import org.bukkit.Bukkit;
import org.bukkit.plugin.Plugin;

/**
 * Stichproben des Haupt-Threads: wie bei einem Profiler wird regelmaessig der Aufruf-Stapel gelesen
 * und dem Plugin zugeordnet, dessen Code gerade laeuft. Rein lesend, ohne Eingriff in den Server.
 */
final class Sampler implements Runnable {
    /** Ergebnis eines Zeitfensters. */
    static final class Fenster {
        long n, aktiv, pauseSumNs, pauseMaxNs;
        final Map<String, Integer> plugins = new HashMap<>();
        final Map<String, Integer> einstiege = new HashMap<>();
        final Map<String, Integer> heiss = new HashMap<>();
    }

    private final long intervallMs;
    private volatile Thread haupt;
    private volatile boolean laeuft = true;
    private Fenster fenster = new Fenster();
    private final Fenster tick = new Fenster();      // Stichproben nur fuer den gerade laufenden Tick (fuer die Liste der langsamsten Ticks)
    private final Object lock = new Object();
    private final Map<String, String> paketZuPlugin = new ConcurrentHashMap<>();
    private final Map<String, String> klasseZuPlugin = new ConcurrentHashMap<>();
    private static final String KEIN = "";

    Sampler(long intervallMs) { this.intervallMs = Math.max(10, Math.min(100, intervallMs)); }

    void setHaupt(Thread t) { this.haupt = t; }

    void stop() { laeuft = false; }

    /** Pakete aller geladenen Plugins einlesen (einmal nach dem Start der Welten). */
    void pluginsErfassen() {
        for (Plugin p : Bukkit.getPluginManager().getPlugins()) {
            if (p.getName().equals("SparkAuslesenAgent")) continue;
            try {
                URL u = p.getClass().getProtectionDomain().getCodeSource().getLocation();
                File f = new File(u.toURI());
                if (!f.isFile()) continue;
                try (JarFile jf = new JarFile(f)) {
                    var en = jf.entries();
                    while (en.hasMoreElements()) {
                        JarEntry e = en.nextElement();
                        String n = e.getName();
                        if (e.isDirectory() || !n.endsWith(".class")) continue;
                        int i = n.lastIndexOf('/');
                        if (i <= 0) continue;
                        paketZuPlugin.putIfAbsent(n.substring(0, i).replace('/', '.'), p.getName());
                    }
                }
            } catch (Exception ignored) {
                // Plugin ohne lesbare Jar-Datei: wird einfach nicht zugeordnet
            }
        }
        klasseZuPlugin.clear();
    }

    private String pluginVon(String klasse) {
        String c = klasseZuPlugin.get(klasse);
        if (c != null) return c.isEmpty() ? null : c;
        String pkg = klasse;
        String ergebnis = KEIN;
        int i = pkg.lastIndexOf('.');
        while (i > 0) {
            pkg = pkg.substring(0, i);
            String p = paketZuPlugin.get(pkg);
            if (p != null) { ergebnis = p; break; }
            i = pkg.lastIndexOf('.');
        }
        if (klasseZuPlugin.size() < 20000) klasseZuPlugin.put(klasse, ergebnis);
        return ergebnis.isEmpty() ? null : ergebnis;
    }

    private static boolean leerlauf(StackTraceElement[] st) {
        if (st.length == 0) return true;
        String m = st[0].getMethodName();
        if (m.equals("park") || m.equals("parkNanos") || m.equals("sleep") || m.equals("wait") || m.equals("onSpinWait")) return true;
        for (int i = 0; i < Math.min(st.length, 8); i++) {
            String n = st[i].getMethodName();
            if (n.equals("waitUntilNextTick") || n.equals("waitForTasks") || n.equals("managedBlock")) return true;
        }
        return false;
    }

    private static void buche(Fenster f, boolean idle, List<String> gefunden, String einstieg, String hot, long pause, boolean pflege) {
        f.n++;
        f.pauseSumNs += pause;
        if (pause > f.pauseMaxNs) f.pauseMaxNs = pause;
        if (idle) return;
        f.aktiv++;
        for (String p : gefunden) f.plugins.merge(p, 1, Integer::sum);
        if (einstieg != null) f.einstiege.merge(einstieg, 1, Integer::sum);
        f.heiss.merge(hot, 1, Integer::sum);
        if (pflege) {
            if (f.heiss.size() > 400) f.heiss.keySet().removeIf(k -> f.heiss.get(k) == 1);
            if (f.einstiege.size() > 400) f.einstiege.keySet().removeIf(k -> f.einstiege.get(k) == 1);
        }
    }

    /** Beginn eines Server-Ticks: Stichproben fuer diesen Tick von vorn zaehlen. */
    void tickStart() {
        synchronized (lock) {
            tick.n = 0;
            tick.aktiv = 0;
            tick.plugins.clear();
            tick.einstiege.clear();
            tick.heiss.clear();
        }
    }

    private static String spitze(Map<String, Integer> m) {
        String best = "";
        int n = 0;
        for (var e : m.entrySet()) if (e.getValue() > n) { n = e.getValue(); best = e.getKey(); }
        return best;
    }

    /** Ende eines Ticks: war er langsamer als die Schwelle, kommt ein JSON-Eintrag mit den Verursachern zurueck, sonst null. */
    String tickEnde(double ms, long jetzt, double schwelleMs) {
        if (ms < schwelleMs) return null;
        synchronized (lock) {
            Json j = new Json().obj().kv("t", jetzt).kv("ms", ms).kv("n", tick.n).kv("aktiv", tick.aktiv);
            Map<String, Double> pl = new java.util.LinkedHashMap<>();
            if (tick.aktiv > 0) {
                tick.plugins.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(4)
                        .forEach(e -> pl.put(e.getKey(), Math.round(e.getValue() * 1000.0 / tick.aktiv) / 10.0));
            }
            j.numMap("pl", pl);
            j.kv("ein", spitze(tick.einstiege)).kv("hot", spitze(tick.heiss));
            return j.endObj().toString();
        }
    }

    @Override
    public void run() {
        while (laeuft) {
            try {
                Thread.sleep(intervallMs);
                Thread t = haupt;
                if (t == null || !t.isAlive()) continue;
                long p0 = System.nanoTime();
                StackTraceElement[] st = t.getStackTrace();
                long pause = System.nanoTime() - p0;      // so lange hat die Stichprobe den Haupt-Thread aufgehalten (inkl. Warten auf den Safepoint)
                boolean idle = leerlauf(st);
                String hot = null, einstieg = null;
                List<String> gefunden = new ArrayList<>(4);
                if (!idle) {
                    hot = kurz(st[0]);
                    for (int i = 0; i < st.length; i++) {
                        String p = pluginVon(st[i].getClassName());
                        if (p != null) {
                            if (!gefunden.contains(p)) gefunden.add(p);
                            einstieg = p + ": " + kurz(st[i]);  // am Ende der Schleife: aeusserster Plugin-Aufruf
                        }
                    }
                }
                synchronized (lock) {
                    buche(fenster, idle, gefunden, einstieg, hot, pause, true);
                    buche(tick, idle, gefunden, einstieg, hot, pause, false);
                }
            } catch (InterruptedException e) {
                return;
            } catch (Throwable ignored) {
                // Sampler darf den Server nie beeintraechtigen
            }
        }
    }

    private static String kurz(StackTraceElement e) {
        String c = e.getClassName();
        int i = c.lastIndexOf('.');
        return (i >= 0 ? c.substring(i + 1) : c) + "." + e.getMethodName();
    }

    /** Aktuelles Fenster abholen und ein neues beginnen. */
    Fenster abholen() {
        synchronized (lock) {
            Fenster f = fenster;
            fenster = new Fenster();
            return f;
        }
    }
}
