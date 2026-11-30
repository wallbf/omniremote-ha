# OmniRemote for Home Assistant

This is the thin Home Assistant client for the
[OmniRemote](https://github.com/wallbf/omniremote) core engine.  It does not
talk to a TV directly and it contains no vendor addresses, credentials or
business logic.  It connects to one OmniRemote JSON API endpoint and mirrors
whatever devices the core reports.

## Requirements

- Home Assistant 2024.6 or newer.
- The `omniremote` core, reachable through either:
  - a Unix socket such as `/share/omniremote/control.sock` (recommended when
    the core runs as a co-located HAOS add-on), or
  - an HTTP URL such as `http://127.0.0.1:8787`.

## Installation

1. In HACS, add this repository as a custom **Integration** repository.
2. Install **OmniRemote** and restart Home Assistant.
3. Add the integration from **Settings → Devices & services**.
4. Choose the connection type, enter the socket path or URL, and submit.

The setup form performs a real `GET /v1/health` request before creating the
entry.  A duplicate endpoint is rejected by its unique ID.

## Entities

The integration reads `devices[]` and each device's `supported_keys` from the
core on every poll (ten seconds by default).  For every device it creates:

- one `remote` entity with `send_command`, `turn_on` and `turn_off`;
- one `switch` entity for explicit power on/off;
- one `binary_sensor` connectivity entity;
- one `button` per supported key, except `power` (the switch owns power so the
  idempotent power state machine is always used).

Adding a new device only requires adding it to the core configuration.  Adding
a new key to a driver automatically creates the button; no integration change
is needed.

Power buttons and switches call `POST /v1/devices/{id}/power`.  Key buttons call
`POST /v1/devices/{id}/keys`.  The core keeps the five-second admission gate and
twenty-second confirmation window, so concurrent power requests surface as a
handled service error instead of toggling twice.

## Connection settings

| Type | Field | Example |
| --- | --- | --- |
| `unix` | Unix socket path | `/share/omniremote/control.sock` |
| `http` | HTTP URL | `http://127.0.0.1:8787` |

The options flow can change the endpoint later.  The client creates its own
`aiohttp` session for Unix sockets because Home Assistant's shared connector is
TCP-only; that session is closed on unload.

## Security

- The integration stores only the endpoint, not keys or device secrets.
- The core owns pairing and key storage.  Keep the TCP API on loopback or a
  trusted management network because the core API has no authentication.
- No entity calls a device driver directly; all commands pass through the
  core's serial queue and safety gates.

## Tests

The test suite is offline.  It exercises the real client against a local
`aiohttp` server, the pure entity mapper, Config Flow and options logic with a
minimal Home Assistant stub, dynamic platform setup, translations, manifest,
HACS metadata and cross-repository key parity.

```sh
python -m pytest
```

The integration is compatible with Home Assistant's real module layout, but a
full Home Assistant runtime is not started by these tests.

## 中文说明

本仓库是 OmniRemote 核心引擎的薄 Home Assistant 客户端，遵循 HACS 集成规范。
它不直接连接电视，也不包含厂商地址、密钥或业务逻辑，只把核心 API 返回的
`devices[]` 和 `supported_keys` 映射成 Home Assistant 实体。

每台设备会生成一个 `remote`、一个电源 `switch`、一个连通性
`binary_sensor`，以及除 `power` 外每个受支持按键对应的 `button`。电源操作
统一走核心的幂等状态机，按键操作走串行命令队列。

安装方式：在 HACS 中添加本仓库为自定义集成仓库，安装 OmniRemote 后重启，
再到“设置 → 设备与服务”添加集成，填写 Unix Socket 路径（同机 Add-on 推荐
`/share/omniremote/control.sock`）或 HTTP 地址（例如
`http://127.0.0.1:8787`）。配置流程会先请求 `/v1/health` 验证连通性。

安全提示：集成只保存连接端点，不保存设备密钥；核心 TCP API 没有认证，应仅
绑定回环地址或可信管理网络。

## License

MIT.  See `LICENSE`.
