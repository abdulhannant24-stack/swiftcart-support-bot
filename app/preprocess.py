import os
import time
import chromadb
from google import genai
from google.genai import types
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config import (
    GEMINI_API_KEY,
    CHROMA_DIR,
    CHROMA_COLLECTION_NAME,
    KB_DIR,
    GEMINI_EMBEDDING_MODEL,
)

# ------------------------------------------------------------------ #
#  CATEGORY MAPPING
# ------------------------------------------------------------------ #
CATEGORY_MAP = {
    "faq":             "faq",
    "product":         "product",
    "return":          "policy",
    "shipping":        "policy",
    "warranty":        "policy",
    "troubleshooting": "troubleshooting",
}

def infer_category(filename: str) -> str:
    """Infers the category from the KB filename."""
    name_lower = filename.lower()
    for keyword, category in CATEGORY_MAP.items():
        if keyword in name_lower:
            return category
    return "general"


# ------------------------------------------------------------------ #
#  GEMINI CLIENT
# ------------------------------------------------------------------ #
client_gemini = genai.Client(api_key=GEMINI_API_KEY)

def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embeds a list of texts using the new google-genai SDK.
    Includes a small delay to respect free-tier rate limits.
    """
    embeddings = []
    for i, text in enumerate(texts):
        result = client_gemini.models.embed_content(
            model=GEMINI_EMBEDDING_MODEL,
            contents=text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
        )
        embeddings.append(result.embeddings[0].values)

        # Free tier rate limit protection — pause every 5 chunks
        if (i + 1) % 5 == 0:
            print(f"    ↳ Embedded {i + 1}/{len(texts)} chunks — pausing briefly...")
            time.sleep(2)

    return embeddings


# ------------------------------------------------------------------ #
#  MAIN INGESTION FUNCTION
# ------------------------------------------------------------------ #
def ingest_kb():
    """Reads all .md files in KBs/, chunks them, embeds them, stores in ChromaDB."""

    # 1. Connect to ChromaDB
    chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)

    # Delete existing collection so re-runs start fresh
    existing = [c.name for c in chroma_client.list_collections()]
    if CHROMA_COLLECTION_NAME in existing:
        chroma_client.delete_collection(CHROMA_COLLECTION_NAME)
        print(f"🗑️  Deleted existing collection: {CHROMA_COLLECTION_NAME}")

    collection = chroma_client.create_collection(
        name=CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    print(f"✅ Created ChromaDB collection: {CHROMA_COLLECTION_NAME}\n")

    # 2. Text splitter
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=200,
        chunk_overlap=40,
    )

    # 3. Find all .md files
    md_files = [f for f in os.listdir(KB_DIR) if f.endswith(".md")]

    if not md_files:
        print(f"❌ No .md files found in {KB_DIR}. Check your KBs folder.")
        return

    print(f"📂 Found {len(md_files)} KB files to ingest:\n")
    for f in md_files:
        print(f"   - {f}")
    print()

    total_chunks = 0

    # 4. Process each file
    for filename in md_files:
        file_path = os.path.join(KB_DIR, filename)
        source_title = os.path.splitext(filename)[0]
        category = infer_category(filename)

        print(f"📄 Processing: {filename}  [category: {category}]")

        with open(file_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

        chunks = splitter.split_text(raw_text)
        print(f"   ↳ Split into {len(chunks)} chunks")

        if not chunks:
            print(f"   ⚠️  Skipping — file appears to be empty.")
            continue

        ids = [f"{source_title}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "category":     category,
                "file_path":    file_path,
                "chunk_index":  i,
                "source_title": source_title,
            }
            for i in range(len(chunks))
        ]

        print(f"   ↳ Embedding {len(chunks)} chunks with Gemini...")
        embeddings = embed_texts(chunks)

        collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        total_chunks += len(chunks)
        print(f"   ✅ Stored {len(chunks)} chunks\n")

    print(f"🎉 Ingestion complete! Total chunks stored: {total_chunks}")
    print(f"   Collection: '{CHROMA_COLLECTION_NAME}' in {CHROMA_DIR}\n")


# ------------------------------------------------------------------ #
#  QUICK VERIFICATION QUERY
# ------------------------------------------------------------------ #
def verify_ingestion():
    """Runs a quick test query to confirm ChromaDB is working."""
    print("🔍 Running verification query: 'what is the return policy?'\n")

    chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = chroma_client.get_collection(name=CHROMA_COLLECTION_NAME)

    result = client_gemini.models.embed_content(
        model=GEMINI_EMBEDDING_MODEL,
        contents="what is the return policy?",
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )
    query_embedding = result.embeddings[0].values

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=3,
        include=["documents", "metadatas", "distances"],
    )

    docs      = results["documents"][0]
    metas     = results["metadatas"][0]
    distances = results["distances"][0]

    for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances)):
        print(f"--- Result {i+1} ---")
        print(f"  Category : {meta['category']}")
        print(f"  Source   : {meta['source_title']}")
        print(f"  Distance : {round(dist, 4)}  (lower = more similar)")
        print(f"  Preview  : {doc[:120]}...")
        print()


if __name__ == "__main__":
    ingest_kb()
    verify_ingestion()