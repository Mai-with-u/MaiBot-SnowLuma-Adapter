from importlib import import_module
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock


import pytest

base = "plugins.MaiBot-SnowLuma-Adapter-main"
profiles = import_module(f"{base}.profile")
receipts = import_module(f"{base}.services.group_receipts")
QQActionService = import_module(f"{base}.services.action_service").QQActionService

MESSAGE = [{"type": "reply", "data": {"id": "-5"}}, {"type": "text", "data": {"text": "你好"}}]
PARAMS = {"message_type": "group", "group_id": "42", "message": MESSAGE}
ERROR = {"status": "failed", "retcode": 1, "message": "send group message rejected: result=241 err="}


def ok(**data):
    return {"status": "ok", "retcode": 0, "data": data}


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(receipts.asyncio, "sleep", AsyncMock())
    monkeypatch.setattr(receipts, "time", SimpleNamespace(time=lambda: 100))
    transport = SimpleNamespace(call_action=AsyncMock())
    return QQActionService(Mock(), transport, profiles.ProfileState(profiles.SNOWLUMA_PROFILE)), transport.call_action


def row(**changes):
    return dict(
        {
            "message_type": "group",
            "group_id": 42,
            "user_id": 7,
            "time": 100,
            "message_id": -123,
            "message_seq": 11,
            "message": MESSAGE,
        },
        **changes,
    )


@pytest.mark.asyncio
async def test_delayed_receipt(service):
    actions, call = service
    call.side_effect = [ERROR, ok(user_id=7), ok(messages=[]), ok(messages=[row()]), ok(**row())]
    assert await actions.call_action("send_msg", PARAMS) == ok(message_id=-123)
    assert [c.args[0] for c in call.await_args_list] == [
        "send_msg",
        "get_login_info",
        "get_group_msg_history",
        "get_group_msg_history",
        "get_msg",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "rows",
    [
        [row(time=99), row(user_id=8), row(group_id=43), row(message_seq=0), row(message=MESSAGE[1:])],
        [row(), row(message_id=124)],
        [],
    ],
)
async def test_unconfirmed(service, rows):
    actions, call = service
    call.side_effect = [ERROR, ok(user_id=7)] + [ok(messages=rows)] * 5
    with pytest.raises(RuntimeError, match="result=241.*群历史"):
        await actions.call_action("send_msg", PARAMS)
    assert all(c.args[0] == "get_group_msg_history" for c in call.await_args_list[2:])


@pytest.mark.asyncio
@pytest.mark.parametrize("detail", [row(message_seq=0), row(message_seq=12), row(user_id=8)])
async def test_repeat_and_invalid_receipt(service, detail):
    actions, call = service
    call.side_effect = [ERROR, ok(user_id=7), ok(messages=[row()]), ok(**detail), ERROR]
    with pytest.raises(RuntimeError, match="result=241.*真实序号"):
        await actions.call_action("send_msg", PARAMS)
    with pytest.raises(RuntimeError, match="同内容请求重复"):
        await actions.call_action("send_msg", PARAMS)
    assert call.await_count == 5


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params,error",
    [
        (PARAMS, dict(ERROR, message="send group message rejected: result=110 err=")),
        ({"message_type": "private", "user_id": 7, "message": MESSAGE}, ERROR),
        (dict(PARAMS, message=[{"type": "image", "data": {"file": "abc"}}]), ERROR),
    ],
)
async def test_no_lookup(service, params, error):
    actions, call = service
    call.return_value = error
    with pytest.raises(RuntimeError, match="对端动作返回失败"):
        await actions.call_action("send_msg", params)
    call.assert_awaited_once_with("send_msg", params)


@pytest.mark.asyncio
async def test_history_failure(service):
    actions, call = service
    call.side_effect = [ERROR, ok(user_id=7), TimeoutError("history timeout")]
    with pytest.raises(RuntimeError, match="result=241.*history timeout"):
        await actions.call_action("send_msg", PARAMS)
