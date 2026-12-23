import discord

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
