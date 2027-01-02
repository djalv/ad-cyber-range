"""Optional MCP adapter (spec §14, ADR-0056). Read-only.

Authority flows one way: AI client -> MCP server -> application service -> engine. No operation
takes or returns a credential, a path or a command, none executes exploitation, and none
reclassifies a severity set by the engine. What changes the platform is approved by a person at the
terminal, and never by an AI's message.
"""
