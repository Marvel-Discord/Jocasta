"""Tests for WS tag-event handling: cache invalidation + targeted re-render."""
from unittest.mock import AsyncMock

import discord
from funcs.polls_api import Tag
from tests.test_tag_cache import install_clock, make_cog, make_tag_dict


def make_poll(poll_id: int, tag: int, **overrides):
    data = {
        "id": poll_id,
        "tag": tag,
        "active": True,
        "persistent": False,
        "start_time": None,
    }
    data.update(overrides)
    return data


async def test_tag_event_clears_cache_and_rerenders_matching_polls(monkeypatch):
    install_clock(monkeypatch)
    cog = make_cog()
    cog.bot.wait_until_ready = AsyncMock()

    cog.bot.polls_api.get_tags = AsyncMock(
        return_value=[Tag(**make_tag_dict(tag=57722, name="Best of 2026"))]
    )
    await cog.fetch_all_tags()

    now = discord.utils.utcnow()
    cog.fetch_tag = AsyncMock(
        return_value=make_tag_dict(tag=57722, guild_id=cog.polls_guild_id())
    )
    cog.fetch_all_polls = AsyncMock(
        return_value=[
            make_poll(1, 57722, active=True, start_time=now),
            make_poll(2, 57722, active=False, persistent=True, start_time=now),
            make_poll(3, 57722, active=False, persistent=False, start_time=now),
            make_poll(4, 999, active=True, start_time=now),
        ]
    )
    cog.do_update_poll_message = AsyncMock()

    await cog.handle_tag_event(57722)

    cog.fetch_all_polls.assert_awaited_once_with(show_unpublished=False)
    rendered = sorted(
        call.args[0]["id"] for call in cog.do_update_poll_message.await_args_list
    )
    assert rendered == [1, 2]  # active OR persistent polls of the tag only
    assert cog.do_update_poll_message.await_args_list[0].kwargs.get("force") is True

    # the tag cache was dropped: a fetch now re-hits the API
    await cog.fetch_all_tags()
    assert cog.bot.polls_api.get_tags.await_count == 2


async def test_tag_event_skips_foreign_guild_tags(monkeypatch):
    install_clock(monkeypatch)
    cog = make_cog()
    cog.bot.wait_until_ready = AsyncMock()

    cog.fetch_tag = AsyncMock(
        return_value=make_tag_dict(tag=1, guild_id=999999)
    )
    cog.fetch_all_polls = AsyncMock()
    cog.do_update_poll_message = AsyncMock()

    await cog.handle_tag_event(1)

    cog.fetch_all_polls.assert_not_awaited()
    cog.do_update_poll_message.assert_not_awaited()


async def test_tag_event_tolerates_deleted_tag(monkeypatch):
    install_clock(monkeypatch)
    cog = make_cog()
    cog.bot.wait_until_ready = AsyncMock()

    cog.fetch_tag = AsyncMock(return_value=None)
    cog.fetch_all_polls = AsyncMock()

    await cog.handle_tag_event(424242)

    cog.fetch_all_polls.assert_not_awaited()


async def test_tag_event_swallows_errors(monkeypatch):
    install_clock(monkeypatch)
    cog = make_cog()
    cog.bot.wait_until_ready = AsyncMock()

    cog.fetch_tag = AsyncMock(side_effect=RuntimeError("api down"))

    await cog.handle_tag_event(57722)  # must not raise
