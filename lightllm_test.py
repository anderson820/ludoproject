"""
LightLLM response test script.

Usage:
    python lightllm_test.py
    python lightllm_test.py --prompt "Reply with pong."
    python lightllm_test.py --list-models-only
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List

import httpx

from app.services.llm_router import LLMRouter


DEFAULT_PROMPTS = [
    ("hello", "Reply in one short sentence: say hello and confirm you are reachable."),
    (
        "ludo",
        "You are a Ludo bot. Suggest the best next move for player red given: "
        "dice=6, tokens={red:[0,12,33,'home'], blue:[14,27,41,52]}. Keep it under 40 words.",
    ),
    (
        "json",
        "Return valid JSON only with keys status and summary. Summary should be 8 words or fewer.",
    ),
]


def build_headers(config: Dict[str, Any]) -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
    }
    if config.get("api_key"):
        headers["x-api-key"] = config["api_key"]
    if config.get("auth_token"):
        headers["Authorization"] = f"Bearer {config['auth_token']}"
    return headers


def get_model_list(base_url: str, headers: Dict[str, str], timeout: float) -> List[str]:
    model_urls = [f"{base_url}/v1/models", f"{base_url}/models"]
    errors = []

    with httpx.Client(timeout=timeout) as client:
        for url in model_urls:
            try:
                response = client.get(url, headers=headers)
                response.raise_for_status()
                payload = response.json()
                return [item["id"] for item in payload.get("data", []) if isinstance(item, dict) and item.get("id")]
            except (httpx.HTTPError, json.JSONDecodeError, KeyError) as exc:
                errors.append(f"{url}: {exc}")

    raise RuntimeError("Unable to fetch model list. " + " | ".join(errors))


def choose_model(configured_model: str, available_models: List[str]) -> str:
    if configured_model:
        if configured_model in available_models:
            return configured_model
        raise RuntimeError(
            f"Model from .claude is not available: {configured_model}. "
            "Update ANTHROPIC_MODEL in .claude to one of the available models."
        )

    preferred_models = [
        "claude-sonnet-4-6",
        "claude-sonnet-4-20250514",
        "claude-opus-4-6",
        "claude-opus-4-20250514",
        "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-20241022",
        "claude-haiku-4-5-20251001",
    ]
    for preferred in preferred_models:
        if preferred in available_models:
            return preferred

    for model_name in available_models:
        if model_name.startswith("claude"):
            return model_name

    if available_models:
        return available_models[0]

    raise RuntimeError("No models returned by the authenticated LightLLM server.")


def extract_text(payload: Dict[str, Any]) -> str:
    if isinstance(payload.get("content"), list):
        text_parts = [
            part.get("text", "")
            for part in payload["content"]
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        text = "\n".join(part for part in text_parts if part).strip()
        if text:
            return text

    if isinstance(payload.get("choices"), list) and payload["choices"]:
        message = payload["choices"][0].get("message", {})
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()

    return json.dumps(payload, indent=2)


def run_prompt(base_url: str, headers: Dict[str, str], model: str, prompt: str, timeout: float) -> Dict[str, Any]:
    payload = {
        "model": model,
        "max_tokens": 300,
        "messages": [{"role": "user", "content": prompt}],
    }

    url = f"{base_url}/v1/messages"
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=headers, json=payload)

    result: Dict[str, Any] = {
        "url": url,
        "status_code": response.status_code,
    }

    try:
        body = response.json()
    except json.JSONDecodeError:
        result["body"] = response.text
        return result

    result["body"] = body
    result["text"] = extract_text(body)
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test prompt responses from the LightLLM server.")
    parser.add_argument("--prompt", action="append", help="Custom prompt. Can be passed multiple times.")
    parser.add_argument("--list-models-only", action="store_true", help="Only print the available models and exit.")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout in seconds.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    router = LLMRouter()
    config = router.claude_config

    if not router.is_configured():
        print("Claude/LightLLM configuration is not usable in strict mode.")
        print(json.dumps(router.get_config_status(), indent=2))
        return 1

    base_url = config["base_url"].rstrip("/")
    headers = build_headers(config)

    print("Resolved config:")
    print(json.dumps(router.get_config_status(), indent=2))

    available_models = get_model_list(base_url, headers, args.timeout)
    print("\nAvailable models:")
    for model_name in available_models:
        print(f"- {model_name}")

    if args.list_models_only:
        return 0

    claude_model = config.get("model", "")
    if claude_model:
        print(f"\nModel from .claude: {claude_model}")
    else:
        print("\nModel from .claude: not set, selecting from authenticated server")

    model = choose_model(claude_model, available_models)
    print(f"\nUsing model: {model}")

    prompts = [(f"custom-{idx}", prompt) for idx, prompt in enumerate(args.prompt, start=1)] if args.prompt else DEFAULT_PROMPTS

    for label, prompt in prompts:
        print(f"\n{'=' * 72}")
        print(f"PROMPT: {label}")
        print(f"{'=' * 72}")
        print(prompt)
        try:
            result = run_prompt(base_url, headers, model, prompt, args.timeout)
        except httpx.HTTPError as exc:
            print(f"HTTP error: {exc}")
            continue

        print(f"\nStatus: {result['status_code']}")
        print("Response:")
        print(result.get("text", result.get("body")))

        if result["status_code"] >= 400:
            print("\nRaw error body:")
            print(json.dumps(result.get("body", {}), indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
