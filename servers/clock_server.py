from datetime import date, datetime
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("clock")


@mcp.tool()
def now(timezone: str = "UTC") -> str:
    """Current date and time in an IANA timezone, e.g. 'Asia/Kolkata'."""
    return datetime.now(ZoneInfo(timezone)).isoformat(timespec="seconds")


@mcp.tool()
def days_between(start: str, end: str) -> int:
    """Number of days between two dates in YYYY-MM-DD format."""
    # dates come as string so convert them first
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


if __name__ == "__main__":
    mcp.run()
