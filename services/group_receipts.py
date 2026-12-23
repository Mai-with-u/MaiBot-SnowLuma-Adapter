"""按 SnowLuma 群历史核实 result=241 的延迟回执。"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Dict, List, Mapping, Optional, Tuple
import asyncio
import time

if TYPE_CHECKING:
    from ..transport import QQTransportClient


Segments = Tuple[Tuple[str, str], ...]


def _segments(message: Any) -> Segments:
    """仅比对可无损识别的消息段，保留空白、顺序、引用和提及对象。"""
    if not isinstance(message, list):
        return ()
    parts: List[Tuple[str, str]] = []
    fields = {"text": "text", "reply": "id", "at": "qq", "face": "id"}
    for segment in message:
        if not isinstance(segment, Mapping):
            return ()
        kind = segment.get("type")
        data = segment.get("data")
        if not isinstance(kind, str) or kind not in fields or not isinstance(data, Mapping):
            return ()
        value = data.get(fields[kind])
        if isinstance(value, bool) or not isinstance(value, (str, int)) or value == "":
            return ()
        if kind == "text" and parts and parts[-1][0] == "text":
            parts[-1] = ("text", parts[-1][1] + str(value))
        else:
            parts.append((kind, str(value)))
    return tuple(parts)


@dataclass
class GroupSend:
    group_id: str
    content: Segments
    started: int
    ambiguous: bool = False


class GroupReceipts:
    def __init__(self, transport: "QQTransportClient") -> None:
        self._transport = transport
        self._recent: Dict[Tuple[str, Segments], GroupSend] = {}

    def clear(self) -> None:
        for attempt in self._recent.values():
            attempt.ambiguous = True
        self._recent.clear()

    def track(self, params: Mapping[str, Any]) -> Optional[GroupSend]:
        content = _segments(params.get("message"))
        if not content:
            return None
        now = int(time.time())
        self._recent = {key: item for key, item in self._recent.items() if now - item.started <= 30}
        key = (str(params["group_id"]), content)
        previous = self._recent.get(key)
        # 同群短时间内重复发送相同内容时，无法判断回执属于哪次请求。
        if previous is not None:
            previous.ambiguous = True
        attempt = GroupSend(key[0], content, now, previous is not None)
        self._recent[key] = attempt
        return attempt

    async def find(self, attempt: GroupSend) -> Mapping[str, Any]:
        if attempt.ambiguous:
            raise RuntimeError("同内容请求重复或连接已切换")
        login = await self._query("get_login_info", {})
        account = str(login.get("user_id"))
        if not account.isdecimal() or int(account) <= 0:
            raise RuntimeError("无法确认当前账号")
        for delay in (0, 1, 2, 3, 3):
            if delay:
                await asyncio.sleep(delay)
            data = await self._query("get_group_msg_history", {"group_id": attempt.group_id, "count": 30})
            if attempt.ambiguous:
                raise RuntimeError("同内容请求重复或连接已切换")
            messages = data.get("messages")
            if not isinstance(messages, list):
                raise RuntimeError("群历史缺少 messages 列表")
            now = int(time.time())
            matches = [
                item
                for item in messages
                if isinstance(item, Mapping)
                and item.get("message_type") == "group"
                and str(item.get("group_id")) == attempt.group_id
                and str(item.get("user_id")) == account
                and type(item.get("time")) is int
                and attempt.started <= item["time"] <= now
                and type(item.get("message_seq")) is int
                and item["message_seq"] > 0
                and type(item.get("message_id")) is int
                and item["message_id"] != 0
                and _segments(item.get("message")) == attempt.content
            ]
            if len(matches) > 1:
                raise RuntimeError("群历史存在多条匹配消息")
            if matches:
                return matches[0]
        raise RuntimeError("群历史中未找到匹配的自身消息")

    async def _query(self, action: str, params: Dict[str, Any]) -> Mapping[str, Any]:
        response = await self._transport.call_action(action, params)
        data = response.get("data")
        if response.get("status") != "ok" or response.get("retcode") != 0 or not isinstance(data, Mapping):
            raise RuntimeError(f"{action} 查询失败: {response.get('wording') or response.get('message')}")
        return data
