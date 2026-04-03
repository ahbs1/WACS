import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

import psycopg2
from psycopg2.extras import execute_values
from sentence_transformers import SentenceTransformer

from ai_companion.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class Memory:
    """Represents a memory entry in the vector store."""

    text: str
    metadata: dict
    score: Optional[float] = None

    @property
    def id(self) -> Optional[str]:
        return self.metadata.get("id")

    @property
    def timestamp(self) -> Optional[datetime]:
        ts = self.metadata.get("timestamp")
        return datetime.fromisoformat(ts) if ts else None


class VectorStore:
    """Vector storage using PostgreSQL + pgvector.

    Each 'collection' maps to a separate table in PostgreSQL.
    Uses cosine similarity for vector search.
    """

    EMBEDDING_MODEL = "all-MiniLM-L6-v2"
    SIMILARITY_THRESHOLD = 0.9

    # Shared resources across all instances
    _model: Optional[SentenceTransformer] = None

    def __init__(self, collection_name: str = "long_term_memory") -> None:
        self.collection_name = self._sanitize_table_name(collection_name)
        self._init_shared_resources()
        self._ensure_table()

    @classmethod
    def _init_shared_resources(cls):
        """Initialize shared embedding model (once)."""
        if cls._model is None:
            cls._model = SentenceTransformer(cls.EMBEDDING_MODEL)

    @property
    def model(self) -> SentenceTransformer:
        return self.__class__._model

    @staticmethod
    def _sanitize_table_name(name: str) -> str:
        """Sanitize collection name for use as a PostgreSQL table name."""
        import re
        sanitized = re.sub(r"[^a-zA-Z0-9_]", "_", name)
        if sanitized[0].isdigit():
            sanitized = f"t_{sanitized}"
        return sanitized.lower()[:63]  # PostgreSQL table name limit

    def _get_conn(self):
        """Get a PostgreSQL connection."""
        return psycopg2.connect(settings.DATABASE_URL)

    def _ensure_table(self) -> None:
        """Create the pgvector extension and collection table if they don't exist."""
        sample_embedding = self.model.encode("sample text")
        dim = len(sample_embedding)

        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                # Enable pgvector extension
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")

                # Create table for this collection
                cur.execute(f"""
                    CREATE TABLE IF NOT EXISTS {self.collection_name} (
                        id TEXT PRIMARY KEY,
                        text TEXT NOT NULL,
                        metadata JSONB DEFAULT '{{}}',
                        embedding vector({dim}) NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)

                # Create HNSW index for fast cosine similarity search
                cur.execute(f"""
                    CREATE INDEX IF NOT EXISTS idx_{self.collection_name}_embedding
                    ON {self.collection_name}
                    USING hnsw (embedding vector_cosine_ops)
                    WITH (m = 16, ef_construction = 64);
                """)

            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to ensure table {self.collection_name}: {e}")
            raise
        finally:
            conn.close()

    def find_similar_memory(self, text: str) -> Optional[Memory]:
        """Find if a similar memory already exists."""
        results = self.search_memories(text, k=1)
        if results and results[0].score is not None and results[0].score >= self.SIMILARITY_THRESHOLD:
            return results[0]
        return None

    def store_memory(self, text: str, metadata: dict) -> None:
        """Store a new memory in the vector store.

        If a similar memory exists, updates it. Otherwise inserts new.
        """
        similar_memory = self.find_similar_memory(text)
        if similar_memory and similar_memory.id:
            metadata["id"] = similar_memory.id

        record_id = metadata.get("id", str(uuid.uuid4()))
        embedding = self.model.encode(text).tolist()
        meta_json = json.dumps({k: v for k, v in metadata.items() if k != "id"})

        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(f"""
                    INSERT INTO {self.collection_name} (id, text, metadata, embedding)
                    VALUES (%s, %s, %s::jsonb, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET
                        text = EXCLUDED.text,
                        metadata = EXCLUDED.metadata,
                        embedding = EXCLUDED.embedding,
                        created_at = NOW();
                """, (record_id, text, meta_json, str(embedding)))
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to store memory: {e}")
            raise
        finally:
            conn.close()

    def search_memories(self, query: str, k: int = 5) -> List[Memory]:
        """Search for similar memories using cosine similarity."""
        query_embedding = self.model.encode(query).tolist()

        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT id, text, metadata,
                           1 - (embedding <=> %s::vector) AS similarity
                    FROM {self.collection_name}
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                """, (str(query_embedding), str(query_embedding), k))

                results = []
                for row in cur.fetchall():
                    record_id, text, meta, score = row
                    meta_dict = meta if isinstance(meta, dict) else json.loads(meta) if meta else {}
                    meta_dict["id"] = record_id
                    results.append(Memory(text=text, metadata=meta_dict, score=float(score)))

                return results
        except Exception as e:
            logger.error(f"Failed to search memories: {e}")
            return []
        finally:
            conn.close()


# Cache vector stores per collection name
_vector_stores: Dict[str, VectorStore] = {}


def get_vector_store(collection_name: str = "long_term_memory") -> VectorStore:
    """Get or create a VectorStore for the given collection."""
    if collection_name not in _vector_stores:
        _vector_stores[collection_name] = VectorStore(collection_name=collection_name)
    return _vector_stores[collection_name]
