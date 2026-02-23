# OmniDocs MCP

**OmniDocs MCP** is an intelligent Model Context Protocol (MCP) server that empowers AI agents to instantly search, index, summarize, and inject live framework documentation directly into their context window.

Stop hallucinating code for outdated framework versions. Let OmniDocs fetch the exact documentation your AI needs, the moment it needs it.

## ✨ Core Features

- **Deep HTML Crawling:** Employs an Indexer & Sniper architecture to map deep documentation sites via XML Sitemaps or pure HTML-crawling, returning dense Tables of Contents for agents to navigate.
- **Local RAG & Semantic Search:** Embeds documentation locally using ONNX (via `fastembed`) and chunks it semantically. Exposes a natural language query interface so agents receive precise, high-density excerpts instead of full massive pages.
- **Local Manifest Auto-Discovery:** Point OmniDocs at any `package.json` or `requirements.txt`. It will seamlessly communicate with the NPM/PyPI registries to auto-discover library documentation URLs and register them in its tracking file.
- **Persistent Disk Caching:** Prevents excessive redundant scraping and LLM token usage by storing fetched markdown via `diskcache`, allowing the user to configure granular TTLs (Time-To-Live).

## 🚀 Quick Start

1. **Clone & Install**
   ```bash
   git clone https://github.com/your-username/omnidocs-mcp.git
   cd omnidocs-mcp
   pip install -r requirements.txt
   ```

2. **Seed your Libraries (Optional)**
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

- `get_library_docs(library, query)`: The primary tool. Performs a semantic vector search and BM25 hybrid ranking over the library's documentation to answer specific questions, automatically crawling if not yet indexed.
- `get_changelog(library)`: Fetches recent release notes so the AI knows about breaking changes.
- `auto_import_from_manifest(manifest_path)`: Analyzes your `package.json` to self-populate the OmniDocs library registry.
- `list_tracked_libraries()`: Shows what the server is currently tracking.
- `refresh_all_docs()`: Hard-busts the cache and pulls live web data.

## 🏗 Architecture & How it Works

OmniDocs operates as a middleware server between an AI Agent and official documentation websites. Instead of the AI browsing the web blindly, it uses OmniDocs to precisely retrieve, parse, chunk, embed, and cache documentation locally.

### Core Modules

1. **Server CLI (`server.py`)**: The main entry point. Exposes `get_library_docs` which agents use to ask natural language questions.
2. **Fetcher (`fetcher.py`)**: Handles outbound HTTP requests, crawling Sitemaps and pure HTML. Uses BeautifulSoup to strip away navbars and footers, and `markdownify` to convert perfectly to Markdown.
3. **Chunker (`chunker.py`)**: Splits massive Markdown pages into smaller, semantically coherent 512-token chunks, keeping Markdown headers intact so the context isn't lost.
4. **Vector Store (`vector_store.py`)**: Embeds chunks locally using the `fastembed` ONNX model and stores them persistently in ChromaDB. Uses a hybrid retrieval method (Dense Vector Search + BM25 keyword re-ranking) for maximum accuracy on exact API names.
5. **Cache Layer (`cache.py`)**: Uses `diskcache` to store the raw downloaded Markdown on the local hard drive to prevent redundant network requests.
6. **Auto-Discovery (`discovery.py`)**: Parses local `package.json` or `requirements.txt` files to auto-register libraries.

### 🔄 Retrieval Workflow

When an AI encounters a library it doesn't know, it just issues a natural language query, and the following flow occurs:

```mermaid
sequenceDiagram
    participant AI as AI Agent
    participant MCP as OmniDocs
    participant VectorDB as ChromaDB
    participant Web as fetcher.py
    
    AI->>MCP: Call `get_library_docs("react", "useActionState usage")`
    MCP->>VectorDB: Check if 'react' is indexed
    
    alt Not Indexed
        MCP->>Web: Crawl entire doc site & convert to Markdown
        Web-->>MCP: Return Markdown pages
        MCP->>MCP: Chunk pages & compute local embeddings
        MCP->>VectorDB: Store chunks & vectors
    end
    
    MCP->>VectorDB: Perform hybrid search (Dense + BM25) for query
    VectorDB-->>MCP: Top 5 semantic chunks
    MCP-->>AI: Return pure, precise Markdown context
```
