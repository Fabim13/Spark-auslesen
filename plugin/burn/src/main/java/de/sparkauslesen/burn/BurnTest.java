package de.sparkauslesen.burn;

import org.bukkit.Bukkit;
import org.bukkit.plugin.java.JavaPlugin;

/** Test-Plugin nur fuer die CI: verbrennt in jedem Tick ca. 8 ms Rechenzeit, damit der Agent sie einem Plugin zuordnen muss. */
public final class BurnTest extends JavaPlugin {
    static volatile double senke;

    @Override
    public void onEnable() {
        Bukkit.getScheduler().runTaskTimer(this, this::burn, 40L, 1L);
    }

    void burn() {
        long ende = System.nanoTime() + 8_000_000L;
        double x = 1;
        while (System.nanoTime() < ende) {
            for (int i = 0; i < 200; i++) x += Math.sqrt(x + i);
        }
        senke = x;
    }
}
