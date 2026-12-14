"""
RevenuePilot AI - Multi-LLM provider gateway.

Primary/fallback order is controlled by LLM_PROVIDER_ORDER in .env.
Only configured providers are attempted. No provider is called merely
by opening the dashboard; API calls occur only when an agent requests
generation.
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _get_setting(name, default=None):
    """Read a setting from local environment/.env or hosted Streamlit secrets.

    Environment variables take precedence so local development behaves as before.
    Streamlit secrets are read lazily and are never written to disk or logged.
    """
    value = os.getenv(name)
    if value is not None and str(value).strip() != "":
        return value
    try:
        import streamlit as st
        value = st.secrets.get(name, default)
        if value is not None and str(value).strip() != "":
            return value
    except Exception:
        # Streamlit may not be available when this module is used in a CLI/test context,
        # or no secrets file may be configured during local development.
        pass
    return default


GEMINI_MODEL = _get_setting("GEMINI_MODEL", "gemini-3.8-flash")
DEFAULT_ORDER = "groq,openrouter,gemini,ollama"
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "llm_provider_events.jsonl"
SETTINGS_FILE = BASE_DIR / "config" / "llm_settings.json"
COOLDOWN_FILE = BASE_DIR / "logs" / "llm_provider_cooldowns.json"
DEFAULT_QUOTA_COOLDOWN_SECONDS = 3600
DEFAULT_TRANSIENT_COOLDOWN_SECONDS = 180


def _saved_settings():
    try:
        if SETTINGS_FILE.exists():
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return {}

PROVIDER_LABELS = {
    "gemini": "Google Gemini",
    "groq": "Groq",
    "openrouter": "OpenRouter",
    "ollama": "Ollama (local)",
}


class LLMProviderError(RuntimeError):
    pass


def _provider_order():
    saved_order = _saved_settings().get("provider_order")
    raw = ",".join(saved_order) if isinstance(saved_order, list) else _get_setting("LLM_PROVIDER_ORDER", DEFAULT_ORDER)
    order = [item.strip().lower() for item in raw.split(",") if item.strip()]
    valid = [name for name in order if name in PROVIDER_LABELS]
    return valid or DEFAULT_ORDER.split(",")


def _provider_settings():
    saved = _saved_settings()
    ollama_enabled = saved.get("ollama_enabled", str(_get_setting("OLLAMA_ENABLED", "false")).lower() in {"1", "true", "yes", "on"})
    return {
        "gemini": {
            "configured": bool(_get_setting("GEMINI_API_KEY")),
            "model": GEMINI_MODEL,
            "detail": "Configured" if _get_setting("GEMINI_API_KEY") else "API key missing",
        },
        "groq": {
            "configured": bool(_get_setting("GROQ_API_KEY")),
            "model": _get_setting("GROQ_MODEL", "openai/gpt-oss-20b"),
            "detail": "Configured" if _get_setting("GROQ_API_KEY") else "API key missing",
        },
        "openrouter": {
            "configured": bool(_get_setting("OPENROUTER_API_KEY")) and (
                _get_setting("OPENROUTER_MODEL", "openrouter/free") == "openrouter/free"
                or _get_setting("OPENROUTER_MODEL", "openrouter/free").endswith(":free")
            ),
            "model": _get_setting("OPENROUTER_MODEL", "openrouter/free"),
            "detail": (
                "Configured (free model route)"
                if _get_setting("OPENROUTER_API_KEY") and (
                    _get_setting("OPENROUTER_MODEL", "openrouter/free") == "openrouter/free"
                    or _get_setting("OPENROUTER_MODEL", "openrouter/free").endswith(":free")
                )
                else ("Blocked: choose a free model ending in :free" if _get_setting("OPENROUTER_API_KEY") else "API key missing")
            ),
        },
        "ollama": {
            "configured": bool(ollama_enabled),
            "model": _get_setting("OLLAMA_MODEL", "llama3.2:3b"),
            "detail": "Enabled locally" if ollama_enabled else "Disabled (opt-in)",
        },
    }


def get_provider_status():
    """Return configuration-only status. Does not make network/API calls."""
    settings = _provider_settings()
    order = _provider_order()
    result = []
    for name in order:
        item = settings[name]
        result.append({
            "provider": PROVIDER_LABELS[name],
            "key": name,
            "priority": len(result) + 1,
            "model": item["model"],
            "configured": item["configured"],
            "status": item["detail"],
        })
    return result


def _config_value(config, key, default=None):
    if config is None:
        return default
    if isinstance(config, dict):
        return config.get(key, default)
    return getattr(config, key, default)


def _normalise_content(contents):
    if isinstance(contents, str):
        return contents
    if isinstance(contents, list):
        chunks = []
        for item in contents:
            text = getattr(item, "text", None)
            chunks.append(str(text if text is not None else item))
        return "\n".join(chunks)
    return str(contents)


def _record(provider, model, status, started, error=None):
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "status": status,
        "latency_ms": round((time.monotonic() - started) * 1000),
    }
    if error:
        event["error"] = str(error)[:500]
    try:
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _gemini_generate(model, contents, config):
    api_key = _get_setting("GEMINI_API_KEY")
    if not api_key:
        raise LLMProviderError("GEMINI_API_KEY is not configured")
    from google import genai
    client = genai.Client(api_key=api_key)
    return client.models.generate_content(model=model or GEMINI_MODEL, contents=contents, config=config)


def _openai_compatible_generate(provider, model, contents, config):
    if provider == "groq":
        api_key = _get_setting("GROQ_API_KEY")
        url = "https://api.groq.com/openai/v1/chat/completions"
    else:
        api_key = _get_setting("OPENROUTER_API_KEY")
        url = "https://openrouter.ai/api/v1/chat/completions"
    if not api_key:
        raise LLMProviderError(f"{provider} API key is not configured")

    system_instruction = _config_value(config, "system_instruction", "")
    temperature = _config_value(config, "temperature", 0.3)
    response_format = _config_value(config, "response_mime_type", None)
    payload = {
        "model": model,
        "messages": [],
        "temperature": float(temperature if temperature is not None else 0.3),
    }
    if system_instruction:
        payload["messages"].append({"role": "system", "content": str(system_instruction)})
    payload["messages"].append({"role": "user", "content": _normalise_content(contents)})
    if response_format == "application/json":
        payload["response_format"] = {"type": "json_object"}

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if provider == "openrouter":
        headers["HTTP-Referer"] = _get_setting("OPENROUTER_SITE_URL", "https://revenuepilot.local")
        headers["X-Title"] = "RevenuePilot AI"
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    if response.status_code >= 400:
        raise LLMProviderError(f"{provider} HTTP {response.status_code}: {response.text[:350]}")
    data = response.json()
    text = data["choices"][0]["message"]["content"]
    return SimpleNamespace(text=text, provider=provider, model=model, raw_response=data)


def _ollama_generate(model, contents, config):
    if not _provider_settings()["ollama"]["configured"]:
        raise LLMProviderError("Ollama is disabled in LLM Provider settings")
    base_url = _get_setting("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    system_instruction = _config_value(config, "system_instruction", "")
    temperature = _config_value(config, "temperature", 0.3)
    prompt = _normalise_content(contents)
    payload = {
        "model": model,
        "prompt": prompt,
        "system": str(system_instruction or ""),
        "stream": False,
        "options": {"temperature": float(temperature if temperature is not None else 0.3)},
    }
    if _config_value(config, "response_mime_type", None) == "application/json":
        payload["format"] = "json"
    response = requests.post(f"{base_url}/api/generate", json=payload, timeout=120)
    if response.status_code >= 400:
        raise LLMProviderError(f"Ollama HTTP {response.status_code}: {response.text[:350]}")
    data = response.json()
    return SimpleNamespace(text=data.get("response", ""), provider="ollama", model=model, raw_response=data)


def _load_cooldowns():
    try:
        if COOLDOWN_FILE.exists():
            data = json.loads(COOLDOWN_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_cooldowns(cooldowns):
    try:
        COOLDOWN_FILE.parent.mkdir(parents=True, exist_ok=True)
        COOLDOWN_FILE.write_text(json.dumps(cooldowns, indent=2), encoding="utf-8")
    except OSError:
        pass


def _cooldown_seconds(error):
    message = str(error).upper()
    if any(token in message for token in ("429", "RESOURCE_EXHAUSTED", "RATE LIMIT", "QUOTA")):
        return DEFAULT_QUOTA_COOLDOWN_SECONDS
    if any(token in message for token in ("401", "403", "UNAUTHENTICATED", "PERMISSION_DENIED")):
        return 1800
    if any(token in message for token in ("500", "502", "503", "504", "UNAVAILABLE", "TIMEOUT", "DEADLINE_EXCEEDED", "CONNECTION")):
        return DEFAULT_TRANSIENT_COOLDOWN_SECONDS
    return 0


def _is_in_cooldown(provider, cooldowns):
    until = cooldowns.get(provider)
    if not until:
        return False, ""
    try:
        remaining = float(until) - time.time()
    except (TypeError, ValueError):
        return False, ""
    if remaining <= 0:
        cooldowns.pop(provider, None)
        return False, ""
    return True, f"cooldown ({int(remaining)} seconds remaining)"


def _generate_one_provider(provider, chosen_model, contents, config=None):
    """Execute one provider using the same adapter used by normal failover."""
    if provider == "gemini":
        response = _gemini_generate(chosen_model, contents, config)
        return SimpleNamespace(
            text=response.text, provider="gemini", model=chosen_model,
            raw_response=response
        )
    if provider in {"groq", "openrouter"}:
        return _openai_compatible_generate(provider, chosen_model, contents, config)
    if provider == "ollama":
        return _ollama_generate(chosen_model, contents, config)
    raise LLMProviderError(f"Unknown provider: {provider}")


def generate_with_fallback(*, model=None, contents, config=None):
    """Generate using the configured free-tier/local provider sequence.

    Quota failures place that provider in a one-hour cooldown so the next
    workflow does not immediately hit the same exhausted quota again.
    """
    settings = _provider_settings()
    attempted = []
    skipped = []
    last_error = None
    cooldowns = _load_cooldowns()

    for provider in _provider_order():
        item = settings[provider]
        if not item["configured"]:
            skipped.append(f"{provider} (not configured or not eligible)")
            continue

        cooling, reason = _is_in_cooldown(provider, cooldowns)
        if cooling:
            skipped.append(f"{provider} ({reason})")
            continue

        chosen_model = model if provider == "gemini" and model else item["model"]
        started = time.monotonic()
        try:
            result = _generate_one_provider(provider, chosen_model, contents, config)
            text = result.text
            if not text:
                raise LLMProviderError(f"{provider} returned an empty response")
            cooldowns.pop(provider, None)
            _save_cooldowns(cooldowns)
            _record(provider, chosen_model, "SUCCESS", started)
            print(f"[LLM] {PROVIDER_LABELS[provider]} handled request using {chosen_model}")
            return result
        except Exception as error:
            last_error = error
            attempted.append(provider)
            cooldown = _cooldown_seconds(error)
            if cooldown:
                cooldowns[provider] = time.time() + cooldown
                _save_cooldowns(cooldowns)
            _record(provider, chosen_model, "FAILED", started, error)
            print(f"[LLM] {PROVIDER_LABELS[provider]} failed: {error}. Trying next configured provider.")

    if not attempted:
        detail = "; ".join(skipped) if skipped else "no providers in the priority list"
        raise LLMProviderError(
            "No eligible LLM provider is currently available. Configure a free-tier API key "
            "for Groq/OpenRouter/Gemini, or enable Ollama. Skipped: " + detail
        )
    raise LLMProviderError(
        "All available LLM providers failed or were unavailable. Attempted: "
        + ", ".join(attempted)
        + (". Skipped: " + "; ".join(skipped) if skipped else "")
        + f". Last error: {last_error}"
    ) from last_error



def test_provider_connection(provider):
    """Test exactly one provider with a harmless prompt; never invokes failover.

    This is an explicit, user-triggered network request from the dashboard.
    The API key is read from the local environment and is never returned/logged.
    """
    provider = str(provider or '').strip().lower()
    if provider not in PROVIDER_LABELS:
        raise LLMProviderError(f"Unknown provider: {provider}")

    settings = _provider_settings()
    item = settings[provider]
    if not item["configured"]:
        raise LLMProviderError(f"{PROVIDER_LABELS[provider]} is not configured or not eligible.")

    chosen_model = item["model"]
    prompt = "Reply with exactly: RevenuePilot connection test successful."
    started = time.monotonic()
    try:
        if provider == "gemini":
            response = _gemini_generate(chosen_model, prompt, None)
            result_text = response.text or ""
        elif provider in {"groq", "openrouter"}:
            response = _openai_compatible_generate(provider, chosen_model, prompt, None)
            result_text = response.text or ""
        else:
            response = _ollama_generate(chosen_model, prompt, None)
            result_text = response.text or ""

        if not result_text.strip():
            raise LLMProviderError(f"{PROVIDER_LABELS[provider]} returned an empty response.")

        cooldowns = _load_cooldowns()
        cooldowns.pop(provider, None)
        _save_cooldowns(cooldowns)
        _record(provider, chosen_model, "TEST_SUCCESS", started)
        return {
            "provider": PROVIDER_LABELS[provider],
            "key": provider,
            "model": chosen_model,
            "status": "SUCCESS",
            "latency_ms": round((time.monotonic() - started) * 1000),
            "response_preview": result_text.strip()[:240],
        }
    except Exception as error:
        cooldown = _cooldown_seconds(error)
        if cooldown:
            cooldowns = _load_cooldowns()
            cooldowns[provider] = time.time() + cooldown
            _save_cooldowns(cooldowns)
        _record(provider, chosen_model, "TEST_FAILED", started, error)
        raise LLMProviderError(
            f"{PROVIDER_LABELS[provider]} connection test failed: {error}"
        ) from error

def test_simulated_failover(failed_provider):
    """Simulate one provider failing locally, then test only its next eligible fallback.

    The simulated provider is NOT contacted. Exactly one real request is sent to
    the next configured provider. If that provider fails, this test stops rather
    than cascading to additional providers.
    """
    failed_provider = str(failed_provider or "").strip().lower()
    order = _provider_order()
    if failed_provider not in order:
        raise LLMProviderError(f"{failed_provider!r} is not in the configured provider order.")

    settings = _provider_settings()
    failed_index = order.index(failed_provider)
    if failed_index >= len(order) - 1:
        raise LLMProviderError("There is no provider after the selected provider to test as fallback.")

    simulated_error = "Simulated provider failure for controlled failover test; no request sent to this provider."
    _record(failed_provider, settings[failed_provider]["model"], "SIMULATED_FAILURE", time.monotonic(), simulated_error)

    fallback_provider = None
    skipped = []
    cooldowns = _load_cooldowns()
    for candidate in order[failed_index + 1:]:
        candidate_settings = settings[candidate]
        if not candidate_settings["configured"]:
            skipped.append(f"{candidate} (not configured or not eligible)")
            continue
        cooling, reason = _is_in_cooldown(candidate, cooldowns)
        if cooling:
            skipped.append(f"{candidate} ({reason})")
            continue
        fallback_provider = candidate
        break

    if fallback_provider is None:
        detail = "; ".join(skipped) if skipped else "no eligible provider follows the selected provider"
        raise LLMProviderError("No eligible fallback provider is available: " + detail)

    chosen_model = settings[fallback_provider]["model"]
    prompt = (
        "This is a controlled RevenuePilot AI failover test. "
        "Reply with exactly: Fallback provider response successful."
    )
    started = time.monotonic()
    try:
        result = _generate_one_provider(fallback_provider, chosen_model, prompt, None)
        response_text = (result.text or "").strip()
        if not response_text:
            raise LLMProviderError(f"{fallback_provider} returned an empty response")
        cooldowns.pop(fallback_provider, None)
        _save_cooldowns(cooldowns)
        _record(
            fallback_provider, chosen_model, "FAILOVER_TEST_SUCCESS", started,
            f"Simulated failure of {failed_provider}; fallback provider responded successfully."
        )
        return {
            "simulated_provider": PROVIDER_LABELS[failed_provider],
            "fallback_provider": PROVIDER_LABELS[fallback_provider],
            "fallback_key": fallback_provider,
            "model": chosen_model,
            "latency_ms": round((time.monotonic() - started) * 1000),
            "response_preview": response_text[:240],
            "skipped": skipped,
        }
    except Exception as error:
        cooldown = _cooldown_seconds(error)
        if cooldown:
            cooldowns[fallback_provider] = time.time() + cooldown
            _save_cooldowns(cooldowns)
        _record(
            fallback_provider, chosen_model, "FAILOVER_TEST_FAILED", started,
            f"Fallback after simulated {failed_provider} failure: {error}"
        )
        raise LLMProviderError(
            f"Simulated {PROVIDER_LABELS[failed_provider]} failure; "
            f"{PROVIDER_LABELS[fallback_provider]} fallback test failed: {error}. "
            "No further provider was attempted."
        ) from error


def get_recent_provider_events(limit=30):
    if not LOG_FILE.exists():
        return []
    try:
        lines = LOG_FILE.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(line) for line in reversed(lines)]
    except (OSError, json.JSONDecodeError):
        return []



def save_provider_settings(provider_order, ollama_enabled):
    allowed = set(PROVIDER_LABELS)
    cleaned = [name for name in provider_order if name in allowed]
    for name in PROVIDER_LABELS:
        if name not in cleaned:
            cleaned.append(name)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(
        json.dumps({
            "provider_order": cleaned,
            "ollama_enabled": bool(ollama_enabled)
        }, indent=2),
        encoding="utf-8"
    )
