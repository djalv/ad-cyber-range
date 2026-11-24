"""Optional MCP adapter (spec §14). Read-only by default.

Authority flows one way: AI client -> MCP server -> application service -> engine. The MCP
server never receives hypervisor credentials, never executes exploitation, and never
reclassifies a severity set by the engine. Mutating operations require explicit approval
through the local CLI/TUI, not an AI message.
"""
