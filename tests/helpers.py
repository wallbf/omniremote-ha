from __future__ import annotations

import asyncio
import socket

from aiohttp import web


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


async def start_app(app: web.Application):
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    port = free_port()
    site = web.TCPSite(runner, "127.0.0.1", port)
    await site.start()
    return f"http://127.0.0.1:{port}", runner


async def health_app(devices=None):
    app = web.Application()

    async def health(request):
        return web.json_response({"ok": True, "version": "0.1.0"})

    async def device_list(request):
        return web.json_response({"ok": True, "devices": devices or []})

    app.router.add_get("/v1/health", health)
    app.router.add_get("/v1/devices", device_list)
    return app


async def call_with_timeout(awaitable, seconds=5):
    return await asyncio.wait_for(awaitable, seconds)
