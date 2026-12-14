import pandas as pd
import streamlit as st

from llm_provider import (
    get_provider_status,
    get_recent_provider_events,
    save_provider_settings,
    test_provider_connection,
    test_simulated_failover,
)


def render_llm_control_page():
    st.title("LLM Provider Control Centre")
    st.caption(
        "Configure the free-tier/local model failover sequence. "
        "Opening this page does not send requests to any provider."
    )

    current = get_provider_status()
    current_order = [item["key"] for item in current]
    all_names = ["groq", "openrouter", "gemini", "ollama"]
    labels = {
        "gemini": "Google Gemini",
        "groq": "Groq",
        "openrouter": "OpenRouter",
        "ollama": "Ollama (local)",
    }

    st.markdown("### Provider configuration")
    st.info(
        "Free-tier quotas, model availability and usage limits are controlled by each provider "
        "and may change. RevenuePilot AI only attempts providers that have credentials configured "
        "or local Ollama enabled."
    )

    configured = {item["key"]: item["configured"] for item in current}
    rows = []
    for item in current:
        rows.append({
            "Priority": item["priority"],
            "Provider": item["provider"],
            "Model": item["model"],
            "Configuration": item["status"],
        })
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.markdown("### Failover priority")
    default_order = [name for name in current_order if name in all_names]
    chosen_order = st.multiselect(
        "Arrange providers from first to last",
        options=all_names,
        default=default_order or all_names,
        format_func=lambda value: labels[value],
        help="The order here is the order attempted for each AI generation request.",
    )
    ollama_default = next(
        (item["configured"] for item in current if item["key"] == "ollama"),
        False,
    )
    ollama_enabled = st.checkbox(
        "Enable Ollama local fallback",
        value=ollama_default,
        help="Enable only after installing Ollama and pulling the configured local model.",
    )
    if st.button("Save provider settings", type="primary"):
        if not chosen_order:
            st.error("Select at least one provider.")
        else:
            with st.spinner("Saving provider settings..."):
                save_provider_settings(chosen_order, ollama_enabled)
            st.toast("Provider settings saved successfully.", icon="✅")
            st.success("Provider priority saved. It will apply to the next AI generation request.")

    with st.expander("API credentials — local .env or hosted Streamlit Secrets"):
        st.markdown(
            """
            Recommended order: Groq → OpenRouter → Gemini → Ollama. Add only keys for services
            you choose to use. For local development, keep keys in the ignored `.env` file.
            For Streamlit Community Cloud, add the same values under App settings → Secrets.
            Never paste API keys into this dashboard, commit `.env`, or share secret values.

            ```toml
            GROQ_API_KEY = "your_groq_key"
            OPENROUTER_API_KEY = "your_openrouter_key"
            GEMINI_API_KEY = "your_gemini_key" # optional last cloud fallback
            LLM_PROVIDER_ORDER = "groq,openrouter,gemini,ollama"
            GROQ_MODEL = "openai/gpt-oss-20b"
            OPENROUTER_MODEL = "openrouter/free"
            GEMINI_MODEL = "gemini-3.8-flash"
            OLLAMA_ENABLED = false
            OLLAMA_MODEL = "llama3.2:3b"
            ```

            For local Ollama, install it, pull the model, then enable it above.
            Example PowerShell commands: `ollama pull llama3.2:3b`.
            """
        )
        st.caption(
            "The model IDs shown are defaults/examples, not a guarantee of current free-tier "
            "availability. OpenRouter is blocked unless its model is openrouter/free or ends in :free. "
            "Confirm your Groq and Gemini accounts are using free-tier access; API keys alone do not "
            "prove that billing is disabled."
        )

    st.markdown("### Test provider connection")
    st.caption(
        "Tests only the provider you select using a harmless prompt. "
        "This does not run the sales workflow and does not trigger another provider if the test fails."
    )
    testable = [
        item["key"] for item in current
        if item["configured"]
    ]
    test_provider = st.selectbox(
        "Select one configured provider",
        options=testable or ["groq"],
        format_func=lambda value: labels[value],
        disabled=not bool(testable),
        key="llm_connection_test_provider",
    )
    if st.button("Test selected provider", type="secondary", disabled=not bool(testable)):
        with st.spinner(f"Testing {labels[test_provider]}... This sends one small API request."):
            try:
                result = test_provider_connection(test_provider)
                st.success(
                    f"{result['provider']} connection successful · "
                    f"{result['model']} · {result['latency_ms']} ms"
                )
                st.toast(f"{labels[test_provider]} connection successful.", icon="✅")
                st.code(result["response_preview"], language="text")
            except Exception as error:
                st.toast(f"{labels[test_provider]} connection test failed.", icon="❌")
                st.error(str(error))
                st.info(
                    "Only the selected provider was tested. No automatic fallback was attempted. "
                    "Check the provider key, model access and free-tier quota."
                )


    st.markdown("### Simulated automatic failover test")
    st.caption(
        "Simulates a failure locally for the selected provider, then sends exactly one "
        "test request to the next configured and available provider. The simulated provider "
        "is not contacted, no sales workflow runs, and the test stops if the fallback fails."
    )
    order_for_test = [item["key"] for item in get_provider_status()]
    failover_sources = order_for_test[:-1]
    if failover_sources:
        simulated_source = st.selectbox(
            "Simulate failure of",
            options=failover_sources,
            index=0,
            format_func=lambda value: labels[value],
            key="llm_simulated_failover_source",
        )
        source_index = order_for_test.index(simulated_source)
        next_provider_label = "No following provider"
        for candidate in order_for_test[source_index + 1:]:
            next_provider_label = labels[candidate]
            break
        st.caption(f"The next provider in the configured order is: **{next_provider_label}** (if configured and not cooling down).")
        if st.button("Run simulated failover test", type="primary"):
            with st.spinner("Simulating the selected provider failure and testing one fallback..."):
                try:
                    result = test_simulated_failover(simulated_source)
                    st.success(
                        f"Failover successful: simulated {result['simulated_provider']} failure → "
                        f"{result['fallback_provider']} responded using {result['model']} "
                        f"in {result['latency_ms']} ms."
                    )
                    st.toast("Simulated failover test completed successfully.", icon="✅")
                    st.code(result["response_preview"], language="text")
                    if result.get("skipped"):
                        st.caption("Skipped before fallback: " + "; ".join(result["skipped"]))
                except Exception as error:
                    st.toast("Simulated failover test failed.", icon="❌")
                    st.error(str(error))
                    st.info("The test does not continue to a third provider if the selected fallback fails.")
    else:
        st.caption("Add at least two providers to the priority list to test failover.")

    st.markdown("### Recent provider execution events")
    events = get_recent_provider_events(30)
    if events:
        event_rows = [{
            "Time (UTC)": event.get("timestamp", ""),
            "Provider": event.get("provider", ""),
            "Model": event.get("model", ""),
            "Result": event.get("status", ""),
            "Latency (ms)": event.get("latency_ms", ""),
            "Error": event.get("error", ""),
        } for event in events]
        st.dataframe(pd.DataFrame(event_rows), width="stretch", hide_index=True)
    else:
        st.caption("No LLM provider requests have been recorded yet.")

    st.warning(
        "This is a best-effort fallback chain, not a guarantee of uninterrupted service. "
        "Providers may impose free-tier quotas, model restrictions, or temporary outages. "
        "All provider requests may send the prompt and business data to the selected provider."
    )


