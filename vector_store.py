import os
import uuid
import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

class FastEmbedEmbeddingFunction(chromadb.EmbeddingFunction):
    """Custom embedding function using fastembed for ONNX-based local embeddings."""
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        self.model_name = model_name
        try:
            from fastembed import TextEmbedding
            self.model = TextEmbedding(model_name=model_name)
        except ImportError:
            raise ImportError("Please install fastembed: pip install fastembed")

    def name(self) -> str:
        """ChromaDB expects name to be a callable method on custom EmbeddingFunctions."""
        return self.model_name
        
    def get_config(self) -> dict:
        """Chroma 0.6+ expects get_config to be implemented, or at least return an empty dict."""
        return {}

    def __call__(self, input: chromadb.Documents) -> chromadb.Embeddings:
        # FastEmbed returns a generator of numpy arrays, we need a list of lists of floats
        embeddings = list(self.model.embed(list(input)))
        return [list(map(float, e)) for e in embeddings]

# Setup ChromaDB Persistent Client
# This sits alongside the cache folder (.cache is used by diskcache, let's use ./.cache/vectorstore for chroma)
VECTOR_STORE_PATH = os.path.join(os.path.dirname(__file__), ".cache", "vectorstore")
client = chromadb.PersistentClient(path=VECTOR_STORE_PATH)

# Initialize the embedding function once
embedding_function = FastEmbedEmbeddingFunction()

def get_or_create_collection(library: str) -> chromadb.Collection:
    """Creates a per-library ChromaDB collection using cosine similarity."""
    return client.get_or_create_collection(
        name=f"docs_{library}",
        embedding_function=embedding_function,
        metadata={"hnsw:space": "cosine"}
    )

def index_chunks(library: str, chunks: list[dict]):
    """
    Batch-embeds all chunk texts using FastEmbed and upserts into the collection
    with IDs, document texts, and metadata.
    """
    collection = get_or_create_collection(library)
    
    if not chunks:
        return
        
    ids = []
    documents = []
    metadatas = []
    
    for i, chunk in enumerate(chunks):
        # Generate a deterministic but unique enough ID based on library and index
        # uuid.uuid4() ensures uniqueness if we re-index, though we usually just upsert
        chunk_id = f"{library}_chunk_{uuid.uuid4()}"
        
        ids.append(chunk_id)
        documents.append(chunk.text if hasattr(chunk, 'text') else chunk.get("text", ""))
        
        # Ensure metadata values are strings, ints, or floats (ChromaDB requirement)
        safe_metadata = {}
        raw_meta = chunk.metadata if hasattr(chunk, 'metadata') else chunk.get("metadata", {})
        for k, v in raw_meta.items():
            if v is not None:
                safe_metadata[k] = str(v)
        
        metadatas.append(safe_metadata)
        
    # Upsert in batches of 100 to avoid memory issues with FastEmbed on large docs
    batch_size = 100
    for i in range(0, len(ids), batch_size):
        collection.upsert(
            ids=ids[i:i + batch_size],
            documents=documents[i:i + batch_size],
            metadatas=metadatas[i:i + batch_size]
        )

def retrieve(library: str, query: str, top_k: int = 20) -> list[str]:
    """Embeds the query and returns top K dense results as a list of strings."""
    try:
        collection = client.get_collection(name=f"docs_{library}", embedding_function=embedding_function)
    except Exception:
        return [] # Collection doesn't exist yet
        
    results = collection.query(
        query_texts=[query],
        n_results=top_k
    )
    
    if not results or not results["documents"] or not results["documents"][0]:
        return []
        
    return results["documents"][0]

def hybrid_retrieve(library: str, query: str, top_k: int = 5) -> list[str]:
    """
    Calls retrieve for 20 candidates, then re-ranks using BM25Okapi from rank-bm25.
    Returns top 5. Handles exact API name matches better than pure vector search.
    """
    # 1. Get top 20 dense candidates
    candidates = retrieve(library, query, top_k=20)
    
    if not candidates:
        return []
        
    if len(candidates) <= top_k:
        return candidates
        
    # 2. Re-rank using BM25
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        # Fallback to pure dense retrieval if bm25 is missing
        return candidates[:top_k]
        
    # Tokenize the candidate documents (simple whitespace tokenization for BM25)
    tokenized_corpus = [doc.lower().split() for doc in candidates]
    bm25 = BM25Okapi(tokenized_corpus)
    
    tokenized_query = query.lower().split()
    
    # Get scores and sort
    doc_scores = bm25.get_scores(tokenized_query)
    
    # Sort candidates by BM25 score in descending order
    scored_candidates = sorted(zip(candidates, doc_scores), key=lambda x: x[1], reverse=True)
    
    # Return the top_k texts
    return [doc for doc, score in scored_candidates[:top_k]]
