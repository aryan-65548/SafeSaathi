import re
import numpy as np
from sentence_transformers import SentenceTransformer
from sqlalchemy.orm import Session
from app.models import LegalDocumentModel
from app.database import SessionLocal

class HybridRetrievalEngine:
    def __init__(self):
        print("Initializing Hybrid Retrieval Engine...")
        # Load a lightweight, performant embedding model
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.documents = []
        self.doc_embeddings = None
        self.reload_cache()

    def reload_cache(self):
        db = SessionLocal()
        try:
            self.documents = db.query(LegalDocumentModel).all()
            if not self.documents:
                print("Warning: No documents found in database. Seed the database first.")
                return
            
            # Pre-calculate embeddings for all documents in the database
            texts = [f"{doc.title} {doc.content} {doc.category}" for doc in self.documents]
            print(f"Embedding {len(texts)} legal documents in memory...")
            self.doc_embeddings = self.model.encode(texts, convert_to_numpy=True)
            print("Hybrid Retrieval Engine cache loaded successfully!")
        except Exception as e:
            print(f"Failed to load retrieval cache: {e}")
        finally:
            db.close()

    def search(self, query: str, top_k: int = 3):
        if not self.documents or self.doc_embeddings is None:
            return []

        # 1. Dense (Semantic Vector) Search
        query_embedding = self.model.encode([query], convert_to_numpy=True)[0]
        dot_products = np.dot(self.doc_embeddings, query_embedding)
        doc_norms = np.linalg.norm(self.doc_embeddings, axis=1)
        query_norm = np.linalg.norm(query_embedding)
        dense_scores = dot_products / (doc_norms * query_norm + 1e-9)

        # 2. Sparse (Keyword Term Overlap) Search
        query_words = set(re.findall(r'\w+', query.lower()))
        sparse_scores = []
        for doc in self.documents:
            title_words = set(re.findall(r'\w+', doc.title.lower()))
            content_words = set(re.findall(r'\w+', doc.content.lower()))
            
            # Score matches with higher weighting for section titles
            title_matches = len(query_words.intersection(title_words))
            content_matches = len(query_words.intersection(content_words))
            score = (title_matches * 3.0) + (content_matches * 1.0)
            sparse_scores.append(score)
            
        sparse_scores = np.array(sparse_scores)
        
        # Normalize Sparse Scores to [0, 1]
        if sparse_scores.max() > 0:
            sparse_scores = sparse_scores / sparse_scores.max()
        else:
            sparse_scores = np.zeros_like(sparse_scores)

        # Normalize Dense Scores to [0, 1]
        if dense_scores.max() - dense_scores.min() > 0:
            dense_scores_normalized = (dense_scores - dense_scores.min()) / (dense_scores.max() - dense_scores.min())
        else:
            dense_scores_normalized = dense_scores

        # 3. Reciprocal/Linear Hybrid Fusion
        hybrid_scores = (0.4 * sparse_scores) + (0.6 * dense_scores_normalized)
        
        # Sort and return top results
        ranked_indices = np.argsort(hybrid_scores)[::-1][:top_k]
        
        results = []
        for idx in ranked_indices:
            doc = self.documents[idx]
            results.append({
                "id": doc.id,
                "section_code": doc.section_code,
                "title": doc.title,
                "content": doc.content,
                "source": doc.source,
                "category": doc.category,
                "score": float(hybrid_scores[idx]),
                "dense_score": float(dense_scores[idx]),
                "sparse_score": float(sparse_scores[idx])
            })
            
        return results

# Singleton initialization pattern
retrieval_engine = None

def get_retrieval_engine():
    global retrieval_engine
    if retrieval_engine is None:
        retrieval_engine = HybridRetrievalEngine()
    return retrieval_engine
