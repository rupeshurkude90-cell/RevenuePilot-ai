# RevenuePilot AI — GitHub / Streamlit deployment

RevenuePilot AI is a Streamlit multi-agent sales-workflow demonstration. The app entry point is `app.py`.

## Included in this deployment package

- Five-agent workflow: Chief Sales Agent plus Lead Research, Marketing, Sales Communication and Presentation agents.
- Multi-LLM provider order: Groq → OpenRouter → Gemini → Ollama.
- Streamlit Community Cloud secrets support, while preserving local `.env` support.
- Interactive studios, rich-text editor, workflow reports and downloadable PowerPoint/Excel/JSON artifacts.
- Seed product catalogue and explicitly `(Demo)` labelled synthetic prospect records.

## Security

- Never commit `.env`, `.streamlit/secrets.toml`, API keys, provider logs, local email identity files, or generated workflow reports.
- The included `.streamlit/secrets.toml.example` contains empty placeholders only.
- For cloud deployment, paste real values into the Streamlit app's **App settings → Secrets** panel. Do not put keys in Python files or dashboard text boxes.
- The application creates drafts and downloadable files. It does not send emails or publish to social platforms.

## Deploy on Streamlit Community Cloud

1. Create a **private** GitHub repository (recommended for this source code).
2. Upload the contents of this folder to the repository root. Ensure `app.py` and `requirements.txt` are at the repository root.
3. In Streamlit Community Cloud, sign in with GitHub and authorize access to the private repository.
4. Create an app using your repository, branch `main`, and main file path `app.py`.
5. In Advanced settings, choose **Python 3.12**.
6. In the Secrets box, paste the contents of `.streamlit/secrets.toml.example`, replace the empty API-key values with your own provider keys, and save. Do not share the values in chat or commit them to GitHub.
7. Deploy and open the generated `*.streamlit.app` URL.

For a private repository, Streamlit Community Cloud can deploy after you authorize access to private repositories. A private app is accessible only to developers and invited viewers; invite the intended demo viewer from the app's sharing/settings controls. If you choose a public app, anyone with the link may access the demo, so review the content and data first.

## Provider configuration for cloud

- Recommended order: `groq,openrouter,gemini,ollama`.
- Set `OLLAMA_ENABLED = false` in cloud Secrets. Ollama running on your Windows laptop is not reachable from the hosted app via `127.0.0.1`.
- Use only provider models and quotas available to your accounts. A configured key does not guarantee free-tier eligibility or model access.
- Opening the provider dashboard does not send an API request; explicit connection tests and AI workflow execution do.

## Local development

Use the existing local `.env` file in your working project. Create a virtual environment, install dependencies from `requirements.txt`, then run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Local environment variables take precedence over Streamlit secrets. For local setup, copy `.env.example` to `.env` and fill in your own keys; `.env` is ignored by Git.

## Important hosting limitation

Streamlit Community Cloud is suitable for a demo, not yet a durable production data store. The application writes campaign reports, provider logs, email identity settings, spreadsheets and presentations to local folders. Files generated on the hosted instance should be downloaded promptly; do not assume they will survive an app reboot, rebuild or instance replacement. For durable multi-user use, add external database/object storage before production.

The included demo prospect data is sample data, not verified prospect/company research. Social publishing, CRM sync and outbound email sending are not enabled.
