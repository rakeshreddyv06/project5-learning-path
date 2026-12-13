"""Configuration for Project 5: Learning Path Generator (MCP)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
YOUTUBE_MCP_URL: str = os.getenv("YOUTUBE_MCP_URL", "")
GOOGLE_DRIVE_MCP_URL: str = os.getenv("GOOGLE_DRIVE_MCP_URL", "")
NOTION_MCP_URL: str = os.getenv("NOTION_MCP_URL", "")
COMPOSIO_API_KEY: str = os.getenv("COMPOSIO_API_KEY", "")
MCP_TRANSPORT: str = os.getenv("MCP_TRANSPORT", "streamable_http")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


@dataclass
class LearningPathConfig:
    """Runtime settings for the Learning Path Generator."""

    gemini_api_key: str = GEMINI_API_KEY
    youtube_mcp_url: str = YOUTUBE_MCP_URL
    drive_mcp_url: str = GOOGLE_DRIVE_MCP_URL
    notion_mcp_url: str = NOTION_MCP_URL
    composio_api_key: str = COMPOSIO_API_KEY
    transport: str = MCP_TRANSPORT
    gemini_model: str = GEMINI_MODEL
