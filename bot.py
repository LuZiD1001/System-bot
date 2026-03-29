import discord
from discord.ext import commands
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

TOKEN    = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0"))

# ─────────────────────────────────────────────
#  Intents
# ─────────────────────────────────────────────
intents = discord.Intents.default()
intents.members         = True
intents.message_content = True
intents.guilds          = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ─────────────────────────────────────────────
#  Cog Loader
# ─────────────────────────────────────────────
COGS = ["cogs.automod", "cogs.moderation", "cogs.utility"]

async def load_cogs():
    for cog in COGS:
        try:
            await bot.load_extension(cog)
            print(f"[WAKE] ✅ Loaded cog: {cog}")
        except Exception as e:
            print(f"[WAKE] ❌ Failed to load {cog}: {e}")

# ─────────────────────────────────────────────
#  Events
# ─────────────────────────────────────────────
@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"[WAKE] ⚡ Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"[WAKE] Sync error: {e}")

    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="den Server 🛡️"
        )
    )
    print(f"[WAKE] 🚀 Online als {bot.user}  |  Guild-Lock: {GUILD_ID}")

@bot.event
async def on_guild_join(guild):
    if GUILD_ID and guild.id != GUILD_ID:
        print(f"[WAKE] 🚫 Unerlaubter Server — verlasse: {guild.name} ({guild.id})")
        await guild.leave()

# ─────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────
async def main():
    async with bot:
        await load_cogs()
        if not TOKEN:
            raise ValueError("[WAKE] DISCORD_TOKEN ist nicht in .env gesetzt!")
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
