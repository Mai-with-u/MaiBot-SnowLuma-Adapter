# MaiBot OneBot 适配器（SnowLuma / NapCat）

支持 MaiBot 1.4.4 至 1.5.99，宿主需包含插件配置「先迁移、后重建」的主程序修复。未包含该修复的 1.4.4 仍会在升级旧配置时丢字段，不能仅凭版本号判断。

连接 SnowLuma / NapCat 及其他 OneBot v11 实现的 MaiBot 适配器插件。

1.0 版起，本插件同时支持两类客户端：连接建立后自动判断连接方为 NapCat 还是 Snowluma

## OneBot v11 标准模式

1.3 版在原插件内增加通用模式，插件 ID `maibot-team.snowluma-adapter`、网关名、原 API、账号归属及配置位置保持不变。QQ 官方适配器的身份同步和仅身份查询租约继续调用原接口。

- `client.client_type = "auto"`（默认）：识别 SnowLuma / NapCat 时沿用对应专用逻辑，其他实现使用标准模式。
- `snowluma` / `napcat`：沿用原有文件、合并转发、语音和通知处理，不受标准模式的动作限制。
- `onebot_v11`：明确使用标准模式，字符串消息按 CQ 码解析；只允许标准动作及消息段，Host 的账号、群和消息 ID 转换为整数动作参数。文件上传、发送合并转发、厂商戳一戳、表情表态及 QZone 等扩展调用明确报错；扩展工具不向模型开放。

原 `adapter.snowluma.*` 和 `adapter.napcat.*` API 保留，并新增等价的 `adapter.onebot.*` 别名。前缀不切换客户端模式。

目前支持 `ws://主机:端口` 正向 WebSocket 根路径连接，不支持反向 WS、HTTP 或 OneBot v12。原有客户端配置无需修改；接入其他实现时可在插件配置页选择标准模式。

自动化测试包含原有功能回归、标准模式限制、CQ 码和本地模拟 WebSocket 收发；实际客户端的媒体可访问性与扩展能力仍以所用版本为准。

## 使用方法

1.在 Maibot webui中插件市场下载或者github下载压缩包并解压到插件plugins目录

2.在napcat/snowluma中创建正向ws(ws服务器)连接，记录端口和token连接令牌

3.在适配器配置中正确填写对应的端口的token令牌

4.在 Maibot Webui中的适配器设置中的 "黑白名单规则" 配置群权限，默认全部阅读（就是所有群消息都接受），可以自行改为全部不阅读（只添加阅读的群号）

## 入站图片与表情包

兼容 LuckyLilliaBot 的图片 `data.subType` 字段及独立的 `mface` 商城表情段，
同时保留 NapCat / SnowLuma 的 `data.sub_type` 字段支持。普通图片（子类型 `0`）
与自定义表情（子类型 `1`）分别传给 MaiBot 的图片与表情包组件；
商城表情按表情包下载并传递，消息的 `is_emoji` 标记跟随实际转换结果。
摘要 `summary` 仅是显示文字，不用于将普通图片或无子类型图片推断为表情包。
若两种子类型字段同时存在，以 `sub_type` 为准，包括显式的 `0`。

字段依据：[LuckyLilliaBot 入站转换](https://github.com/LLOneBot/LuckyLilliaBot/blob/dc2b2b90092ef0f571b5546878288b83fff1e436/src/onebot11/transform/message/incoming.ts#L79-L89)
及 [QQ 图片子类型定义](https://github.com/LLOneBot/LuckyLilliaBot/blob/dc2b2b90092ef0f571b5546878288b83fff1e436/src/ntqqapi/types/msg.ts#L147-L150)。

## 与 QQ 官方适配器同步成员身份

同时运行新版 QQ 官方适配器时，可在官方侧先绑定真实群号，并将「关联QQ号」填为本连接器登录的 QQ 号。之后官方适配器通过公开的 `identity_observations` API 获取指定账号、指定群的短期消息指纹和昵称、群名片；双向唯一的三条不同正文匹配成功后，自动建立本群用户身份对应关系，无需成员发送验证码。

本连接器不保存官方 OpenID 映射，也不缓存聊天正文。观察缓存最多 2000 条、每群 128 条，120 秒过期，断开连接时清空；私聊不采集。短文本和媒体消息不作为身份确认依据，但可为已确认的 QQ 号刷新名称。映射由官方适配器独立保存和管理，不用于管理员身份认证。

官方适配器还提供默认关闭的「SL 仅作身份查询」开关。启用后，由在线的官方适配器每 5 秒续期 `identity_only_lease`，本连接器才暂停对应账号的群消息、私聊和通知向 MaiBot 投递，同时通过标准网关状态撤销 Host 出站路由，避免同一条回复被两个适配器各发送一次；底层连接、群身份采集和查询继续运行。租约固定 15 秒有效，普通身份查询不会续期；停止续期后由独立到期任务恢复收发路由，不依赖新消息到达。断连、停用或重启清空，无任何持久化暂停开关，被暂停的消息不补投。

支持运行标记接口的 MaiBot 会在适配器列表中显示「仅身份查询」。本连接器通过通用能力 `runtime.set_status_badges` 上报标记和实际租约的到期时间，续期更新、释放或断连清除；主程序和浏览器按期限自动移除过期标记，不根据配置开关推断，也不需要按插件 ID 特判。旧主程序不支持该接口时会记录上报失败，租约控制仍独立生效。

身份查询模式中的指纹采集不受 SL 的发送者黑名单、正则黑白名单、机器人过滤或自身消息过滤限制，也不会经过 Host 的 SL 聊天名单校验；官方适配器仍只查询其已绑定的群。采集到的消息仅用于身份匹配，不投递给 MaiBot。租约结束后，新消息重新遵守 SL 原有过滤规则；即使租约在解析过程中到期，已绕过名单的那条消息也不会补投给 MaiBot。

## 群消息发送确认

SnowLuma 群聊发送返回 `result=241` 时，适配器最多用 12 秒查询群历史，无需开启自身消息上报。
仅对文本、回复、@ 和 QQ 表情组成的消息核对账号、群号、时间和完整内容，再用 `get_msg` 核实消息 ID 和群序号。
同群 30 秒内重复发送相同内容、匹配不唯一或查询失败时，保留错误，不自动重发。

连接 SnowLuma 时，群消息及合并转发在动作返回后还会查询对应消息，
只有消息 ID、目标群和正数群消息序号均匹配，才向 MaiBot 报告发送成功。
本地合成记录（序号为 0）、仅受理的异步动作或查询失败会报告失败；
“投递未确认”表示尚无真实群消息回执，消息仍可能迟到，适配器不会自动重发。

## 文本转 QQ 表情

在 WebUI 的适配器「插件设置」中开启「启用文本转QQ表情」（默认关闭），
或将 `[plugin]` 下的 `enable_text_face_conversion` 设为 `true`。
发送时，`[流泪]` 和 `/流泪` 均会转换为对应的 QQ 原生表情，支持连续或混合使用（如 `[流泪]/捂脸`）；
空格、标点、其他消息段和未知名称保持原样。名称必须完整匹配，
例如 `/捂脸不存在` 和 `[流泪不存在]` 不会被部分转换，只转换映射表中存在的表情名。
群聊、私聊及合并转发节点均生效，修改开关后对后续发送生效。

## 文本转 @

在「插件设置」开启「启用文本转@」（默认关闭），对应
`[plugin].enable_text_at_conversion = true`。群聊发送文本中的 `@QQ号`、
`@群名片`、`@昵称` 必须完整、唯一匹配当前群成员才转换为实际 @；
未知名称、重名、邮箱及查询失败时的文本保持原样，不自动转换 @全体成员。
真实 @ 的相邻去重始终生效，不受文本转换开关控制。
相邻的同目标 @（包括中间仅有空格或制表符）合并为一个，兼容宿主已有的实际 @；
不同目标、隔着正文或换行的 @ 保留。私聊与历史合并转发内容不处理。
修改开关后对后续发送生效。

## 其他插件调用 API

通过 SDK 的 `ctx.api.call` 调用，两种前缀均使用 `version="1"`：

```python
member = await self.ctx.api.call(
    "adapter.snowluma.group.get_group_member_info",
    version="1",
    group_id=123456,
    user_id=654321,
)
# 将上面的 adapter.snowluma. 替换为 adapter.napcat.，调用行为完全相同。

data = await self.ctx.api.call(
    "adapter.snowluma.action.call_data",
    version="1",
    action_name="get_group_info",
    params={"group_id": 123456},
)
```

`await self.ctx.api.list()` 可查看已注册的两组名称。前缀不会切换客户端类型；
实际能力仍取决于当前连接的客户端，两个前缀下的 QZone API 均仅支持 SnowLuma。

### 动作发现

`client.client_type = "auto"` 时，登录后会查询 `get_supported_actions`。支持发现的客户端应返回
`{"status":"ok","retcode":0,"data":{"actions":["get_custom_data"]},"echo":"请求的 echo"}`，
其中 `actions` 是当前连接完整的动作名单。客户端未提供动作发现时，通用调用按当前画像运行。

`ctx.api.list()` 会列出这条连接注册的 `adapter.onebot.raw.<动作名>`。调用时通过 `params` 传递协议端需要的参数，
例如 `await self.ctx.api.call("adapter.onebot.raw.get_custom_data", params={"key": "value"})`。
已有的 `adapter.onebot.action.call` 和 `call_data` 也可以调用名单里的动作。断线后动态 API 下线，重连后重新注册。

## 能力差异参考

| 维度 | napcat 画像 | snowluma 画像 |
| --- | --- | --- |
| 发送动作 | `send_group_msg` / `send_private_msg` | 通用 `send_msg` + `message_type` |
| 出站文件 | 内联 `file` 段 | 拆独立 `upload_group_file` / `upload_private_file` |
| 合并转发参数键 | `message` | `messages` |
| 语音 `get_record` 格式 | `wav` | `mp3`（silk 自动转码兜底） |
| QZone API | 不支持（显式报错） | 支持 |

token 鉴权不区分画像：连接时同时附带 `Authorization: Bearer` 头与 URL
`access_token` 参数（OneBot v11 两种标准方式），两类服务端各取所需。

```


## 配置页运行时控件

需要支持运行时控件的新版主程序及 SDK >= 2.19.0。

配置页新增 QQ 连接器状态及“重新连接”按钮。登录仍由 SnowLuma / NapCat 客户端完成：OneBot 接口没有统一扫码登录协议，因此此处不显示二维码。

本地开发可设置 `MAIBOT_PLUGIN_SDK_PATH` 指向新版 SDK 仓库，然后重启主程序。
