"""The agent skill and Claude plugin in plugins/internacia stay in step with the SDK."""

import importlib.util
import json
import re
from pathlib import Path

from internacia.tools import TOOL_CLIENTS, tool_schemas
from internacia.version import __version__

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "internacia"
SKILL = PLUGIN / "skills" / "internacia"

_spec = importlib.util.spec_from_file_location(
    "generate_skill_tools", REPO / "scripts" / "generate_skill_tools.py"
)
assert _spec and _spec.loader
generate_skill_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate_skill_tools)


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def test_tool_reference_is_current():
    assert generate_skill_tools.TOOLS_MD.read_text(encoding="utf-8") == (
        generate_skill_tools.render()
    ), "run python scripts/generate_skill_tools.py"


def test_skill_mentions_only_existing_tools():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    prefixes = "|".join(TOOL_CLIENTS)
    mentioned = set(re.findall(rf"`((?:{prefixes})_\w+|country_lookup|intblock_lookup)", text))
    assert "countries_normalize" in mentioned
    assert mentioned <= {schema["name"] for schema in tool_schemas()}


def test_skill_sdk_calls_exist():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    calls = re.findall(r"client\.(\w+)\.(\w+)\(", text)
    assert calls
    for client_name, method in calls:
        assert hasattr(TOOL_CLIENTS[client_name], method), f"client.{client_name}.{method}"


def test_skill_frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---\n")[1]
    assert re.search(r"^name: internacia$", front, re.M)
    description = front.split("description:", 1)[1]
    assert 100 < len(" ".join(description.split())) <= 1024


def test_plugin_manifests_match_the_sdk():
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert plugin["name"] == "internacia"
    assert plugin["version"] == __version__

    marketplace = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text("utf-8"))
    (entry,) = marketplace["plugins"]
    assert entry["name"] == plugin["name"]
    assert (REPO / entry["source"]).resolve() == PLUGIN


def test_pinned_sdk_versions_are_released_by_this_version():
    """The MCP server and the script need the SDK that ships countries.normalize (0.7)."""
    mcp = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    args = mcp["internacia"]["args"]
    script = (SKILL / "scripts" / "normalize_countries.py").read_text(encoding="utf-8")
    pins = re.findall(r"internacia(?:\[mcp\])?>=([\d.]+)", " ".join(args) + script)
    assert len(pins) == 2
    for pin in pins:
        assert _version("0.7") <= _version(pin) <= _version(__version__)
