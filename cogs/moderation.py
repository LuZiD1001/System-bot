"""
WakeSettings — Moderation Cog
──────────────────────────────
Features:
  • /warn         — User verwarnen
  • /warns        — Verwarnungen eines Users anzeigen
  • /clearwarns   — Verwarnungen löschen
  • /mute         — User muten (Timeout oder Muted-Rolle)
  • /unmute       — User entmuten
  • /kick         — User kicken
  • /ban          — User bannen
  • /unban        — User entbannen
  • /purge        — Nachrichten löschen (bulk)
  • /slowmode     — Slowmode für Channel setzen
  • /lockdown     — Channel/Server sperren
  • /unlock       — Channel/Server entsperren
  • /userinfo     — Detaillierte User-Infos
  • /serverinfo   — Server-Infos
"""

import discord
from discord.ext import commands
from discord import app_commands
import os, json, asyncio
from datetime import datetime, timezone, timedelta

# ─────────────────────────────────────────────
#  Config from .env
# ─────────────────────────────────────────────
GUILD_ID       = int(os.getenv("GUILD_ID", "0"))
LOG_CHANNEL_ID = int(os.getenv("AUTOMOD_LOG_CHANNEL_ID", os.getenv("LOG_CHANNEL_ID", "0")))
MOD_ROLE_ID    = int(os.getenv("MOD_ROLE_ID", "0"))
MUTED_ROLE_ID  = int(os.getenv("MUTED_ROLE_ID", "0"))

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "automod.json")

# ─────────────────────────────────────────────
#  Data Helpers (shared mit automod.py)
# ─────────────────────────────────────────────
def load_data() -> dict:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    if not os.path.exists(DATA_FILE):
        return {"config": {}, "warns": {}, "mutes": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"config": {}, "warns": {}, "mutes": {}}

def save_data(data: dict):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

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
#  Helper: Log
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

def is_mod(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if MOD_ROLE_ID and any(r.id == MOD_ROLE_ID for r in member.roles):
        return True
    if member.guild_permissions.manage_messages:
        return True
    return False

# ─────────────────────────────────────────────
#  Cog
# ─────────────────────────────────────────────
class ModerationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ─────────────────────────────────────────
    #  /warn
    # ─────────────────────────────────────────
    @app_commands.command(name="warn", description="Verwarnt einen User.")
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.describe(member="Der zu verwarnende User", reason="Grund der Verwarnung")
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str = "Kein Grund angegeben"):
        if member.bot:
            await interaction.response.send_message("❌ Bots können nicht verwarnt werden.", ephemeral=True)
            return
        if member.id == interaction.user.id:
            await interaction.response.send_message("❌ Du kannst dich nicht selbst verwarnen.", ephemeral=True)
            return

        warn_count = add_warn(member.id, reason, interaction.user.id)

        embed = discord.Embed(
            title="⚠️ User verwarnt",
            color=0xFF9900,
        )
        embed.add_field(name="👤 User",            value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="📝 Grund",           value=reason, inline=False)
        embed.add_field(name="⚠️ Verwarnungen",    value=f"`{warn_count}` gesamt", inline=True)
        embed.add_field(name="🛡️ Moderator",       value=interaction.user.mention, inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Moderation")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)

        # DM an User
        try:
            dm = discord.Embed(
                title="⚠️ Du wurdest verwarnt — WakeSettings",
                description=f"**Grund:** {reason}\n**Verwarnungen gesamt:** `{warn_count}`",
                color=0xFF9900,
            )
            dm.set_footer(text=".gg/wakesettings")
            await member.send(embed=dm)
        except (discord.Forbidden, discord.HTTPException):
            pass

        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  /warns
    # ─────────────────────────────────────────
    @app_commands.command(name="warns", description="Zeigt die Verwarnungen eines Users.")
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.describe(member="Der User")
    async def warns(self, interaction: discord.Interaction, member: discord.Member):
        warns_list = get_warns(member.id)

        embed = discord.Embed(
            title=f"📋 Verwarnungen — {member.display_name}",
            color=0x7B2FBE,
        )
        embed.set_thumbnail(url=member.display_avatar.url)

        if not warns_list:
            embed.description = "✅ Dieser User hat keine Verwarnungen."
        else:
            for i, w in enumerate(warns_list, 1):
                ts = datetime.fromisoformat(w["timestamp"])
                mod = interaction.guild.get_member(w["moderator_id"])
                mod_name = str(mod) if mod else f"ID: {w['moderator_id']}"
                embed.add_field(
                    name=f"#{i} — <t:{int(ts.timestamp())}:d>",
                    value=f"**Grund:** {w['reason']}\n**Von:** {mod_name}",
                    inline=False,
                )

        embed.set_footer(text=f".gg/wakesettings  •  {len(warns_list)} Verwarnungen")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ─────────────────────────────────────────
    #  /clearwarns
    # ─────────────────────────────────────────
    @app_commands.command(name="clearwarns", description="Löscht alle Verwarnungen eines Users.")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(member="Der User")
    async def clearwarns(self, interaction: discord.Interaction, member: discord.Member):
        count = len(get_warns(member.id))
        if count == 0:
            await interaction.response.send_message(f"⚠️ {member.mention} hat keine Verwarnungen.", ephemeral=True)
            return
        clear_warns(member.id)
        await interaction.response.send_message(
            f"✅ **{count}** Verwarnung(en) von {member.mention} gelöscht.", ephemeral=True
        )

        log = discord.Embed(title="🗑️ Verwarnungen gelöscht", color=0x7B2FBE)
        log.add_field(name="User",     value=f"{member} (`{member.id}`)", inline=True)
        log.add_field(name="Gelöscht", value=f"`{count}` Verwarnungen", inline=True)
        log.add_field(name="Von",      value=f"{interaction.user} (`{interaction.user.id}`)", inline=False)
        log.timestamp = discord.utils.utcnow()
        await send_log(self.bot, log)

    # ─────────────────────────────────────────
    #  /mute
    # ─────────────────────────────────────────
    @app_commands.command(name="mute", description="Mutet einen User.")
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.describe(
        member="Der zu mutende User",
        duration="Dauer in Minuten (Standard: 10)",
        reason="Grund"
    )
    async def mute(self, interaction: discord.Interaction,
                   member: discord.Member, duration: int = 10, reason: str = "Kein Grund angegeben"):
        if member.bot:
            await interaction.response.send_message("❌ Bots können nicht gemutet werden.", ephemeral=True)
            return

        muted_role = interaction.guild.get_role(MUTED_ROLE_ID)

        if muted_role:
            if muted_role in member.roles:
                await interaction.response.send_message(f"⚠️ {member.mention} ist bereits gemutet.", ephemeral=True)
                return
            try:
                await member.add_roles(muted_role, reason=f"Mute von {interaction.user}: {reason}")
            except discord.Forbidden:
                await interaction.response.send_message("❌ Keine Berechtigung zum Muten.", ephemeral=True)
                return
        else:
            # Discord Timeout Fallback
            try:
                until = discord.utils.utcnow() + timedelta(minutes=duration)
                await member.timeout(until, reason=f"Mute von {interaction.user}: {reason}")
            except discord.Forbidden:
                await interaction.response.send_message("❌ Keine Berechtigung zum Muten.", ephemeral=True)
                return

        embed = discord.Embed(title="🔇 User gemutet", color=0xFF4444)
        embed.add_field(name="👤 User",       value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="⏱️ Dauer",      value=f"`{duration}` Minuten", inline=True)
        embed.add_field(name="📝 Grund",      value=reason, inline=False)
        embed.add_field(name="🛡️ Moderator",  value=interaction.user.mention, inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Moderation")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)

        try:
            dm = discord.Embed(
                title="🔇 Du wurdest gemutet — WakeSettings",
                description=f"**Dauer:** {duration} Minuten\n**Grund:** {reason}",
                color=0xFF4444,
            )
            dm.set_footer(text=".gg/wakesettings")
            await member.send(embed=dm)
        except (discord.Forbidden, discord.HTTPException):
            pass

        await send_log(self.bot, embed)

        # Auto-Unmute wenn Muted-Rolle benutzt wird
        if muted_role:
            async def auto_unmute():
                await asyncio.sleep(duration * 60)
                try:
                    if muted_role in member.roles:
                        await member.remove_roles(muted_role, reason="Mute-Dauer abgelaufen")
                except Exception:
                    pass
            asyncio.create_task(auto_unmute())

    # ─────────────────────────────────────────
    #  /unmute
    # ─────────────────────────────────────────
    @app_commands.command(name="unmute", description="Entmutet einen User.")
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.describe(member="Der zu entmutende User", reason="Grund")
    async def unmute(self, interaction: discord.Interaction,
                     member: discord.Member, reason: str = "Kein Grund angegeben"):
        muted_role = interaction.guild.get_role(MUTED_ROLE_ID)

        if muted_role and muted_role in member.roles:
            await member.remove_roles(muted_role, reason=f"Unmute von {interaction.user}: {reason}")
        elif member.is_timed_out():
            await member.timeout(None, reason=f"Unmute von {interaction.user}: {reason}")
        else:
            await interaction.response.send_message(f"⚠️ {member.mention} ist nicht gemutet.", ephemeral=True)
            return

        embed = discord.Embed(
            description=f"✅ {member.mention} wurde entmutet. **Grund:** {reason}",
            color=0x2ECC71,
        )
        await interaction.response.send_message(embed=embed)
        await send_log(self.bot, discord.Embed(
            title="🔊 User entmutet",
            description=f"**User:** {member}\n**Grund:** {reason}\n**Von:** {interaction.user}",
            color=0x2ECC71,
        ))

    # ─────────────────────────────────────────
    #  /kick
    # ─────────────────────────────────────────
    @app_commands.command(name="kick", description="Kickt einen User vom Server.")
    @app_commands.checks.has_permissions(kick_members=True)
    @app_commands.describe(member="Der zu kickende User", reason="Grund")
    async def kick(self, interaction: discord.Interaction,
                   member: discord.Member, reason: str = "Kein Grund angegeben"):
        if member.top_role >= interaction.user.top_role and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Du kannst keinen User mit gleicher/höherer Rolle kicken.", ephemeral=True)
            return

        try:
            dm = discord.Embed(
                title="👢 Du wurdest gekickt — WakeSettings",
                description=f"**Grund:** {reason}",
                color=0xFF9900,
            )
            dm.set_footer(text=".gg/wakesettings")
            await member.send(embed=dm)
        except (discord.Forbidden, discord.HTTPException):
            pass

        try:
            await member.kick(reason=f"Kick von {interaction.user}: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung zum Kicken.", ephemeral=True)
            return

        embed = discord.Embed(title="👢 User gekickt", color=0xFF9900)
        embed.add_field(name="👤 User",       value=f"{member} (`{member.id}`)", inline=False)
        embed.add_field(name="📝 Grund",      value=reason, inline=False)
        embed.add_field(name="🛡️ Moderator",  value=f"{interaction.user} (`{interaction.user.id}`)", inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Moderation")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)
        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  /ban
    # ─────────────────────────────────────────
    @app_commands.command(name="ban", description="Bannt einen User vom Server.")
    @app_commands.checks.has_permissions(ban_members=True)
    @app_commands.describe(
        member="Der zu bannende User",
        reason="Grund",
        delete_days="Nachrichten der letzten X Tage löschen (0-7)"
    )
    async def ban(self, interaction: discord.Interaction,
                  member: discord.Member, reason: str = "Kein Grund angegeben", delete_days: int = 1):
        if member.top_role >= interaction.user.top_role and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Du kannst keinen User mit gleicher/höherer Rolle bannen.", ephemeral=True)
            return

        delete_days = max(0, min(7, delete_days))

        try:
            dm = discord.Embed(
                title="🔨 Du wurdest gebannt — WakeSettings",
                description=f"**Grund:** {reason}\n\nWenn du denkst, dass dies ein Fehler ist, wende dich an einen Admin.",
                color=0x8B0000,
            )
            dm.set_footer(text=".gg/wakesettings")
            await member.send(embed=dm)
        except (discord.Forbidden, discord.HTTPException):
            pass

        try:
            await member.ban(reason=f"Ban von {interaction.user}: {reason}", delete_message_days=delete_days)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung zum Bannen.", ephemeral=True)
            return

        embed = discord.Embed(title="🔨 User gebannt", color=0x8B0000)
        embed.add_field(name="👤 User",          value=f"{member} (`{member.id}`)", inline=False)
        embed.add_field(name="📝 Grund",         value=reason, inline=False)
        embed.add_field(name="🗑️ Nachrichten",   value=f"Letzte `{delete_days}` Tag(e) gelöscht", inline=True)
        embed.add_field(name="🛡️ Moderator",     value=f"{interaction.user} (`{interaction.user.id}`)", inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=".gg/wakesettings  •  Moderation")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)
        await send_log(self.bot, embed)

    # ─────────────────────────────────────────
    #  /unban
    # ─────────────────────────────────────────
    @app_commands.command(name="unban", description="Entbannt einen User.")
    @app_commands.checks.has_permissions(ban_members=True)
    @app_commands.describe(user_id="Die User-ID des gebannten Users", reason="Grund")
    async def unban(self, interaction: discord.Interaction, user_id: str, reason: str = "Kein Grund angegeben"):
        try:
            uid = int(user_id.strip())
        except ValueError:
            await interaction.response.send_message("❌ Ungültige User-ID.", ephemeral=True)
            return

        try:
            ban_entry = await interaction.guild.fetch_ban(discord.Object(id=uid))
        except discord.NotFound:
            await interaction.response.send_message("⚠️ Dieser User ist nicht gebannt.", ephemeral=True)
            return

        await interaction.guild.unban(ban_entry.user, reason=f"Unban von {interaction.user}: {reason}")

        embed = discord.Embed(
            description=f"✅ **{ban_entry.user}** wurde entbannt. **Grund:** {reason}",
            color=0x2ECC71,
        )
        await interaction.response.send_message(embed=embed)
        await send_log(self.bot, discord.Embed(
            title="✅ User entbannt",
            description=f"**User:** {ban_entry.user}\n**Grund:** {reason}\n**Von:** {interaction.user}",
            color=0x2ECC71,
        ))

    # ─────────────────────────────────────────
    #  /purge
    # ─────────────────────────────────────────
    @app_commands.command(name="purge", description="Löscht mehrere Nachrichten auf einmal.")
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.describe(
        amount="Anzahl der zu löschenden Nachrichten (1-100)",
        member="Nur Nachrichten von diesem User löschen (optional)"
    )
    async def purge(self, interaction: discord.Interaction,
                    amount: int, member: discord.Member = None):
        amount = max(1, min(100, amount))
        await interaction.response.defer(ephemeral=True)

        def check(m):
            if member:
                return m.author.id == member.id
            return True

        try:
            deleted = await interaction.channel.purge(limit=amount, check=check)
        except discord.Forbidden:
            await interaction.followup.send("❌ Keine Berechtigung zum Löschen von Nachrichten.", ephemeral=True)
            return

        target_txt = f" von {member.mention}" if member else ""
        await interaction.followup.send(
            f"🗑️ **{len(deleted)}** Nachricht(en){target_txt} gelöscht.", ephemeral=True
        )

        log = discord.Embed(title="🗑️ Purge", color=0xFF9900)
        log.add_field(name="Channel",    value=interaction.channel.mention, inline=True)
        log.add_field(name="Gelöscht",   value=f"`{len(deleted)}`", inline=True)
        log.add_field(name="Filter",     value=str(member) if member else "Alle", inline=True)
        log.add_field(name="Von",        value=f"{interaction.user}", inline=True)
        log.timestamp = discord.utils.utcnow()
        await send_log(self.bot, log)

    # ─────────────────────────────────────────
    #  /slowmode
    # ─────────────────────────────────────────
    @app_commands.command(name="slowmode", description="Setzt den Slowmode im Channel.")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.describe(
        seconds="Sekunden zwischen Nachrichten (0 = deaktiviert, max 21600)",
        channel="Channel (Standard: aktueller)"
    )
    async def slowmode(self, interaction: discord.Interaction,
                       seconds: int, channel: discord.TextChannel = None):
        ch      = channel or interaction.channel
        seconds = max(0, min(21600, seconds))

        try:
            await ch.edit(slowmode_delay=seconds)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)
            return

        if seconds == 0:
            msg = f"✅ Slowmode in {ch.mention} **deaktiviert**."
        else:
            msg = f"✅ Slowmode in {ch.mention} auf **{seconds}s** gesetzt."

        await interaction.response.send_message(msg)

    # ─────────────────────────────────────────
    #  /lockdown
    # ─────────────────────────────────────────
    @app_commands.command(name="lockdown", description="Sperrt einen Channel für normale User.")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.describe(
        channel="Channel (Standard: aktueller)",
        reason="Grund für das Lockdown"
    )
    async def lockdown(self, interaction: discord.Interaction,
                       channel: discord.TextChannel = None, reason: str = "Kein Grund angegeben"):
        ch = channel or interaction.channel

        try:
            await ch.set_permissions(
                interaction.guild.default_role,
                send_messages=False,
                reason=f"Lockdown von {interaction.user}: {reason}"
            )
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)
            return

        embed = discord.Embed(
            title="🔒 Channel gesperrt",
            description=(
                f"Dieser Channel wurde von {interaction.user.mention} gesperrt.\n"
                f"**Grund:** {reason}\n\n"
                "Normale User können keine Nachrichten mehr senden."
            ),
            color=0xFF4444,
        )
        embed.set_footer(text=".gg/wakesettings  •  Moderation")
        embed.timestamp = discord.utils.utcnow()

        await ch.send(embed=embed)
        await interaction.response.send_message(f"🔒 {ch.mention} wurde gesperrt.", ephemeral=True)

        log = discord.Embed(title="🔒 Lockdown", color=0xFF4444)
        log.add_field(name="Channel", value=ch.mention, inline=True)
        log.add_field(name="Grund",   value=reason, inline=False)
        log.add_field(name="Von",     value=f"{interaction.user}", inline=True)
        log.timestamp = discord.utils.utcnow()
        await send_log(self.bot, log)

    # ─────────────────────────────────────────
    #  /unlock
    # ─────────────────────────────────────────
    @app_commands.command(name="unlock", description="Entsperrt einen gesperrten Channel.")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.describe(channel="Channel (Standard: aktueller)")
    async def unlock(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        ch = channel or interaction.channel

        try:
            await ch.set_permissions(
                interaction.guild.default_role,
                send_messages=None,
                reason=f"Unlock von {interaction.user}"
            )
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)
            return

        embed = discord.Embed(
            description=f"✅ {ch.mention} wurde von {interaction.user.mention} entsperrt.",
            color=0x2ECC71,
        )
        await ch.send(embed=embed)
        await interaction.response.send_message(f"✅ {ch.mention} entsperrt.", ephemeral=True)

    # ─────────────────────────────────────────
    #  /userinfo
    # ─────────────────────────────────────────
    @app_commands.command(name="userinfo", description="Zeigt detaillierte Infos zu einem User.")
    @app_commands.describe(member="Der User (Standard: du selbst)")
    async def userinfo(self, interaction: discord.Interaction, member: discord.Member = None):
        m = member or interaction.user
        warns = get_warns(m.id)

        roles = [r.mention for r in reversed(m.roles) if r.id != interaction.guild.id]
        roles_str = " ".join(roles[:10]) + (f" + {len(roles)-10} weitere" if len(roles) > 10 else "") if roles else "*Keine*"

        flags = []
        if m.bot:                                    flags.append("🤖 Bot")
        if m.guild_permissions.administrator:        flags.append("👑 Admin")
        elif m.guild_permissions.manage_messages:    flags.append("🛡️ Moderator")
        if m.is_timed_out():                         flags.append("🔇 Gemutet")

        embed = discord.Embed(
            title=f"👤 {m.display_name}",
            color=m.color if m.color.value else 0x7B2FBE,
        )
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="🏷️ Username",       value=f"`{m}`", inline=True)
        embed.add_field(name="🆔 ID",             value=f"`{m.id}`", inline=True)
        embed.add_field(name="🎭 Nickname",        value=m.nick or "*Keiner*", inline=True)
        embed.add_field(name="📅 Account erstellt", value=f"<t:{int(m.created_at.timestamp())}:F>\n<t:{int(m.created_at.timestamp())}:R>", inline=True)
        embed.add_field(name="📥 Server beigetreten", value=f"<t:{int(m.joined_at.timestamp())}:F>\n<t:{int(m.joined_at.timestamp())}:R>", inline=True)
        embed.add_field(name="⚠️ Verwarnungen",   value=f"`{len(warns)}`", inline=True)
        embed.add_field(name="🎖️ Rollen",         value=roles_str, inline=False)
        if flags:
            embed.add_field(name="🏳️ Status", value=" | ".join(flags), inline=False)
        embed.set_footer(text=".gg/wakesettings  •  User Info")
        embed.timestamp = discord.utils.utcnow()
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /serverinfo
    # ─────────────────────────────────────────
    @app_commands.command(name="serverinfo", description="Zeigt Infos zum Server.")
    async def serverinfo(self, interaction: discord.Interaction):
        g = interaction.guild

        bots    = sum(1 for m in g.members if m.bot)
        humans  = g.member_count - bots
        online  = sum(1 for m in g.members if m.status != discord.Status.offline and not m.bot)

        embed = discord.Embed(
            title=f"🌐 {g.name}",
            color=0x7B2FBE,
        )
        if g.icon:
            embed.set_thumbnail(url=g.icon.url)
        if g.banner:
            embed.set_image(url=g.banner.url)

        embed.add_field(name="👑 Owner",          value=f"<@{g.owner_id}>", inline=True)
        embed.add_field(name="🆔 Server ID",      value=f"`{g.id}`", inline=True)
        embed.add_field(name="📅 Erstellt",       value=f"<t:{int(g.created_at.timestamp())}:D>", inline=True)
        embed.add_field(name="👥 Mitglieder",     value=f"👤 `{humans}` User | 🤖 `{bots}` Bots | 🟢 `{online}` Online", inline=False)
        embed.add_field(name="📺 Channels",       value=f"💬 `{len(g.text_channels)}` Text | 🔊 `{len(g.voice_channels)}` Voice | 📁 `{len(g.categories)}` Kategorien", inline=False)
        embed.add_field(name="🎭 Rollen",         value=f"`{len(g.roles)}`", inline=True)
        embed.add_field(name="😀 Emojis",         value=f"`{len(g.emojis)}`", inline=True)
        embed.add_field(name="🔒 Verification",   value=str(g.verification_level).capitalize(), inline=True)
        embed.add_field(name="🚀 Boosts",         value=f"`{g.premium_subscription_count}` (Level `{g.premium_tier}`)", inline=True)
        embed.set_footer(text=".gg/wakesettings  •  Server Info")
        embed.timestamp = discord.utils.utcnow()
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
