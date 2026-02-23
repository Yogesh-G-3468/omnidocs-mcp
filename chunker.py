import re
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

def chunk_markdown(markdown_content: str, source_url: str) -> list[dict]:
    """
    Splits raw Markdown string into semantically coherent chunks.
    Preserves heading metadata (h1, h2, h3) and source URL on every chunk.
    """
    
    # Define headers to split on
    headers_to_split_on = [
        ("#", "h1"),
        ("##", "h2"),
        ("###", "h3"),
    ]
    
    # 1. Split by Markdown headers to keep sections together
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False
    )
    header_splits = markdown_splitter.split_text(markdown_content)
    
    # 2. Apply RecursiveCharacterTextSplitter on large sections
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=512,
        chunk_overlap=64,
        length_function=len,
        separators=["\n\n", "\n", " ", ""]
    )
    
    final_chunks = []
    
    for doc in header_splits:
        # Split the document further if it exceeds the chunk size
        splits = text_splitter.split_text(doc.page_content)
        
        for split in splits:
            # Build the metadata dictionary
            metadata = doc.metadata.copy()
            metadata["source"] = source_url
            
            # Extract section name if present for easier debugging/display
            section = metadata.get("h3") or metadata.get("h2") or metadata.get("h1") or "General"
            metadata["section"] = section
            
            final_chunks.append({
                "text": split,
                "metadata": metadata
            })
            
    return final_chunks
