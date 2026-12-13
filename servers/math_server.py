from mcp.server.mcpserver import MCPServer

# FastMCP got renamed to MCPServer in v2, took me a while to figure out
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
    # runs on stdio, dont use print here it breaks the conection
    mcp.run()
