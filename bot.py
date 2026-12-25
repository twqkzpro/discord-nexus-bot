
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
import aiosqlite
import asyncio
import os
import re

load_dotenv()

COLOR = 0x6366F1
DB = "nexus.db"
lock = asyncio.Lock()

async def query(sql, params=(), fetch=False):
    async with aiosqlite.connect(DB) as db:
        cursor = await db.execute(sql, params)
        result = await cursor.fetchone() if fetch else None
        await db.commit()
        return result

def embed(title, description):
    e = discord.Embed(
        title=title,
        description=description,
        color=COLOR
    )
    e.set_footer(text="Nexus | Support System")
    return e

async def reply(interaction, title, description):
    await interaction.response.send_message(
        embed=embed(title, description),
        ephemeral=True
    )

async def config(guild_id):
    return await query(
        "SELECT role_id, category_id FROM settings WHERE guild_id=?",
        (guild_id,), True
    )

async def ticket(channel_id):
    return await query(
        "SELECT owner_id, claimed_by FROM tickets WHERE channel_id=?",
        (channel_id,), True
    )

async def is_staff(interaction):
    if not interaction.guild:
        return False

    if interaction.user.guild_permissions.manage_guild:
        return True

    settings = await config(interaction.guild.id)

    return bool(settings and any(
        role.id == settings[0]
        for role in interaction.user.roles
    ))

async def authorized(interaction):
    record = await ticket(interaction.channel_id)

    return bool(record and (
        record[0] == interaction.user.id
        or await is_staff(interaction)
    ))

class ConfirmClose(discord.ui.View):
    def __init__(self, requester):
        super().__init__(timeout=30)
        self.requester = requester

    @discord.ui.button(
        label="Confirm Close",
        style=discord.ButtonStyle.danger
    )
    async def confirm(self, interaction, button):
        if interaction.user.id != self.requester:
            await reply(interaction, "Denied", "Not your confirmation.")
            return

        if not await authorized(interaction):
            await reply(interaction, "Denied", "Access denied.")
            return

        await interaction.response.send_message(
            "Closing ticket...", ephemeral=True
        )

        channel_id = interaction.channel_id
        await interaction.channel.delete(reason="Ticket closed")

        await query(
            "DELETE FROM tickets WHERE channel_id=?",
            (channel_id,)
        )

        self.stop()

    @discord.ui.button(
        label="Cancel",
        style=discord.ButtonStyle.secondary
    )
    async def cancel(self, interaction, button):
        if interaction.user.id != self.requester:
            await reply(interaction, "Denied", "Not your confirmation.")
            return

        await interaction.response.edit_message(
            content="Closure cancelled.",
            embed=None,
            view=None
        )
        self.stop()

async def close_prompt(interaction):
    if not await authorized(interaction):
        await reply(interaction, "Denied", "You cannot close this ticket.")
        return

    await interaction.response.send_message(
        embed=embed(
            "Close Ticket?",
            "This permanently deletes the ticket channel."
        ),
        view=ConfirmClose(interaction.user.id),
        ephemeral=True
    )

class TicketControls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Close Ticket",
        style=discord.ButtonStyle.danger,
        custom_id="nexus:close"
    )
    async def close(self, interaction, button):
        await close_prompt(interaction)

class TicketPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Create Ticket",
        emoji="🎫",
        style=discord.ButtonStyle.primary,
        custom_id="nexus:create"
    )
    async def create(self, interaction, button):
        await interaction.response.defer(ephemeral=True)

        async with lock:
            guild = interaction.guild

            if guild is None:
                await interaction.followup.send(
                    "Use this in a server.", ephemeral=True
                )
                return

            settings = await config(guild.id)

            if not settings:
                await interaction.followup.send(
                    "Staff must run /setup first.",
                    ephemeral=True
                )
                return

            role = guild.get_role(settings[0])
            category = guild.get_channel(settings[1])

            if (
                role is None
                or role.is_default()
                or not isinstance(category, discord.CategoryChannel)
            ):
                await interaction.followup.send(
                    "Invalid configuration. Contact staff.",
                    ephemeral=True
                )
                return

            existing = await query(
                "SELECT channel_id FROM tickets WHERE guild_id=? AND owner_id=?",
                (guild.id, interaction.user.id), True
            )

            if existing:
                channel = guild.get_channel(existing[0])

                if channel:
                    await interaction.followup.send(
                        f"You already have a ticket: {channel.mention}",
                        ephemeral=True
                    )
                    return

                await query(
                    "DELETE FROM tickets WHERE channel_id=?",
                    (existing[0],)
                )

            access = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )

            overwrites = {
                guild.default_role: discord.PermissionOverwrite(
                    view_channel=False
                ),
                interaction.user: access,
                role: access,
                guild.me: discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_channels=True,
                    manage_roles=True
                )
            }

            channel = await guild.create_text_channel(
                name=f"ticket-{interaction.user.id}",
                category=category,
                overwrites=overwrites,
                reason="Nexus support ticket"
            )

            await query(
                "INSERT INTO tickets VALUES (?, ?, ?, NULL)",
                (channel.id, guild.id, interaction.user.id)
            )

            await channel.send(
                content=interaction.user.mention,
                embed=embed(
                    "Support Ticket",
                    "Describe your issue and wait for staff.\n\n"
                    "Never share passwords, tokens or private information.\n"
                    "Authorized staff and server administrators "
                    "may access this channel."
                ),
                view=TicketControls(),
                allowed_mentions=discord.AllowedMentions(
                    users=True, roles=False, everyone=False
                )
            )

            await interaction.followup.send(
                f"Ticket created: {channel.mention}",
                ephemeral=True
            )

class Nexus(commands.Bot):
    async def setup_hook(self):
        await query("""
            CREATE TABLE IF NOT EXISTS settings (
                guild_id INTEGER PRIMARY KEY,
                role_id INTEGER,
                category_id INTEGER
            )
        """)

        await query("""
            CREATE TABLE IF NOT EXISTS tickets (
                channel_id INTEGER PRIMARY KEY,
                guild_id INTEGER,
                owner_id INTEGER,
                claimed_by INTEGER
            )
        """)

        self.add_view(TicketPanel())
        self.add_view(TicketControls())

        await self.tree.sync()

bot = Nexus(
    command_prefix="!",
    intents=discord.Intents.default(),
    help_command=None
)

@bot.event
async def on_ready():
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="Support Tickets | /help"
        )
    )

    print(f"Logged in as {bot.user}")
    print("Nexus is online!")

@bot.event
async def on_guild_channel_delete(channel):
    await query(
        "DELETE FROM tickets WHERE channel_id=?",
        (channel.id,)
    )

@bot.tree.command(name="setup", description="Configure Nexus")
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def setup(
    interaction: discord.Interaction,
    staff_role: discord.Role,
    category: discord.CategoryChannel
):
    if staff_role.is_default():
        await reply(
            interaction, "Error",
            "Choose a dedicated staff role, not @everyone."
        )
        return

    await query(
        "INSERT OR REPLACE INTO settings VALUES (?, ?, ?)",
        (interaction.guild.id, staff_role.id, category.id)
    )

    await reply(
        interaction,
        "Setup Complete",
        f"Staff: {staff_role.mention}\n"
        f"Category: {category.name}\n\n"
        "Run /panel to publish the support panel."
    )

@bot.tree.command(name="panel", description="Publish ticket panel")
@app_commands.guild_only()
async def panel(interaction: discord.Interaction):
    if not await is_staff(interaction):
        await reply(interaction, "Denied", "Staff only.")
        return

    if not await config(interaction.guild.id):
        await reply(interaction, "Error", "Run /setup first.")
        return

    await interaction.response.send_message(
        embed=embed(
            "Nexus Support Center",
            "Need assistance?\n\n"
            "Click the button below to open a support ticket.\n"
            "Please be respectful and patient."
        ),
        view=TicketPanel()
    )

@bot.tree.command(name="close", description="Close a ticket")
@app_commands.guild_only()
async def close(interaction: discord.Interaction):
    await close_prompt(interaction)

@bot.tree.command(name="claim", description="Claim a support ticket")
@app_commands.guild_only()
async def claim(interaction: discord.Interaction):
    if not await is_staff(interaction):
        await reply(interaction, "Denied", "Staff only.")
        return

    async with lock:
        record = await ticket(interaction.channel_id)

        if not record:
            await reply(interaction, "Error", "Not a ticket channel.")
            return

        if record[1]:
            await reply(interaction, "Error", "Already claimed.")
            return

        await query(
            "UPDATE tickets SET claimed_by=? WHERE channel_id=?",
            (interaction.user.id, interaction.channel_id)
        )

    await interaction.response.send_message(
        embed=embed(
            "Ticket Claimed",
            f"Assigned to {interaction.user.mention}."
        )
    )

@bot.tree.command(name="add", description="Add a member to a ticket")
@app_commands.guild_only()
async def add(
    interaction: discord.Interaction,
    member: discord.Member
):
    if not await is_staff(interaction) or not await ticket(interaction.channel_id):
        await reply(interaction, "Denied", "Staff in tickets only.")
        return

    await interaction.channel.set_permissions(
        member,
        view_channel=True,
        send_messages=True,
        read_message_history=True
    )

    await interaction.response.send_message(
        embed=embed("Member Added", f"{member.mention} now has access.")
    )

@bot.tree.command(name="remove", description="Remove additional ticket access")
@app_commands.guild_only()
async def remove(
    interaction: discord.Interaction,
    member: discord.Member
):
    record = await ticket(interaction.channel_id)

    if not record or not await is_staff(interaction):
        await reply(interaction, "Denied", "Staff in tickets only.")
        return

    if member.id in (record[0], bot.user.id):
        await reply(interaction, "Error", "Cannot remove the owner or bot.")
        return

    await interaction.channel.set_permissions(
        member, overwrite=None
    )

    await reply(
        interaction, "Access Updated",
        "Individual access removed. Staff or administrator "
        "permissions may still grant access."
    )

@bot.tree.command(name="rename", description="Rename a ticket")
@app_commands.guild_only()
async def rename(
    interaction: discord.Interaction,
    name: str
):
    if not await is_staff(interaction) or not await ticket(interaction.channel_id):
        await reply(interaction, "Denied", "Staff in tickets only.")
        return

    safe_name = re.sub(r"[^a-z0-9-]", "-", name.lower())[:80]

    if not safe_name.strip("-"):
        await reply(interaction, "Error", "Invalid name.")
        return

    await interaction.channel.edit(name=f"ticket-{safe_name}")

    await reply(interaction, "Renamed", f"ticket-{safe_name}")

@bot.tree.command(name="tickets", description="View ticket statistics")
@app_commands.guild_only()
async def tickets(interaction: discord.Interaction):
    if not await is_staff(interaction):
        await reply(interaction, "Denied", "Staff only.")
        return

    total = await query(
        "SELECT COUNT(*) FROM tickets WHERE guild_id=?",
        (interaction.guild.id,), True
    )

    claimed = await query(
        "SELECT COUNT(*) FROM tickets WHERE guild_id=? AND claimed_by IS NOT NULL",
        (interaction.guild.id,), True
    )

    await reply(
        interaction,
        "Ticket Statistics",
        f"Open tickets: **{total[0]}**\n"
        f"Claimed: **{claimed[0]}**\n"
        f"Unclaimed: **{total[0] - claimed[0]}**"
    )

@bot.tree.command(name="ping", description="Check latency")
async def ping(interaction: discord.Interaction):
    await reply(
        interaction,
        "Latency",
        f"{round(bot.latency * 1000)} ms"
    )

@bot.tree.command(name="help", description="View Nexus commands")
async def help_command(interaction: discord.Interaction):
    await reply(
        interaction,
        "Nexus Command Center",
        "**Administration**\n"
        "`/setup` - Configure support\n"
        "`/panel` - Publish ticket panel\n\n"
        "**Ticket Management**\n"
        "`/close` - Close ticket\n"
        "`/claim` - Claim ticket\n"
        "`/add` - Add member\n"
        "`/remove` - Remove access\n"
        "`/rename` - Rename ticket\n"
        "`/tickets` - Statistics\n\n"
        "**System**\n"
        "`/ping` - Latency\n"
        "`/help` - Commands"
    )

@bot.tree.error
async def on_command_error(interaction, error):
    message = "Command failed. Check permissions and configuration."

    if isinstance(error, app_commands.MissingPermissions):
        message = "You do not have permission."

    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(
            message, ephemeral=True
        )

token = os.getenv("DISCORD_TOKEN")

if not token:
    print("ERROR: Missing DISCORD_TOKEN")
else:
    bot.run(token)
