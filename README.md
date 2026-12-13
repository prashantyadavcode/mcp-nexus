# mcp-nexus

A multi-server AI agent built from scratch in Python with the **Model Context Protocol (MCP)**.

One agent connects to **three MCP servers at once**, calls `list_tools` on each, merges everything into a single tool list, and lets an LLM plan and run **multi-step tasks** that hop between servers. Each tool call is routed to the server that owns it.

I wrote the MCP client side myself (no agent framework) so I could understand how each piece works.

```
you> How many days until 2027-01-01? Save it as a note called countdown, then list my notes
  [turn 1] → clock__now({'timezone': 'UTC'})
  [turn 2] → clock__days_between({'start': '2026-12-13', 'end': '2027-01-01'})
  [turn 3] → notes__save_note({'title': 'countdown', 'text': '19 days'})
  [turn 4] → notes__list_notes({})

agent> There are 19 days until 2027-01-01. Saved as "countdown". Your notes: countdown
```

---

## Architecture

```mermaid
flowchart LR
    U([User]) -->|task| A[agent.py<br/>agent loop]
    A <-->|messages + tool list| L[(LLM<br/>Groq / Gemini / OpenRouter)]
    A -->|tool call| H[hub.py<br/>MCP client + router]
    H -->|stdio| M[math_server.py<br/>add, multiply]
    H -->|stdio| N[notes_server.py<br/>save / list / read notes]
    H -->|stdio| C[clock_server.py<br/>now, days_between]
    N --> F[(notes/*.txt)]
```

The project has three layers, and each one does a single job:

| Layer | File(s) | Responsibility |
|---|---|---|
| **Agent loop** | `client/agent.py` | Talks to the LLM, runs the think → call tool → read result loop, and stops when the model gives a final answer |
| **MCP client + router** | `client/hub.py` | Starts and connects to every MCP server, discovers their tools, namespaces them, and routes each call to the right server |
| **MCP servers** | `servers/*.py` | Small independent programs that expose tools over MCP. They know nothing about the LLM |

### How a request flows

```mermaid
sequenceDiagram
    participant U as User
    participant A as agent.py
    participant L as LLM
    participant H as hub.py
    participant S as MCP server

    Note over H,S: Startup: connect + initialize + list_tools on every server
    U->>A: "15 percent of 354, save it as note tip"
    A->>L: system prompt + task + all tools
    L-->>A: tool_call math__multiply(354, 0.15)
    A->>H: call("math__multiply", args)
    H->>S: call_tool("multiply") on the math server
    S-->>H: 53.1
    H-->>A: ("53.1", is_error=False)
    A->>L: history + tool result
    L-->>A: tool_call notes__save_note("tip", "53.1")
    A->>H: call("notes__save_note", args)
    H->>S: call_tool("save_note") on the notes server
    S-->>A: Saved note 'tip'
    A->>L: history + tool result
    L-->>A: final text answer (no tool calls)
    A-->>U: "53.1, saved as note 'tip'"
```

### Key design decisions

- **Tool namespacing (`server__tool`).** Each tool is registered as `math__add`, `notes__save_note`, and so on. Two servers can never clash on a tool name, routing becomes a dictionary lookup (`routes["math__add"] → ("math", "add")`), and the model can see which system each tool belongs to.
- **One `AsyncExitStack` for all connections.** Every MCP connection is an async context manager. The stack keeps them all open while the agent runs and closes them together on exit.
- **Errors go back to the model, not to the user.** An unknown tool or a failing tool returns `(message, is_error=True)` as a tool result. The model reads it and usually corrects itself instead of the program crashing.
- **The LLM is swappable.** The hub produces tools in the OpenAI "function" format, so switching between Groq, Gemini and OpenRouter is a one-line change (`PROVIDER = "groq"`).
- **A turn limit (`MAX_TURNS = 10`)** stops a confused model from looping forever.

---

## Project structure

```
mcp-nexus/
├── servers/
│   ├── math_server.py      # add, multiply
│   ├── notes_server.py     # save_note, list_notes, read_note (files in notes/)
│   └── clock_server.py     # now(timezone), days_between(start, end)
├── client/
│   ├── step1_single.py     # simplest MCP client: one server, no LLM
│   ├── hub.py              # multi-server client + router (run it alone to test)
│   └── agent.py            # the agent: LLM + hub + loop
├── notes/                  # where the notes server writes .txt files
└── pyproject.toml
```

---

## Getting started

**Requirements:** Python 3.12+, [uv](https://docs.astral.sh/uv/), and a free API key from [Groq](https://console.groq.com) (no credit card).

```bash
git clone https://github.com/prashantyadavcode/mcp-nexus.git
cd mcp-nexus
uv sync
```

**1. Test one server, no LLM needed:**

```bash
uv run client/step1_single.py
```

**2. Test all servers and the router, no LLM needed:**

```bash
uv run client/hub.py
```

**3. Run the agent:**

```bash
export GROQ_API_KEY="your-key"
uv run client/agent.py
```

Type `quit` to exit.

### Things to try

| Task | What it shows |
|---|---|
| `What is 345 times 12?` | One tool on one server |
| `What time is it in Tokyo and in New York?` | Two calls to the same server |
| `Multiply 17 by 23, then save the result in a note called calc` | Two servers, chained |
| `Read my note calc and add 100 to the number in it` | Using one tool's output as the next tool's input |
| `How many days until 2027-01-01? Save it as a note called countdown, then list my notes` | All three servers in one task |
| `Write hello world in Python` | No tools: the model answers directly |

### Switching LLM provider

In `client/agent.py`, change `PROVIDER` to `"gemini"` or `"openrouter"` and export the matching key (`GEMINI_API_KEY` or `OPENROUTER_API_KEY`). All three have free tiers, with daily limits.

---

## What I learned

I built this step by step, testing each layer before adding the next. These are the things that clicked along the way.

### 1. What MCP actually is

At first I thought MCP was a way to make LLMs cheaper. It isn't. An LLM on its own is a closed box: it can't know the current time, read my files, or take actions. **Tools give it eyes and hands**, and MCP is the **standard plug** for those tools. Without a standard, every AI app writes custom code for every tool (N × M integrations). With MCP, a server written once works in any MCP client (N + M). My `notes_server.py` would work unchanged inside Claude Desktop or Cursor.

### 2. The LLM decides, the tools act

For *"what is 15 percent of 354"*, the math server didn't understand the question. The LLM did. It turned "15 percent of" into `multiply(354, 0.15)`, my server did the exact calculation locally, and the LLM wrote the final sentence. So one simple question took **two LLM calls**: one to pick the tool and one to write the answer.

The model also decides when *not* to use tools. "Write hello world in Python" used zero tools, and the notes server only runs when the task actually mentions saving or reading a note.

### 3. Build the server first, then the client

Writing the servers first made the client much easier to follow. With `MCPServer`, a plain Python function becomes a tool, and **the type hints and docstring become the schema and description the LLM reads**. Seeing the auto-generated JSON schema printed in `step1_single.py` made that obvious.

### 4. The core client mechanic is just four calls

`stdio_client` → `ClientSession.initialize()` → `list_tools()` → `call_tool()`. The client launches the server as a child process and talks to it over stdin/stdout. Everything else in the project is built on those four calls.

### 5. Gotchas I hit

- **Never `print()` inside a stdio server.** stdout *is* the protocol channel, so a stray print corrupts the connection. Debug output has to go to stderr.
- **MCP SDK v2 renamed things.** `uv add mcp` installed v2, so tutorial code failed: `FastMCP` is now `MCPServer` (`from mcp.server.mcpserver import MCPServer`), `inputSchema` is now `input_schema`, and `isError` is now `is_error`. Lesson: check the installed version before copying examples.
- **Relative paths break depending on where you run from.** I switched the server paths in `hub.py` to absolute ones built from `__file__`.
- **Ctrl+C prints a long traceback** while the three server connections shut down. It's harmless, but typing `quit` exits cleanly.

### 6. Local models vs free APIs

I started with a local model (Qwen3 8B through Ollama), which is completely free and offline, but it was **slow** on my laptop, partly because of its "thinking" step. I moved to **Groq's free tier**, which is much faster. Because I'd kept the MCP layer separate from the LLM, **`hub.py` didn't change at all**. Only the agent loop changed, and I saw the differences between API formats:

| | Ollama | OpenAI-compatible (Groq, Gemini, OpenRouter) |
|---|---|---|
| Tool arguments | Already a dict | A JSON string, so it needs `json.loads` |
| Tool result message | `tool_name` | `tool_call_id` (required) |

I also learned that no API is "free forever". Free tiers have rate limits (requests per minute and per day) and can change, so the code makes switching providers a one-line change.

### 7. Agents have no memory unless you give them one

Each new `you>` line starts a fresh conversation, because `run_agent` builds a new `messages` list each time. Asking "save that in a note" after a previous answer doesn't work, because the agent doesn't know what "that" is. Memory is just keeping the message history around.

### 8. Keep API keys out of code and out of git

The key lives in an environment variable (`export GROQ_API_KEY=...`) and is read with `os.environ`, so it never ends up in a file that git can push. If a key is ever exposed (even pasted into a chat), revoke it and create a new one.

---

## Next steps

- [ ] Conversation memory across tasks
- [ ] Clean exit on Ctrl+C
- [ ] Approval prompt (`y/n`) before a tool writes anything
- [ ] Run parallel tool calls with `asyncio.gather`
- [ ] Add a 4th server (weather or SQLite). Only one line in `SERVERS` changes
- [ ] Connect a ready-made MCP server (filesystem, GitHub)
- [ ] Connect to a remote MCP server over HTTP instead of stdio
- [ ] Use MCP **resources** and **prompts**, not just tools
