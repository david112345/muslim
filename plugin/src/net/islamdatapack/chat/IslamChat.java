package net.islamdatapack.chat;

import io.papermc.paper.event.player.AsyncChatEvent;
import java.text.Normalizer;
import java.util.regex.Pattern;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.Bukkit;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scoreboard.Objective;

/**
 * Companion plugin for the Islam Datapack: data packs can't read chat, so this one notices when a
 * player says "Bismillah" or "Alhamdulillah" and tells the data pack through the isl.bism / isl.hamd scoreboards.
 * It also keeps "#plugin isl.bism" topped up, so the data pack only enforces the Bismillah rule
 * while this plugin is actually running.
 */
public final class IslamChat extends JavaPlugin implements Listener {
    static final String OBJECTIVE = "isl.bism";
    static final String HAMD_OBJECTIVE = "isl.hamd";
    static final int WINDOW = 600;      // ticks: say it, then you have 30 s to start eating
    static final int HEARTBEAT = 40;    // the data pack counts this down every tick
    // bismillah, bismallah, bismilah, bsmllah, b i s m i l l a h, "bismillahi awwalahu..."; Arabic بسم الله
    static final Pattern LATIN = Pattern.compile("b[iy]?sm[iae]?ll?ah?");
    static final Pattern ARABIC = Pattern.compile("بسم\\s*[ا]?لله");
    // alhamdulillah, alhamdulilah, hamdulillah, alhamdolillah, elhamdulillah; Arabic الحمد لله
    static final Pattern HAMD_LATIN = Pattern.compile("h[ae]?md[ueo]?ll?[iy]?ll?ah?");
    static final Pattern HAMD_ARABIC = Pattern.compile("الحمد\\s*لله");

    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(this, this);
        Bukkit.getScheduler().runTaskTimer(this, () -> setScore(OBJECTIVE, "#plugin", HEARTBEAT), 1L, 20L);
        getLogger().info("Listening for Bismillah and Alhamdulillah in chat.");
    }

    static String latin(String message) {
        return Normalizer.normalize(message, Normalizer.Form.NFD).toLowerCase().replaceAll("[^a-z]", "");
    }

    static boolean saysBismillah(String message) {
        return ARABIC.matcher(message).find() || LATIN.matcher(latin(message)).find();
    }

    static boolean saysAlhamdulillah(String message) {
        return HAMD_ARABIC.matcher(message).find() || HAMD_LATIN.matcher(latin(message)).find();
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onChat(AsyncChatEvent event) {
        String text = PlainTextComponentSerializer.plainText().serialize(event.message());
        boolean bism = saysBismillah(text), hamd = saysAlhamdulillah(text);
        if (!bism && !hamd) return;
        String name = event.getPlayer().getName();
        Bukkit.getScheduler().runTask(this, () -> {
            if (bism) setScore(OBJECTIVE, name, WINDOW);
            if (hamd) setScore(HAMD_OBJECTIVE, name, 1);
        });
    }

    private void setScore(String objectiveName, String entry, int value) {
        var manager = Bukkit.getScoreboardManager();
        if (manager == null) return;
        Objective objective = manager.getMainScoreboard().getObjective(objectiveName);
        if (objective != null) objective.getScore(entry).setScore(value);
    }
}
