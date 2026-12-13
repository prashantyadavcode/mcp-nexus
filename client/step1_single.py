import asyncio
import sys

from mcp import ClientSession, StdioServerParameters, stdio_client


async def main():
    # The client STARTS the server as a child process and talks to it over stdio
    params = StdioServerParameters(command=sys.executable, args=["servers/math_server.py"])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()  # MCP handshake

            tools = await session.list_tools()
            for t in tools.tools:
                print(f"{t.name}: {t.description}")
                print(f"   schema: {t.input_schema}")  # v2 uses snake_case (v1: inputSchema)

            result = await session.call_tool("multiply", {"a": 6, "b": 7})
            print("\nmultiply(6, 7) =", result.content[0].text)


asyncio.run(main())
