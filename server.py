import yaml
from pathlib import Path
from fastmcp import FastMCP
from rich.console import Console

import cache
from fetcher import fetch_as_markdown, fetch_sitemap_index, fetch_html_index
import discovery
from chunker import chunk_markdown
from vector_store import index_chunks, hybrid_retrieve

# Initialize FastMCP and Rich Console
mcp = FastMCP(name="docs-context-server")
console = Console(stderr=True)

# Load REGISTRY once at module level
registry_path = Path(__file__).parent / "libraries.yaml"
try:
    with open(registry_path, "r") as f:
        REGISTRY = yaml.safe_load(f).get("libraries", {})
except FileNotFoundError:
    REGISTRY = {}
    console.print("[warning]libraries.yaml not found. Library registry is empty.[/warning]")

@mcp.tool()
async def get_library_docs(library: str, query: str, top_k: int = 5) -> str:
    """
    Search a library's official documentation for specific questions or keywords.
    Will intelligently fetch, chunk, and embed the latest documentation if it hasn't been indexed.
    """
    if library not in REGISTRY:
        available = ", ".join(REGISTRY.keys())
        return f"Error: Library '{library}' not found. Available: {available}"

    if not cache.is_indexed(library):
        console.print(f"[yellow]! Library '{library}' not indexed. Starting crawl...[/yellow]")
        config = REGISTRY[library]
        docs_url = config.get("docs_url").rstrip('/')
        ttl_hours = config.get("ttl_hours", 24)
        
        # Determine paths to crawl
        urls_to_crawl = []
        sitemap_res = await fetch_sitemap_index(docs_url)
        if sitemap_res.startswith("Sitemap URLs discovered:"):
            # Extract paths from the sitemap string
            urls_to_crawl = sitemap_res.replace("Sitemap URLs discovered:\n", "").splitlines()
        else:
            # Fallback to HTML crawl
            html_res = await fetch_html_index(docs_url)
            if html_res.startswith("Table of Contents"):
                # Extract paths from '- /path (Title)' format
                for line in html_res.splitlines()[1:]:
                    if line.startswith("- "):
                        path = line.split(" (")[0][2:]
                        urls_to_crawl.append(path)
        
        if not urls_to_crawl:
            # If discovery completely failed, just index the homepage
            urls_to_crawl = ["/"]
            
        console.print(f"Found {len(urls_to_crawl)} pages to index. Processing...")
        
        all_chunks = []
        for path in urls_to_crawl:
            path = "/" + path.lstrip("/")
            full_url = docs_url if path == "/" else docs_url + path
            cache_key = f"docs_{library}_{path}"
            
            # Use cached markdown if we natively have it
            cached_markdown = cache.get_cached(cache_key)
            if cached_markdown:
                markdown_content = cached_markdown
            else:
                markdown_content = await fetch_as_markdown(full_url)
                if not markdown_content.startswith("Error"):
                    cache.set_cached(cache_key, markdown_content, ttl_hours)
                    
            if not markdown_content.startswith("Error"):
                chunks = chunk_markdown(markdown_content, full_url)
                all_chunks.extend(chunks)
                
        # Fire them into the vector DB
        console.print(f"Embedding {len(all_chunks)} semantic chunks for {library}...")
        index_chunks(library, all_chunks)
        console.print(f"[green]✓ Indexing complete[/green]")

    # Perform the semantic search
    results = hybrid_retrieve(library, query, top_k=top_k)
    
    if not results:
        return f"No relevant documentation found for your query in '{library}'."
        
    return "\n\n---\n\n".join(results)

@mcp.tool()
async def get_changelog(library: str) -> str:
    """
    Get the changelog or release notes for a library. 
    Use this to check for breaking changes before using deprecated patterns.
    """
    if library not in REGISTRY:
        available = ", ".join(REGISTRY.keys())
        return f"Error: Library '{library}' not found. Available libraries: {available}"

    config = REGISTRY[library]
    changelog_url = config.get("changelog_url")
    
    if not changelog_url:
        return f"Error: No changelog_url configured for '{library}'."
        
    ttl_hours = 6 # Changelogs refresh faster
    cache_key = f"changelog_{library}"
    
    cached_docs = cache.get_cached(cache_key)
    if cached_docs:
        console.print(f"[green]✓ Cache HIT[/green] for changelog: {library}")
        return cached_docs
            
    console.print(f"[yellow]! Cache MISS[/yellow] for changelog: {library}. Fetching...")
    markdown_content = await fetch_as_markdown(changelog_url)
    
    if not markdown_content.startswith("Error"):
        cache.set_cached(cache_key, markdown_content, ttl_hours)
        
    return markdown_content

@mcp.tool()
def list_tracked_libraries() -> dict:
    """List all libraries tracked by this docs context server."""
    return REGISTRY

@mcp.tool()
async def refresh_all_docs() -> str:
    """
    Force refresh cached docs for all tracked libraries. 
    Run this when a library has released a new version.
    """
    results = []
    for library in REGISTRY.keys():
        await get_library_docs(library, force_refresh=True)
        results.append(f"✓ Refreshed: {library}")
        
    return "\n".join(results)

@mcp.tool()
def auto_import_from_manifest(manifest_path: str) -> str:
    """
    Point to a package.json or requirements.txt file to auto-discover libraries,
    fetch their documentation URLs from PyPI/NPM, and automatically add them to libraries.yaml.
    """
    global REGISTRY
    new_libraries = discovery.discover_manifest(manifest_path)
    
    if not new_libraries:
        return f"No new libraries found to track, or invalid manifest path: {manifest_path}"
        
    # Update our in-memory cache
    REGISTRY.update(new_libraries)
    
    # Save back to libraries.yaml to persist for future sessions
    try:
        with open(registry_path, "w", encoding="utf-8") as f:
            yaml.dump({"libraries": REGISTRY}, f, default_flow_style=False, sort_keys=False)
            
        added = ", ".join(new_libraries.keys())
        return f"Successfully discovered and added {len(new_libraries)} new libraries from {Path(manifest_path).name}: {added}"
    except Exception as e:
        return f"Libraries discovered but failed to save to libraries.yaml: {e}"

@mcp.tool()
async def get_library_index(library: str) -> str:
    """
    [DEPRECATED/ADMIN USE ONLY] Gets a Table of Contents for a library.
    Instead, use get_library_docs with natural language queries.
    """
    if library not in REGISTRY:
        return f"Error: Library '{library}' not found."
        
    config = REGISTRY[library]
    docs_url = config.get("docs_url")
    
    console.print(f"[yellow]! Indexing[/yellow] {library} via Sitemap...")
    index_content = await fetch_sitemap_index(docs_url)
    if index_content:
        return index_content
        
    console.print(f"[yellow]! Indexing[/yellow] {library} via HTML Crawl...")
    return await fetch_html_index(docs_url)

if __name__ == "__main__":
    mcp.run()
