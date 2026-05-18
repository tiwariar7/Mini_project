"""
Database connection and operations using SQLite.
"""

import sqlite3
from typing import List, Dict, Any
from config import DB_PATH

def get_db_connection() -> sqlite3.Connection:
    """Get a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return dict-like objects
    return conn

def init_db():
    """Initialize the database schema."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create hotels table
    # We store the FAISS index ID implicitly as the SQLite ROWID
    # so we can map FAISS vector index -> SQLite row.
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hotels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            HotelName TEXT NOT NULL,
            cityName TEXT,
            countyName TEXT,
            HotelRating TEXT,
            HotelFacilities TEXT,
            Description TEXT,
            Search_Text TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def insert_hotel(hotel_data: Dict[str, Any]) -> int:
    """Insert a single hotel and return its ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO hotels (HotelName, cityName, countyName, HotelRating, HotelFacilities, Description, Search_Text)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        hotel_data.get('HotelName', ''),
        hotel_data.get('cityName', ''),
        hotel_data.get('countyName', ''),
        hotel_data.get('HotelRating', ''),
        hotel_data.get('HotelFacilities', ''),
        hotel_data.get('Description', ''),
        hotel_data.get('Search_Text', '')
    ))
    
    hotel_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return hotel_id

def get_hotel_by_id(hotel_id: int) -> Dict[str, Any]:
    """Retrieve a hotel by its ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM hotels WHERE id = ?', (hotel_id,))
    row = cursor.fetchone()
    
    conn.close()
    return dict(row) if row else None

def get_hotels_by_ids(hotel_ids: List[int]) -> List[Dict[str, Any]]:
    """Retrieve multiple hotels by their IDs."""
    if not hotel_ids:
        return []
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    placeholders = ','.join('?' * len(hotel_ids))
    cursor.execute(f'SELECT * FROM hotels WHERE id IN ({placeholders})', hotel_ids)
    rows = cursor.fetchall()
    
    conn.close()
    
    # Return in the same order as requested, if possible
    hotel_dict = {row['id']: dict(row) for row in rows}
    return [hotel_dict[hid] for hid in hotel_ids if hid in hotel_dict]

def get_all_locations() -> tuple[list[str], list[str]]:
    """Retrieve all unique countries and cities for filtering/auto-detection."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT DISTINCT countyName FROM hotels WHERE countyName IS NOT NULL AND countyName != ""')
    countries_set = set()
    for row in cursor.fetchall():
        countries_set.add(row['countyName'].strip())
    
    cursor.execute('SELECT DISTINCT cityName FROM hotels WHERE cityName IS NOT NULL AND cityName != ""')
    raw_cities = [row['cityName'] for row in cursor.fetchall()]
    
    cities_set = set()
    for rc in raw_cities:
        # Many datasets have "City, State" in the cityName column. We split to extract distinct entities.
        parts = str(rc).split(',')
        for p in parts:
            clean_p = p.strip()
            if len(clean_p) > 2:
                cities_set.add(clean_p)
                
    conn.close()
    return list(countries_set), list(cities_set)
