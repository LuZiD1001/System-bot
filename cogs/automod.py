"""
WakeSettings — AutoMod Cog
──────────────────────────────
Features:
  • Schimpfwort-Filter (konfigurierbare Wortliste)
  • Anti-Spam (zu viele Nachrichten in kurzer Zeit)
  • Anti-Mention-Spam (zu viele @Erwähnungen)
  • Anti-Link-Spam (Discord Invite-Links blocken)
  • Anti-Caps (zu viele Großbuchstaben)
  • Raid-Schutz (viele neue Joins in kurzer Zeit)
  • Auto-Warn → Auto-Mute → Auto-Ban bei Wiederholung
  • Vollständiges Logging aller AutoMod-Aktionen
  • /automod Konfigurationsbefehle (Staff)
"""

import discord
from discord.ext import commands, tasks
from discord import app_commands
import os, json, re, asyncio
from datetime import datetime, timezone, timedelta
from collections import defaultdict

# ─────────────────────────────────────────────
#  Config from .env
# ─────────────────────────────────────────────
GUILD_ID         = int(os.getenv("GUILD_ID", "0"))
LOG_CHANNEL_ID   = int(os.getenv("AUTOMOD_LOG_CHANNEL_ID", os.getenv("LOG_CHANNEL_ID", "0")))
MOD_ROLE_ID      = int(os.getenv("MOD_ROLE_ID", "0"))
MUTED_ROLE_ID    = int(os.getenv("MUTED_ROLE_ID", "0"))

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "automod.json")

# ─────────────────────────────────────────────
#  Default AutoMod Config
# ─────────────────────────────────────────────
DEFAULT_CONFIG = {
    "enabled": True,
    "spam_enabled": True,
    "spam_limit": 5,            # max Nachrichten
    "spam_interval": 5,         # in Sekunden
    "mention_limit": 5,         # max Mentions pro Nachricht
    "caps_enabled": True,
    "caps_min_length": 10,      # min. Zeichenanzahl bevor gecheckt wird
    "caps_percentage": 70,      # % Großbuchstaben bis zur Aktion
    "invite_filter": True,      # Discord Invite-Links blocken
    "link_filter": False,       # Alle Links blocken
    "badwords_enabled": True,
    "badwords": [
        "nigger", "nigga", "faggot", "retard", "hurensohn", "wichser",
        "scheiß", "fotze", "arschloch", "nazi", "heil", "kkk",
        "fick dich", "verpiss dich", "kill yourself", "kys"
    ],
    "raid_enabled": True,
    "raid_join_limit": 10,      # Joins in...
    "raid_join_interval": 10,   # ...Sekunden
    "exempt_roles": [],         # Rollen-IDs die ignoriert werden
    "exempt_channels": [],      # Channel-IDs die ignoriert werden
    "log_deletes": True,        # Gelöschte Nachrichten loggen
    "log_edits": True,          # Bearbeitete Nachrichten loggen
}

# ─────────────────────────────────────────────
#  Data Persistence
# ─────────────────────────────────────────────
def load_data() -> dict:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    if not os.path.exists(DATA_FILE):
        return {"config": DEFAULT_CONFIG.copy(), "warns": {}, "mutes": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Merge fehlende Keys aus Default
            for k, v in DEFAULT_CONFIG.items():
                data["config"].setdefault(k, v)
            data.setdefault("warns", {})
            data.setdefault("mutes", {})
            return data
    except Exception:
        return {"config": DEFAULT_CONFIG.copy(), "warns": {}, "mutes": {}}

def save_data(data: dict):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def get_config() -> dict:
    return load_data()["config"]

def add_warn(user_id: int, reason: str, moderator_id: int) -> int:
    data = load_data()
    uid  = str(user_id)
    data["warns"].setdefault(uid, [])
    data["warns"][uid].append({
        "reason":       reason,
        "moderator_id": moderator_id,
        "timestamp":    datetime.now(timezone.utc).isoformat(),
    })
    save_data(data)
    return len(data["warns"][uid])

def get_warns(user_id: int) -> list:
    data = load_data()
    return data["warns"].get(str(user_id), [])

def clear_warns(user_id: int):
    data = load_data()
    data["warns"].pop(str(user_id), None)
    save_data(data)

# ─────────────────────────────────────────────
#  Helper: Log to log channel
# ─────────────────────────────────────────────
async def send_log(bot: commands.Bot, embed: discord.Embed):
    if not LOG_CHANNEL_ID:
        return
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return
    ch = guild.get_channel(LOG_CHANNEL_ID)
    if ch:
        try:
            await ch.send(embed=embed)
        except Exception:
            pass

# ─────────────────────────────────────────────
#  Helper: Check if user/channel is exempt
# ─────────────────────────────────────────────
def is_exempt(member: discord.Member, channel_id: int, config: dict) -> bool:
    if member.guild_permissions.administrator:
        return True
    if MOD_ROLE_ID and any(r.id == MOD_ROLE_ID for r in member.roles):
        return True
    for role in member.roles:
        if role.id in config.get("exempt_roles", []):
            return True
    if channel_id in config.get("exempt_channels", []):
        return True
    return False

# ─────────────────────────────────────────────
#  Cog
# ─────────────────────────────────────────────
class AutoModCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Spam-Tracking: {user_id: [timestamp, ...]}
        self._message_cache: dict[int, list[float]] = defaultdict(list)
        # Raid-Tracking: [timestamp, ...]
        self._join_cache: list[float] = []
        # Cleanup loop
        self._cleanup_loop.start()

    def cog_unload(self):
        self._cleanup_loop.cancel()

    # ── Periodische Cache-Bereinigung ──────────
    @tasks.loop(minutes=5)
    async def _cleanup_loop(self):
        now = datetime.now(timezone.utc).timestamp()
        for uid in list(self._message_cache.keys()):
            self._message_cache[uid] = [t for t in self._message_cache[uid] if now - t < 60]
            if not self._message_cache[uid]:
                del self._message_cache[uid]
        self._join_cache = [t for t in self._join_cache if now - t < 60]

    # ─────────────────────────────────────────
    #  Mute / Unmute Helpers
    # ─────────────────────────────────────────
    async def mute_member(self, guild: discord.Guild, member: discord.Member,
                           reason: str, duration_minutes: int = 10):
        muted_role = guild.get_role(MUTED_ROLE_ID)
        if not muted_role:
            # Fallback: Discord Timeout nutzen
            try:
                until = discord.utils.utcnow() + timedelta(minutes=duration_minutes)
                await member.timeout(until, reason=reason)
            except discord.Forbidden:
                pass
            return

        try:
            await member.add_roles(muted_role, reason=reason)
            # Auto-Unmute nach duration_minutes
            async def auto_unmute():
                await asyncio.sleep(duration_minutes * 60)
                try:
                    await member.remove_roles(muted_role, reason="AutoMod: Mute abgelaufen")
                except Exception:
                    pass
            asyncio.create_task(auto_unmute())
        except discord.Forbidden:
            pass

    # ─────────────────────────────────────────
    #  AutoMod Aktion ausführen
    # ─────────────────────────────────────────
    async def punish(self, message: discord.Message, violation: str, reason: str):
        """Warn → Mute → Ban je nach Anzahl der Verwarnungen."""
        member  = message.author
        guild   = message.guild
        warn_count = add_warn(member.id, f"[AutoMod] {reason}", self.bot.user.id)

        embed = discord.Embed(color=0xFF4444)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="👤 User",      value=f"{member} (`{member.id}`)", inline=True)
        embed.add_field(name="📋 Verstoß",   value=violation, inline=True)
        embed.add_field(name="📝 Grund",     value=reason, inline=False)
        embed.add_field(name="⚠️ Verwarnungen", value=f"`{warn_count}`", inline=True)
        embed.set_footer(text=".gg/wakesettings  •  AutoMod")
        embed.timestamp = discord.utils.utcnow()

        # Nachricht löschen
        try:
            await message.delete()
        except (discord.Forbidden, discord.NotFound):
            pass

        if warn_count == 1:
            embed.title = "⚠️ AutoMod — Verwarnung"
            # DM an User
            try:
                dm = discord.Embed(
                    title="⚠️ Du wurdest verwarnt — WakeSettings",
                    description=(
                        f"**Verstoß:** {violation}\n"
                        f"**Grund:** {reason}\n\n"
                        f"Bitte halte dich an die Serverregeln!"
                    ),
                    color=0xFF9900,
                )
                dm.set_footer(text=".gg/wakesettings")
                await member.send(embed=dm)
            except (discord.Forbidden, discord.HTTPException):
                pass

        elif warn_count == 2:
            embed.title = "🔇 AutoMod — Mute (10 Min)"
            await self.mute_member(guild, member, f"AutoMod: 2. Verwarnung — {reason}", duration_minutes=10)
            try:
                dm = discord.Embed(
                    title="🔇 Du wurdest gemutet — WakeSettings",
                    description=(
                        f"**Verstoß:** {violation}\n"
                        f"**Grund:** {reason}\n\n"
                        f"Du wurdest für **10 Minuten** gemutet.\n"
                        f"Dies ist deine 2. Verwarnung."
                    ),
                    color=0xFF4444,
                )
                dm.set_footer(text=".gg/wakesettings")
                await member.send(embed=dm)
            except (discord.Forbidden, discord.HTTPException):
                pass

        elif warn_count == 3:
            embed.title = "🔇 AutoMod — Mute (1 Stunde)"
            await self.mute_member(guild, member, f"AutoMod: 3. Verwarnung — {reason}", duration_minutes=60)
            try:
                dm = discord.Embed(
                    title="🔇 Du wurdest gemutet — WakeSettings",
                    description=(
                        f"**Verstoß:** {violation}\n"
                        f"**Grund:** {reason}\n\n"
                        f"Du wurdest für **1 Stunde** gemutet.\n"
                        f"Dies ist deine 3. Verwarnung. Nächste Stufe: **Ban**."
                    ),
                    color=0xFF4444,
                )
                dm.set_footer(text=".gg/wakesettings")
                await member.send(embed=dm)
            except (discord.Forbidden, discord.HTTPException):
                pass

        else:
            embed.title = "🔨 AutoMod — Ban"
            try:
                dm = discord.Embed(
                    title="🔨 Du wurdest gebannt — WakeSettings",
                    description=(
                        f"**Verstoß:** {violation}\n"
                        f"**Grund:** {reason}\n\n"
                        f"Du wurdest wegen wiederholter Regelverstöße gebannt."
                    ),
                    color=0x8B0000,
                )
                dm.set_footer(text=".gg/wakesettings")
                await member.send(embed=dm)
            except (discord.Forbidden, discord.HTTPException):
                pass
            try:
                await guild.ban(member, reason=f"AutoMod: {warn_count}. Verwarnung — {reason}", delete_message_days=1)
            except discord.Forbidden:
                pass

        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  on_message — Haupt-Filter
    # ─────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if message.guild.id != GUILD_ID:
            return

        cfg    = get_config()
        member = message.author

        if not cfg.get("enabled"):
            return
        if is_exempt(member, message.channel.id, cfg):
            return

        content = message.content or ""
        now     = datetime.now(timezone.utc).timestamp()

        # ── 1. Schimpfwort-Filter ───────────────
        if cfg.get("badwords_enabled"):
            lower = content.lower()
            for word in cfg.get("badwords", []):
                pattern = re.compile(re.escape(word.lower()), re.IGNORECASE)
                if pattern.search(lower):
                    await self.punish(message, "🤬 Schimpfwort/Beleidigung", f'Verbotenes Wort: `{word}`')
                    return

        # ── 2. Anti-Invite-Link ─────────────────
        if cfg.get("invite_filter"):
            invite_pattern = re.compile(
                r"(discord\.gg/|discord\.com/invite/|discordapp\.com/invite/)[a-zA-Z0-9\-_]+",
                re.IGNORECASE
            )
            if invite_pattern.search(content):
                await self.punish(message, "🔗 Discord-Invite-Link", "Invite-Links sind nicht erlaubt")
                return

        # ── 3. Anti-Link ────────────────────────
        if cfg.get("link_filter"):
            link_pattern = re.compile(r"https?://[^\s]+", re.IGNORECASE)
            if link_pattern.search(content):
                await self.punish(message, "🔗 Unerlaubter Link", "Links sind in diesem Channel nicht erlaubt")
                return

        # ── 4. Anti-Caps ────────────────────────
        if cfg.get("caps_enabled") and len(content) >= cfg.get("caps_min_length", 10):
            letters = [c for c in content if c.isalpha()]
            if letters:
                caps_pct = sum(1 for c in letters if c.isupper()) / len(letters) * 100
                if caps_pct >= cfg.get("caps_percentage", 70):
                    await self.punish(message, "🔠 Zu viele Großbuchstaben", f"{caps_pct:.0f}% Großbuchstaben")
                    return

        # ── 5. Anti-Mention-Spam ────────────────
        mention_count = len(message.mentions) + len(message.role_mentions)
        if mention_count >= cfg.get("mention_limit", 5):
            await self.punish(message, "📢 Mention-Spam", f"{mention_count} Erwähnungen in einer Nachricht")
            return

        # ── 6. Anti-Spam (Nachrichten-Frequenz) ─
        if cfg.get("spam_enabled"):
            self._message_cache[member.id].append(now)
            limit    = cfg.get("spam_limit", 5)
            interval = cfg.get("spam_interval", 5)
            recent   = [t for t in self._message_cache[member.id] if now - t <= interval]
            self._message_cache[member.id] = recent
            if len(recent) >= limit:
                self._message_cache[member.id] = []  # Reset nach Aktion
                await self.punish(message, "💬 Nachrichten-Spam", f"{len(recent)} Nachrichten in {interval}s")
                return

    # ─────────────────────────────────────────
    #  on_message_edit — Log
    # ─────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild:
            return
        if before.guild.id != GUILD_ID:
            return
        cfg = get_config()
        if not cfg.get("log_edits"):
            return
        if before.content == after.content:
            return

        embed = discord.Embed(
            title="✏️ Nachricht bearbeitet",
            color=0xF0A500,
        )
        embed.add_field(name="👤 User", value=f"{before.author.mention} (`{before.author.id}`)", inline=False)
        embed.add_field(name="📍 Channel", value=after.channel.mention, inline=True)
        embed.add_field(name="🔗 Nachricht", value=f"[Springen]({after.jump_url})", inline=True)
        embed.add_field(
            name="📝 Vorher",
            value=before.content[:500] if before.content else "*Kein Text*",
            inline=False,
        )
        embed.add_field(
            name="📝 Nachher",
            value=after.content[:500] if after.content else "*Kein Text*",
            inline=False,
        )
        embed.set_thumbnail(url=before.author.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Message Log")
        embed.timestamp = discord.utils.utcnow()
        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  on_message_delete — Log
    # ─────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if message.guild.id != GUILD_ID:
            return
        cfg = get_config()
        if not cfg.get("log_deletes"):
            return

        embed = discord.Embed(
            title="🗑️ Nachricht gelöscht",
            color=0xFF4444,
        )
        embed.add_field(name="👤 User", value=f"{message.author.mention} (`{message.author.id}`)", inline=False)
        embed.add_field(name="📍 Channel", value=message.channel.mention, inline=True)
        embed.add_field(
            name="📝 Inhalt",
            value=message.content[:1000] if message.content else "*Kein Text / nur Anhang*",
            inline=False,
        )
        if message.attachments:
            embed.add_field(
                name="📎 Anhänge",
                value="\n".join(a.filename for a in message.attachments),
                inline=False,
            )
        embed.set_thumbnail(url=message.author.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Message Log")
        embed.timestamp = discord.utils.utcnow()
        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  on_member_join — Raid-Schutz
    # ─────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.guild.id != GUILD_ID:
            return
        cfg = get_config()
        if not cfg.get("raid_enabled"):
            return

        now      = datetime.now(timezone.utc).timestamp()
        interval = cfg.get("raid_join_interval", 10)
        limit    = cfg.get("raid_join_limit", 10)

        self._join_cache.append(now)
        recent = [t for t in self._join_cache if now - t <= interval]
        self._join_cache = recent

        if len(recent) >= limit:
            guild = member.guild
            embed = discord.Embed(
                title="🚨 RAID ERKANNT — Automatische Schutzmaßnahme",
                description=(
                    f"**{len(recent)} Joins** innerhalb von **{interval} Sekunden** erkannt!\n\n"
                    "⚠️ Admins: Überprüft die neuen Mitglieder!\n"
                    f"Letzter Join: {member.mention} (`{member.id}`)"
                ),
                color=0x8B0000,
            )
            embed.set_footer(text=".gg/wakesettings  •  Raid-Schutz")
            embed.timestamp = discord.utils.utcnow()
            await send_log(self.bot, embed)

            # Channel-Cache leeren damit keine Spam-Alerts
            self._join_cache = []

    # ─────────────────────────────────────────
    #  on_member_remove / ban / unban — Log
    # ─────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        if member.guild.id != GUILD_ID:
            return
        embed = discord.Embed(title="👋 Member verlassen", color=0x95A5A6)
        embed.add_field(name="User", value=f"{member} (`{member.id}`)", inline=False)
        embed.add_field(name="Account erstellt", value=f"<t:{int(member.created_at.timestamp())}:R>", inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Member Log")
        embed.timestamp = discord.utils.utcnow()
        await send_log(self.bot, embed)

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        if guild.id != GUILD_ID:
            return
        embed = discord.Embed(title="🔨 Member gebannt", color=0x8B0000)
        embed.add_field(name="User", value=f"{user} (`{user.id}`)", inline=False)
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Mod Log")
        embed.timestamp = discord.utils.utcnow()
        await send_log(self.bot, embed)

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        if guild.id != GUILD_ID:
            return
        embed = discord.Embed(title="✅ Member entbannt", color=0x2ECC71)
        embed.add_field(name="User", value=f"{user} (`{user.id}`)", inline=False)
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Mod Log")
        embed.timestamp = discord.utils.utcnow()
        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  /automod group
    # ─────────────────────────────────────────
    automod_group = app_commands.Group(name="automod", description="AutoMod-Einstellungen verwalten (Admin)")

    @automod_group.command(name="status", description="Zeigt den aktuellen AutoMod-Status.")
    @app_commands.checks.has_permissions(administrator=True)
    async def automod_status(self, interaction: discord.Interaction):
        cfg = get_config()
        status = lambda b: "✅ Aktiv" if b else "❌ Deaktiviert"

        embed = discord.Embed(
            title="🛡️ AutoMod — Status",
            description=f"Gesamt: {status(cfg['enabled'])}",
            color=0x7B2FBE,
        )
        embed.add_field(name="💬 Anti-Spam",          value=f"{status(cfg['spam_enabled'])}\n`{cfg['spam_limit']}` Msgs / `{cfg['spam_interval']}s`", inline=True)
        embed.add_field(name="🔠 Anti-Caps",           value=f"{status(cfg['caps_enabled'])}\nAb `{cfg['caps_percentage']}`% Großbuchstaben", inline=True)
        embed.add_field(name="🔗 Invite-Filter",       value=status(cfg['invite_filter']), inline=True)
        embed.add_field(name="🔗 Link-Filter",         value=status(cfg['link_filter']), inline=True)
        embed.add_field(name="🤬 Schimpfwort-Filter",  value=f"{status(cfg['badwords_enabled'])}\n`{len(cfg['badwords'])}` Wörter", inline=True)
        embed.add_field(name="🚨 Raid-Schutz",         value=f"{status(cfg['raid_enabled'])}\n`{cfg['raid_join_limit']}` Joins / `{cfg['raid_join_interval']}s`", inline=True)
        embed.add_field(name="✏️ Edit-Log",            value=status(cfg['log_edits']), inline=True)
        embed.add_field(name="🗑️ Delete-Log",          value=status(cfg['log_deletes']), inline=True)
        embed.set_footer(text=".gg/wakesettings  •  AutoMod Config")
        embed.timestamp = discord.utils.utcnow()
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @automod_group.command(name="toggle", description="AutoMod ein- oder ausschalten.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(feature="Welches Feature? (spam/caps/invites/links/badwords/raid/editlog/deletelog/all)")
    async def automod_toggle(self, interaction: discord.Interaction, feature: str):
        data = load_data()
        cfg  = data["config"]
        feature = feature.lower().strip()

        toggle_map = {
            "all":       "enabled",
            "spam":      "spam_enabled",
            "caps":      "caps_enabled",
            "invites":   "invite_filter",
            "links":     "link_filter",
            "badwords":  "badwords_enabled",
            "raid":      "raid_enabled",
            "editlog":   "log_edits",
            "deletelog": "log_deletes",
        }

        if feature not in toggle_map:
            keys = ", ".join(f"`{k}`" for k in toggle_map)
            await interaction.response.send_message(
                f"❌ Unbekanntes Feature. Verfügbar: {keys}", ephemeral=True
            )
            return

        key = toggle_map[feature]
        cfg[key] = not cfg[key]
        save_data(data)

        state = "✅ Aktiviert" if cfg[key] else "❌ Deaktiviert"
        await interaction.response.send_message(
            f"**{feature.capitalize()}** ist jetzt **{state}**.", ephemeral=True
        )

        log = discord.Embed(title="⚙️ AutoMod Konfiguration geändert", color=0x7B2FBE)
        log.add_field(name="Feature",  value=feature, inline=True)
        log.add_field(name="Status",   value=state, inline=True)
        log.add_field(name="Geändert von", value=f"{interaction.user} (`{interaction.user.id}`)", inline=False)
        log.timestamp = discord.utils.utcnow()
        await send_log(self.bot, log)

    @automod_group.command(name="addword", description="Fügt ein Wort zur Blacklist hinzu.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(word="Das zu blockierende Wort")
    async def automod_addword(self, interaction: discord.Interaction, word: str):
        data = load_data()
        word = word.lower().strip()
        if word in data["config"]["badwords"]:
            await interaction.response.send_message(f"⚠️ `{word}` ist bereits auf der Blacklist.", ephemeral=True)
            return
        data["config"]["badwords"].append(word)
        save_data(data)
        await interaction.response.send_message(f"✅ `{word}` zur Wort-Blacklist hinzugefügt.", ephemeral=True)

    @automod_group.command(name="removeword", description="Entfernt ein Wort von der Blacklist.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(word="Das zu entfernende Wort")
    async def automod_removeword(self, interaction: discord.Interaction, word: str):
        data = load_data()
        word = word.lower().strip()
        if word not in data["config"]["badwords"]:
            await interaction.response.send_message(f"⚠️ `{word}` ist nicht auf der Blacklist.", ephemeral=True)
            return
        data["config"]["badwords"].remove(word)
        save_data(data)
        await interaction.response.send_message(f"✅ `{word}` von der Blacklist entfernt.", ephemeral=True)

    @automod_group.command(name="wordlist", description="Zeigt alle gesperrten Wörter.")
    @app_commands.checks.has_permissions(administrator=True)
    async def automod_wordlist(self, interaction: discord.Interaction):
        cfg   = get_config()
        words = cfg.get("badwords", [])
        if not words:
            await interaction.response.send_message("📋 Die Blacklist ist leer.", ephemeral=True)
            return
        chunks = [words[i:i+20] for i in range(0, len(words), 20)]
        embed = discord.Embed(
            title=f"🤬 Wort-Blacklist ({len(words)} Einträge)",
            description="\n".join(f"`{w}`" for w in chunks[0]),
            color=0x7B2FBE,
        )
        embed.set_footer(text=".gg/wakesettings  •  AutoMod")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @automod_group.command(name="spamconfig", description="Spam-Schwellenwert anpassen.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(limit="Max. Nachrichten", interval="In wie vielen Sekunden?")
    async def automod_spamconfig(self, interaction: discord.Interaction, limit: int, interval: int):
        if limit < 2 or interval < 1:
            await interaction.response.send_message("❌ Limit mind. 2, Interval mind. 1 Sekunde.", ephemeral=True)
            return
        data = load_data()
        data["config"]["spam_limit"]    = limit
        data["config"]["spam_interval"] = interval
        save_data(data)
        await interaction.response.send_message(
            f"✅ Spam-Config: `{limit}` Nachrichten in `{interval}` Sekunden.", ephemeral=True
        )

    @automod_group.command(name="exemptchannel", description="Channel vom AutoMod ausnehmen / wiederherstellen.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(channel="Der Channel")
    async def automod_exemptchannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        data = load_data()
        exempts = data["config"].setdefault("exempt_channels", [])
        if channel.id in exempts:
            exempts.remove(channel.id)
            msg = f"✅ {channel.mention} wird wieder vom AutoMod überwacht."
        else:
            exempts.append(channel.id)
            msg = f"✅ {channel.mention} ist jetzt vom AutoMod ausgenommen."
        save_data(data)
        await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(AutoModCog(bot))
