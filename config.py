import os
import time
from dotenv import load_dotenv
from google import genai


# ==========================================
# REVENUEPILOT AI - CENTRAL CONFIGURATION
# ==========================================

# Load local environment variables. On Streamlit Community Cloud, secrets are
# supplied through st.secrets; the active multi-LLM gateway handles that path.
load_dotenv()

try:
    import streamlit as st
    _cloud_secrets = st.secrets
except Exception:
    _cloud_secrets = {}

# Gemini is an optional last-resort provider; this legacy module must not prevent
# Groq/OpenRouter-only deployments from starting.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or _cloud_secrets.get("GEMINI_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

# Retry configuration
MAX_RETRIES = 4
INITIAL_RETRY_DELAY = 5


# ==========================================
# VALIDATE CONFIGURATION
# ==========================================



# ==========================================
# INITIALIZE GEMINI CLIENT
# ==========================================

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


# ==========================================
# CONFIGURATION STATUS
# ==========================================

print("\n===================================")
print("       REVENUEPILOT AI")
print("       GEMINI CONFIGURATION")
print("===================================")

print(f"Model: {GEMINI_MODEL}")
print(f"Gemini Client: {'INITIALIZED' if client else 'NOT CONFIGURED (optional)'}")
print("Retry Mechanism: ENABLED")
print(f"Maximum Retries: {MAX_RETRIES}")

print("===================================\n")


# ==========================================
# CENTRALIZED GEMINI API RETRY HANDLER
# ==========================================

def generate_with_retry(**kwargs):

    """
    Executes Gemini API requests with automatic
    retry handling for temporary service failures.

    Handles:
        503 - Service unavailable
        429 - Rate limit exceeded
        500 - Internal server error
        502 - Bad gateway
        504 - Gateway timeout
    """

    if client is None:
        raise RuntimeError("Gemini is not configured. Use the multi-LLM provider gateway or add GEMINI_API_KEY to the environment/secrets.")

    for attempt in range(MAX_RETRIES):

        try:

            print(
                f"[GEMINI] API Request "
                f"{attempt + 1}/{MAX_RETRIES}"
            )

            # Enforce the centrally configured model
            kwargs["model"] = GEMINI_MODEL

            response = client.models.generate_content(
                **kwargs
            )

            print("[GEMINI] Request successful.")

            return response

        except Exception as error:

            error_message = str(error).upper()

            retryable_errors = [
                "503",
                "UNAVAILABLE",
                "429",
                "RESOURCE_EXHAUSTED",
                "500",
                "INTERNAL",
                "502",
                "504",
                "DEADLINE_EXCEEDED"
            ]

            should_retry = any(
                code in error_message
                for code in retryable_errors
            )

            if not should_retry:

                print(
                    f"[GEMINI] Non-retryable error: {error}"
                )

                raise

            if attempt == MAX_RETRIES - 1:

                print(
                    "[GEMINI] Maximum retry attempts reached."
                )

                raise

            wait_time = (
                INITIAL_RETRY_DELAY * (2 ** attempt)
            )

            print(
                f"[GEMINI] Temporary API failure: {error}"
            )

            print(
                f"[GEMINI] Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


# ==========================================
# CONFIGURATION COMPLETE
# ==========================================