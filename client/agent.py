import asyncio
import json
import os
from openai import AsyncOpenAI
from hub import MCPHub, SERVERS

# ---- Pick a provider: change ONE line to switch ----
PROVIDERS = {
    "groq":       ("https://api.groq.com/openai/v1",                          "GROQ_API_KEY",       "openai/gpt-oss-120b"),
    "gemini":     ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY",     "gemini-2.5-flash"),
    "openrouter": ("https://openrouter.ai/api/v1",                             "OPENROUTER_API_KEY", "qwen/qwen3-coder:free"),
}
PROVIDER = "groq"

BASE_URL, KEY_ENV, MODEL = PROVIDERS[PROVIDER]
MAX_TURNS = 10

SYSTEM = """You are a helpful agent. You have tools from several servers;
tool names are prefixed with the server: math__, notes__, clock__.
Solve the task step by step. Use tools for any math, dates, or notes —
never guess those. When the task is complete, reply with a short final answer."""


async def run_agent(hub: MCPHub, task: str) -> str:
    llm = AsyncOpenAI(base_url=BASE_URL, api_key=os.environ[KEY_ENV])
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]

    for turn in range(1, MAX_TURNS + 1):
        resp = await llm.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=hub.tools,
            temperature=0,
        )
        msg = resp.choices[0].message

        if not msg.tool_calls:                      # plain text = final answer
            return msg.content

        # Save the assistant's turn (including its tool-call requests) to history
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
        })

        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")   # OpenAI format sends a JSON *string*
            except json.JSONDecodeError:
                args = {}
            print(f"  [turn {turn}] → {name}({args})")
            text, is_error = await hub.call(name, args)
            print(f"             ← {'ERROR: ' if is_error else ''}{text[:200]}")

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,                # links the result to the request
                "content": f"ERROR: {text}" if is_error else text,
            })

    return "Stopped: too many steps."


async def main():
    hub = MCPHub()
    try:
        await hub.connect_all(SERVERS)
        print(f"\nAgent ready on {PROVIDER} / {MODEL}. Type a task (or 'quit').\n")
        while True:
            task = input("you> ").strip()
            if task.lower() in {"quit", "exit"}:
                break
            print(f"\nagent> {await run_agent(hub, task)}\n")
    finally:
        await hub.close()


if __name__ == "__main__":
    asyncio.run(main())