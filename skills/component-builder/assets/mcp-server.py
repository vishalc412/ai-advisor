#!/usr/bin/env python3
"""A small MCP server without dependencies. Copy it, rename it, and replace the example tool with your own.

Each tool is a function plus one entry in TOOLS. Say in the description when to use the tool: it is all the agent sees.
Print nothing: the output belongs to the protocol. Use log() instead.
"""
import json
import sys

NAME = "example"


def find_item(id):
    """Replace this. Return text or anything JSON can hold; raise ValueError with a message that says what to do next."""
    items = {"1": {"id": "1", "state": "open"}}
    if str(id) not in items:
        raise ValueError("no item %s; known ids start at 1" % id)
    return items[str(id)]


TOOLS = {
    "find_item": {
        "run": find_item,
        "description": "Find one item by its id. Use when someone asks what state an item is in.",
        "input": {"id": {"type": "string", "description": "the id, such as 1"}},
        "required": ["id"],
        "reads_only": True,
    },
}


def log(text):
    print(text, file=sys.stderr, flush=True)


def listed():
    return [{"name": name, "description": tool["description"],
             "inputSchema": {"type": "object", "properties": tool["input"], "required": tool.get("required", []), "additionalProperties": False},
             "annotations": {"readOnlyHint": bool(tool.get("reads_only")), "destructiveHint": not tool.get("reads_only")}}
            for name, tool in TOOLS.items()]


def call(name, given):
    tool = TOOLS.get(name)
    try:
        if not tool:
            raise ValueError("there is no tool %s" % name)
        unknown, lacking = set(given) - set(tool["input"]), set(tool.get("required", [])) - set(given)
        if unknown or lacking:
            raise ValueError("this tool takes: %s" % ", ".join(tool["input"]))
        result = tool["run"](**given)
        return {"content": [{"type": "text", "text": result if isinstance(result, str) else json.dumps(result, default=str, ensure_ascii=False)}]}
    except ValueError as error:
        return {"content": [{"type": "text", "text": str(error)}], "isError": True}
    except Exception as error:  # the details go to the log, because they may name hosts or passwords
        log("%s failed: %r" % (name, error))
        return {"content": [{"type": "text", "text": "%s failed; its log says why" % name}], "isError": True}


def answer(method, params):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": NAME, "version": "1.0.0"}}
    if method == "tools/list":
        return {"tools": listed()}
    if method == "tools/call":
        return call(params.get("name"), params.get("arguments") or {})
    return {} if method == "ping" else None


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if "id" not in message or "method" not in message:  # a notification wants no answer
            continue
        result = answer(message["method"], message.get("params") or {})
        out = {"jsonrpc": "2.0", "id": message["id"]}
        out.update({"result": result} if result is not None else {"error": {"code": -32601, "message": "unknown method"}})
        print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
