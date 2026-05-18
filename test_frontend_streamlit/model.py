"""
NLP model loading and FAISS vector index loading.
"""

import streamlit as st
import faiss
import os
from sentence_transformers import SentenceTransformer

from config import MODEL_NAME, FAISS_INDEX_PATH

@st.cache_resource
def load_model():
    """Load the sentence-transformer model."""
    return SentenceTransformer(MODEL_NAME)

@st.cache_resource
def load_index():
    """
    Load the pre-computed FAISS index from disk.
    """
    if os.path.exists(FAISS_INDEX_PATH):
        return faiss.read_index(FAISS_INDEX_PATH)
    else:
        st.error(f"FAISS index not found at {FAISS_INDEX_PATH}.")
        return None
