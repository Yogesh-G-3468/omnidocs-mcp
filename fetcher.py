"""
Async document fetcher and HTML to Markdown converter for docs-context-server.
"""
import re
import httpx
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from markdownify import markdownify

async def fetch_as_markdown(url: str) -> str:
    """
    Fetch a documentation URL and convert its main content to Markdown.
    Returns a formatted error string if the HTTP request fails.
    """
    headers = {
        "User-Agent": "docs-context-server/1.0 (MCP Documentation Fetcher)"
    }
    
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        try:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as e:
            return f"Error fetching documentation: HTTP Error {e} for url {url}"
            
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Strip noisy tags
    tags_to_strip = ['nav', 'footer', 'header', 'script', 'style']
    for tag in tags_to_strip:
        for element in soup.find_all(tag):
            element.decompose()
            
    # Also strip by class name
    for class_name in ['sidebar', 'cookie-banner']:
        for element in soup.find_all(class_=class_name):
            element.decompose()

    # Find the main content node
    main_content = soup.find('main')
    if not main_content:
        main_content = soup.find('article')
    if not main_content:
        main_content = soup.find('body')
        
    if not main_content:
        return "Error: Could not find main content node in the HTML."

    # Convert to Markdown
    markdown_content = markdownify(
        str(main_content), 
        heading_style="ATX", 
        strip=['a', 'img']
    )
    
    # Clean up excess whitespace/newlines and hard cap at 12,000 characters
    clean_markdown = "\n".join(line for line in markdown_content.splitlines() if line.strip())
    
    if len(clean_markdown) > 12000:
        import llm
        clean_markdown = await llm.summarize_markdown(clean_markdown, max_chars=12000)
        
    return clean_markdown

async def fetch_sitemap_index(url: str) -> str:
    """Attempt to find a sitemap.xml and return all the URL paths."""
    base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    sitemap_url = f"{base_url}/sitemap.xml"
    
    headers = {"User-Agent": "docs-context-server/1.0 (MCP Documentation Fetcher)"}
    urls = []
    
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            response = await client.get(sitemap_url, headers=headers)
            if response.status_code == 200 and "xml" in response.headers.get("content-type", ""):
                # Basic string processing to snag <loc> tags from the XML so we don't need lxml
                matches = re.findall(r'<loc>(http.*?)</loc>', response.text)
                for match in matches:
                    path = urlparse(match).path
                    if path and path != "/":
                        urls.append(path)
                
                # Limit to 300 so the Index list doesn't get unreadable
                urls = list(dict.fromkeys(urls))[:300]
                if urls:
                    return "Sitemap URLs discovered:\n" + "\n".join(urls)
    except Exception:
        pass
        
    return ""

async def fetch_html_index(url: str) -> str:
    """Fetch an HTML page and return a Table of Contents of all the valid internal links."""
    headers = {"User-Agent": "docs-context-server/1.0 (MCP Documentation Fetcher)"}
    
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Only grab links that lead somewhere
        links = soup.find_all('a', href=True)
        base_netloc = urlparse(url).netloc
        
        indexed = []
        for link in links:
            href = link['href']
            # Ignore anchors and mailto
            if href.startswith(('#', 'mailto:', 'tel:')):
                continue
            
            parsed_href = urlparse(urljoin(url, href))
            # Must stay on identical domain
            if parsed_href.netloc == base_netloc:
                path = parsed_href.path
                if path and path != "/" and path not in [i['path'] for i in indexed]:
                    indexed.append({
                        "path": path,
                        "title": link.text.strip() or path.split('/')[-1]
                    })
        
        # Format the table of contents 
        lines = ["Table of Contents (Discovered Links):"]
        for entry in indexed[:150]:  # Limit output length
            lines.append(f"- {entry['path']} ({entry['title']})")
        return "\n".join(lines)
        
    except Exception as e:
        return f"Error indexing HTML at {url}: {e}"
