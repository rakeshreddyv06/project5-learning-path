"""Project 5: Standalone Personalized Learning Path Generator (MCP)."""

from __future__ import annotations

import streamlit as st

import config as defaults
from config import LearningPathConfig
from utils import generate_learning_path_sync, load_urls_from_cursor

st.set_page_config(
    page_title="Project 5 — Learning Path Generator (MCP)",
    page_icon="🤖",
    layout="wide",
)

if "p5_youtube_url" not in st.session_state:
    st.session_state.p5_youtube_url = defaults.YOUTUBE_MCP_URL
if "p5_drive_url" not in st.session_state:
    st.session_state.p5_drive_url = defaults.GOOGLE_DRIVE_MCP_URL
if "p5_notion_url" not in st.session_state:
    st.session_state.p5_notion_url = defaults.NOTION_MCP_URL

st.sidebar.header("Project 5 Configuration")

if st.sidebar.button("Import YouTube/Drive/Notion from Cursor", use_container_width=True):
    found = load_urls_from_cursor()
    if found:
        if "youtube" in found:
            st.session_state.p5_youtube_url = found["youtube"]
        if "drive" in found:
            st.session_state.p5_drive_url = found["drive"]
        if "notion" in found:
            st.session_state.p5_notion_url = found["notion"]
        st.sidebar.success(f"Imported {', '.join(found.keys())} from ~/.cursor/mcp.json")
    else:
        st.sidebar.info("No YouTube/Drive/Notion entries found in ~/.cursor/mcp.json.")

google_api_key = st.sidebar.text_input(
    "Google AI Studio (Gemini) API Key",
    value=defaults.GEMINI_API_KEY,
    type="password",
)
gemini_model = st.sidebar.selectbox(
    "Gemini Model",
    options=["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-3.1-pro-preview"],
    index=0,
)
composio_api_key = st.sidebar.text_input(
    "Composio API Key (Optional, for v3 URLs)",
    value=defaults.COMPOSIO_API_KEY,
    type="password",
)
transport = st.sidebar.selectbox(
    "MCP Transport",
    options=["streamable_http", "sse"],
    index=0 if defaults.MCP_TRANSPORT != "sse" else 1,
)

st.sidebar.divider()
st.sidebar.subheader("MCP Server URLs")
youtube_url = st.sidebar.text_input(
    "YouTube MCP URL (Required)",
    key="p5_youtube_url",
    placeholder="https://backend.composio.dev/v3/mcp/... or Pipedream URL",
)
doc_targets = st.sidebar.multiselect(
    "Secondary Documentation Tools",
    options=["Drive", "Notion"],
    default=["Notion"] if defaults.NOTION_MCP_URL or not defaults.GOOGLE_DRIVE_MCP_URL else ["Drive"],
)
drive_url = (
    st.sidebar.text_input(
        "Google Drive MCP URL",
        key="p5_drive_url",
        placeholder="Drive MCP URL",
    )
    if "Drive" in doc_targets
    else ""
)
notion_url = (
    st.sidebar.text_input(
        "Notion MCP URL",
        key="p5_notion_url",
        placeholder="Notion MCP URL",
    )
    if "Notion" in doc_targets
    else ""
)

st.title("Model Context Protocol (MCP) — Learning Path Generator")
st.info(
    "**Quick Guide:**\n"
    "1. Configure your Gemini API key and YouTube MCP URL in the sidebar.\n"
    "2. Configure Google Drive and/or Notion MCP URL.\n"
    "3. Enter a clear learning goal (e.g., *I want to learn Python basics in 5 days*)."
)

example_goal = st.selectbox(
    "Quick Example Goals (Optional)",
    options=[
        "",
        "I want to learn Python basics in 5 days",
        "I want to learn Data Science basics in 10 days",
        "I want to learn Model Context Protocol (MCP) in 4 days",
    ],
)
user_goal = st.text_input(
    "Enter your learning goal:",
    value=example_goal,
    placeholder="I want to learn Python basics in 5 days",
)

if st.button("Generate Learning Path", type="primary"):
    if not google_api_key.strip():
        st.error("Please enter your Google API Key in the sidebar.")
    elif not youtube_url.strip():
        st.error("YouTube MCP URL is required in the sidebar.")
    elif not doc_targets:
        st.error("Select at least one secondary tool (Drive or Notion) in the sidebar.")
    elif "Drive" in doc_targets and not drive_url.strip():
        st.error("Please enter your Google Drive MCP URL in the sidebar.")
    elif "Notion" in doc_targets and not notion_url.strip():
        st.error("Please enter your Notion MCP URL in the sidebar.")
    elif not user_goal.strip():
        st.warning("Please enter your learning goal.")
    else:
        status_box = st.status("Generating learning path...", expanded=True)
        try:
            runtime_cfg = LearningPathConfig(
                gemini_api_key=google_api_key,
                youtube_mcp_url=youtube_url,
                drive_mcp_url=drive_url,
                notion_mcp_url=notion_url,
                composio_api_key=composio_api_key,
                transport=transport,
                gemini_model=gemini_model,
            )
            res = generate_learning_path_sync(
                config=runtime_cfg,
                user_goal=user_goal,
                progress_callback=lambda m: status_box.write(f"→ {m}"),
            )
            status_box.update(label="Learning path generated!", state="complete", expanded=False)
            st.header("Your Learning Path")
            st.markdown(res.final_text)

            with st.expander(f"Tool Execution Trace ({len(res.tool_events)} events)"):
                st.caption("Available tools: " + ", ".join(res.tool_names))
                for idx, ev in enumerate(res.tool_events, start=1):
                    st.markdown(f"**{idx}. [{ev.kind.upper()}] `{ev.tool_name}`**")
                    st.code(ev.payload, language="json" if ev.kind == "call" else "text")
        except Exception as exc:
            status_box.update(label="Generation failed", state="error", expanded=True)
            st.error(f"An error occurred: {exc}")
