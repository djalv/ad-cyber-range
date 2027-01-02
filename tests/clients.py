"""An AI client, in the process of the test."""

import asyncio

from mcp.client import Client

from adlab import service
from adlab.assistant.server import build_server
from adlab.models import Role


def ask(*requests, role=Role.OPERATOR, is_on=True):
    """Send requests in one session, the way a client does; the operator turned it on before."""
    if is_on:
        service.enable_assistant(role)

    async def _ask():
        async with Client(build_server(role)) as client:
            return [await client.call_tool(name, arguments) for name, arguments in requests]

    return asyncio.run(_ask())


def list_tools(role=Role.OPERATOR):
    """List what a server offers."""

    async def _list():
        async with Client(build_server(role)) as client:
            return (await client.list_tools()).tools

    return asyncio.run(_list())
