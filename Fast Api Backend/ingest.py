"""
Offline ingestion script to build the persistent SQLite DB and FAISS index.
"""

import os
import pandas as pd
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

from config import DATA_PATH, MODEL_NAME, SAMPLE_SIZE, RANDOM_SEED, FAISS_INDEX_PATH
from database import init_db, insert_hotel

def ingest_data():
    print(f"Loading data from {DATA_PATH}...")
    try:
        df = pd.read_csv(DATA_PATH, encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(DATA_PATH, encoding="latin1")

    # Sample and clean
    df = df.sample(n=SAMPLE_SIZE, random_state=RANDOM_SEED)
    df.columns = df.columns.str.strip()
    df = df.fillna("")

    print("Initializing Database...")
    if os.path.exists('data/hotels.db'):
        os.remove('data/hotels.db')
    init_db()

    print("Loading NLP Model...")
    model = SentenceTransformer(MODEL_NAME)
    
    # We will build the Search_Text and insert row by row, keeping track of the vectors
    # FAISS indices map 0 -> N-1. Our SQLite IDs map 1 -> N.
    # We must insert into SQLite first to guarantee order, then into FAISS.
    
    texts_to_encode = []
    print(f"Inserting {len(df)} hotels into SQLite...")
    
    for _, row in df.iterrows():
        search_text = f"{row['HotelName']} {row['Description']} {row['HotelFacilities']} {row['cityName']} {row['countyName']}"
        hotel_data = {
            "HotelName": str(row['HotelName']),
            "cityName": str(row['cityName']),
            "countyName": str(row['countyName']),
            "HotelRating": str(row['HotelRating']),
            "HotelFacilities": str(row['HotelFacilities']),
            "Description": str(row['Description']),
            "Search_Text": search_text
        }
        
        insert_hotel(hotel_data)
        texts_to_encode.append(search_text)

    print("Generating embeddings (this may take a few minutes)...")
    embeddings = model.encode(texts_to_encode, convert_to_tensor=False)
    embeddings = np.array(embeddings).astype("float32")

    print("Building and saving FAISS index...")
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings)
    
    faiss.write_index(index, FAISS_INDEX_PATH)
    
    print("Ingestion Complete! Database and Vectors saved persistently.")

if __name__ == "__main__":
    # Ensure data directory exists
    os.makedirs('data', exist_ok=True)
    ingest_data()
