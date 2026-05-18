"""
Query preprocessing and intent extraction module.
Handles real ML engineering work: extracting positive constraints (locations, ratings),
negative constraints, and isolating semantic intent.
"""

import re
from typing import Tuple, List

# Common negative keywords to look for
NEGATION_TOKENS = ["no", "not", "without", "except", "exclude", "excluding", "avoid", "minus", "lacking", "lacks", "lacked", "deny", "denies", "denied", "ban", "banned", "prohibit", "prohibited", "prohibits", "free", "free-from", "non", "non-", "neither", "nor", "remove", "removed", "excluding", "absence", "absent", "omit", "omitting", "outside", "other-than", "instead-of", "against", "disallow", "disallowed", "forbid", "forbidden", "prevent", "restricted", "block", "blocked"]

def extract_negative_constraints(query: str) -> Tuple[List[str], str]:
    """
    Extracts negative constraints like "no pets" -> "pets", "without pool" -> "pool".
    Returns a tuple: (list of negative constraints, cleaned query without those phrases)
    """
    negative_constraints = []
    cleaned_query = query
    
    # Replace hyphens with spaces to catch "non-smoking" as "non smoking"
    query_lower = query.lower().replace("-", " ")
    words = query_lower.split()
    
    i = 0
    while i < len(words):
        if words[i] in NEGATION_TOKENS and i + 1 < len(words):
            constraint = words[i+1].strip('.,?!;')
            if constraint:
                negative_constraints.append(constraint)
            
            phrase = f"{words[i]} {words[i+1]}"
            cleaned_query = re.sub(rf"\b{re.escape(phrase)}\b", "", cleaned_query, flags=re.IGNORECASE)
            
            i += 2
        else:
            i += 1
            
    cleaned_query = re.sub(r'\s+', ' ', cleaned_query).strip()
    return negative_constraints, cleaned_query

def extract_rating(query: str) -> Tuple[float, str]:
    """
    Extracts rating like "5 star" or "3.5 stars".
    Returns (rating, cleaned_query)
    """
    match = re.search(r'(\d+(?:\.\d+)?)\s*star', query, flags=re.IGNORECASE)
    if match:
        rating = float(match.group(1))
        cleaned_query = re.sub(r'\b\d+(?:\.\d+)?\s*stars?\b', '', query, flags=re.IGNORECASE)
        # Also remove words like 'rating' or 'with' around it if needed
        cleaned_query = re.sub(r'\bwith\s+rating\b', '', cleaned_query, flags=re.IGNORECASE)
        cleaned_query = re.sub(r'\brating\b', '', cleaned_query, flags=re.IGNORECASE)
        cleaned_query = re.sub(r'\s+', ' ', cleaned_query).strip()
        return rating, cleaned_query
    return 0.0, query

def extract_locations(query: str, all_countries: List[str], all_cities: List[str]) -> Tuple[List[str], List[str], str]:
    """
    Extracts known cities and countries from the query.
    Returns (detected_countries, detected_cities, cleaned_query)
    """
    query_lower = query.lower()
    detected_countries = []
    detected_cities = []
    cleaned_query = query
    
    # Sort locations by length descending to match longest phrases first (e.g., "United Kingdom")
    all_countries_sorted = sorted([c for c in all_countries if c], key=len, reverse=True)
    all_cities_sorted = sorted([c for c in all_cities if c and len(c) > 2], key=len, reverse=True)
    
    for country in all_countries_sorted:
        if re.search(rf"\b{re.escape(country.lower())}\b", query_lower):
            detected_countries.append(country)
            # Optionally remove it from the semantic intent so it focuses on features, not geography
            # But sometimes leaving it helps. We will remove it here for cleaner semantic search.
            cleaned_query = re.sub(rf"\b{re.escape(country)}\b", "", cleaned_query, flags=re.IGNORECASE)
            # Remove prepositions like "in" or "at"
            cleaned_query = re.sub(r'\bin\s+\b(?!\w)', '', cleaned_query, flags=re.IGNORECASE)
            cleaned_query = re.sub(r'\s+', ' ', cleaned_query).strip()

    for city in all_cities_sorted:
        if re.search(rf"\b{re.escape(city.lower())}\b", cleaned_query.lower()):
            detected_cities.append(city)
            cleaned_query = re.sub(rf"\b{re.escape(city)}\b", "", cleaned_query, flags=re.IGNORECASE)
            cleaned_query = re.sub(r'\bin\s+\b(?!\w)', '', cleaned_query, flags=re.IGNORECASE)
            cleaned_query = re.sub(r'\s+', ' ', cleaned_query).strip()
            
    return detected_countries, detected_cities, cleaned_query

# Predefined mandatory features
STRICT_FEATURES = {
    "pool": [
        "pool",
        "swimming pool",
        "indoor pool",
        "outdoor pool"
    ],

    "pet": [
        "pet",
        "pets",
        "pet-friendly",
        "pet friendly",
        "pets allowed",
        "dog friendly",
        "cat friendly",
        "allows pets"
    ],

    "parking": [
        "parking",
        "free parking",
        "car parking",
        "private parking",
        "garage",
        "valet parking"
    ],

    "family": [
        "family",
        "families",
        "family-friendly",
        "family friendly",
        "children",
        "kids",
        "child",
        "infant",
        "toddler"
    ],

    "gym": [
        "gym",
        "fitness",
        "fitness center",
        "fitness centre",
        "workout",
        "exercise room"
    ],

    "wifi": [
        "wifi",
        "wi-fi",
        "internet",
        "wireless internet",
        "free wifi",
        "free wi-fi"
    ],

    "breakfast": [
        "breakfast",
        "free breakfast",
        "complimentary breakfast",
        "buffet breakfast"
    ],

    "smoking": [
        "smoking",
        "smoking room",
        "smoking allowed"
    ],

    "non_smoking": [
        "non smoking",
        "non-smoking",
        "smoke free",
        "smoke-free",
        "no smoking"
    ],

    "air_conditioning": [
        "ac",
        "a/c",
        "air conditioning",
        "air-conditioned"
    ],

    "spa": [
        "spa",
        "wellness",
        "massage"
    ],

    "restaurant": [
        "restaurant",
        "dining",
        "in-house restaurant"
    ],

    "bar": [
        "bar",
        "pub",
        "lounge"
    ],

    "beach": [
        "beach access",
        "beachfront",
        "near beach",
        "private beach"
    ],

    "airport_shuttle": [
        "airport shuttle",
        "airport transfer",
        "pickup",
        "drop"
    ],

    "business": [
        "business center",
        "conference room",
        "meeting room"
    ],

    "accessible": [
        "wheelchair accessible",
        "accessible",
        "disabled access"
    ],

    "quiet": [
        "quiet",
        "peaceful",
        "calm",
        "silent"
    ],

    "luxury": [
        "luxury",
        "premium",
        "5 star",
        "five star"
    ],

    "budget": [
        "budget",
        "cheap",
        "affordable",
        "low cost"
    ],
    # ---------- CORRECTIONS / VARIATIONS ----------
    "gym": [  # Add to existing
        "gym",
        "fitness center", 
        "fitness centre",
        "exercise room",
        "workout room", 
        "weight room"
    ],

    "spa": [  # Add to existing
        "spa",
        "wellness spa",
        "massage service",
    "sauna",
    "steam room",
    "hot tub",      
    "jacuzzi"       
    ],
    # ---------- KITCHEN / DINING ----------
    "kitchen": [
        "kitchen",
        "full kitchen",
        "kitchenette",
        "microwave",
        "refrigerator",
        "fridge",
        "stove",
        "oven",
        "dishwasher"
    ],

    "washer_dryer": [
    "washer",
    "washing machine",
    "dryer",
    "laundry",
    "in unit laundry",
    "in-unit laundry"
    ],

    "dishwasher": [ 
        "dishwasher"
    ],

    # ---------- BEDROOM / SLEEPING ----------
    "king_bed": [
    "king bed",
    "king size bed",
    "king-sized bed"
    ],

    "queen_bed": [
        "queen bed",
        "queen size bed"
    ],

    "twin_bed": [
        "twin bed",
        "single bed"
    ],

    "sofa_bed": [
        "sofa bed",
        "pullout couch",
        "pull-out sofa"
    ],

    # ---------- BATHROOM ----------
    "bathtub": [
        "bathtub",
    "tub",
    "jacuzzi",
    "hot tub",
    "whirlpool"
    ],

    "shower": [
        "shower",
        "rain shower",
        "walk-in shower"
    ],

    # ---------- ENTERTAINMENT ----------
    "tv": [
        "tv",
    "television",
    "smart tv",
    "cable tv",
    "flat screen tv",
    "netflix",
    "streaming"
    ],

    # ---------- OUTDOOR ----------
    "balcony": [
        "balcony",
        "terrace",
        "patio",
        "outdoor seating",
        "private balcony"
    ],

    "bbq": [
        "bbq",
        "barbecue",
        "grill",
        "gas grill"
    ],

    "fireplace": [
        "fireplace",
        "wood fireplace",
        "gas fireplace"
    ],

    # ---------- WORK / TECH ----------
    "desk": [
        "desk",
        "workstation",
        "dining table",
        "workspace",
        "laptop friendly",
        "laptop-friendly"
    ],

    # ---------- SAFETY ----------
    "safe": [
        "safe",
        "in-room safe",
        "security box",
        "lockbox"
    ],

    # ---------- SERVICES ----------
    "room_service": [
    "room service",
    "in-room dining"
    ],

    "concierge": [
        "concierge",
        "front desk",
        "24 hour front desk",
        "24-hour front desk"
    ],

    # ---------- ECO / SPECIAL ----------
    "electric_vehicle": [
        "ev charging",
        "electric vehicle charging",
        "tesla charger",
        "ev charger"
    ],

}

def extract_positive_constraints(query: str) -> Tuple[List[str], str]:
    """
    Extracts positive mandatory constraints. 
    If a feature is mentioned but NOT negated, it is added.
    """
    positive_constraints = []
    query_lower = query.lower()
    
    # We shouldn't extract it if it's right after a negation token, 
    # but our extract_negative_constraints usually runs first and removes "no pool" 
    # so we just need to look for remaining features!
    for constraint_name, keywords in STRICT_FEATURES.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", query_lower):
                positive_constraints.append(constraint_name)
                break # Move to next constraint type
                
    return positive_constraints, query

def parse_query(query: str, all_countries: List[str], all_cities: List[str]) -> dict:
    """
    Parses a natural language query into actionable structured components.
    """
    negative_constraints, semantic_intent = extract_negative_constraints(query)
    positive_constraints, semantic_intent = extract_positive_constraints(semantic_intent)
    rating, semantic_intent = extract_rating(semantic_intent)
    detected_countries, detected_cities, semantic_intent = extract_locations(semantic_intent, all_countries, all_cities)
    
    # Final cleanup of semantic intent (e.g., hanging words like "with", "in", "and")
    semantic_intent = re.sub(r'\b(in|with|and|but)\b\s*$', '', semantic_intent, flags=re.IGNORECASE)
    semantic_intent = re.sub(r'\s+', ' ', semantic_intent).strip()
    
    return {
        "original_query": query,
        "positive_constraints": positive_constraints,
        "negative_constraints": negative_constraints,
        "extracted_rating": rating,
        "extracted_countries": detected_countries,
        "extracted_cities": detected_cities,
        "semantic_intent": semantic_intent
    }
