import asyncio
import json
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

# using full path so it works from any folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVERS = {
    "math":  PROJECT_ROOT / "servers" / "math_server.py",
    "notes": PROJECT_ROOT / "servers" / "notes_server.py",
    "clock": PROJECT_ROOT / "servers" / "clock_server.py",
}


class MCPHub:
    def __init__(self):
        # exit stack keeps all the conections open and closes them togather
        self.stack = AsyncExitStack()
        self.sessions = {}
        # routes is like "math__add" -> ("math", "add")
        self.routes = {}
        self.tools = []

    async def connect_all(self, servers: dict):
        for name, script in servers.items():
            params = StdioServerParameters(command=sys.executable, args=[str(script)])
            read, write = await self.stack.enter_async_context(stdio_client(params))
            session = await self.stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self.sessions[name] = session

            result = await session.list_tools()
            for t in result.tools:
                # adding server name infront so two servers cant have same tool name
                qualified = f"{name}__{t.name}"
                self.routes[qualified] = (name, t.name)
                self.tools.append({
                    "type": "function",
                    "function": {
                        "name": qualified,
                        "description": t.description or "",
                        "parameters": t.input_schema,
                    },
                })
            print(f"✓ {name}: {[t.name for t in result.tools]}")

    # router - finds which server has the tool and calls it there
    async def call(self, qualified: str, args: dict) -> tuple[str, bool]:
        if qualified not in self.routes:
            return f"Unknown tool '{qualified}'. Available: {list(self.routes)}", True
        server, tool = self.routes[qualified]
        try:
            result = await self.sessions[server].call_tool(tool, args)
            text = "\n".join(
                c.text if c.type == "text" else json.dumps(c.model_dump()) for c in result.content
            )
            return text, bool(result.is_error)
        except Exception as e:
            # send the error back to llm insted of crashing
            return f"{type(e).__name__}: {e}", True

    async def close(self):
        await self.stack.aclose()


# testing hub without llm
async def _demo():
    hub = MCPHub()
    try:
        await hub.connect_all(SERVERS)
        print(await hub.call("math__add", {"a": 2, "b": 3}))
        print(await hub.call("clock__now", {"timezone": "Asia/Kolkata"}))
        print(await hub.call("notes__save_note", {"title": "hello", "text": "first note"}))
        print(await hub.call("notes__list_notes", {}))
        print(await hub.call("math__divide", {"a": 1, "b": 0}))
    finally:
        await hub.close()


if __name__ == "__main__":
    asyncio.run(_demo())
