"""
Hybrid semantic search logic with two-layer filtering and explainability logging.
"""

import re
import time
import logging
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from config import DESCRIPTION_TRUNCATE_LENGTH
from query_parser import parse_query
from database import get_hotels_by_ids, get_all_locations

logger = logging.getLogger(__name__)

# Rating text → numeric mapping
RATING_MAP = {
    "onestar": 1.0,
    "twostar": 2.0,
    "threestar": 3.0,
    "fourstar": 4.0,
    "fivestar": 5.0,
    "all": 0.0,
}

def _parse_rating(value) -> float:
    s = str(value).strip().lower()
    if s in RATING_MAP:
        return RATING_MAP[s]
    try:
        return float(s)
    except (ValueError, TypeError):
        return 0.0

def _detect_locations(query_lower: str) -> tuple[list[str], list[str]]:
    all_countries, all_cities = get_all_locations()
    
    detected_countries = [
        c for c in all_countries
        if c and re.search(rf"\b{re.escape(c.lower())}\b", query_lower)
    ]

    detected_cities = [
        c for c in all_cities
        if c and len(c) > 2 and re.search(rf"\b{re.escape(c.lower())}\b", query_lower)
    ]

    return detected_countries, detected_cities

def hybrid_search(
    query: str,
    top_k: int,
    model: SentenceTransformer,
    index: faiss.IndexFlatL2,
    strict_country: str | None = None,
    strict_city: str | None = None,
    min_rating: float = 0.0,
) -> dict:
    """
    Perform hybrid search with constraint extraction and explainability.
    """
    start_time = time.time()
    
    # Get all possible locations for NLP extraction
    all_countries, all_cities = get_all_locations()
    
    # 1. Query Preprocessing & Intent Extraction
    logger.info(f"Parsing query: '{query}'")
    parsed_query = parse_query(query, all_countries, all_cities)
    
    semantic_intent = parsed_query["semantic_intent"] or query
    negative_constraints = parsed_query["negative_constraints"]
    positive_constraints = parsed_query["positive_constraints"]
    
    # Merge payload strict filters with NLP extracted filters
    # If the payload explicitly defines them, they override the NLP extraction.
    final_country = strict_country or (parsed_query["extracted_countries"][0] if parsed_query["extracted_countries"] else None)
    final_city = strict_city or (parsed_query["extracted_cities"][0] if parsed_query["extracted_cities"] else None)
    final_rating = max(min_rating, parsed_query["extracted_rating"])
    
    logger.info(f"Extracted Negative Constraints: {negative_constraints}")
    logger.info(f"Extracted Locations: Country={final_country}, City={final_city}")
    logger.info(f"Extracted Rating: {final_rating}")
    logger.info(f"Semantic Intent for Vector Search: '{semantic_intent}'")

    # 2. Semantic Retrieval (fetch a larger pool for filtering)
    logger.info("Executing FAISS vector search...")
    query_vector = model.encode([semantic_intent], convert_to_tensor=False)
    query_vector = np.array(query_vector).astype("float32")

    # Fetch top 10000 to ensure we don't drop valid candidates before strict DB filtering
    # In a real enterprise system, we would use pre-filtering inside ChromaDB/Weaviate
    distances, indices = index.search(query_vector, 10000)
    
    # FAISS indices map to SQLite ROWIDs (which are 1-indexed if inserted in order)
    # We add 1 to indices because SQLite AUTOINCREMENT starts at 1, while FAISS starts at 0
    db_ids = [int(idx) + 1 for idx in indices[0] if idx != -1]
    
    candidates = get_hotels_by_ids(db_ids)
    
    candidate_map = {c['id']: c for c in candidates}
    
    # 3. Apply Filters and Negative Constraints
    filtered_results = []
    rejected_candidates = []
    
    for db_id in db_ids:
        if db_id not in candidate_map:
            continue
            
        hotel = dict(candidate_map[db_id]) # Copy
        reject_reason = None
        
        # Layer 1: Strict Filters (Now populated directly from NLP)
        # Using case-insensitive substring match since database locations can be messy like "Goa, GOA"
        if final_country and final_country.lower() not in str(hotel.get('countyName', '')).lower():
            reject_reason = f"Failed strict country filter: {final_country}"
        elif final_city and final_city.lower() not in str(hotel.get('cityName', '')).lower():
            reject_reason = f"Failed strict city filter: {final_city}"
        elif final_rating > 0 and _parse_rating(hotel.get('HotelRating', 0)) < final_rating:
            reject_reason = f"Failed minimum rating filter: {final_rating}"
                
        # Layer 3: Negative Constraints
        if not reject_reason and negative_constraints:
            searchable_text = f"{hotel.get('Description', '')} {hotel.get('HotelFacilities', '')}".lower()
            for constraint in negative_constraints:
                if constraint.lower() in searchable_text:
                    reject_reason = f"Violated negative constraint: '{constraint}'"
                    break
                    
        # Layer 4: Positive Constraints (Scoring)
        matched_constraints = []
        if not reject_reason and positive_constraints:
            searchable_text = f"{hotel.get('Description', '')} {hotel.get('HotelFacilities', '')}".lower()
            
            # Pet is a special case: if they ask for pet, and it says "no pets", it's a strict reject.
            if "pet" in positive_constraints:
                if any(phrase in searchable_text for phrase in ["no pets", "pets not allowed", "pets are not allowed", "not pet-friendly", "no pet"]):
                    reject_reason = f"Violated strict positive rule: 'no pets' found in description"
                    
            if not reject_reason:
                for constraint in positive_constraints:
                    if constraint == "family":
                        if any(kw in searchable_text for kw in ["family", "children", "kids", "child"]):
                            matched_constraints.append(constraint)
                    elif constraint == "pet":
                        # We already checked for "no pets", now check for positive pet words
                        if any(kw in searchable_text for kw in ["pet", "pets", "dog", "cat", "animal"]):
                            matched_constraints.append(constraint)
                    else:
                        if constraint in searchable_text:
                            matched_constraints.append(constraint)
                
                # Reject only if it matches ZERO of the requested positive constraints
                if len(matched_constraints) == 0:
                    reject_reason = f"Failed to match any requested positive constraints"
                    
        hotel["matched_constraints"] = matched_constraints

        if reject_reason:
            rejected_candidates.append({
                "HotelName": hotel.get("HotelName", "Unknown"),
                "reason": reject_reason
            })
        else:
            filtered_results.append(hotel)

    # Sort results by the number of matched positive constraints (descending)
    filtered_results.sort(key=lambda x: len(x.get("matched_constraints", [])), reverse=True)

    # === Format results ======================================================
    if top_k > 0:
        top_matches = filtered_results[:top_k]
    else:
        top_matches = filtered_results

    results_list = []
    for hotel in top_matches:
        desc = str(hotel.get("Description", "")).replace("\n", " ").replace("\r", " ").strip()
        matched = hotel.get("matched_constraints", [])
        missing = [c for c in positive_constraints if c not in matched]
        
        if len(positive_constraints) > 0:
            score = len(matched) / len(positive_constraints)
        else:
            score = 1.0
            
        results_list.append({
            "HotelName": hotel.get("HotelName"),
            "cityName": hotel.get("cityName"),
            "countyName": hotel.get("countyName"),
            "HotelRating": hotel.get("HotelRating"),
            "HotelFacilities": hotel.get("HotelFacilities"),
            "Description": desc[:DESCRIPTION_TRUNCATE_LENGTH] + "...",
            "matched_constraints": matched,
            "missing_constraints": missing,
            "relevance_score": score,
            "match_confidence_pct": int(score * 100)
        })

    execution_time = (time.time() - start_time) * 1000

    return {
        "results": results_list,
        "strict_country": final_country,
        "strict_city": final_city,
        "min_rating": final_rating,
        "auto_detected_countries": parsed_query["extracted_countries"],
        "auto_detected_cities": parsed_query["extracted_cities"],
        "explainability": {
            "extracted_locations": parsed_query["extracted_countries"] + parsed_query["extracted_cities"],
            "extracted_rating": parsed_query["extracted_rating"],
            "positive_constraints": positive_constraints,
            "negative_constraints": negative_constraints,
            "semantic_intent": semantic_intent,
            "rejected_candidates": rejected_candidates[:10], # Cap explainability output to avoid massive payload
            "execution_time_ms": round(execution_time, 2)
        }
    }
