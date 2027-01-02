"""An AI client, in the process of the test."""

import asyncio

from mcp.client import Client

from adlab.assistant.server import build_server


def ask(*requests, **choices):
    """Send requests in one session, the way a client does."""

    async def _ask():
        async with Client(build_server(**choices)) as client:
            return [await client.call_tool(name, arguments) for name, arguments in requests]

    return asyncio.run(_ask())


def list_tools(**choices):
    """List what a server offers."""

    async def _list():
        async with Client(build_server(**choices)) as client:
            return (await client.list_tools()).tools

    return asyncio.run(_list())
