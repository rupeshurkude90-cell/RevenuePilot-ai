# Deployment checklist — RevenuePilot AI

## A. Create the GitHub repository

1. Sign in at https://github.com.
2. Create a new repository named `revenuepilot-ai`.
3. Set visibility to **Private**. Do not initialize it with a README because this deployment folder already has one.
4. Extract this package to a clean folder such as `C:\RevenuePilot-AI-GitHub`.
5. Open PowerShell in that folder and run:

```powershell
git init
git branch -M main
git add .
git status --short
```

6. Before committing, confirm there is **no `.env`**, no `.streamlit/secrets.toml`, no API key, no `logs/*.jsonl`, and no generated `outputs` report or presentation listed by `git status`.
7. Commit and connect the remote (replace the placeholder with your GitHub username):

```powershell
git commit -m "Prepare RevenuePilot AI cloud demo"
git remote add origin https://github.com/<GITHUB_USERNAME>/revenuepilot-ai.git
git push -u origin main
```

## B. Connect Streamlit Community Cloud

1. Open https://share.streamlit.io and sign in with GitHub.
2. Authorize Streamlit to access the private repository. Streamlit may request the additional private-repository permission/deploy-key setup.
3. Choose **Create app**.
4. Select repository `revenuepilot-ai`, branch `main`, main file path `app.py`.
5. Open **Advanced settings** and select Python `3.12`.
6. Paste the edited contents of `.streamlit/secrets.toml.example` into the Secrets field. Replace the empty `GROQ_API_KEY` and `OPENROUTER_API_KEY` values with your own credentials. Include Gemini only if you intend to use it as a last fallback. Keep `OLLAMA_ENABLED = false`.
7. Deploy.

## C. Share with the demo viewer

- If the app stays private, add the viewer's email address in the Streamlit app sharing/access controls. They will need to authenticate using the invited email.
- If you intentionally change the app to public, anyone with the URL can access it. Check the sample data and outputs first.

## D. After the first deployment

1. Open the published URL in an incognito/private browser window.
2. Check all nine workspaces before running an AI workflow.
3. Confirm LLM Provider Control shows Groq → OpenRouter → Gemini → Ollama and Ollama is disabled.
4. Test one provider at a time only when needed; each test sends a real API request.
5. Run a small campaign only after confirming free-tier quota and model availability.
6. Download important PPTX/XLSX/report deliverables because the hosted local filesystem is not a durable database or object store.

## E. Updating the hosted app

Make code changes in the GitHub repository and push them to the deployed branch. Streamlit Community Cloud detects repository updates and redeploys the app. Keep secrets in Streamlit settings, not in GitHub.
