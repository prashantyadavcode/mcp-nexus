from mcp.server.mcpserver import MCPServer  # MCP SDK v2 (v1 called this FastMCP)

mcp = MCPServer("math")


@mcp.tool()
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b


@mcp.tool()
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b


if __name__ == "__main__":
    mcp.run()  # talks over stdin/stdout ("stdio transport") - never print() to stdout here
