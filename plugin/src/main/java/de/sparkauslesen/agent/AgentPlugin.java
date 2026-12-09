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
import java.util.UUID;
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
    private String spielerLastJson = "null";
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
        if (a.length >= 4 && a[0].equalsIgnoreCase("chunk")) {
            try {
                int cz = Integer.parseInt(a[a.length - 1]), cx = Integer.parseInt(a[a.length - 2]);
                chunkAnfrage(String.join(" ", Arrays.copyOfRange(a, 1, a.length - 2)), cx, cz);
            } catch (NumberFormatException ignored) { }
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
        if (ladeTask != null) ladeTask.cancel();
        for (World w : Bukkit.getWorlds()) { try { w.removePluginChunkTickets(this); } catch (Throwable ignored) { } }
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
            j.key("spieler_last").raw(spielerLastJson);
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

    /** Gemessene Last eines Server-Bereichs (% der Server-Zeit, letzte ~60 s). */
    private double bereichLast(String name) {
        long sumN = 0, sumB = 0;
        for (Sampler.Fenster w : letzteFenster) { sumN += w.n; sumB += w.bereiche.getOrDefault(name, 0); }
        return sumN > 0 ? sumB * 100.0 / sumN : 0;
    }

    /** Gemessene Last pro Entity-Typ (% der Server-Zeit, letzte ~60 s). */
    private Map<String, Double> typLast() {
        long sumN = 0;
        Map<String, Integer> sumT = new HashMap<>();
        for (Sampler.Fenster w : letzteFenster) {
            sumN += w.n;
            w.typen.forEach((k, v) -> sumT.merge(k, v, Integer::sum));
        }
        Map<String, Double> out = new HashMap<>();
        final long gesamtN = sumN;
        if (gesamtN > 0) sumT.forEach((k, v) -> out.put(k, v * 100.0 / gesamtN));
        return out;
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
    private record SP(UUID id, String name, String welt, int cx, int cz) {}
    private record Perle(UUID owner, String welt, int cx, int cz, double x, double y, double z) {}
    private final Map<String, int[]> scanTiles = new HashMap<>();                    // Chunk -> {Block-Entities ohne Trichter, Trichter}
    private final List<SP> scanSp = new ArrayList<>();
    private final List<Perle> scanPerlen = new ArrayList<>();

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
        scanSp.clear();
        scanPerlen.clear();
        scanTiles.clear();
        for (Player p : Bukkit.getOnlinePlayers()) {
            var l = p.getLocation();
            scanSp.add(new SP(p.getUniqueId(), p.getName(), p.getWorld().getName(), l.getBlockX() >> 4, l.getBlockZ() >> 4));
        }
        for (World w : Bukkit.getWorlds()) scanChunks.addAll(Arrays.asList(w.getLoadedChunks()));
        scanTask = Bukkit.getScheduler().runTaskTimer(this, this::scanSchritt, 1L, 1L);
    }

    private record Z(String key, double l, int e, int t, int h, String typen) {}
    private final Map<String, Z> chunkZeilen = new HashMap<>();        // Chunk-Last fuer chunks.json (nur Haupt-Thread)
    private final Map<String, Long> sofortAlter = new HashMap<>();     // auf Anfrage geladene Chunks -> Zeitpunkt
    private double fTileLast, fHopLast, fTileSum, fHopSum;             // Verteilungsfaktoren der letzten Zaehlung
    private Map<String, Double> fTypLast = new HashMap<>();
    private Map<String, Integer> fTypGesamt = new HashMap<>();

    private Z zeile(String key, Map<String, Integer> et, int tiles, int hops) {
        double l = 0;
        int e = 0;
        if (fTileSum > 0) l += fTileLast * tiles / fTileSum;
        if (fHopSum > 0) l += fHopLast * hops / fHopSum;
        for (var t : et.entrySet()) {
            e += t.getValue();
            Integer tot = fTypGesamt.get(t.getKey());
            Double tlast = fTypLast.get(t.getKey());
            if (tot != null && tot > 0 && tlast != null) l += tlast * t.getValue() / tot;
        }
        String typen = et.entrySet().stream().sorted((x, y) -> y.getValue() - x.getValue()).limit(3).map(x -> x.getKey() + " " + x.getValue()).collect(java.util.stream.Collectors.joining(", "));
        return new Z(key, l, e, tiles, hops, typen);
    }

    /** Last aller Chunks mit Entities/Block-Entities nach einer Zaehlung (fuer die Chunk-Auswertung der App): "welt cx cz" -> [Entities, Block-Entities, Trichter, Last %, Haupttypen]. */
    private String chunksJsonBauen(long jetzt) {
        fTypLast = typLast();
        fTypGesamt = new HashMap<>(scanTypen);
        fTileLast = bereichLast("Block-Entities");
        fHopLast = bereichLast("Trichter");
        fTileSum = 0;
        fHopSum = 0;
        for (int[] tc : scanTiles.values()) { fTileSum += tc[0]; fHopSum += tc[1]; }
        java.util.Set<String> alle = new java.util.HashSet<>(scanOrtTyp.keySet());
        alle.addAll(scanTiles.keySet());
        Map<String, Z> neu = new HashMap<>();
        for (String ort : alle) {
            int[] tc = scanTiles.getOrDefault(ort, new int[2]);
            String[] q = ort.split(" ");
            String welt = ort.substring(0, ort.length() - q[q.length - 1].length() - q[q.length - 2].length() - 2);
            int cx = Integer.parseInt(q[q.length - 2]) >> 4, cz = Integer.parseInt(q[q.length - 1]) >> 4;
            String key = welt + " " + cx + " " + cz;
            neu.put(key, zeile(key, scanOrtTyp.getOrDefault(ort, Map.of()), tc[0], tc[1]));
        }
        long halten = getConfig().getLong("chunk_laden.halten_sek", 300) * 1000L;
        sofortAlter.values().removeIf(t -> jetzt - t > halten);
        for (String k : sofortAlter.keySet()) if (!neu.containsKey(k) && chunkZeilen.containsKey(k)) neu.put(k, chunkZeilen.get(k));
        chunkZeilen.clear();
        chunkZeilen.putAll(neu);
        return chunksText(jetzt);
    }

    private String chunksText(long jetzt) {
        List<Z> zeilen = new ArrayList<>(chunkZeilen.values());
        zeilen.sort((a, b) -> Double.compare(b.l(), a.l()));
        Json j = new Json().obj().kv("t", jetzt).kv("gesamt", zeilen.size());
        j.key("chunks").obj();
        for (int i = 0; i < zeilen.size() && i < 8000; i++) {
            Z z = zeilen.get(i);
            j.key(z.key()).arr().num(z.e()).num(z.t()).num(z.h()).num(Math.round(z.l() * 100.0) / 100.0).str(z.typen()).endArr();
        }
        return j.endObj().endObj().toString();
    }

    // ---- Chunks auf Anfrage der App laden: hintereinander (kein Lag-Spike), nur bei gesundem Tick
    private final ArrayDeque<String[]> ladeQueue = new ArrayDeque<>();
    private BukkitTask ladeTask;

    private void chunkAnfrage(String welt, int cx, int cz) {
        if (!getConfig().getBoolean("chunk_laden.aktiv", true)) return;
        if (ladeQueue.size() >= getConfig().getInt("chunk_laden.max_warteschlange", 200)) return;
        for (String[] q : ladeQueue) if (q[0].equals(welt) && q[1].equals("" + cx) && q[2].equals("" + cz)) return;
        ladeQueue.add(new String[]{welt, "" + cx, "" + cz});
        if (ladeTask == null) {
            long abstand = Math.max(1, getConfig().getLong("chunk_laden.abstand_ticks", 4));
            ladeTask = Bukkit.getScheduler().runTaskTimer(this, this::ladeSchritt, abstand, abstand);
        }
    }

    private void ladeSchritt() {
        if (ladeQueue.isEmpty()) {
            if (ladeTask != null) ladeTask.cancel();
            ladeTask = null;
            return;
        }
        double maxMs = getConfig().getDouble("chunk_laden.max_tick_ms", 40);
        double tick = Bukkit.getAverageTickTime();
        if (tick > maxMs) return;                                              // Server ausgelastet: warten
        int n = Math.max(1, getConfig().getInt("chunk_laden.pro_schritt", 4));
        if (tick > maxMs * 0.6) n = 1;                                         // Tick wird knapp: nur noch einzeln
        else if (tick > maxMs * 0.4) n = Math.max(1, n / 2);
        for (int i = 0; i < n && !ladeQueue.isEmpty(); i++) {
            String[] q = ladeQueue.poll();
            World w = Bukkit.getWorld(q[0]);
            if (w == null) continue;
            final int cx = Integer.parseInt(q[1]), cz = Integer.parseInt(q[2]);
            w.getChunkAtAsync(cx, cz, false).thenAccept(c -> Bukkit.getScheduler().runTask(this, () -> chunkGeladen(w, cx, cz, c)));
        }
    }

    private void chunkGeladen(World w, int cx, int cz, Chunk c) {
        long jetzt = System.currentTimeMillis();
        String key = w.getName() + " " + cx + " " + cz;
        if (c == null) {
            chunkZeilen.put(key, new Z(key, 0, 0, 0, 0, "nicht erzeugt"));
            sofortAlter.put(key, jetzt);
        } else {
            try {
                c.addPluginChunkTicket(this);   // nur solange wir zaehlen; direkt danach wieder freigeben, der Server entlaedt den Chunk von selbst
                Map<String, Integer> et = new HashMap<>();
                for (Entity e : c.getEntities()) et.merge(e.getType().name().toLowerCase(), 1, Integer::sum);
                int tiles = 0, hops = 0;
                for (var bs : c.getTileEntities(false)) { if (bs instanceof org.bukkit.block.Hopper) hops++; else tiles++; }
                chunkZeilen.put(key, zeile(key, et, tiles, hops));
                sofortAlter.put(key, jetzt);
                c.removePluginChunkTicket(this);
            } catch (Throwable t) {
                try { c.removePluginChunkTicket(this); } catch (Throwable ignored) { }
                getLogger().warning("Chunk laden fehlgeschlagen: " + t);
                return;
            }
        }
        if (!chunksSchreibtGleich) {
            chunksSchreibtGleich = true;
            Bukkit.getScheduler().runTaskLater(this, () -> {
                chunksSchreibtGleich = false;
                final String text = chunksText(System.currentTimeMillis());
                schreiber.execute(() -> schreiben(datei.resolveSibling("chunks.json"), text));
            }, 10L);   // mehrere Chunks innerhalb einer halben Sekunde -> eine Schreibung
        }
    }
    private boolean chunksSchreibtGleich;

    private static final class Acc {
        String name; boolean online; double l; double e;
        final Map<String, Double> typen = new HashMap<>();
        final List<double[]> perlen = new ArrayList<>();   // {x, y, z, Last, Entities}
        final List<String> perlenWelt = new ArrayList<>();
    }

    /** Verteilt die gemessene Typ-Last auf die Chunks und ordnet sie Enderperlen-Besitzern bzw. Spielern in Reichweite zu (Schaetzung). */
    private String spielerLastBauen(long jetzt) {
        Map<String, Double> tl = typLast();
        int sim = Math.max(2, Bukkit.getSimulationDistance());
        Map<String, Integer> perleVonChunk = new HashMap<>();
        for (int i = 0; i < scanPerlen.size(); i++) {
            Perle pe = scanPerlen.get(i);
            for (int dx = -2; dx <= 2; dx++) for (int dz = -2; dz <= 2; dz++)
                perleVonChunk.putIfAbsent(pe.welt() + " " + ((pe.cx() + dx) * 16) + " " + ((pe.cz() + dz) * 16), i);
        }
        Map<UUID, Acc> accs = new HashMap<>();
        Map<UUID, String> online = new HashMap<>();
        for (SP s : scanSp) online.put(s.id(), s.name());
        double[][] perleAcc = new double[scanPerlen.size()][2];
        Acc ohne = new Acc();
        double tileLast = bereichLast("Block-Entities"), hopLast = bereichLast("Trichter");
        long tileSum = 0, hopSum = 0;
        for (int[] tc : scanTiles.values()) { tileSum += tc[0]; hopSum += tc[1]; }
        java.util.Set<String> alleOrte = new java.util.HashSet<>(scanOrtTyp.keySet());
        alleOrte.addAll(scanTiles.keySet());
        for (String ort : alleOrte) {
            Map<String, Integer> entTyp = new HashMap<>(scanOrtTyp.getOrDefault(ort, Map.of()));
            int[] tc = scanTiles.get(ort);
            double l = 0, n = 0;
            if (tc != null) {
                if (tileSum > 0) l += tileLast * tc[0] / tileSum;
                if (hopSum > 0) l += hopLast * tc[1] / hopSum;
                if (tc[0] > 0) entTyp.put("block_entity", tc[0]);
                if (tc[1] > 0) entTyp.put("hopper", tc[1]);
            }
            for (var t : entTyp.entrySet()) {
                if (t.getKey().equals("block_entity") || t.getKey().equals("hopper")) continue;
                Integer tot = scanTypen.get(t.getKey());
                Double tlast = tl.get(t.getKey());
                n += t.getValue();
                if (tot != null && tot > 0 && tlast != null) l += tlast * t.getValue() / tot;
            }
            Integer pi = perleVonChunk.get(ort);
            if (pi != null) {
                Perle pe = scanPerlen.get(pi);
                Acc a = accs.computeIfAbsent(pe.owner(), k -> new Acc());
                a.l += l; a.e += n;
                perleAcc[pi][0] += l; perleAcc[pi][1] += n;
                for (var t : entTyp.entrySet()) a.typen.merge(t.getKey(), (double) t.getValue(), Double::sum);
                continue;
            }
            String[] q = ort.split(" ");
            String welt = ort.substring(0, ort.length() - q[q.length - 1].length() - q[q.length - 2].length() - 2);
            int cx = Integer.parseInt(q[q.length - 2]) >> 4, cz = Integer.parseInt(q[q.length - 1]) >> 4;
            List<SP> nah = new ArrayList<>();
            for (SP s : scanSp) if (s.welt().equals(welt) && Math.max(Math.abs(s.cx() - cx), Math.abs(s.cz() - cz)) <= sim) nah.add(s);
            if (nah.isEmpty()) {
                ohne.l += l; ohne.e += n;
                continue;
            }
            for (SP s : nah) {
                Acc a = accs.computeIfAbsent(s.id(), k -> new Acc());
                a.l += l / nah.size(); a.e += n / nah.size();
                for (var t : entTyp.entrySet()) a.typen.merge(t.getKey(), (double) t.getValue() / nah.size(), Double::sum);
            }
        }
        for (int i = 0; i < scanPerlen.size(); i++) {
            Perle pe = scanPerlen.get(i);
            Acc a = accs.get(pe.owner());
            a.perlen.add(new double[]{Math.round(pe.x()), Math.round(pe.y()), Math.round(pe.z()), perleAcc[i][0], perleAcc[i][1]});
            a.perlenWelt.add(pe.welt());
        }
        for (SP s : scanSp) accs.computeIfAbsent(s.id(), k -> new Acc());
        List<Map.Entry<UUID, Acc>> liste = new ArrayList<>(accs.entrySet());
        liste.sort((x, y) -> Double.compare(y.getValue().l, x.getValue().l));
        Json j = new Json().obj().kv("t", jetzt).kv("sim", sim);
        j.key("liste").arr();
        int cnt = 0;
        for (var en : liste) {
            if (cnt++ >= 40) break;
            Acc a = en.getValue();
            String name = online.get(en.getKey());
            boolean on = name != null;
            if (name == null) { name = Bukkit.getOfflinePlayer(en.getKey()).getName(); if (name == null) name = en.getKey().toString().substring(0, 8); }
            Map<String, Double> tp = new java.util.LinkedHashMap<>();
            a.typen.entrySet().stream().sorted((x, y) -> Double.compare(y.getValue(), x.getValue())).limit(4).forEach(x -> tp.put(x.getKey(), (double) Math.round(x.getValue())));
            j.obj().kv("n", name).kv("on", on).kv("l", Math.round(a.l * 10.0) / 10.0).kv("e", Math.round(a.e)).numMap("tp", tp);
            j.key("perlen").arr();
            for (int i = 0; i < a.perlen.size() && i < 6; i++) {
                double[] p = a.perlen.get(i);
                j.obj().kv("w", a.perlenWelt.get(i)).kv("x", p[0]).kv("y", p[1]).kv("z", p[2]).kv("l", Math.round(p[3] * 10.0) / 10.0).kv("e", Math.round(p[4])).endObj();
            }
            j.endArr().endObj();
        }
        j.endArr();
        j.key("ohne").obj().kv("l", Math.round(ohne.l * 10.0) / 10.0).kv("e", Math.round(ohne.e)).endObj();
        return j.endObj().toString();
    }

    private void scanSchritt() {
        long t0 = System.nanoTime();
        try {
            while (!scanChunks.isEmpty() && System.nanoTime() - t0 < BUDGET_NS) {
                Chunk c = scanChunks.poll();
                if (!c.isLoaded()) continue;
                String ort = c.getWorld().getName() + " " + (c.getX() * 16) + " " + (c.getZ() * 16);
                var tiles = c.getTileEntities(false);
                if (tiles.length > 0) {
                    int[] tc = new int[2];
                    for (var bs : tiles) { if (bs instanceof org.bukkit.block.Hopper) tc[1]++; else tc[0]++; }
                    scanTiles.put(ort, tc);
                }
                Entity[] es = c.getEntities();
                if (es.length == 0) continue;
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
                    if (e instanceof org.bukkit.entity.EnderPearl ep && scanPerlen.size() < 100) {
                        UUID o = ep.getOwnerUniqueId();
                        if (o != null) scanPerlen.add(new Perle(o, c.getWorld().getName(), c.getX(), c.getZ(), e.getX(), e.getY(), e.getZ()));
                    }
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
                try { spielerLastJson = spielerLastBauen(scanStart); } catch (Exception ex) { spielerLastJson = "null"; }
                try {
                    final String cj = chunksJsonBauen(scanStart);
                    schreiber.execute(() -> schreiben(datei.resolveSibling("chunks.json"), cj));
                } catch (Exception ex) { getLogger().warning("chunks.json: " + ex); }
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
