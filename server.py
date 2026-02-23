import yaml
from pathlib import Path
from fastmcp import FastMCP
from rich.console import Console

import cache
from fetcher import fetch_as_markdown, fetch_sitemap_index, fetch_html_index
import discovery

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

def extract_section(markdown: str, section: str) -> str:
    """Extract a specific section by its heading from a Markdown document."""
    lines = markdown.splitlines(keepends=True)
    output = []
    in_section = False
    section_level = 0
    target_header = section.lower()
    
    for line in lines:
        if line.startswith("#"):
            parts = line.split(" ", 1)
            if len(parts) == 2 and set(parts[0]) == {"#"}:
                level = len(parts[0])
                title = parts[1].strip().lower()
                
                if not in_section:
                    if target_header in title:
                        in_section = True
                        section_level = level
                        output.append(line)
                else:
                    if level <= section_level:
                        break
                    output.append(line)
        elif in_section:
            output.append(line)
            
    if not output:
        return f"> Warning: Section '{section}' not found. Returning full page...\n\n" + markdown
        
    return "".join(output)

@mcp.tool()
async def get_library_docs(library: str, force_refresh: bool = False) -> str:
    """
    Fetch the latest official documentation for a given library. 
    Call this before writing any code that uses the library.
    """
    if library not in REGISTRY:
        available = ", ".join(REGISTRY.keys())
        return f"Error: Library '{library}' not found. Available libraries: {available}"

    config = REGISTRY[library]
    docs_url = config.get("docs_url")
    ttl_hours = config.get("ttl_hours", 24)
    
    cache_key = f"docs_{library}"
    
    if not force_refresh:
        cached_docs = cache.get_cached(cache_key)
        if cached_docs:
            console.print(f"[green]✓ Cache HIT[/green] for docs: {library}")
            return cached_docs
            
    console.print(f"[yellow]! Cache MISS or force_refresh[/yellow] for docs: {library}. Fetching...")
    markdown_content = await fetch_as_markdown(docs_url)
    
    if not markdown_content.startswith("Error"):
        cache.set_cached(cache_key, markdown_content, ttl_hours)
        
    return markdown_content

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
    Get a Table of Contents (indexer) for a library.
    Use this first to see what sub-pages exist before fetching a specific page.
    """
    if library not in REGISTRY:
        return f"Error: Library '{library}' not found."
        
    config = REGISTRY[library]
    docs_url = config.get("docs_url")
    
    # Try sitemap first
    console.print(f"[yellow]! Indexing[/yellow] {library} via Sitemap...")
    index_content = await fetch_sitemap_index(docs_url)
    if index_content:
        return index_content
        
    # Fallback to HTML link scraping
    console.print(f"[yellow]! Indexing[/yellow] {library} via HTML Crawl...")
    return await fetch_html_index(docs_url)

@mcp.tool()
async def get_library_page(library: str, target_path: str, force_refresh: bool = False, section: str = None) -> str:
    """
    Fetch a specific deeply-nested page from a library using its path.
    Example: get_library_page("react", "/learn/managing-state")
    Optionally, provide a 'section' parameter to extract ONLY that specific Markdown heading (e.g. "Usage").
    """
    if library not in REGISTRY:
        return f"Error: Library '{library}' not found."
        
    config = REGISTRY[library]
    base_url = config.get("docs_url").rstrip("/")
    target_path = "/" + target_path.lstrip("/")
    
    full_url = f"{base_url}{target_path}"
    cache_key = f"docs_{library}_{target_path}"
    ttl_hours = config.get("ttl_hours", 24)
    
    if not force_refresh:
        cached_docs = cache.get_cached(cache_key)
        if cached_docs:
            console.print(f"[green]✓ Cache HIT[/green] for page: {library} at {target_path}")
            return cached_docs
            
    console.print(f"[yellow]! Cache MISS[/yellow] for page: {library} at {target_path}. Fetching...")
    markdown_content = await fetch_as_markdown(full_url)
    
    if not markdown_content.startswith("Error"):
        cache.set_cached(cache_key, markdown_content, ttl_hours)
        
    if section and not markdown_content.startswith("Error"):
        return extract_section(markdown_content, section)
        
    return markdown_content

if __name__ == "__main__":
    mcp.run()
