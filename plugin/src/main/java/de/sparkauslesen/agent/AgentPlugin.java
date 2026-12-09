package de.sparkauslesen.agent;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.bukkit.Bukkit;
import org.bukkit.Chunk;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import com.destroystokyo.paper.event.server.ServerTickEndEvent;
import com.destroystokyo.paper.event.server.ServerTickStartEvent;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitTask;

/**
 * Passiver Live-Daten-Lieferant: schreibt regelmaessig plugins/SparkAuslesenAgent/live.json.
 * Keine Befehle, keine Chat-Ausgabe, kein offener Port.
 */
public final class AgentPlugin extends JavaPlugin implements Listener {
    private static final int FORMAT = 1;

    private Sampler sampler;
    private Thread samplerThread;
    private BukkitTask task;
    private ExecutorService schreiber;
    private Path datei;
    private final ArrayDeque<String> verlauf = new ArrayDeque<>();
    private int verlaufMax;
    private long start;
    private long letzteHotspots;
    private String hotspotsJson = "null";
    private long hotspotsMs;
    private int hotspotsInterval;
    private boolean hotspotsAktiv;
    private long vorherGcMs, vorherGcN;
    private final ArrayDeque<Sampler.Fenster> letzteFenster = new ArrayDeque<>();   // die letzten ~60 s Stichproben (6 Fenster)
    private final ArrayDeque<String> langsam = new ArrayDeque<>();   // letzte besonders langsame Ticks (nur Haupt-Thread)
    private long langsamGesamt;
    private double langsamSchwelle = 100;
    private int langsamMax = 20;

    // ---- Profil-Sperre: verhindert, dass mehrere Programme gleichzeitig einen Spark-Profiler starten.
    // Befehle kommen nacheinander auf dem Haupt-Thread an -> wer zuerst kommt, bekommt die Sperre.
    private String sperreId = "";
    private String sperreName = "";
    private long sperreBis;

    private boolean sperreAktiv(long jetzt) { return !sperreId.isEmpty() && sperreBis > jetzt; }

    @Override
    public boolean onCommand(CommandSender sender, Command cmd, String label, String[] a) {
        long jetzt = System.currentTimeMillis();
        if (a.length >= 2 && a[0].equalsIgnoreCase("lock")) {
            String id = a[1];
            long sek = 1800;
            if (a.length >= 3) {
                try { sek = Long.parseLong(a[2]); } catch (NumberFormatException ignored) { }
            }
            sek = Math.max(30, Math.min(7200, sek));
            String name = a.length >= 4 ? String.join(" ", Arrays.copyOfRange(a, 3, a.length)) : id;
            if (!sperreAktiv(jetzt) || sperreId.equals(id)) {
                sperreId = id;
                sperreName = name.length() > 40 ? name.substring(0, 40) : name;
                sperreBis = jetzt + sek * 1000L;
                getLogger().info("Profil-Sperre fuer " + sperreName + " (" + sek + " s)");
            } else {
                getLogger().info("Profil-Sperre abgelehnt fuer " + name + " - belegt von " + sperreName);
            }
            sperreSchreiben(jetzt);
            return true;
        }
        if (a.length >= 2 && a[0].equalsIgnoreCase("unlock")) {
            if (a[1].equals("*") || a[1].equals(sperreId)) {
                if (!sperreId.isEmpty()) getLogger().info("Profil-Sperre freigegeben (" + sperreName + ")");
                sperreId = "";
                sperreName = "";
                sperreBis = 0;
            }
            sperreSchreiben(jetzt);
            return true;
        }
        return false;
    }

    @EventHandler
    public void onTickStart(ServerTickStartEvent e) {
        if (sampler != null) sampler.tickStart();
    }

    @EventHandler
    public void onTickEnd(ServerTickEndEvent e) {
        if (sampler == null) return;
        String r = sampler.tickEnde(e.getTickDuration(), System.currentTimeMillis(), langsamSchwelle);
        if (r == null) return;
        langsam.addLast(r);
        langsamGesamt++;
        while (langsam.size() > langsamMax) langsam.removeFirst();
    }

    private void sperreSchreiben(long jetzt) {
        Json j = new Json().obj().kv("v", FORMAT).kv("t", jetzt).kv("owner", sperreAktiv(jetzt) ? sperreId : "")
                .kv("name", sperreAktiv(jetzt) ? sperreName : "").kv("bis", sperreAktiv(jetzt) ? sperreBis : 0).endObj();
        final String text = j.toString();
        schreiber.execute(() -> schreiben(datei.resolveSibling("lock.json"), text));
    }

    @Override
    public void onEnable() {
        saveDefaultConfig();
        int sek = Math.max(2, Math.min(60, getConfig().getInt("intervall_sek", 10)));
        verlaufMax = Math.max(10, Math.min(1000, getConfig().getInt("verlauf_punkte", 180)));
        hotspotsAktiv = getConfig().getBoolean("hotspots.aktiv", true);
        hotspotsInterval = Math.max(10, getConfig().getInt("hotspots.intervall_sek", 60));
        start = System.currentTimeMillis();
        datei = getDataFolder().toPath().resolve("live.json");
        schreiber = Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r, "SparkAuslesenAgent-Writer");
            t.setDaemon(true);
            return t;
        });

        if (getConfig().getBoolean("sampler.aktiv", true)) {
            sampler = new Sampler(getConfig().getLong("sampler.intervall_ms", 20));
            samplerThread = new Thread(sampler, "SparkAuslesenAgent-Sampler");
            samplerThread.setDaemon(true);
            samplerThread.setPriority(Thread.MIN_PRIORITY);
            samplerThread.start();
        }
        // Erster Server-Tick: Haupt-Thread merken und installierte Plugins erfassen
        Bukkit.getScheduler().runTask(this, () -> {
            if (sampler != null) {
                sampler.setHaupt(Thread.currentThread());
                sampler.pluginsErfassen();
            }
        });
        if (sampler != null && getConfig().getBoolean("langsame_ticks.aktiv", true)) {
            langsamSchwelle = Math.max(50, getConfig().getDouble("langsame_ticks.schwelle_ms", 100));
            langsamMax = Math.max(5, Math.min(100, getConfig().getInt("langsame_ticks.behalten", 20)));
            Bukkit.getPluginManager().registerEvents(this, this);
        }
        sperreSchreiben(System.currentTimeMillis());
        task = Bukkit.getScheduler().runTaskTimer(this, this::messen, 40L, sek * 20L);
        getLogger().info("Live-Daten aktiv (alle " + sek + " s) -> " + datei);
    }

    @Override
    public void onDisable() {
        if (task != null) task.cancel();
        if (scanTask != null) scanTask.cancel();
        if (sampler != null) sampler.stop();
        if (samplerThread != null) samplerThread.interrupt();
        if (schreiber != null) schreiber.shutdown();
    }

    // ---- laeuft auf dem Haupt-Thread (Welt-Zaehler brauchen ihn)
    private double messenMsLetzte, messenMsMax;

    private void messen() {
        final long m0 = System.nanoTime();
        try {
            long jetzt = System.currentTimeMillis();
            double[] tps = Bukkit.getTPS();
            long[] ticks = Bukkit.getTickTimes();
            double[] ms = new double[ticks.length];
            for (int i = 0; i < ticks.length; i++) ms[i] = ticks[i] / 1_000_000.0;
            Arrays.sort(ms);
            double med = ms.length > 0 ? ms[ms.length / 2] : 0;
            double p95 = ms.length > 0 ? ms[Math.min(ms.length - 1, (int) (ms.length * 0.95))] : 0;
            double max = ms.length > 0 ? ms[ms.length - 1] : 0;
            double avg = Bukkit.getAverageTickTime();

            Runtime rt = Runtime.getRuntime();
            long heapMax = rt.maxMemory(), heapBelegt = rt.totalMemory() - rt.freeMemory();
            double cpuProz = -1, cpuSys = -1;
            if (ManagementFactory.getOperatingSystemMXBean() instanceof com.sun.management.OperatingSystemMXBean os) {
                cpuProz = os.getProcessCpuLoad() * 100.0;
                cpuSys = os.getCpuLoad() * 100.0;
            }
            long gcN = 0, gcMs = 0;
            for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
                if (g.getCollectionCount() > 0) gcN += g.getCollectionCount();
                if (g.getCollectionTime() > 0) gcMs += g.getCollectionTime();
            }
            long dGcN = gcN - vorherGcN, dGcMs = gcMs - vorherGcMs;
            vorherGcN = gcN;
            vorherGcMs = gcMs;

            List<Player> spieler = new ArrayList<>(Bukkit.getOnlinePlayers());
            int pingMax = 0;
            long pingSumme = 0;
            for (Player p : spieler) {
                int pg = p.getPing();
                pingSumme += pg;
                pingMax = Math.max(pingMax, pg);
            }

            Json j = new Json().obj();
            j.kv("v", FORMAT).kv("version", getPluginMeta().getVersion()).kv("t", jetzt).kv("laeuft_seit", start);
            j.kv("server", Bukkit.getName() + " " + Bukkit.getMinecraftVersion());
            j.key("tps").arr().num(tps[0]).num(tps[1]).num(tps[2]).endArr();
            j.key("mspt").obj().kv("avg", avg).kv("med", med).kv("p95", p95).kv("max", max).endObj();
            j.key("jvm").obj().kv("heap_used", heapBelegt).kv("heap_max", heapMax).kv("cpu_proc", cpuProz).kv("cpu_sys", cpuSys)
                    .kv("gc_n", dGcN).kv("gc_ms", dGcMs).kv("threads", Thread.activeCount()).endObj();
            j.key("spieler").obj().kv("online", spieler.size()).kv("max", Bukkit.getMaxPlayers())
                    .kv("ping_avg", spieler.isEmpty() ? 0 : (double) pingSumme / spieler.size()).kv("ping_max", pingMax).endObj();

            j.key("spieler_liste").arr();
            spieler.stream().sorted((a, b) -> b.getPing() - a.getPing()).limit(60)
                    .forEach(p -> j.obj().kv("n", p.getName()).kv("p", p.getPing()).kv("w", p.getWorld().getName()).endObj());
            j.endArr();
            j.key("langsam").obj().kv("schwelle", langsamSchwelle).kv("gesamt", langsamGesamt).key("liste").raw("[" + String.join(",", langsam) + "]").endObj();

            j.key("welten").arr();
            for (World w : Bukkit.getWorlds()) {
                j.obj().kv("name", w.getName()).kv("chunks", w.getChunkCount()).kv("entities", w.getEntityCount())
                        .kv("tiles", w.getTileEntityCount()).kv("spieler", w.getPlayerCount()).endObj();
            }
            j.endArr();

            if (hotspotsAktiv && scanTask == null && jetzt - letzteHotspots >= hotspotsInterval * 1000L) {
                scanStarten(jetzt);
            }
            j.key("sperre").obj().kv("owner", sperreAktiv(jetzt) ? sperreId : "").kv("name", sperreAktiv(jetzt) ? sperreName : "")
                    .kv("bis", sperreAktiv(jetzt) ? sperreBis : 0).endObj();
            j.key("hotspots").raw(hotspotsJson);
            j.kv("hotspots_ms", hotspotsMs);

            Map<String, Double> plProz = new HashMap<>();
            double aktivProz = 0;
            if (sampler != null) {
                Sampler.Fenster f = sampler.abholen();
                j.key("sampler").obj().kv("n", f.n).kv("aktiv", f.aktiv)
                        .kv("pause_us_avg", f.n > 0 ? f.pauseSumNs / 1000.0 / f.n : 0).kv("pause_us_max", f.pauseMaxNs / 1000.0);
                j.numMap("plugins", top(f.plugins, 12));
                j.numMap("einstiege", top(f.einstiege, 10));
                j.numMap("heiss", top(f.heiss, 10));
                j.endObj();
                letzteFenster.addLast(f);
                while (letzteFenster.size() > 6) letzteFenster.removeFirst();
                long sumN = 0;
                Map<String, Integer> sumB = new HashMap<>(), sumT = new HashMap<>();
                for (Sampler.Fenster w : letzteFenster) {
                    sumN += w.n;
                    w.bereiche.forEach((k, v) -> sumB.merge(k, v, Integer::sum));
                    w.typen.forEach((k, v) -> sumT.merge(k, v, Integer::sum));
                }
                Map<String, Double> pb = new java.util.LinkedHashMap<>(), pt = new java.util.LinkedHashMap<>();
                if (sumN > 0) {
                    for (var e : top(sumB, 12).entrySet()) pb.put(e.getKey(), Math.round(e.getValue() * 1000.0 / sumN) / 10.0);
                    for (var e : top(sumT, 15).entrySet()) pt.put(e.getKey(), Math.round(e.getValue() * 1000.0 / sumN) / 10.0);
                }
                j.key("last").obj().kv("n", sumN).numMap("bereiche", pb).numMap("typen", pt).endObj();
                if (f.n > 0) aktivProz = f.aktiv * 100.0 / f.n;
                if (f.n > 0) for (var e : top(f.plugins, 6).entrySet()) plProz.put(e.getKey(), Math.round(e.getValue() * 1000.0 / f.n) / 10.0);
            }

            // Verlaufspunkt (klein halten)
            Json h = new Json().obj().kv("t", jetzt).kv("tps", tps[0]).kv("med", med).kv("p95", p95).kv("max", max)
                    .kv("ram", heapMax > 0 ? heapBelegt * 100.0 / heapMax : 0).kv("cpu", cpuProz).kv("sp", spieler.size())
                    .kv("gc_ms", dGcMs).kv("ak", aktivProz).numMap("pl", plProz).endObj();
            verlauf.addLast(h.toString());
            while (verlauf.size() > verlaufMax) verlauf.removeFirst();
            j.key("verlauf").raw("[" + String.join(",", verlauf) + "]");
            j.key("selbst").obj().kv("messen_ms", messenMsLetzte).kv("messen_ms_max", messenMsMax).kv("hotspot_ms", hotspotsMs).endObj();
            j.endObj();

            final String text = j.toString();
            schreiber.execute(() -> schreiben(datei, text));
            messenMsLetzte = (System.nanoTime() - m0) / 1_000_000.0;
            if (messenMsLetzte > messenMsMax) messenMsMax = messenMsLetzte;
        } catch (Throwable t) {
            getLogger().warning("Messung fehlgeschlagen: " + t);
        }
    }

    private static Map<String, Integer> top(Map<String, Integer> m, int n) {
        Map<String, Integer> out = new java.util.LinkedHashMap<>();
        m.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(n).forEach(e -> out.put(e.getKey(), e.getValue()));
        return out;
    }

    // ---- Entity-Hotspots: auf viele Ticks verteilt, hoechstens ~1 ms pro Tick (kein Lag-Spike)
    private static final long BUDGET_NS = 1_000_000L;
    private BukkitTask scanTask;
    private final ArrayDeque<Chunk> scanChunks = new ArrayDeque<>();
    private final Map<String, Integer> scanTypen = new HashMap<>();
    private final Map<String, Integer> scanOrte = new HashMap<>();
    private final Map<String, Map<String, Integer>> scanOrtTyp = new HashMap<>();   // Chunk -> Typ -> Anzahl
    private final Map<String, double[]> scanPos = new HashMap<>();                  // Chunk -> {Anzahl, Summe X, Summe Y, Summe Z, min Y, max Y} (Block-Koordinaten der Entities)
    private final Map<String, Integer> scanItems = new HashMap<>();                 // Material der herumliegenden Items -> Anzahl
    private long scanStart, scanNs;

    private void scanStarten(long jetzt) {
        letzteHotspots = jetzt;
        scanStart = jetzt;
        scanNs = 0;
        scanTypen.clear();
        scanOrte.clear();
        scanOrtTyp.clear();
        scanPos.clear();
        scanItems.clear();
        scanChunks.clear();
        for (World w : Bukkit.getWorlds()) scanChunks.addAll(Arrays.asList(w.getLoadedChunks()));
        scanTask = Bukkit.getScheduler().runTaskTimer(this, this::scanSchritt, 1L, 1L);
    }

    private void scanSchritt() {
        long t0 = System.nanoTime();
        try {
            while (!scanChunks.isEmpty() && System.nanoTime() - t0 < BUDGET_NS) {
                Chunk c = scanChunks.poll();
                if (!c.isLoaded()) continue;
                Entity[] es = c.getEntities();
                if (es.length == 0) continue;
                String ort = c.getWorld().getName() + " " + (c.getX() * 16) + " " + (c.getZ() * 16);
                Map<String, Integer> hier = scanOrtTyp.computeIfAbsent(ort, k -> new HashMap<>());
                double[] pos = scanPos.computeIfAbsent(ort, k -> new double[]{0, 0, 0, 0, 1e9, -1e9});
                for (Entity e : es) {
                    pos[0]++;
                    pos[1] += e.getX();
                    pos[2] += e.getY();
                    pos[3] += e.getZ();
                    if (e.getY() < pos[4]) pos[4] = e.getY();
                    if (e.getY() > pos[5]) pos[5] = e.getY();
                    String typ = e.getType().name().toLowerCase();
                    scanTypen.merge(typ, 1, Integer::sum);
                    hier.merge(typ, 1, Integer::sum);
                    if (e instanceof org.bukkit.entity.Item it) scanItems.merge(it.getItemStack().getType().name().toLowerCase(), 1, Integer::sum);
                }
                scanOrte.merge(ort, es.length, Integer::sum);
            }
            scanNs += System.nanoTime() - t0;
            if (scanChunks.isEmpty()) {
                Json j = new Json().obj().kv("t", scanStart);
                j.numMap("typen", top(scanTypen, 10));
                j.numMap("chunks", top(scanOrte, 10));
                Map<String, Integer> topTypen = top(scanTypen, 10);
                j.key("typen_detail").obj();
                for (String typ : topTypen.keySet()) {
                    Map<String, Integer> orte = new HashMap<>();
                    for (var e : scanOrtTyp.entrySet()) {
                        Integer n = e.getValue().get(typ);
                        if (n != null) orte.put(e.getKey(), n);
                    }
                    j.key(typ).obj().numMap("orte", top(orte, 4));
                    if (typ.equals("item")) j.numMap("arten", top(scanItems, 6));
                    j.endObj();
                }
                j.endObj();
                j.key("chunks_pos").obj();
                for (String ort : top(scanOrte, 10).keySet()) {
                    double[] q = scanPos.get(ort);
                    if (q == null || q[0] == 0) continue;
                    j.key(ort).arr().num(Math.round(q[1] / q[0])).num(Math.round(q[2] / q[0])).num(Math.round(q[3] / q[0])).num(Math.floor(q[4])).num(Math.ceil(q[5])).endArr();
                }
                j.endObj();
                j.key("chunks_detail").obj();
                for (String ort : top(scanOrte, 10).keySet()) j.numMap(ort, top(scanOrtTyp.get(ort), 6));
                j.endObj();
                hotspotsJson = j.endObj().toString();
                hotspotsMs = scanNs / 1_000_000;
                scanTask.cancel();
                scanTask = null;
            }
        } catch (Throwable t) {
            scanChunks.clear();
            if (scanTask != null) scanTask.cancel();
            scanTask = null;
            getLogger().warning("Hotspot-Zaehlung fehlgeschlagen: " + t);
        }
    }

    // ---- laeuft im Schreib-Thread
    private void schreiben(Path ziel, String text) {
        try {
            Files.createDirectories(ziel.getParent());
            Path tmp = ziel.resolveSibling(ziel.getFileName() + ".tmp");
            Files.write(tmp, text.getBytes(StandardCharsets.UTF_8));
            try {
                Files.move(tmp, ziel, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp, ziel, StandardCopyOption.REPLACE_EXISTING);
            }
        } catch (Exception e) {
            getLogger().warning(ziel.getFileName() + " konnte nicht geschrieben werden: " + e);
        }
    }
}
