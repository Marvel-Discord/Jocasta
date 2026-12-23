"""Tests for cogs/selfroles.py — registry, view, and button callbacks."""
from unittest.mock import AsyncMock, MagicMock

import discord

from cogs.selfroles import SELF_ROLE_BUTTONS, SelfRoleView

GIVEAWAYS_ROLE_ID = 1584767371355234344


def make_view():
    config = SELF_ROLE_BUTTONS[0]
    return SelfRoleView(
        config["role_id"], config["enable_label"], config["disable_label"]
    )


def button(view, custom_id):
    return next(c for c in view.children if c.custom_id == custom_id)


def make_role(role_id=GIVEAWAYS_ROLE_ID):
    role = MagicMock(spec=discord.Role)
    role.id = role_id
    role.mention = f"<@&{role_id}>"
    return role


def make_interaction(role, has_role):
    interaction = MagicMock()
    interaction.guild.get_role.return_value = role
    interaction.user.roles = [role] if has_role else []
    interaction.user.add_roles = AsyncMock()
    interaction.user.remove_roles = AsyncMock()
    interaction.response.send_message = AsyncMock()
    return interaction


def sent_text(interaction):
    return interaction.response.send_message.await_args.args[0]


def test_registry_is_well_formed():
    assert SELF_ROLE_BUTTONS, "registry must not be empty"
    role_ids = [c["role_id"] for c in SELF_ROLE_BUTTONS]
    assert len(role_ids) == len(set(role_ids))
    for config in SELF_ROLE_BUTTONS:
        assert isinstance(config["role_id"], int)
        assert isinstance(config["enable_label"], str) and config["enable_label"]
        assert isinstance(config["disable_label"], str) and config["disable_label"]


def test_view_is_persistent_with_two_buttons():
    view = make_view()

    assert view.timeout is None
    assert len(view.children) == 2
    assert {c.custom_id for c in view.children} == {
        f"selfrole-enable-{GIVEAWAYS_ROLE_ID}",
        f"selfrole-disable-{GIVEAWAYS_ROLE_ID}",
    }
    labels = {c.custom_id: c.label for c in view.children}
    assert labels[f"selfrole-enable-{GIVEAWAYS_ROLE_ID}"] == "Enable Giveaways ping"
    assert labels[f"selfrole-disable-{GIVEAWAYS_ROLE_ID}"] == "Disable Giveaways ping"


async def test_enable_button_adds_missing_role():
    role = make_role()
    interaction = make_interaction(role, has_role=False)

    await button(make_view(), f"selfrole-enable-{GIVEAWAYS_ROLE_ID}").callback(
        interaction
    )

    interaction.user.add_roles.assert_awaited_once_with(
        role, reason="Self-assigned via button"
    )
    assert "**Gave** you the" in sent_text(interaction)


async def test_enable_button_is_noop_when_already_member():
    role = make_role()
    interaction = make_interaction(role, has_role=True)

    await button(make_view(), f"selfrole-enable-{GIVEAWAYS_ROLE_ID}").callback(
        interaction
    )

    interaction.user.add_roles.assert_not_awaited()
    assert "already have" in sent_text(interaction)


async def test_disable_button_removes_role():
    role = make_role()
    interaction = make_interaction(role, has_role=True)

    await button(make_view(), f"selfrole-disable-{GIVEAWAYS_ROLE_ID}").callback(
        interaction
    )

    interaction.user.remove_roles.assert_awaited_once_with(
        role, reason="Self-removed via button"
    )
    assert "**Removed** the" in sent_text(interaction)


async def test_disable_button_is_noop_when_not_member():
    role = make_role()
    interaction = make_interaction(role, has_role=False)

    await button(make_view(), f"selfrole-disable-{GIVEAWAYS_ROLE_ID}").callback(
        interaction
    )

    interaction.user.remove_roles.assert_not_awaited()
    assert "don't have" in sent_text(interaction)


async def test_button_reports_missing_role():
    interaction = make_interaction(make_role(), has_role=False)
    interaction.guild.get_role.return_value = None

    await button(make_view(), f"selfrole-enable-{GIVEAWAYS_ROLE_ID}").callback(
        interaction
    )

    interaction.user.add_roles.assert_not_awaited()
    assert sent_text(interaction) == "Cannot access role in this server!"
