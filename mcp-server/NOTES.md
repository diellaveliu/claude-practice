# What I learned in the MCP course

*Based on `server.py` and `mcp_client.py` in this folder.*

## The big idea
MCP (Model Context Protocol) is a standard way to give Claude access to outside data and actions. My server wraps the todo API (`localhost:3000`) so Claude can read and change my todos. It is built with the Python SDK's `FastMCP`, and the same server works with Claude Code, the MCP Inspector and my own client.

## The three building blocks

| Primitive | Who controls it | My example | What it does |
|---|---|---|---|
| **Tool** | Claude (the model) | `add_todo` | Performs an action, like a POST. |
| **Resource** | The app | `todos://list` and `todos://list/{todo_id}` | Gives read-only data, like a GET. |
| **Prompt** | The user | `plan_day` | Provides a reusable message template. It shows up as the slash command `/mcp__todos__plan_day`. |

1. **Tools (lesson 3).** A tool is a decorated Python function. The type hints and `Field(description=...)` become the JSON schema Claude reads, so clear descriptions help Claude choose and call the tool correctly. Errors such as an empty title or an unreachable API are raised as clear messages.
2. **Resources (lesson 6).** A direct resource has a fixed URI (`todos://list`). A templated resource has parameters in the URI (`todos://list/{todo_id}`). Each declares a MIME type, JSON for the list and plain text for a single todo.
3. **Prompts (lesson 8).** These are templates the user triggers. `plan_day` takes a `focus` argument and builds the instructions for planning my day. It tells Claude to ask before adding todos.

## Building a client (lessons 5, 7, 9)
- `MCPClient` wraps `ClientSession` and `stdio_client`. `AsyncExitStack` keeps the connection open until `close()`, and `async with` handles setup and cleanup.
- It has matching methods for each primitive: `list_tools` and `call_tool`, `read_resource` (parses JSON automatically), and `list_prompts` and `get_prompt`.

## Practical lessons
- **stdio transport:** the client starts the server as a subprocess and talks to it over stdin/stdout. Never `print()` to stdout in the server, because that corrupts the protocol.
- **Config:** the API URL comes from the `TODO_API_URL` environment variable, with a localhost default.
- **Testing:** the MCP Inspector, my own `mcp_client.py`, and Claude Code (`/mcp`) all work. `mcp_client.py` created the "Demo from mcp_client.py" todo.
- **Restarts:** after changing server code, reconnect with `/mcp`.

## Next steps
- Add `complete_todo` and `delete_todo` tools. Today Claude can only add todos.
- Clean up the duplicate todos (#4/#5 and #8/#12).
