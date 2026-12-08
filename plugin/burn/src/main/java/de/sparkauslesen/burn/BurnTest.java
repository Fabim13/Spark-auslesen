package de.sparkauslesen.burn;

import org.bukkit.Bukkit;
import org.bukkit.plugin.java.JavaPlugin;

/** Test-Plugin nur fuer die CI: verbrennt in jedem Tick ca. 8 ms Rechenzeit, damit der Agent sie einem Plugin zuordnen muss. */
public final class BurnTest extends JavaPlugin {
    static volatile double senke;
    private int zaehler;

    @Override
    public void onEnable() {
        Bukkit.getScheduler().runTaskTimer(this, this::burn, 40L, 1L);
    }

    void burn() {
        // Alle 30 Minuten (nach der Uhr) 3 Minuten lang Lag: Ticks von ca. 80 ms -> TPS faellt auf etwa 12
        long minute = (System.currentTimeMillis() / 60000L) % 30L;
        long ende = System.nanoTime() + (!Boolean.getBoolean("burn.keinlag") && minute >= 20 && minute <= 22 ? 80_000_000L : 8_000_000L);
        // Nur fuer den Test der "langsamsten Ticks": alle 200 Ticks (ca. 10 s) ein einzelner Tick von ca. 150 ms
        if (Boolean.getBoolean("burn.spike") && ++zaehler % 200 == 0) ende = System.nanoTime() + 150_000_000L;
        double x = 1;
        while (System.nanoTime() < ende) {
            for (int i = 0; i < 200; i++) x += Math.sqrt(x + i);
        }
        senke = x;
    }
}
