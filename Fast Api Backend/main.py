"""
FastAPI application entry point.

Run with:
    uvicorn main:app --reload
"""

import os
import faiss
import logging
from fastapi import FastAPI
from sentence_transformers import SentenceTransformer

from config import API_TITLE, API_DESCRIPTION, API_VERSION, MODEL_NAME, FAISS_INDEX_PATH
from database import init_db
from routes import router

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- Create FastAPI App ---
app = FastAPI(
    title=API_TITLE,
    description=API_DESCRIPTION,
    version=API_VERSION,
)

# --- Register Routes ---
app.include_router(router)

# --- Global Engine State ---
# We load the model and the FAISS index into memory, but NOT the full dataset.
# The dataset stays in SQLite.
model = None
index = None

@app.on_event("startup")
async def startup_event():
    global model, index
    
    logger.info("Initializing application...")
    
    # 1. Ensure DB exists (it should be pre-populated by ingest.py)
    if not os.path.exists('data/hotels.db'):
        logger.warning("Database not found! Creating an empty one. Please run ingest.py")
        os.makedirs('data', exist_ok=True)
        init_db()
        
    # 2. Load the NLP Model
    logger.info(f"Loading NLP Model '{MODEL_NAME}'...")
    model = SentenceTransformer(MODEL_NAME)
    
    # 3. Load FAISS Index
    if os.path.exists(FAISS_INDEX_PATH):
        logger.info(f"Loading pre-computed FAISS index from {FAISS_INDEX_PATH}...")
        index = faiss.read_index(FAISS_INDEX_PATH)
    else:
        logger.warning(f"FAISS index not found at {FAISS_INDEX_PATH}. Creating an empty index. Please run ingest.py")
        dimension = model.get_sentence_embedding_dimension()
        index = faiss.IndexFlatL2(dimension)
        
    logger.info("✅ Server Ready! Waiting for requests...")
