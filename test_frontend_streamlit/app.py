import streamlit as st

from config import apply_page_config
from model import load_model, load_index
from search import hybrid_search

# --- Apply UI Theme ---
apply_page_config()

# --- Main App ---
st.title("🌍 AI Travel Agent: Hotel Finder")
st.markdown(
    "Describe your ideal stay in **pure natural language**, including the city, country, "
    "star rating, amenities, and any restrictions (e.g., 'no pets'). Our AI backend will extract all constraints automatically."
)

# Load everything up
with st.spinner("Loading AI models and data..."):
    model = load_model()
    index = load_index()

# --- Search Input ---
query = st.text_input(
    "What kind of stay are you looking for?",
    placeholder="e.g., A quiet boutique hotel with a pool but no smoking in London with 5 star rating",
)

col1, col2 = st.columns([1, 4])
with col1:
    top_k = st.selectbox("Results", options=[3, 5, 10, 25, 50], index=1)

if query and index is not None:
    with st.spinner("Executing Local Hybrid Search Pipeline..."):
        
        data = hybrid_search(query, top_k, model, index)
            
        # --- Show Explainability UI ---
        st.markdown("### 🧠 How the AI understood your query:")
        explain = data.get("explainability", {})
        
        exp_cols = st.columns(5)
        with exp_cols[0]:
            st.metric("Locations Detected", ", ".join(explain.get("extracted_locations", [])) or "None")
        with exp_cols[1]:
            st.metric("Min Rating", f"{explain.get('extracted_rating', 0.0)} Stars")
        with exp_cols[2]:
            st.metric("Detected Requirements", ", ".join(explain.get("positive_constraints", [])) or "None")
        with exp_cols[3]:
            st.metric("Detected Negative Constraints", ", ".join(explain.get("negative_constraints", [])) or "None")
        with exp_cols[4]:
            st.metric("Execution Time", f"{explain.get('execution_time_ms', 0)} ms")
        
        st.info(f"**Semantic Intent used for Vector Search:** {explain.get('semantic_intent', 'N/A')}")
        
        # --- Show Results ---
        results = data.get("results", [])
        
        if not results:
            st.warning("No hotels found matching your strict locations, ratings, and negative constraints.")
            
            if explain.get("rejected_candidates"):
                with st.expander("Why were hotels rejected?"):
                    for r in explain["rejected_candidates"]:
                        st.write(f"- **{r['HotelName']}**: {r['reason']}")
        else:
            st.markdown(f"### ✨ Top {len(results)} Recommendations")
            
            for hotel in results:
                matched_badges = " ".join([f'<span style="background:#00FF0033; color:#00FF00; padding:2px 6px; border-radius:4px; font-size:12px; margin-right:4px;">✓ {c}</span>' for c in hotel.get('matched_constraints', [])])
                missing_badges = " ".join([f'<span style="background:#FF000033; color:#FF0000; padding:2px 6px; border-radius:4px; font-size:12px; margin-right:4px;">✗ {c}</span>' for c in hotel.get('missing_constraints', [])])
                
                score_pct = hotel.get('match_confidence_pct', 100)
                relevance_badge = f'<span style="background:#0000FF33; color:#0000FF; padding:2px 6px; border-radius:4px; font-size:12px; margin-right:4px; font-weight:bold;">Score: {score_pct}%</span>'
                
                st.markdown(
                    f"""
                <div class="hotel-card">
                    <div class="hotel-name">{hotel['HotelName']} <span class="rating-badge">{hotel['HotelRating']}</span></div>
                    <div class="hotel-location">📍 {hotel['cityName']}, {hotel['countyName']}</div>
                    <div style="margin-bottom: 8px;">{relevance_badge}</div>
                    <div style="margin-bottom: 4px;"><strong>Matched:</strong> {matched_badges if matched_badges else 'None'}</div>
                    <div style="margin-bottom: 8px;"><strong>Missing:</strong> {missing_badges if missing_badges else 'None'}</div>
                    <div class="hotel-desc">{str(hotel['Description'])[:400]}...</div>
                    <div class="hotel-facilities"><strong>Amenities:</strong> {hotel['HotelFacilities']}</div>
                </div>
                """,
                    unsafe_allow_html=True,
                )
            
            if explain.get("rejected_candidates"):
                with st.expander("See why other top matches were rejected"):
                    for r in explain["rejected_candidates"]:
                        st.write(f"- **{r['HotelName']}**: {r['reason']}")