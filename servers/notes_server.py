from pathlib import Path

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("notes")

# notes get saved as txt files in the notes folder
NOTES_DIR = Path(__file__).parent.parent / "notes"
NOTES_DIR.mkdir(exist_ok=True)


@mcp.tool()
def save_note(title: str, text: str) -> str:
    """Save a note with a short title. Overwrites if the title exists."""
    (NOTES_DIR / f"{title}.txt").write_text(text)
    return f"Saved note '{title}'"


@mcp.tool()
def list_notes() -> list[str]:
    """List the titles of all saved notes."""
    return [p.stem for p in NOTES_DIR.glob("*.txt")]


@mcp.tool()
def read_note(title: str) -> str:
    """Read the text of a note by its title."""
    path = NOTES_DIR / f"{title}.txt"
    return path.read_text() if path.exists() else f"No note called '{title}'"


if __name__ == "__main__":
    mcp.run()
