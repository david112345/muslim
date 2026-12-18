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
 * player says "Bismillah" and tells the data pack through the isl.bism scoreboard.
 * It also keeps "#plugin isl.bism" topped up, so the data pack only enforces the Bismillah rule
 * while this plugin is actually running.
 */
public final class IslamChat extends JavaPlugin implements Listener {
    static final String OBJECTIVE = "isl.bism";
    static final int WINDOW = 600;      // ticks: say it, then you have 30 s to start eating
    static final int HEARTBEAT = 40;    // the data pack counts this down every tick
    // bismillah, bismallah, bismilah, bsmllah, b i s m i l l a h, "bismillahi awwalahu..."; Arabic بسم الله
    static final Pattern LATIN = Pattern.compile("b[iy]?sm[iae]?ll?ah?");
    static final Pattern ARABIC = Pattern.compile("بسم\\s*[ا]?لله");

    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(this, this);
        Bukkit.getScheduler().runTaskTimer(this, () -> setScore("#plugin", HEARTBEAT), 1L, 20L);
        getLogger().info("Listening for Bismillah in chat (scoreboard " + OBJECTIVE + ").");
    }

    static boolean saysBismillah(String message) {
        if (ARABIC.matcher(message).find()) return true;
        String s = Normalizer.normalize(message, Normalizer.Form.NFD).toLowerCase().replaceAll("[^a-z]", "");
        return LATIN.matcher(s).find();
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onChat(AsyncChatEvent event) {
        String text = PlainTextComponentSerializer.plainText().serialize(event.message());
        if (!saysBismillah(text)) return;
        String name = event.getPlayer().getName();
        Bukkit.getScheduler().runTask(this, () -> setScore(name, WINDOW));
    }

    private void setScore(String entry, int value) {
        var manager = Bukkit.getScoreboardManager();
        if (manager == null) return;
        Objective objective = manager.getMainScoreboard().getObjective(OBJECTIVE);
        if (objective != null) objective.getScore(entry).setScore(value);
    }
}
