# Project 5 — Learning Path Generator (MCP)

Standalone Streamlit + LangGraph + Gemini + YouTube / Drive / Notion MCP application for **MCP Mega Workshop Project 5** (upgraded from `revanthgopi-nw/mcp-learning-path-demo` with `config.py`, Composio v3 `x-api-key` headers, `gemini-3.5-flash-lite` default, and Cursor `~/.cursor/mcp.json` import).

## Setup & Run

```powershell
# From d:\Downloads\nextwave\project-5-learning-path
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Add GEMINI_API_KEY, YOUTUBE_MCP_URL, and GOOGLE_DRIVE_MCP_URL / NOTION_MCP_URL in .env
streamlit run app.py
```

## Tests

```powershell
python -m unittest discover -s tests -v
```
