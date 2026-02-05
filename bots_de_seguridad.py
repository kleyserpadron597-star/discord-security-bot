import discord
from discord.ext import commands
import asyncio
from datetime import datetime
import os  # 🔑 Importamos os para leer variables de entorno

# =======================
# CONFIGURACIÓN
# =======================
OWNER_ID = 1188003926818168942
TOKEN = os.getenv("MTQ2ODgwMDUyMjY1MDc4Mzc3NA.Gm38vi.F9QRQou_u2fD8hL70xBjamc3adQO_dyUYeqP7A")  # 🔑 Ahora el token se lee desde la variable de entorno
MESSAGE_LIMIT = 5
PERIOD_SECONDS = 300
MAX_STRIKES = 2

# =======================
# INTENTS
# =======================
intents = discord.Intents.default()
intents.members = True
intents.guilds = True
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

# =======================
# DATOS
# =======================
WHITELIST = {OWNER_ID}
message_log = {}
strikes = {}
pending_actions = {}

# =======================
# FUNCIONES
# =======================
async def enact_ban(guild, target_user_id, reason):
    key = (guild.id, target_user_id)
    if key in pending_actions:
        return
    pending_actions[key] = True
    try:
        user = await bot.fetch_user(target_user_id)
        await guild.ban(user, reason=reason, delete_message_days=0)
        print(f"[BAN] {user} | {reason}")
    except Exception as e:
        print(f"[ERROR BAN] {e}")
    finally:
        await asyncio.sleep(1)
        pending_actions.pop(key, None)

def is_owner(ctx):
    return ctx.author.id == OWNER_ID

# =======================
# EVENTOS
# =======================
@bot.event
async def on_ready():
    print(f"{bot.user} activo. Protección total iniciada.")

# -----------------------
# SPAM
# -----------------------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    uid = message.author.id
    now = datetime.utcnow()

    if uid not in WHITELIST:
        if uid not in message_log:
            message_log[uid] = [1, now]
        else:
            count, first = message_log[uid]
            if (now - first).seconds > PERIOD_SECONDS:
                message_log[uid] = [1, now]
            else:
                message_log[uid][0] += 1
                if message_log[uid][0] > MESSAGE_LIMIT:
                    strikes[uid] = strikes.get(uid, 0) + 1
                    if strikes[uid] >= MAX_STRIKES:
                        await enact_ban(message.guild, uid, "Spam sin whitelist")
                    else:
                        await message.channel.send(
                            f"⚠️ {message.author.mention} STRIKE ({strikes[uid]}/{MAX_STRIKES})"
                        )

    await bot.process_commands(message)

# -----------------------
# CANALES Y ROLES
# -----------------------
async def check_action(guild, action_type, target_id):
    action_map = {
        "channel_create": discord.AuditLogAction.channel_create,
        "channel_delete": discord.AuditLogAction.channel_delete,
        "role_create": discord.AuditLogAction.role_create,
        "role_delete": discord.AuditLogAction.role_delete
    }

    try:
        async for entry in guild.audit_logs(limit=10, action=action_map[action_type]):
            if getattr(entry.target, "id", None) == target_id:
                user = entry.user
                if user.id not in WHITELIST:
                    if "channel" in action_type:
                        channel = guild.get_channel(target_id)
                        if channel:
                            await channel.delete(reason="Creación sin whitelist")
                    if "role" in action_type:
                        role = discord.utils.get(guild.roles, id=target_id)
                        if role:
                            await role.delete(reason="Creación sin whitelist")
                    await enact_ban(guild, user.id, f"{action_type} sin whitelist")
                break
    except Exception as e:
        print(f"[ERROR AUDIT] {e}")

@bot.event
async def on_guild_channel_create(channel):
    await check_action(channel.guild, "channel_create", channel.id)

@bot.event
async def on_guild_channel_delete(channel):
    await check_action(channel.guild, "channel_delete", channel.id)

@bot.event
async def on_guild_role_create(role):
    await check_action(role.guild, "role_create", role.id)

@bot.event
async def on_guild_role_delete(role):
    await check_action(role.guild, "role_delete", role.id)

# -----------------------
# BOTS
# -----------------------
@bot.event
async def on_member_join(member):
    if member.bot:
        guild = member.guild
        async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.bot_add):
            if entry.user.id not in WHITELIST:
                await member.ban(reason="Bot agregado sin whitelist")
                await enact_ban(guild, entry.user.id, "Agregó bot sin whitelist")
            break

# -----------------------
# ADMIN ELEVATION
# -----------------------
@bot.event
async def on_member_update(before, after):
    if not before.guild_permissions.administrator and after.guild_permissions.administrator:
        if after.id not in WHITELIST:
            await enact_ban(after.guild, after.id, "Elevó admin sin whitelist")

# =======================
# COMANDOS WHITELIST
# =======================
@bot.command()
async def wl_add(ctx, user: discord.User):
    if not is_owner(ctx):
        return await ctx.send("❌ Solo el dueño.")
    WHITELIST.add(user.id)
    await ctx.send(f"✅ {user} agregado.")

@bot.command()
async def wl_remove(ctx, user: discord.User):
    if not is_owner(ctx):
        return await ctx.send("❌ Solo el dueño.")
    WHITELIST.discard(user.id)
    await ctx.send(f"❌ {user} eliminado.")

@bot.command()
async def wl_list(ctx):
    if not is_owner(ctx):
        return await ctx.send("❌ Solo el dueño.")
    await ctx.send(
        "📋 Whitelist:\n" + "\n".join(f"<@{uid}>" for uid in WHITELIST)
    )

# =======================
# EJECUTAR BOT
# =======================
bot.run(TOKEN)
