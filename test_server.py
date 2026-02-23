"""
Manual test script for docs-context-server MCP tools.
"""
import asyncio
from rich.console import Console

import server

console = Console()

async def run_tests():
    console.print("\n[bold cyan]--- Starting docs-context-server Tests ---[/bold cyan]\n")

    # 1. list_tracked_libraries()
    console.print("[bold yellow]Test 1: list_tracked_libraries()[/bold yellow]")
    libraries = server.list_tracked_libraries()
    console.print(libraries)
    console.print("\n")

    # 2. get_library_docs("fastapi")
    console.print("[bold yellow]Test 2: get_library_docs('fastapi') - First Call (Expect Miss)[/bold yellow]")
    docs1 = await server.get_library_docs("fastapi")
    console.print(f"Result length: {len(docs1)} characters")
    console.print("\n")

    # 3. get_library_docs("fastapi") again — must show cache hit this time
    console.print("[bold yellow]Test 3: get_library_docs('fastapi') - Second Call (Expect Hit)[/bold yellow]")
    docs2 = await server.get_library_docs("fastapi")
    console.print(f"Result length: {len(docs2)} characters")
    console.print("\n")

    # 4. get_changelog("sqlalchemy")
    console.print("[bold yellow]Test 4: get_changelog('sqlalchemy')[/bold yellow]")
    changelog = await server.get_changelog("sqlalchemy")
    console.print(f"Result length: {len(changelog)} characters")
    console.print("\n")

    # 5. refresh_all_docs()
    console.print("[bold yellow]Test 5: refresh_all_docs()[/bold yellow]")
    refresh_result = await server.refresh_all_docs()
    console.print(refresh_result)
    console.print("\n")

    # 6. get_library_docs("nonexistent") — must return a helpful error
    console.print("[bold yellow]Test 6: get_library_docs('nonexistent') - Expect Error[/bold yellow]")
    error_result = await server.get_library_docs("nonexistent")
    console.print(error_result)
    console.print("\n")

    # 7. get_library_index("react")
    console.print("[bold yellow]Test 7: get_library_index('react')[/bold yellow]")
    index_result = await server.get_library_index("react")
    console.print(index_result)
    console.print("\n")

    # 8. get_library_page("react", "/learn/managing-state")
    console.print("[bold yellow]Test 8: get_library_page('react', '/learn/managing-state')[/bold yellow]")
    page_result = await server.get_library_page("react", "/learn/managing-state")
    # Just print the first 500 characters so we don't flood the terminal
    console.print(page_result[:500] + "\n...[truncated for display]...")
    console.print("\n")

    console.print("[bold cyan]--- Tests Completed ---[/bold cyan]\n")

if __name__ == "__main__":
    asyncio.run(run_tests())
