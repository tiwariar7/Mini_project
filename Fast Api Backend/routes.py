"""
API route definitions.
"""

import logging
import numpy as np
from fastapi import APIRouter, HTTPException

from schemas import SearchQuery, SearchResponse, SearchParameters, SearchFilters, IngestRequest, Explainability
from search import hybrid_search
from database import insert_hotel

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/search", response_model=SearchResponse)
async def search_hotels(request: SearchQuery):
    """
    Search for hotels using natural language and structured constraints.
    """
    import main  # Import the global state (model, index)
    
    if main.model is None or main.index is None:
        raise HTTPException(status_code=503, detail="Model or Index not loaded. Is the server ready?")

    logger.info(f"Received search request: {request.query}")

    try:
        search_result = hybrid_search(
            query=request.query,
            top_k=request.top_k,
            model=main.model,
            index=main.index,
            strict_country=request.country,
            strict_city=request.city,
            min_rating=request.min_rating,
        )

        return SearchResponse(
            status="success",
            search_parameters=SearchParameters(
                original_query=request.query,
                filters_applied=SearchFilters(
                    strict_country=search_result["strict_country"],
                    strict_city=search_result["strict_city"],
                    min_rating=search_result["min_rating"],
                    auto_detected_countries=search_result["auto_detected_countries"],
                    auto_detected_cities=search_result["auto_detected_cities"],
                ),
            ),
            explainability=Explainability(**search_result["explainability"]),
            results=search_result["results"],
            result_count=len(search_result["results"]),
        )

    except Exception as e:
        logger.error(f"Error during search: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/hotels", response_model=dict)
async def ingest_new_hotel(request: IngestRequest):
    """
    Ingest a new hotel into the system dynamically.
    Demonstrates background/incremental indexing capabilities.
    """
    import main
    
    if main.model is None or main.index is None:
        raise HTTPException(status_code=503, detail="Model or Index not loaded. Is the server ready?")

    try:
        hotel_data = request.dict()
        search_text = f"{hotel_data['HotelName']} {hotel_data['Description']} {hotel_data['HotelFacilities']} {hotel_data['cityName']} {hotel_data['countyName']}"
        hotel_data["Search_Text"] = search_text
        
        # 1. Insert into SQLite
        db_id = insert_hotel(hotel_data)
        
        # 2. Add to FAISS index
        vector = main.model.encode([search_text], convert_to_tensor=False)
        vector = np.array(vector).astype("float32")
        main.index.add(vector)
        
        # NOTE: In a true production system, you'd save the FAISS index to disk periodically 
        # or use a proper vector DB like ChromaDB/Pinecone that handles this automatically.
        # For this demo, it stays in memory until the server restarts, mimicking incremental indexing.
        
        logger.info(f"Ingested new hotel '{hotel_data['HotelName']}' with SQLite ID {db_id}")
        
        return {
            "status": "success",
            "message": "Hotel ingested and indexed successfully.",
            "hotel_id": db_id
        }
    except Exception as e:
        logger.error(f"Error during ingestion: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
