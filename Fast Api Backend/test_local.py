import json
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_hybrid_search():
    print("Testing Search Endpoint with Negative Constraints...")
    payload = {
        "query": "A quiet hotel with a pool that allows pets and no smoking , free parking that can accommodate a family of four in Goa, India",
        "top_k": 5
    }
    
    with TestClient(app) as client:
        response = client.post("/search", json=payload)
        print("Status Code:", response.status_code)
        
        if response.status_code == 200:
            data = response.json()
            print("\nSuccess! Response successfully generated!")
            print("Explainability Data:", json.dumps(data.get("explainability"), indent=2))
            print(f"\nReturned {len(data['results'])} results.")
            
            with open("test_results_local.json", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        else:
            print("Failed:", response.text)

if __name__ == "__main__":
    test_hybrid_search()
