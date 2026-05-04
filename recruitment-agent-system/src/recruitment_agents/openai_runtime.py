from __future__ import annotations

import os
import re


class OpenAIValidationError(RuntimeError):
    pass


_TRUSTSTORE_INJECTED = False


PROXY_ENV_NAMES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)


def disable_broken_localhost_proxy() -> None:
    for name in PROXY_ENV_NAMES:
        value = os.environ.get(name, "")
        normalized = value.lower()
        if "127.0.0.1:9" in normalized or "localhost:9" in normalized:
            os.environ.pop(name, None)


def enable_windows_certificate_store() -> None:
    global _TRUSTSTORE_INJECTED
    if _TRUSTSTORE_INJECTED:
        return
    try:
        import truststore

        truststore.inject_into_ssl()
        _TRUSTSTORE_INJECTED = True
    except Exception:
        return


def normalize_openai_api_key(raw_value: str | None) -> str:
    if not raw_value:
        return ""

    value = raw_value.strip()
    match = re.search(r"sk-[A-Za-z0-9_\-]+", value)
    if match:
        return match.group(0)

    if "=" in value:
        value = value.split("=", 1)[1].strip()
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
    return value.strip().strip("\"'`").strip()


def validate_openai_api_key_format(api_key: str) -> None:
    if not api_key:
        raise OpenAIValidationError("OpenAI API key is missing.")
    if not api_key.startswith("sk-"):
        raise OpenAIValidationError("OpenAI API key must start with sk-. Paste only the API key value.")
    if len(api_key) < 40:
        raise OpenAIValidationError("OpenAI API key looks too short. Paste the full key.")
    if any(char.isspace() for char in api_key):
        raise OpenAIValidationError("OpenAI API key contains spaces or line breaks. Paste it as one line.")


def configure_openai_environment(api_key: str, timeout_seconds: int = 25) -> None:
    disable_broken_localhost_proxy()
    enable_windows_certificate_store()
    validate_openai_api_key_format(api_key)
    os.environ["OPENAI_API_KEY"] = api_key
    os.environ["OPENAI_TIMEOUT"] = str(timeout_seconds)
    os.environ["OPENAI_MAX_RETRIES"] = "1"


def validate_openai_connection(api_key: str, model: str, timeout_seconds: int = 25) -> None:
    configure_openai_environment(api_key, timeout_seconds=timeout_seconds)

    try:
        from openai import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, OpenAI
    except Exception as exc:
        raise OpenAIValidationError(f"OpenAI package is not available: {exc}") from exc

    try:
        client = OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=1)
        client.responses.create(
            model=model,
            input="Reply with OK.",
            max_output_tokens=16,
        )
    except AuthenticationError as exc:
        raise OpenAIValidationError("OpenAI rejected the API key. Regenerate the key and paste only the sk-... value.") from exc
    except APITimeoutError as exc:
        raise OpenAIValidationError("OpenAI connection timed out. Check VPN/proxy/firewall and try again.") from exc
    except APIConnectionError as exc:
        raise OpenAIValidationError("Could not connect to OpenAI. Check internet/VPN/proxy/firewall access to api.openai.com.") from exc
    except APIStatusError as exc:
        raise OpenAIValidationError(f"OpenAI returned an API error: HTTP {exc.status_code} - {exc.message}") from exc
    except Exception as exc:
        raise OpenAIValidationError(f"OpenAI validation failed: {exc}") from exc
