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
        final Map<String, Integer> bereiche = new HashMap<>();   // Server-Bereich (Entities, Hopper, ...) -> Stichproben
        final Map<String, Integer> typen = new HashMap<>();      // Entity-Typ -> Stichproben (nur waehrend Entity-Ticks)
    }

    private static final java.util.Set<String> ABSTRAKT = java.util.Set.of("entity", "living_entity", "mob", "path_finder_mob",
            "pathfinder_mob", "monster", "animal", "ageable_mob", "projectile", "vehicle_entity", "raider", "abstract_hurting_projectile",
            "abstract_arrow", "abstract_minecart", "abstract_villager", "abstract_horse", "abstract_chested_horse", "abstract_fish",
            "abstract_schooling_fish", "tamable_animal", "water_animal", "ambient_creature", "flying_mob", "hurting_projectile",
            "abstract_golem", "abstract_skeleton", "abstract_illager", "spellcasting_illager", "abstract_piglin", "abstract_cow",
            "display", "abstract_boat", "abstract_chest_boat", "abstract_thrown_potion", "throwable_projectile",
            "throwable_item_projectile", "abstract_nautilus", "player", "server_player");
    private static final Map<String, String> TYP_SONDER = Map.of("item_entity", "item", "primed_tnt", "tnt",
            "falling_block_entity", "falling_block", "experience_orb", "experience_orb");
    private final Map<String, String> typCache = new ConcurrentHashMap<>();

    /** Entity-Typ zu einer Server-Klasse (net.minecraft.world.entity.*), oder "" wenn kein konkreter Typ. */
    private String typVon(String klasse) {
        String c = typCache.get(klasse);
        if (c != null) return c;
        String erg = "";
        if (klasse.startsWith("net.minecraft.world.entity.")) {
            String einfach = klasse.substring(klasse.lastIndexOf('.') + 1);
            int d = einfach.indexOf('$');
            if (d > 0) einfach = einfach.substring(0, d);
            String snake = einfach.replaceAll("([a-z0-9])([A-Z])", "$1_$2").toLowerCase();
            if (TYP_SONDER.containsKey(snake)) snake = TYP_SONDER.get(snake);
            if (!ABSTRAKT.contains(snake)) {
                try { org.bukkit.entity.EntityType.valueOf(snake.toUpperCase()); erg = snake; } catch (Exception ignored) { /* kein Entity-Typ */ }
            }
        }
        if (typCache.size() < 5000) typCache.put(klasse, erg);
        return erg;
    }

    /** Ordnet eine Stichprobe einem Server-Bereich zu; schreibt bei Entity-Ticks den Typ nach typ[0]. */
    private String bereichVon(StackTraceElement[] st, boolean plugin, String[] typ) {
        boolean ent = false, bent = false, hopper = false, redstone = false, chunkTick = false, laden = false, netz = false;
        int entIdx = -1;
        int max = Math.min(st.length, 160);
        for (int i = 0; i < max; i++) {
            String m = st[i].getMethodName(), k = st[i].getClassName();
            if (m.equals("tickNonPassenger") || m.equals("guardEntityTick")) { if (!ent) entIdx = i; ent = true; }
            else if (m.equals("tickBlockEntities")) bent = true;
            else if (m.equals("tickChunk") || m.equals("randomTick") || m.equals("tickBlocks")) chunkTick = true;
            else if (m.equals("neighborChanged") || m.equals("updateNeighbors") || k.contains("RedStone") || k.contains("Redstone")) redstone = true;
            if (k.endsWith("HopperBlockEntity")) hopper = true;
            else if (k.contains("ChunkMap") || k.contains("ChunkHolder") || k.contains("moonrise") || k.contains("ChunkStorage") || k.contains("ChunkSerializer")) laden = true;
            else if (k.contains("ServerGamePacketListenerImpl") || k.contains("PacketUtils") || k.endsWith(".Connection")) netz = true;
        }
        if (ent) {
            for (int i = entIdx - 1; i >= 0; i--) {
                String t = typVon(st[i].getClassName());
                if (!t.isEmpty()) { typ[0] = t; break; }
            }
        }
        if (plugin) return "Plugins";
        if (ent) return "Entities";
        if (hopper) return "Trichter";
        if (bent) return "Block-Entities";
        if (redstone) return "Redstone";
        if (chunkTick) return "Chunk-Ticks";
        if (laden) return "Chunks laden/speichern";
        if (netz) return "Netzwerk";
        return "Sonstiges";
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

    /**
     * Jede Stichprobe haelt den Haupt-Thread kurz an (Safepoint fuer getStackTrace). Unter 50 ms
     * wird das zur spuerbaren Dauerlast, daher mindestens 50 ms (auch wenn eine alte Config 20 enthaelt).
     */
    Sampler(long intervallMs) { this.intervallMs = Math.max(50, Math.min(100, intervallMs)); }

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

    private static void buche(Fenster f, boolean idle, List<String> gefunden, String einstieg, String hot, long pause, boolean pflege, String bereich, String typ) {
        f.n++;
        f.pauseSumNs += pause;
        if (pause > f.pauseMaxNs) f.pauseMaxNs = pause;
        if (idle) return;
        f.aktiv++;
        for (String p : gefunden) f.plugins.merge(p, 1, Integer::sum);
        if (einstieg != null) f.einstiege.merge(einstieg, 1, Integer::sum);
        f.heiss.merge(hot, 1, Integer::sum);
        if (bereich != null) f.bereiche.merge(bereich, 1, Integer::sum);
        if (typ != null && !typ.isEmpty()) f.typen.merge(typ, 1, Integer::sum);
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
            tick.bereiche.clear();
            tick.typen.clear();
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
                String hot = null, einstieg = null, bereich = null;
                String[] typ = {""};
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
                    bereich = bereichVon(st, !gefunden.isEmpty(), typ);
                }
                synchronized (lock) {
                    buche(fenster, idle, gefunden, einstieg, hot, pause, true, bereich, typ[0]);
                    buche(tick, idle, gefunden, einstieg, hot, pause, false, bereich, typ[0]);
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
