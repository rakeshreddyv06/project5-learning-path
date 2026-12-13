"""MCP client & LangGraph runner for Project 5 (Learning Path Generator)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

from config import GEMINI_MODEL, MCP_TRANSPORT, LearningPathConfig
from prompt import user_goal_prompt

cfg = RunnableConfig(recursion_limit=100)


@dataclass
class ToolEvent:
    kind: str
    tool_name: str
    payload: str


@dataclass
class LearningPathResult:
    final_text: str
    tool_events: list[ToolEvent] = field(default_factory=list)
    tool_names: list[str] = field(default_factory=list)
    raw_messages: list[Any] = field(default_factory=list)


def normalize_transport(transport: str | None) -> str:
    raw = (transport or "streamable_http").strip().lower()
    return "sse" if raw == "sse" else "streamable_http"


def _make_http_conn(url: str, transport: str, composio_api_key: str) -> dict[str, Any]:
    clean_url = url.strip()
    conn: dict[str, Any] = {
        "url": clean_url,
        "transport": normalize_transport(transport),
    }
    if composio_api_key.strip() and "composio.dev" in clean_url.lower():
        conn["headers"] = {"x-api-key": composio_api_key.strip()}
    return conn


def build_learning_path_connections(config: LearningPathConfig) -> dict[str, dict[str, Any]]:
    """Build MultiServerMCPClient connections for YouTube and Drive/Notion."""
    if not config.youtube_mcp_url.strip():
        raise ValueError("YouTube MCP URL is required.")
    if not config.drive_mcp_url.strip() and not config.notion_mcp_url.strip():
        raise ValueError("At least one secondary MCP URL (Google Drive or Notion) is required.")

    connections: dict[str, dict[str, Any]] = {
        "youtube": _make_http_conn(
            config.youtube_mcp_url, config.transport, config.composio_api_key
        )
    }
    if config.drive_mcp_url.strip():
        connections["drive"] = _make_http_conn(
            config.drive_mcp_url, config.transport, config.composio_api_key
        )
    if config.notion_mcp_url.strip():
        connections["notion"] = _make_http_conn(
            config.notion_mcp_url, config.transport, config.composio_api_key
        )
    return connections


def load_urls_from_cursor(cursor_path: Path | None = None) -> dict[str, str]:
    """Read YouTube, Google Drive, and Notion MCP URLs from Cursor's `~/.cursor/mcp.json`."""
    target = cursor_path or (Path.home() / ".cursor" / "mcp.json")
    if not target.exists():
        return {}
    data = json.loads(target.read_text(encoding="utf-8"))
    servers = data.get("mcpServers", {}) if isinstance(data, dict) else {}
    found: dict[str, str] = {}
    for name, entry in servers.items():
        if not isinstance(entry, dict) or not entry.get("url"):
            continue
        low = str(name).lower()
        if "youtube" in low:
            found["youtube"] = str(entry["url"]).strip()
        elif "drive" in low:
            found["drive"] = str(entry["url"]).strip()
        elif "notion" in low:
            found["notion"] = str(entry["url"]).strip()
    return found


def extract_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            item["text"]
            for item in content
            if isinstance(item, dict) and isinstance(item.get("text"), str)
        ]
        return "\n".join(p for p in parts if p.strip())
    return str(content)


def summarize_messages(messages: list[Any]) -> tuple[str, list[ToolEvent]]:
    events: list[ToolEvent] = []
    final_text = ""
    for msg in messages:
        if isinstance(msg, AIMessage):
            for tc in getattr(msg, "tool_calls", None) or []:
                events.append(
                    ToolEvent(
                        kind="call",
                        tool_name=str(tc.get("name", "unknown")),
                        payload=json.dumps(tc.get("args", {}), indent=2, default=str),
                    )
                )
            text = extract_text(msg.content)
            if text.strip():
                final_text = text
        elif isinstance(msg, ToolMessage):
            events.append(
                ToolEvent(
                    kind="result",
                    tool_name=str(getattr(msg, "name", None) or "tool"),
                    payload=extract_text(msg.content),
                )
            )
    return final_text, events


def generate_learning_path_sync(
    config: LearningPathConfig,
    user_goal: str,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> LearningPathResult:
    """Run Gemini + YouTube + Drive/Notion MCP ReAct agent."""
    if not config.gemini_api_key.strip():
        raise ValueError("Google AI Studio (Gemini) API Key is required.")
    if not user_goal.strip():
        raise ValueError("Learning goal cannot be empty.")

    connections = build_learning_path_connections(config)

    async def _run() -> LearningPathResult:
        if progress_callback:
            progress_callback("Setting up MCP client with YouTube and documentation tools...")

        client = MultiServerMCPClient(connections)
        tools = await client.get_tools()
        if not tools:
            raise ValueError("No tools were exposed by the configured MCP servers.")

        tool_names = [getattr(t, "name", "unnamed") for t in tools]
        if progress_callback:
            progress_callback(f"Loaded {len(tools)} MCP tool(s). Creating Gemini agent...")

        model = ChatGoogleGenerativeAI(
            model=config.gemini_model.strip() or GEMINI_MODEL,
            google_api_key=config.gemini_api_key.strip(),
        )
        agent = create_react_agent(model, tools)

        if progress_callback:
            progress_callback("Generating your personalized learning path...")

        prompt_text = f"User Goal: {user_goal.strip()}\n{user_goal_prompt}"
        raw = await agent.ainvoke(
            {"messages": [HumanMessage(content=prompt_text)]},
            config=cfg,
        )

        if progress_callback:
            progress_callback("Learning path generation complete!")

        messages = raw.get("messages", []) if isinstance(raw, dict) else []
        final_text, events = summarize_messages(messages)
        return LearningPathResult(
            final_text=final_text or "Learning path generation finished.",
            tool_events=events,
            tool_names=tool_names,
            raw_messages=messages,
        )

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()


def run_agent_sync(
    google_api_key: str,
    youtube_pipedream_url: str,
    drive_pipedream_url: Optional[str] = None,
    notion_pipedream_url: Optional[str] = None,
    user_goal: str = "",
    progress_callback: Optional[Callable[[str], None]] = None,
    composio_api_key: str = "",
) -> dict[str, Any]:
    """Workshop-compatible wrapper returning dict with messages and final_text."""
    runtime_cfg = LearningPathConfig(
        gemini_api_key=google_api_key,
        youtube_mcp_url=youtube_pipedream_url,
        drive_mcp_url=drive_pipedream_url or "",
        notion_mcp_url=notion_pipedream_url or "",
        composio_api_key=composio_api_key,
        transport=MCP_TRANSPORT,
        gemini_model=GEMINI_MODEL,
    )
    res = generate_learning_path_sync(
        config=runtime_cfg,
        user_goal=user_goal,
        progress_callback=progress_callback,
    )
    return {"messages": res.raw_messages, "final_text": res.final_text}
