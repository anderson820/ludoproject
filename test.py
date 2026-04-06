"""
MCP Server Test Script (Session-aware)
Target: https://blueprintmcp.aistechnolabs.pro/mcp

Usage:
    pip install httpx
    python test_mcp_server.py
"""

import httpx
import json

MCP_URL = "https://blueprintmcp.aistechnolabs.pro/mcp"
TIMEOUT = 15

BASE_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}

def pretty(label, status, body):
    print(f"\n{'='*58}")
    print(f"  {label}")
    print(f"{'='*58}")
    print(f"  HTTP Status : {status}")
    print(f"  Response    :")
    print(json.dumps(body, indent=4) if isinstance(body, dict) else body)


def send(client, method, params, req_id):
    payload = {"jsonrpc": "2.0", "method": method, "id": req_id}
    if params:
        payload["params"] = params
    r = client.post(MCP_URL, json=payload, timeout=TIMEOUT)
    ct = r.headers.get("content-type", "")
    if "text/event-stream" in ct:
        for line in r.text.splitlines():
            if line.startswith("data:"):
                return r.status_code, r.headers, json.loads(line[5:].strip())
        return r.status_code, r.headers, {"raw": r.text}
    return r.status_code, r.headers, r.json()


def test_initialize(client):
    status, headers, body = send(client, "initialize", {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "python-test-client", "version": "1.0.0"},
    }, req_id=1)
    pretty("TEST 1 — initialize", status, body)

    # Print ALL response headers so we can see the session ID key
    print("\n  📋 Response Headers:")
    for k, v in headers.items():
        print(f"     {k}: {v}")

    if status == 200 and "result" in body:
        info = body["result"]
        print(f"\n  ✅ Connected!")
        print(f"     Server   : {info.get('serverInfo', {}).get('name')} {info.get('serverInfo', {}).get('version')}")
        print(f"     Protocol : {info.get('protocolVersion')}")

        # Try common session ID header names
        session_id = (
            headers.get("mcp-session-id") or
            headers.get("x-session-id") or
            headers.get("session-id") or
            headers.get("x-mcp-session-id")
        )
        if session_id:
            print(f"     Session ID : {session_id}")
        else:
            print("     ⚠️  No session ID found in headers — server may use cookies or stateless routing")

        return True, session_id
    print("  ❌ initialize failed.")
    return False, None


def send_with_session(session_id, method, params, req_id):
    """Send request with session ID injected into headers."""
    headers = {**BASE_HEADERS}
    if session_id:
        headers["mcp-session-id"] = session_id

    payload = {"jsonrpc": "2.0", "method": method, "id": req_id}
    if params:
        payload["params"] = params

    r = httpx.post(MCP_URL, json=payload, headers=headers, timeout=TIMEOUT)
    ct = r.headers.get("content-type", "")
    if "text/event-stream" in ct:
        for line in r.text.splitlines():
            if line.startswith("data:"):
                return r.status_code, json.loads(line[5:].strip())
        return r.status_code, {"raw": r.text}
    return r.status_code, r.json()


def test_tools_list(session_id):
    status, body = send_with_session(session_id, "tools/list", None, req_id=2)
    pretty("TEST 2 — tools/list", status, body)
    tools = body.get("result", {}).get("tools", [])
    if tools:
        print(f"\n  ✅ Found {len(tools)} tool(s):")
        for t in tools:
            print(f"     • {t.get('name')} — {t.get('description', 'no description')}")
    else:
        print("  ⚠️  No tools returned.")
    return status == 200


def test_prompts_list(session_id):
    status, body = send_with_session(session_id, "prompts/list", None, req_id=3)
    pretty("TEST 3 — prompts/list", status, body)
    prompts = body.get("result", {}).get("prompts", [])
    if prompts:
        print(f"\n  ✅ Found {len(prompts)} prompt(s):")
        for p in prompts:
            print(f"     • {p.get('name')} — {p.get('description', '')}")
    else:
        print("  ⚠️  No prompts returned.")
    return status == 200


def test_resources_list(session_id):
    status, body = send_with_session(session_id, "resources/list", None, req_id=4)
    pretty("TEST 4 — resources/list", status, body)
    resources = body.get("result", {}).get("resources", [])
    if resources:
        print(f"\n  ✅ Found {len(resources)} resource(s):")
        for res in resources:
            print(f"     • {res.get('name')} — {res.get('uri', '')}")
    else:
        print("  ⚠️  No resources returned.")
    return status == 200


def test_invalid_method(session_id):
    status, body = send_with_session(session_id, "nonexistent/method", None, req_id=5)
    pretty("TEST 5 — invalid method (error handling)", status, body)
    if "error" in body:
        print("  ✅ Server correctly returned a JSON-RPC error.")
    else:
        print("  ⚠️  Unexpected response.")
    return True


if __name__ == "__main__":
    print(f"\n🔍 Testing MCP Server: {MCP_URL}\n")
    results = {}

    with httpx.Client(headers=BASE_HEADERS) as client:
        init_ok, session_id = test_initialize(client)
        results["initialize"] = init_ok

        if not init_ok:
            print("\n  ⛔ initialize failed — skipping remaining tests.")
        else:
            # Send initialized notification with session ID
            try:
                notify_headers = {**BASE_HEADERS}
                if session_id:
                    notify_headers["mcp-session-id"] = session_id
                client.post(MCP_URL, json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=notify_headers, timeout=TIMEOUT)
                print("\n  📤 Sent notifications/initialized")
            except Exception as e:
                print(f"\n  ⚠️  Could not send initialized notification: {e}")

            results["tools/list"]     = test_tools_list(session_id)
            results["prompts/list"]   = test_prompts_list(session_id)
            results["resources/list"] = test_resources_list(session_id)
            results["invalid method"] = test_invalid_method(session_id)

    print(f"\n{'='*58}\n  SUMMARY\n{'='*58}")
    for test, passed in results.items():
        print(f"  {'✅' if passed else '❌'}  {test}")
    print(f"\n  {sum(results.values())}/{len(results)} tests passed.\n")