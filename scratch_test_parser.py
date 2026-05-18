import sys
import os

# Add Backend path so we can import
sys.path.append(r"d:\mini_project\Fast Api Backend")

from query_parser import parse_query

query = "free parking, no pets, quiet restaurant"
print(parse_query(query, [], []))
