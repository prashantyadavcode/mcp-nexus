import asyncio
import sys

from mcp import ClientSession, StdioServerParameters, stdio_client


async def main():
    # client starts the server by itself as a child proccess
    params = StdioServerParameters(command=sys.executable, args=["servers/math_server.py"])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            # handshake first, otherwise nothing works
            await session.initialize()

            tools = await session.list_tools()
            for t in tools.tools:
                print(f"{t.name}: {t.description}")
                # its input_schema in v2 not inputSchema
                print(f"   schema: {t.input_schema}")

            result = await session.call_tool("multiply", {"a": 6, "b": 7})
            print("\nmultiply(6, 7) =", result.content[0].text)


asyncio.run(main())
