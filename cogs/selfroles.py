import discord
from discord import app_commands
from discord.ext import commands

from config import homeserver

SELF_ROLE_BUTTONS = [
    {
        "role_id": 1584767371355234344,
        "enable_label": "Enable Giveaways ping",
        "disable_label": "Disable Giveaways ping",
    },
]


class SelfRoleView(discord.ui.View):
    """Persistent self-assign view: Enable adds the role, Disable removes it."""

    def __init__(self, role_id: int, enable_label: str, disable_label: str):
        super().__init__(timeout=None)
        self.add_item(self.EnableButton(role_id, enable_label))
        self.add_item(self.DisableButton(role_id, disable_label))

    class EnableButton(discord.ui.Button):
        def __init__(self, role_id: int, label: str):
            super().__init__(
                label=label,
                custom_id=f"selfrole-enable-{role_id}",
                style=discord.ButtonStyle.success,
            )
            self.role_id = role_id

        async def callback(self, interaction: discord.Interaction):
            role = interaction.guild.get_role(self.role_id)
            if role is None:
                return await interaction.response.send_message(
                    "Cannot access role in this server!", ephemeral=True
                )
            if role in interaction.user.roles:
                return await interaction.response.send_message(
                    f"You already have the {role.mention} role", ephemeral=True
                )
            await interaction.user.add_roles(role, reason="Self-assigned via button")
            await interaction.response.send_message(
                f"**Gave** you the {role.mention} role", ephemeral=True
            )

    class DisableButton(discord.ui.Button):
        def __init__(self, role_id: int, label: str):
            super().__init__(
                label=label,
                custom_id=f"selfrole-disable-{role_id}",
                style=discord.ButtonStyle.danger,
            )
            self.role_id = role_id

        async def callback(self, interaction: discord.Interaction):
            role = interaction.guild.get_role(self.role_id)
            if role is None:
                return await interaction.response.send_message(
                    "Cannot access role in this server!", ephemeral=True
                )
            if role not in interaction.user.roles:
                return await interaction.response.send_message(
                    f"You don't have the {role.mention} role", ephemeral=True
                )
            await interaction.user.remove_roles(role, reason="Self-removed via button")
            await interaction.response.send_message(
                f"**Removed** the {role.mention} role", ephemeral=True
            )


class SelfRolesCog(commands.Cog, name="SelfRoles"):
    """Self-assignable role buttons, configured via SELF_ROLE_BUTTONS."""

    def __init__(self, bot):
        self.bot = bot
        self.bot.loop.create_task(self.on_startup())

    selfroles_group = app_commands.Group(
        name="selfroles",
        description="Self-assignable role button commands",
        guild_ids=[homeserver],
    )

    async def on_startup(self):
        await self.bot.wait_until_ready()
        guild = self.bot.get_guild(homeserver)
        if guild is None:
            return
        for config in SELF_ROLE_BUTTONS:
            role = guild.get_role(config["role_id"])
            if role is None:
                continue
            self.bot.add_view(
                SelfRoleView(
                    config["role_id"],
                    config["enable_label"],
                    config["disable_label"],
                )
            )

    @selfroles_group.command(name="post")
    @app_commands.describe(
        role="The self-assignable role to offer buttons for",
        message="Optional message to send above the buttons.",
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def selfrolespost(
        self, interaction: discord.Interaction, role: discord.Role, message: str | None = None
    ):
        """Posts a message with the role's enable/disable buttons."""
        config = next(
            (c for c in SELF_ROLE_BUTTONS if c["role_id"] == role.id), None
        )
        if config is None:
            return await interaction.response.send_message(
                "That role is not configured for self-assign buttons!", ephemeral=True
            )
        view = SelfRoleView(
            config["role_id"], config["enable_label"], config["disable_label"]
        )
        await interaction.channel.send(message, view=view)
        await interaction.response.send_message("Sent!", ephemeral=True)


async def setup(bot):
    await bot.add_cog(SelfRolesCog(bot))
