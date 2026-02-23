"""
Manual test script for docs-context-server MCP tools.
"""
import asyncio
import warnings
from rich.console import Console

# Suppress ChromaDB's legacy embedding function DeprecationWarning
warnings.filterwarnings("ignore", category=DeprecationWarning, module="chromadb")

import server

console = Console()

async def run_tests():
    console.print("\n[bold cyan]--- Starting docs-context-server Tests ---[/bold cyan]\n")

    # 1. list_tracked_libraries()
    console.print("[bold yellow]Test 1: list_tracked_libraries()[/bold yellow]")
    libraries = server.list_tracked_libraries()
    console.print(libraries)
    console.print("\n")

    # 2. get_library_docs("react", "how to manage form state with useActionState")
    console.print("[bold yellow]Test 2: get_library_docs('react', query) - First Call (Expect Indexing Crawl)[/bold yellow]")
    docs1 = await server.get_library_docs("react", "how to manage form state with useActionState")
    console.print(f"Result length: {len(docs1)} characters")
    console.print("Sample text:\n" + docs1[:500] + "\n...")
    console.print("\n")

    # 3. get_library_docs("react", query) again — must show immediate retrieval this time
    console.print("[bold yellow]Test 3: get_library_docs('react', query) - Second Call (Expect fast retrieval)[/bold yellow]")
    docs2 = await server.get_library_docs("react", "useActionState usage")
    console.print(f"Result length: {len(docs2)} characters")
    console.print("Sample text:\n" + docs2[:500] + "\n...")
    console.print("\n")

    # 4. get_changelog("react")
    console.print("[bold yellow]Test 4: get_changelog('react')[/bold yellow]")
    changelog = await server.get_changelog("react")
    console.print(f"Result length: {len(changelog)} characters")
    console.print("\n")

    # 5. get_library_docs("nonexistent", "query") — must return a helpful error
    console.print("[bold yellow]Test 5: get_library_docs('nonexistent') - Expect Error[/bold yellow]")
    error_result = await server.get_library_docs("nonexistent", "how to install")
    console.print(error_result)
    console.print("\n")

    console.print("[bold cyan]--- Tests Completed ---[/bold cyan]\n")

if __name__ == "__main__":
    asyncio.run(run_tests())
