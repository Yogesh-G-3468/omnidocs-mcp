# OmniDocs MCP

**OmniDocs MCP** is an intelligent Model Context Protocol (MCP) server that empowers AI agents to instantly search, index, summarize, and inject live framework documentation directly into their context window.

Stop hallucinating code for outdated framework versions. Let OmniDocs fetch the exact documentation your AI needs, the moment it needs it.

## ✨ Core Features

- **Deep HTML Crawling:** Employs an Indexer & Sniper architecture to map deep documentation sites via XML Sitemaps or pure HTML-crawling, returning dense Tables of Contents for agents to navigate.
- **Intelligent Summarization (Gemini):** Automatically detects massively oversized documentation chunks (12k+ characters) and pipes them through `gemini-2.5-flash` to gracefully structurally compress the markdown, preserving code blocks while eliminating marketing fluff.
- **Local Manifest Auto-Discovery:** Point OmniDocs at any `package.json` or `requirements.txt`. It will seamlessly communicate with the NPM/PyPI registries to auto-discover library documentation URLs and register them in its tracking file.
- **Persistent Disk Caching:** Prevents excessive redundant scraping and LLM token usage by storing fetched markdown via `diskcache`, allowing the user to configure granular TTLs (Time-To-Live).

## 🚀 Quick Start

1. **Clone & Install**
   ```bash
   git clone https://github.com/your-username/omnidocs-mcp.git
   cd omnidocs-mcp
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   Create a `.env` file for intelligent Markdown compression and specify your model (optional):
   ```env
   GEMINI_API_KEY=your_genai_api_key_here
   GEMINI_MODEL=gemini-2.5-pro # optionally change the model, defaults to gemini-2.5-flash
   ```
   *(Note: If no API key is provided, the server gracefully disables LLM support and falls back to fast string truncation instead of crashing).*

3. **Seed your Libraries (Optional)**
   OmniDocs stores your tracked libraries in `libraries.yaml`. You can auto-fill this by running the server tool `auto_import_from_manifest` against your project, or manually insert overrides:
   ```yaml
   libraries:
     react:
       docs_url: https://react.dev/learn
       ttl_hours: 24
   ```

## 🔌 Connecting to AI Agents (Antigravity, Roo/Cline, Claude Desktop)

To connect OmniDocs to your MCP-compatible client, add this configuration block to your client's MCP settings file (e.g., `%APPDATA%\Code\User\globalStorage\rooveterinaryinc.roo-cline\settings\cline_mcp_settings.json`):

```json
{
  "mcpServers": {
    "omnidocs-mcp": {
      "command": "C:/absolute/path/to/omnidocs-mcp/venv/Scripts/python.exe",
      "args": [
        "C:/absolute/path/to/omnidocs-mcp/server.py"
      ],
      "env": {}
    }
  }
}
```

*Note: Ensure you point the `command` variable to the Python executable from inside the virtual environment where you installed the `requirements.txt` dependencies.*

## 🛠 Available Tools

Once connected, your AI gains the following native tools:

- `get_library_index(library)`: Extracts a full Table of Contents from a library's homepage.
- `get_library_page(library, target_path, section=None)`: The "Sniper". Downloads a specific tutorial or guide and perfectly converts the HTML to Markdown. Optionally accepts a `section` (e.g., "Usage") to extract ONLY that specific heading to save tokens.
- `get_library_docs(library)`: Fetches a broad documentation snapshot.
- `get_changelog(library)`: Fetches recent release notes so the AI knows about breaking changes.
- `auto_import_from_manifest(manifest_path)`: Analyzes your `package.json` to self-populate the OmniDocs library registry.
- `list_tracked_libraries()`: Shows what the server is currently tracking.
- `refresh_all_docs()`: Hard-busts the cache and pulls live web data.
