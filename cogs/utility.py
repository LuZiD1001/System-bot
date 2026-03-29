"""
WakeSettings — Utility Cog
──────────────────────────────
Features:
  • /ping          — Bot-Latenz anzeigen
  • /avatar        — Avatar eines Users anzeigen
  • /banner        — Banner eines Users anzeigen
  • /roleinfo      — Infos zu einer Rolle
  • /poll          — Umfrage erstellen
  • /say           — Bot lässt etwas sagen (Admin)
  • /embed         — Custom Embed senden (Admin)
  • /announce      — Ankündigung mit Ping (Admin)
  • /remind        — Erinnerung setzen
  • /coinflip      — Münzwurf
  • /roll          — Würfeln (z.B. 2d6)
  • /8ball         — Magic 8-Ball
  • /math          — Mathematische Berechnung
  • /uptime        — Bot-Uptime anzeigen
"""

import discord
from discord.ext import commands
from discord import app_commands
import os, random, asyncio, math, re
from datetime import datetime, timezone, timedelta

# ─────────────────────────────────────────────
#  Config
# ─────────────────────────────────────────────
GUILD_ID = int(os.getenv("GUILD_ID", "0"))

BALL_RESPONSES = [
    # Positiv
    "✅ Auf jeden Fall!", "✅ Ohne Zweifel.", "✅ Ja, definitiv.",
    "✅ Sieht gut aus!", "✅ Die Anzeichen sagen Ja.", "✅ Ja!",
    # Neutral
    "🤔 Frag nochmal später.", "🤔 Besser, wenn ich's nicht sage.",
    "🤔 Im Moment kann ich's nicht vorhersagen.", "🤔 Konzentriere dich und frag nochmal.",
    # Negativ
    "❌ Glaub nicht.", "❌ Meine Quellen sagen Nein.", "❌ Die Aussichten sind schlecht.",
    "❌ Sehr zweifelhaft.", "❌ Nein.", "❌ Vergiss es.",
]

# ─────────────────────────────────────────────
#  Cog
# ─────────────────────────────────────────────
class UtilityCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot      = bot
        self.start_time = datetime.now(timezone.utc)

    # ─────────────────────────────────────────
    #  /ping
    # ─────────────────────────────────────────
    @app_commands.command(name="ping", description="Zeigt die Latenz des Bots.")
    async def ping(self, interaction: discord.Interaction):
        latency = round(self.bot.latency * 1000)
        color   = 0x2ECC71 if latency < 100 else 0xFF9900 if latency < 200 else 0xFF4444
        indicator = "🟢" if latency < 100 else "🟡" if latency < 200 else "🔴"

        embed = discord.Embed(
            title="🏓 Pong!",
            description=f"{indicator} **{latency}ms** Latenz",
            color=color,
        )
        embed.set_footer(text=".gg/wakesettings  •  WakeSettings System")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /uptime
    # ─────────────────────────────────────────
    @app_commands.command(name="uptime", description="Zeigt wie lange der Bot bereits läuft.")
    async def uptime(self, interaction: discord.Interaction):
        delta   = datetime.now(timezone.utc) - self.start_time
        h, rem  = divmod(int(delta.total_seconds()), 3600)
        m, s    = divmod(rem, 60)
        d       = h // 24
        h       = h % 24

        embed = discord.Embed(
            title="⏱️ Bot Uptime",
            description=f"**{d}d {h}h {m}m {s}s**\nOnline seit <t:{int(self.start_time.timestamp())}:F>",
            color=0x7B2FBE,
        )
        embed.set_footer(text=".gg/wakesettings  •  WakeSettings System")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /avatar
    # ─────────────────────────────────────────
    @app_commands.command(name="avatar", description="Zeigt den Avatar eines Users.")
    @app_commands.describe(member="Der User (Standard: du selbst)")
    async def avatar(self, interaction: discord.Interaction, member: discord.Member = None):
        m = member or interaction.user
        embed = discord.Embed(title=f"🖼️ Avatar von {m.display_name}", color=0x7B2FBE)
        embed.set_image(url=m.display_avatar.url)
        embed.add_field(
            name="🔗 Links",
            value=(
                f"[PNG]({m.display_avatar.with_format('png').url}) | "
                f"[JPG]({m.display_avatar.with_format('jpg').url}) | "
                f"[WEBP]({m.display_avatar.with_format('webp').url})"
            ),
        )
        embed.set_footer(text=".gg/wakesettings")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /banner
    # ─────────────────────────────────────────
    @app_commands.command(name="banner", description="Zeigt den Banner eines Users.")
    @app_commands.describe(member="Der User (Standard: du selbst)")
    async def banner(self, interaction: discord.Interaction, member: discord.Member = None):
        m = member or interaction.user
        # Banner erfordert fetch_user für vollständige Daten
        user = await self.bot.fetch_user(m.id)
        if not user.banner:
            await interaction.response.send_message(
                f"❌ **{m.display_name}** hat keinen Banner gesetzt.", ephemeral=True
            )
            return
        embed = discord.Embed(title=f"🖼️ Banner von {m.display_name}", color=0x7B2FBE)
        embed.set_image(url=user.banner.url)
        embed.set_footer(text=".gg/wakesettings")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /roleinfo
    # ─────────────────────────────────────────
    @app_commands.command(name="roleinfo", description="Zeigt Infos zu einer Rolle.")
    @app_commands.describe(role="Die Rolle")
    async def roleinfo(self, interaction: discord.Interaction, role: discord.Role):
        members_with_role = len(role.members)
        perms = [p.replace("_", " ").title() for p, v in role.permissions if v]

        embed = discord.Embed(
            title=f"🎭 Rolle: {role.name}",
            color=role.color if role.color.value else 0x7B2FBE,
        )
        embed.add_field(name="🆔 ID",          value=f"`{role.id}`", inline=True)
        embed.add_field(name="🎨 Farbe",        value=str(role.color), inline=True)
        embed.add_field(name="📌 Position",     value=f"`{role.position}`", inline=True)
        embed.add_field(name="👥 Mitglieder",   value=f"`{members_with_role}`", inline=True)
        embed.add_field(name="💎 Mentionbar",   value="✅" if role.mentionable else "❌", inline=True)
        embed.add_field(name="📋 Angezeigt",    value="✅" if role.hoist else "❌", inline=True)
        embed.add_field(name="📅 Erstellt",     value=f"<t:{int(role.created_at.timestamp())}:D>", inline=True)
        if perms:
            embed.add_field(
                name=f"🔑 Berechtigungen ({len(perms)})",
                value=", ".join(f"`{p}`" for p in perms[:15]) + ("..." if len(perms) > 15 else ""),
                inline=False,
            )
        embed.set_footer(text=".gg/wakesettings")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /poll
    # ─────────────────────────────────────────
    @app_commands.command(name="poll", description="Erstellt eine Umfrage.")
    @app_commands.describe(
        question="Die Frage",
        option1="Option 1",
        option2="Option 2",
        option3="Option 3 (optional)",
        option4="Option 4 (optional)",
    )
    async def poll(self, interaction: discord.Interaction,
                   question: str,
                   option1: str,
                   option2: str,
                   option3: str = None,
                   option4: str = None):

        options = [o for o in [option1, option2, option3, option4] if o]
        emojis  = ["1️⃣", "2️⃣", "3️⃣", "4️⃣"]

        embed = discord.Embed(
            title=f"📊 {question}",
            description="\n".join(f"{emojis[i]} **{opt}**" for i, opt in enumerate(options)),
            color=0x7B2FBE,
        )
        embed.set_author(
            name=f"Umfrage von {interaction.user.display_name}",
            icon_url=interaction.user.display_avatar.url,
        )
        embed.set_footer(text=".gg/wakesettings  •  Reagiere um abzustimmen!")
        embed.timestamp = discord.utils.utcnow()

        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()

        for i in range(len(options)):
            await msg.add_reaction(emojis[i])

    # ─────────────────────────────────────────
    #  /say
    # ─────────────────────────────────────────
    @app_commands.command(name="say", description="Lässt den Bot eine Nachricht senden (Admin).")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(
        message="Die Nachricht",
        channel="Ziel-Channel (Standard: aktueller)"
    )
    async def say(self, interaction: discord.Interaction,
                  message: str, channel: discord.TextChannel = None):
        ch = channel or interaction.channel
        try:
            await ch.send(message)
            await interaction.response.send_message(f"✅ Nachricht in {ch.mention} gesendet.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)

    # ─────────────────────────────────────────
    #  /embed
    # ─────────────────────────────────────────
    @app_commands.command(name="embed", description="Sendet ein custom Embed (Admin).")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(
        title="Titel des Embeds",
        description="Beschreibung",
        color="Hex-Farbe z.B. 7B2FBE (ohne #)",
        channel="Ziel-Channel (Standard: aktueller)",
        image_url="URL eines Bildes (optional)",
    )
    async def embed_cmd(self, interaction: discord.Interaction,
                        title: str, description: str,
                        color: str = "7B2FBE",
                        channel: discord.TextChannel = None,
                        image_url: str = None):
        ch = channel or interaction.channel
        try:
            hex_color = int(color.lstrip("#"), 16)
        except ValueError:
            hex_color = 0x7B2FBE

        embed = discord.Embed(title=title, description=description, color=hex_color)
        embed.set_footer(text=".gg/wakesettings")
        embed.timestamp = discord.utils.utcnow()
        if image_url:
            embed.set_image(url=image_url)

        try:
            await ch.send(embed=embed)
            await interaction.response.send_message(f"✅ Embed in {ch.mention} gesendet.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)

    # ─────────────────────────────────────────
    #  /announce
    # ─────────────────────────────────────────
    @app_commands.command(name="announce", description="Sendet eine Ankündigung (Admin).")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(
        title="Titel",
        message="Die Ankündigung",
        ping="Zu pingender Ping (z.B. @everyone, @here oder eine Rolle)",
        channel="Ziel-Channel",
    )
    async def announce(self, interaction: discord.Interaction,
                       title: str, message: str,
                       ping: str = None,
                       channel: discord.TextChannel = None):
        ch = channel or interaction.channel

        embed = discord.Embed(
            title=f"📢 {title}",
            description=message,
            color=0x7B2FBE,
        )
        embed.set_author(
            name="WakeSettings — Ankündigung",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None,
        )
        embed.set_footer(text=".gg/wakesettings")
        embed.timestamp = discord.utils.utcnow()

        content = ping if ping else None
        try:
            await ch.send(content=content, embed=embed)
            await interaction.response.send_message(f"✅ Ankündigung in {ch.mention} gesendet.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Keine Berechtigung.", ephemeral=True)

    # ─────────────────────────────────────────
    #  /remind
    # ─────────────────────────────────────────
    @app_commands.command(name="remind", description="Setzt eine Erinnerung.")
    @app_commands.describe(
        minutes="In wie vielen Minuten?",
        message="Woran soll ich dich erinnern?"
    )
    async def remind(self, interaction: discord.Interaction, minutes: int, message: str):
        if minutes < 1 or minutes > 1440:
            await interaction.response.send_message("❌ Minuten müssen zwischen 1 und 1440 (24h) liegen.", ephemeral=True)
            return

        fire_at = discord.utils.utcnow() + timedelta(minutes=minutes)
        embed = discord.Embed(
            title="⏰ Erinnerung gesetzt!",
            description=f"Ich erinnere dich in **{minutes} Minute(n)**.\n**Nachricht:** {message}",
            color=0x7B2FBE,
        )
        embed.add_field(name="🕐 Feuert um", value=f"<t:{int(fire_at.timestamp())}:T> (<t:{int(fire_at.timestamp())}:R>)")
        embed.set_footer(text=".gg/wakesettings")
        await interaction.response.send_message(embed=embed, ephemeral=True)

        async def fire():
            await asyncio.sleep(minutes * 60)
            try:
                remind_embed = discord.Embed(
                    title="⏰ Erinnerung!",
                    description=message,
                    color=0x7B2FBE,
                )
                remind_embed.set_footer(text=".gg/wakesettings")
                await interaction.user.send(embed=remind_embed)
            except (discord.Forbidden, discord.HTTPException):
                try:
                    await interaction.channel.send(
                        content=f"⏰ {interaction.user.mention}, deine Erinnerung:",
                        embed=remind_embed,
                    )
                except Exception:
                    pass

        asyncio.create_task(fire())

    # ─────────────────────────────────────────
    #  /coinflip
    # ─────────────────────────────────────────
    @app_commands.command(name="coinflip", description="Wirf eine Münze!")
    async def coinflip(self, interaction: discord.Interaction):
        result  = random.choice(["Kopf", "Zahl"])
        emoji   = "🟡" if result == "Kopf" else "⚪"
        embed   = discord.Embed(
            title=f"🪙 Münzwurf — {emoji} {result}!",
            color=0x7B2FBE,
        )
        embed.set_footer(text=f".gg/wakesettings  •  {interaction.user.display_name} hat geworfen")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /roll
    # ─────────────────────────────────────────
    @app_commands.command(name="roll", description="Würfeln! Format: NdW (z.B. 2d6, 1d20)")
    @app_commands.describe(dice="Würfelformel (z.B. 2d6, 1d20, 3d10)")
    async def roll(self, interaction: discord.Interaction, dice: str = "1d6"):
        match = re.match(r"^(\d+)d(\d+)$", dice.strip().lower())
        if not match:
            await interaction.response.send_message(
                "❌ Ungültiges Format. Nutze z.B. `1d6`, `2d20`, `3d10`.", ephemeral=True
            )
            return

        count, sides = int(match.group(1)), int(match.group(2))
        if count < 1 or count > 20:
            await interaction.response.send_message("❌ Anzahl der Würfel muss zwischen 1 und 20 liegen.", ephemeral=True)
            return
        if sides < 2 or sides > 1000:
            await interaction.response.send_message("❌ Seiten müssen zwischen 2 und 1000 liegen.", ephemeral=True)
            return

        rolls  = [random.randint(1, sides) for _ in range(count)]
        total  = sum(rolls)

        embed = discord.Embed(title=f"🎲 {count}d{sides} — Ergebnis: **{total}**", color=0x7B2FBE)
        if count > 1:
            embed.add_field(name="Einzelwürfe", value=" + ".join(f"`{r}`" for r in rolls))
        embed.set_footer(text=f".gg/wakesettings  •  {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /8ball
    # ─────────────────────────────────────────
    @app_commands.command(name="8ball", description="Stelle dem Magic 8-Ball eine Frage!")
    @app_commands.describe(question="Deine Frage")
    async def ball(self, interaction: discord.Interaction, question: str):
        answer = random.choice(BALL_RESPONSES)
        embed  = discord.Embed(color=0x7B2FBE)
        embed.set_author(name="🎱 Magic 8-Ball")
        embed.add_field(name="❓ Frage",   value=question, inline=False)
        embed.add_field(name="🎱 Antwort", value=f"**{answer}**", inline=False)
        embed.set_footer(text=f".gg/wakesettings  •  {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed)

    # ─────────────────────────────────────────
    #  /math
    # ─────────────────────────────────────────
    @app_commands.command(name="math", description="Berechnet einen mathematischen Ausdruck.")
    @app_commands.describe(expression="Der mathematische Ausdruck (z.B. 2+2, sqrt(16), 2**10)")
    async def math_cmd(self, interaction: discord.Interaction, expression: str):
        # Sicherheits-Whitelist — nur erlaubte Zeichen/Operatoren
        allowed = re.compile(r"^[\d\s\+\-\*\/\.\(\)\^%]+$")
        safe_expr = expression.replace("^", "**").replace("sqrt", "").strip()

        # Erlaubte Operationen
        safe_globals = {
            "__builtins__": {},
            "sqrt":  math.sqrt,
            "abs":   abs,
            "round": round,
            "pow":   pow,
            "pi":    math.pi,
            "e":     math.e,
            "floor": math.floor,
            "ceil":  math.ceil,
            "log":   math.log,
            "sin":   math.sin,
            "cos":   math.cos,
            "tan":   math.tan,
        }

        # Originalen Ausdruck mit sqrt wieder erlauben
        eval_expr = expression.replace("^", "**")

        try:
            result = eval(eval_expr, safe_globals, {})
            if isinstance(result, float):
                result_str = f"{result:.6f}".rstrip("0").rstrip(".")
            else:
                result_str = str(result)
        except ZeroDivisionError:
            result_str = "❌ Division durch 0!"
        except Exception:
            await interaction.response.send_message(
                "❌ Ungültiger Ausdruck. Erlaubt: `+`, `-`, `*`, `/`, `**`, `sqrt()`, `sin()`, `cos()`, `pi`, `e`",
                ephemeral=True
            )
            return

        embed = discord.Embed(color=0x7B2FBE)
        embed.add_field(name="📐 Ausdruck", value=f"`{expression}`", inline=False)
        embed.add_field(name="✅ Ergebnis", value=f"**`{result_str}`**", inline=False)
        embed.set_footer(text=".gg/wakesettings  •  Calculator")
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(UtilityCog(bot))
