from typing import Dict, Any, Optional, List
import json
from pathlib import Path

import httpx

from app.core.config import settings

class LLMRouter:
    """Router for LLM providers using .claude configuration"""
    
    def __init__(self):
        self.config_path = self._resolve_claude_config_path()
        self.claude_config = self._load_claude_config()
        self._resolved_model: Optional[str] = None
        self.providers = {
            "claude": self._call_claude
        }
        self.default_provider = "claude"

    def _env_config(self) -> Dict[str, Any]:
        """Allow container-friendly config from environment variables."""
        return {
            "api_key": settings.ANTHROPIC_API_KEY,
            "auth_token": settings.ANTHROPIC_AUTH_TOKEN,
            "base_url": settings.ANTHROPIC_BASE_URL,
            "model": settings.ANTHROPIC_MODEL,
        }
    
    def _candidate_config_paths(self) -> List[Path]:
        """Return likely Claude config locations in priority order."""
        configured = Path(settings.CLAUDE_CONFIG_PATH).expanduser()
        home = Path.home()

        candidates = [
            configured,
            Path.cwd() / ".claude",
            home / ".claude",
            home / ".claude" / "settings.local.json",
            home / ".claude" / "settings.json",
        ]

        unique_candidates = []
        seen = set()
        for candidate in candidates:
            candidate_str = str(candidate)
            if candidate_str not in seen:
                seen.add(candidate_str)
                unique_candidates.append(candidate)
        return unique_candidates

    def _resolve_claude_config_path(self) -> Optional[Path]:
        """Resolve the actual config file path from supported Claude layouts."""
        for candidate in self._candidate_config_paths():
            if candidate.is_file():
                return candidate
            if candidate.is_dir():
                for name in ("settings.local.json", "settings.json"):
                    nested = candidate / name
                    if nested.is_file():
                        return nested
        return None

    def _normalize_claude_config(self, raw_config: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize config from Claude directory settings into a flat structure."""
        env_config = raw_config.get("env", {}) if isinstance(raw_config.get("env"), dict) else {}
        normalized = dict(raw_config)
        normalized["api_key"] = raw_config.get("api_key") or env_config.get("ANTHROPIC_API_KEY", "")
        normalized["auth_token"] = raw_config.get("auth_token") or env_config.get("ANTHROPIC_AUTH_TOKEN", "")
        normalized["base_url"] = raw_config.get("base_url") or env_config.get("ANTHROPIC_BASE_URL", "")
        normalized["model"] = raw_config.get("model") or env_config.get("ANTHROPIC_MODEL", "")
        return normalized 

    def _load_claude_config(self) -> Dict[str, Any]:
        """Load Claude configuration from .claude file"""
        if self.config_path:
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    file_config = self._normalize_claude_config(json.load(f))
                    env_config = self._env_config()
                    return {
                        **file_config,
                        **{key: value for key, value in env_config.items() if value},
                    }
            except (json.JSONDecodeError, OSError):
                pass
        return self._env_config()

    def _is_placeholder_secret(self, value: str) -> bool:
        lowered = value.strip().lower()
        return lowered.startswith("<") and lowered.endswith(">") or "your-" in lowered or "placeholder" in lowered

    def get_config_errors(self) -> List[str]:
        """Return strict validation errors for .claude-based LightLLM usage."""
        errors: List[str] = []

        base_url = str(self.claude_config.get("base_url", "")).strip()
        api_key = str(self.claude_config.get("api_key", "")).strip()
        auth_token = str(self.claude_config.get("auth_token", "")).strip()

        if not self.config_path and not any([base_url, api_key, auth_token]):
            errors.append("No .claude configuration file was found and no Anthropic env vars were provided.")
            return errors

        if not base_url:
            errors.append("ANTHROPIC_BASE_URL is missing in config.")
        if not api_key and not auth_token:
            errors.append("ANTHROPIC_AUTH_TOKEN or ANTHROPIC_API_KEY is required in config.")
        if auth_token and self._is_placeholder_secret(auth_token):
            errors.append("ANTHROPIC_AUTH_TOKEN is still a placeholder value.")
        if api_key and self._is_placeholder_secret(api_key):
            errors.append("ANTHROPIC_API_KEY is still a placeholder value.")

        return errors

    def ensure_strict_config(self) -> None:
        """Raise a clear error if .claude is not fully configured for LLM calls."""
        errors = self.get_config_errors()
        if errors:
            raise ValueError("Invalid .claude configuration: " + " ".join(errors))

    def _choose_model_from_list(self, available_models: List[str]) -> str:
        configured_model = str(self.claude_config.get("model", "")).strip()
        if configured_model:
            if configured_model in available_models:
                return configured_model
            raise ValueError(
                f"Configured model '{configured_model}' was not returned by the authenticated server."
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

        raise ValueError("No models were returned by the authenticated server.")

    async def _resolve_model(self, headers: Dict[str, str]) -> str:
        if self._resolved_model:
            return self._resolved_model

        base_url = self.claude_config.get("base_url", "").rstrip("/")
        model_urls = [f"{base_url}/v1/models", f"{base_url}/models"]
        errors = []

        async with httpx.AsyncClient(timeout=20.0) as client:
            for url in model_urls:
                try:
                    response = await client.get(url, headers=headers)
                    response.raise_for_status()
                    payload = response.json()
                    available_models = [
                        item["id"]
                        for item in payload.get("data", [])
                        if isinstance(item, dict) and item.get("id")
                    ]
                    self._resolved_model = self._choose_model_from_list(available_models)
                    return self._resolved_model
                except (httpx.HTTPError, json.JSONDecodeError, KeyError, ValueError) as exc:
                    errors.append(f"{url}: {exc}")

        raise ValueError("Unable to resolve model from authenticated server. " + " | ".join(errors))
    
    async def generate_response(self, prompt: str, provider: Optional[str] = None) -> str:
        """Generate response using specified or default provider"""
        provider_func = self.providers.get(provider or self.default_provider)
        if not provider_func:
            raise ValueError(f"Unsupported provider: {provider}")
        
        return await provider_func(prompt)
    
    async def _call_claude(self, prompt: str) -> str:
        """Call a Claude-compatible API using resolved .claude configuration."""
        self.ensure_strict_config()

        api_key = self.claude_config.get("api_key", "")
        auth_token = self.claude_config.get("auth_token", "")
        base_url = self.claude_config.get("base_url", "").rstrip("/")

        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        if api_key:
            headers["x-api-key"] = api_key
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"

        model = await self._resolve_model(headers)

        endpoint_candidates = [base_url]
        if not base_url.endswith("/messages"):
            endpoint_candidates.append(f"{base_url}/messages")
        if "/v1" not in base_url:
            endpoint_candidates.append(f"{base_url}/v1/messages")

        payload = {
            "model": model,
            "max_tokens": 300,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        }

        errors = []
        async with httpx.AsyncClient(timeout=20.0) as client:
            for endpoint in endpoint_candidates:
                try:
                    response = await client.post(endpoint, headers=headers, json=payload)
                    response.raise_for_status()
                    body = response.json()

                    if isinstance(body.get("content"), list):
                        text_parts = [
                            part.get("text", "")
                            for part in body["content"]
                            if isinstance(part, dict) and part.get("type") == "text"
                        ]
                        if text_parts:
                            return "\n".join(part for part in text_parts if part).strip()

                    if isinstance(body.get("message"), dict) and body["message"].get("content"):
                        return str(body["message"]["content"]).strip()

                    if isinstance(body.get("choices"), list) and body["choices"]:
                        message = body["choices"][0].get("message", {})
                        content = message.get("content")
                        if content:
                            return str(content).strip()

                    raise ValueError("Claude API returned an unexpected response shape")
                except (httpx.HTTPError, ValueError, json.JSONDecodeError) as exc:
                    errors.append(f"{endpoint}: {exc}")

        raise ValueError("Failed Claude request. " + " | ".join(errors))

    def is_configured(self) -> bool:
        """Return whether a usable Claude config was resolved."""
        return not self.get_config_errors()

    def get_config_status(self) -> Dict[str, Any]:
        """Expose safe config status for debugging without leaking secrets."""
        errors = self.get_config_errors()
        return {
            "resolved_path": str(self.config_path) if self.config_path else None,
            "path_exists": bool(self.config_path),
            "is_configured": not errors,
            "base_url": self.claude_config.get("base_url", ""),
            "model": self.claude_config.get("model", ""),
            "resolved_model": self._resolved_model,
            "has_api_key": bool(self.claude_config.get("api_key")),
            "has_auth_token": bool(self.claude_config.get("auth_token")),
            "errors": errors,
        }
    
    def get_available_providers(self) -> list:
        """Get list of available providers"""
        return list(self.providers.keys())
