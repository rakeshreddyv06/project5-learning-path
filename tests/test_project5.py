"""Unit tests for Project 5: Learning Path Generator."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from langchain_core.messages import AIMessage, ToolMessage

from config import LearningPathConfig
from utils import (
    build_learning_path_connections,
    generate_learning_path_sync,
    load_urls_from_cursor,
    run_agent_sync,
)


class TestProject5LearningPath(unittest.TestCase):
    def test_build_connections_with_composio_v3_and_cursor(self) -> None:
        cfg = LearningPathConfig(
            youtube_mcp_url="https://backend.composio.dev/v3/mcp/yt/mcp?user_id=1",
            notion_mcp_url="https://backend.composio.dev/v3/mcp/nt/mcp?user_id=1",
            composio_api_key="comp_key",
        )
        conns = build_learning_path_connections(cfg)
        self.assertEqual(set(conns.keys()), {"youtube", "notion"})
        self.assertEqual(conns["youtube"]["headers"], {"x-api-key": "comp_key"})

        with tempfile.TemporaryDirectory() as tmpdir:
            mcp_file = Path(tmpdir) / "mcp.json"
            mcp_file.write_text(
                json.dumps(
                    {
                        "mcpServers": {
                            "youtube": {"url": "https://mcp.composio.dev/u1/youtube"},
                            "drive": {"url": "https://mcp.composio.dev/u1/drive"},
                            "notion": {"url": "https://mcp.composio.dev/u1/notion"},
                        }
                    }
                ),
                encoding="utf-8",
            )
            found = load_urls_from_cursor(mcp_file)
            self.assertEqual(set(found.keys()), {"youtube", "drive", "notion"})

    def test_generate_learning_path_sync_and_compat_wrapper_mocked(self) -> None:
        t1, t2 = MagicMock(), MagicMock()
        t1.name = "YOUTUBE_SEARCH"
        t2.name = "NOTION_CREATE_PAGE"
        client = MagicMock()
        client.get_tools = AsyncMock(return_value=[t1, t2])

        agent = MagicMock()
        agent.ainvoke = AsyncMock(
            return_value={
                "messages": [
                    AIMessage(
                        content="",
                        tool_calls=[{"name": "YOUTUBE_SEARCH", "args": {"q": "python"}, "id": "1"}],
                    ),
                    ToolMessage(content="Video URL", tool_call_id="1", name="YOUTUBE_SEARCH"),
                    AIMessage(
                        content=[
                            {
                                "type": "text",
                                "text": "Here is your learning path document link: https://notion.so/p1\n"
                                "Here is your YouTube playlist link: https://youtube.com/playlist?list=123",
                            }
                        ]
                    ),
                ]
            }
        )

        cfg = LearningPathConfig(
            gemini_api_key="g_key",
            youtube_mcp_url="https://mcp.composio.dev/u1/youtube",
            notion_mcp_url="https://mcp.composio.dev/u1/notion",
        )
        with (
            patch("utils.MultiServerMCPClient", return_value=client),
            patch("utils.ChatGoogleGenerativeAI", return_value=MagicMock()),
            patch("utils.create_react_agent", return_value=agent),
        ):
            res = generate_learning_path_sync(cfg, "Learn Python in 5 days")
            compat = run_agent_sync(
                google_api_key="g_key",
                youtube_pipedream_url="https://mcp.composio.dev/u1/youtube",
                notion_pipedream_url="https://mcp.composio.dev/u1/notion",
                user_goal="Learn Python in 5 days",
            )

        self.assertIn("https://notion.so/p1", res.final_text)
        self.assertIn("https://youtube.com/playlist?list=123", compat["final_text"])
        self.assertEqual(res.tool_names, ["YOUTUBE_SEARCH", "NOTION_CREATE_PAGE"])


if __name__ == "__main__":
    unittest.main()
