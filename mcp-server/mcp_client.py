"""A small MCP client for server.py (lessons 5, 7 and 9 of the course).

The course never shows the wiring, so it is here: AsyncExitStack keeps the stdio
connection and the ClientSession open until close() is called.

Run:  .venv\\Scripts\\python mcp_client.py   (todo API must be running)
"""
import asyncio
import json
import sys
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl


class MCPClient:
    def __init__(self, command: str, args: list[str]):
        self._params = StdioServerParameters(command=command, args=args)
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None

    async def connect(self):
        read, write = await self._stack.enter_async_context(stdio_client(self._params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()

    def session(self) -> ClientSession:
        if self._session is None:
            raise ConnectionError("Client not connected. Use 'async with MCPClient(...)'.")
        return self._session

    async def close(self):
        await self._stack.aclose()
        self._session = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, *exc):
        await self.close()

    # Lesson 5: tools
    async def list_tools(self) -> list[types.Tool]:
        return (await self.session().list_tools()).tools

    async def call_tool(self, tool_name: str, tool_input: dict) -> types.CallToolResult:
        return await self.session().call_tool(tool_name, tool_input)

    # Lesson 7: resources
    async def read_resource(self, uri: str) -> Any:
        result = await self.session().read_resource(AnyUrl(uri))
        resource = result.contents[0]
        if isinstance(resource, types.TextResourceContents):
            if resource.mimeType == "application/json":
                return json.loads(resource.text)
            return resource.text
        return resource  # binary content: hand it back untouched

    # Lesson 9: prompts
    async def list_prompts(self) -> list[types.Prompt]:
        return (await self.session().list_prompts()).prompts

    async def get_prompt(self, prompt_name: str, args: dict[str, str]):
        return (await self.session().get_prompt(prompt_name, args)).messages


async def main():
    async with MCPClient(command=sys.executable, args=["server.py"]) as client:
        print("TOOLS   :", [t.name for t in await client.list_tools()])
        print("PROMPTS :", [p.name for p in await client.list_prompts()])

        result = await client.call_tool("add_todo", {"title": "Demo from mcp_client.py"})
        print("add_todo:", result.content[0].text)

        todos = await client.read_resource("todos://list")  # parsed JSON -> list
        print("RESOURCE todos://list ->", type(todos).__name__, f"({len(todos)} items)")
        print("RESOURCE todos://list/1 ->", await client.read_resource("todos://list/1"))

        messages = await client.get_prompt("plan_day", {"focus": "finish MCP course"})
        print("PROMPT plan_day ->", messages[0].role, "|", messages[0].content.text.strip()[:80], "...")


if __name__ == "__main__":
    asyncio.run(main())
