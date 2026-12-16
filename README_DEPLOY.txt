SEO AUDITOR — WEB APP

Files:
- app.py: Streamlit browser interface
- seo_auditor_core.py: Existing SEO audit engine extracted from your desktop app
- requirements.txt: Required packages

LOCAL TEST (Windows):
1. Install Python 3.10+ if needed.
2. Open Command Prompt in this folder.
3. Run: pip install -r requirements.txt
4. Run: streamlit run app.py
5. Browser opens at http://localhost:8501

ONLINE DEPLOY (Streamlit Community Cloud):
1. Create a GitHub account and a new public repository (or private repo if supported for your account).
2. Upload app.py, seo_auditor_core.py, and requirements.txt to the repository root.
3. Open https://share.streamlit.io/ and sign in with GitHub.
4. Choose the repository, branch, and app.py as the main file.
5. Click Deploy. Streamlit will install requirements and provide a public URL.

The public URL will be created by Streamlit during deployment; it cannot be pre-created from this package.
