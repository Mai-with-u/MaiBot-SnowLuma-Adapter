"""Regression tests for private poke actor detection (issue #32)."""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType

import pytest

PACKAGE = "sl_poke_notice_test"
package = ModuleType(PACKAGE)
package.__path__ = [str(Path(__file__).resolve().parents[1])]
sys.modules[PACKAGE] = package
QQNoticeTextRenderer = import_module(f"{PACKAGE}.codecs.notice.renderer").QQNoticeTextRenderer


async def _resolve(group_id: str, user_id: str, default: str) -> str:
    return f"name:{user_id}" if user_id else default


@pytest.mark.asyncio
async def test_private_self_poke_echo_is_suppressed() -> None:
    """NapCat private poke: user_id is the peer, sender_id is the actor."""

    renderer = QQNoticeTextRenderer()
    text = await renderer._build_poke_notice_text(
        {
            "user_id": "10001",  # peer
            "sender_id": "90001",  # bot
            "target_id": "10001",
            "notice_type": "notify",
            "sub_type": "poke",
        },
        _resolve,
        group_id="",
        self_id="90001",
    )
    assert text == ""


@pytest.mark.asyncio
async def test_private_peer_poke_is_kept() -> None:
    renderer = QQNoticeTextRenderer()
    text = await renderer._build_poke_notice_text(
        {
            "user_id": "10001",
            "sender_id": "10001",
            "target_id": "90001",
            "notice_type": "notify",
            "sub_type": "poke",
        },
        _resolve,
        group_id="",
        self_id="90001",
    )
    assert "发起了戳一戳" in text
    assert "name:10001" in text


@pytest.mark.asyncio
async def test_group_self_poke_still_suppressed_without_sender_id() -> None:
    renderer = QQNoticeTextRenderer()
    text = await renderer._build_poke_notice_text(
        {
            "user_id": "90001",
            "target_id": "10001",
            "notice_type": "notify",
            "sub_type": "poke",
        },
        _resolve,
        group_id="12345",
        self_id="90001",
    )
    assert text == ""


@pytest.mark.asyncio
async def test_group_peer_poke_is_kept() -> None:
    renderer = QQNoticeTextRenderer()
    text = await renderer._build_poke_notice_text(
        {
            "user_id": "10001",
            "target_id": "90001",
            "notice_type": "notify",
            "sub_type": "poke",
        },
        _resolve,
        group_id="12345",
        self_id="90001",
    )
    assert "name:10001" in text
    assert "name:90001" in text
