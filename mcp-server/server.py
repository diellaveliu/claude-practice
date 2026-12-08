"""MCP server that lets Claude talk to the todo API in ../server (localhost:3000).

Run the todo API first (cd server && npm start), then test this server
with the MCP Inspector or connect it to Claude Code.
"""
import os

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.prompts import base
from pydantic import Field

API_URL = os.environ.get("TODO_API_URL", "http://localhost:3000/api/todos")

mcp = FastMCP("todos")


# Lesson 3 of the course: a tool is a decorated Python function. The type hints
# and Field descriptions become the JSON schema that Claude reads.
@mcp.tool(
    name="add_todo",
    description="Add a new todo item to the user's todo list and return the created item.",
)
def add_todo(
    title: str = Field(description="Short text of the todo, e.g. 'Learn MCP'"),
) -> dict:
    title = title.strip()
    if not title:
        raise ValueError("title must not be empty")
    try:
        response = httpx.post(API_URL, json={"title": title}, timeout=10)
        response.raise_for_status()
    except httpx.ConnectError:
        raise RuntimeError(
            "Cannot reach the todo API. Start it with: cd server && npm start"
        )
    return response.json()


def _fetch_todos() -> list[dict]:
    try:
        response = httpx.get(API_URL, timeout=10)
        response.raise_for_status()
    except httpx.ConnectError:
        raise RuntimeError(
            "Cannot reach the todo API. Start it with: cd server && npm start"
        )
    return response.json()


# Lesson 6: resources are read-only data (like GET handlers), controlled by the app.
# A direct resource has a fixed URI...
@mcp.resource("todos://list", mime_type="application/json")
def list_todos() -> list[dict]:
    return _fetch_todos()


# ...and a templated resource has parameters in the URI ({todo_id}).
@mcp.resource("todos://list/{todo_id}", mime_type="text/plain")
def get_todo(todo_id: str) -> str:
    for todo in _fetch_todos():
        if str(todo["id"]) == todo_id:
            status = "done" if todo["done"] else "open"
            return f"#{todo['id']} {todo['title']} [{status}]"
    raise ValueError(f"Todo with id {todo_id} not found")


# Lesson 8: prompts are reusable message templates the *user* triggers
# (in Claude Code they show up as slash commands, e.g. /mcp__todos__plan_day).
@mcp.prompt(
    name="plan_day",
    description="Turn the open todos into a short, ordered plan for the day.",
)
def plan_day(
    focus: str = Field(description="What matters most today, e.g. 'finish MCP course'"),
) -> list[base.Message]:
    prompt = f"""
Look at my todo list using the resource todos://list.

My focus today is: {focus}

Write a short plan for the day: put the open todos in a sensible order, say
which ones support my focus, and suggest anything missing. If something is
missing, offer to add it with the add_todo tool (ask me before adding).
"""
    return [base.UserMessage(prompt)]


if __name__ == "__main__":
    # stdio transport: the client (Inspector / Claude Code) starts this process
    # and talks to it over stdin/stdout, so never print() to stdout here.
    mcp.run(transport="stdio")
