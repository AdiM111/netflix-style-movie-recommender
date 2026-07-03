import requests
import streamlit as st

# =============================
# CONFIG
# =============================
API_BASE = "https://movie-rec-466x.onrender.com"
TMDB_IMG = "https://image.tmdb.org/t/p/w500"

st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")

# =============================
# STYLES (Professional Modern)
# =============================
st.markdown(
    """
<style>
/* Main Container */
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px; }

/* Typography */
.small-muted { color:#6b7280; font-size: 0.95rem; margin-bottom: 5px; }
.movie-title { font-size: 1rem; font-weight: 600; line-height: 1.25rem; height: 2.5rem; overflow: hidden; margin-top: 8px; color: #1f2937; }

/* Card Styling with Hover Effects */
.card { 
    border: 1px solid rgba(0,0,0,0.08); 
    border-radius: 16px; 
    padding: 20px; 
    background: #ffffff; 
    box-shadow: 0 4px 6px rgba(0,0,0,0.04);
    transition: transform 0.2s ease-in-out, box-shadow 0.2s ease-in-out;
}
.card:hover {
    transform: translateY(-5px);
    box-shadow: 0 12px 20px rgba(0,0,0,0.1);
}

/* Badges */
.genre-badge {
    display: inline-block;
    background-color: #f3f4f6;
    color: #374151;
    padding: 4px 10px;
    border-radius: 9999px;
    font-size: 0.85rem;
    font-weight: 500;
    margin-right: 6px;
    margin-bottom: 6px;
}

/* Footer */
.footer {
    text-align: center;
    color: #9ca3af;
    font-size: 0.9rem;
    margin-top: 50px;
    padding-top: 20px;
    border-top: 1px solid #e5e7eb;
}
</style>
""",
    unsafe_allow_html=True,
)

# =============================
# STATE + ROUTING
# =============================
if "view" not in st.session_state:
    st.session_state.view = "home"
if "selected_tmdb_id" not in st.session_state:
    st.session_state.selected_tmdb_id = None

# NEW: Initialize Favorites Dictionary in Session State
if "favorites" not in st.session_state:
    st.session_state.favorites = {}  # Format: {tmdb_id: {tmdb_id, title, poster_url}}

qp_view = st.query_params.get("view")
qp_id = st.query_params.get("id")

if qp_view in ("home", "details", "favorites"):
    st.session_state.view = qp_view
if qp_id:
    try:
        st.session_state.selected_tmdb_id = int(qp_id)
        st.session_state.view = "details"
    except:
        pass


def goto_home():
    st.session_state.view = "home"
    st.query_params["view"] = "home"
    if "id" in st.query_params:
        del st.query_params["id"]


def goto_favorites():
    st.session_state.view = "favorites"
    st.query_params["view"] = "favorites"
    if "id" in st.query_params:
        del st.query_params["id"]


def goto_details(tmdb_id: int):
    st.session_state.view = "details"
    st.session_state.selected_tmdb_id = int(tmdb_id)
    st.query_params["view"] = "details"
    st.query_params["id"] = str(int(tmdb_id))


# NEW: Function to handle adding/removing favorites
def toggle_favorite(movie_id, title, poster_url):
    if movie_id in st.session_state.favorites:
        del st.session_state.favorites[movie_id]
        st.toast(f"Removed '{title}' from Favorites 💔", icon="🗑️")
    else:
        st.session_state.favorites[movie_id] = {
            "tmdb_id": movie_id,
            "title": title,
            "poster_url": poster_url
        }
        st.toast(f"Added '{title}' to Favorites ❤️", icon="✅")


# =============================
# API HELPERS
# =============================
@st.cache_data(ttl=60)
def api_get_json(path: str, params: dict | None = None):
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=60)
        if r.status_code >= 400:
            return None, f"HTTP {r.status_code}: {r.text[:300]}"
        return r.json(), None
    except Exception as e:
        return None, f"Request failed: {e}"


def poster_grid(cards, cols=6, key_prefix="grid"):
    if not cards:
        st.info("No movies to show here right now. 🍿")
        return

    rows = (len(cards) + cols - 1) // cols
    idx = 0
    for r in range(rows):
        colset = st.columns(cols)
        for c in range(cols):
            if idx >= len(cards):
                break
            m = cards[idx]
            idx += 1

            tmdb_id = m.get("tmdb_id")
            title = m.get("title", "Untitled")
            poster = m.get("poster_url")

            with colset[c]:
                if poster:
                    st.image(poster, use_container_width=True)
                else:
                    st.write("🖼️ No poster")

                if st.button("Details", key=f"{key_prefix}_{r}_{c}_{idx}_{tmdb_id}", use_container_width=True):
                    if tmdb_id:
                        goto_details(tmdb_id)
                        st.rerun()

                st.markdown(f"<div class='movie-title'>{title}</div>", unsafe_allow_html=True)


def to_cards_from_tfidf_items(tfidf_items):
    cards = []
    for x in tfidf_items or []:
        tmdb = x.get("tmdb") or {}
        if tmdb.get("tmdb_id"):
            cards.append({
                "tmdb_id": tmdb["tmdb_id"],
                "title": tmdb.get("title") or x.get("title") or "Untitled",
                "poster_url": tmdb.get("poster_url"),
            })
    return cards


def parse_tmdb_search_to_cards(data, keyword: str, limit: int = 24):
    keyword_l = keyword.strip().lower()

    if isinstance(data, dict) and "results" in data:
        raw = data.get("results") or []
        raw_items = [{"tmdb_id": m.get("id"), "title": m.get("title", "").strip(), 
                      "poster_url": f"{TMDB_IMG}{m.get('poster_path')}" if m.get("poster_path") else None,
                      "release_date": m.get("release_date", "")} 
                     for m in raw if m.get("title") and m.get("id")]
    elif isinstance(data, list):
        raw_items = [{"tmdb_id": m.get("tmdb_id") or m.get("id"), "title": m.get("title", "").strip(),
                      "poster_url": m.get("poster_url"), "release_date": m.get("release_date", "")}
                     for m in data if m.get("title") and (m.get("tmdb_id") or m.get("id"))]
    else:
        return [], []

    matched = [x for x in raw_items if keyword_l in x["title"].lower()]
    final_list = matched if matched else raw_items

    suggestions = []
    for x in final_list[:10]:
        year = (x.get("release_date") or "")[:4]
        label = f"{x['title']} ({year})" if year else x["title"]
        suggestions.append((label, x["tmdb_id"]))

    cards = [{"tmdb_id": x["tmdb_id"], "title": x["title"], "poster_url": x["poster_url"]} for x in final_list[:limit]]
    return suggestions, cards


# =============================
# SIDEBAR
# =============================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/3172/3172555.png", width=60)
    st.markdown("## Navigation")
    
    if st.button("🏠 Home", use_container_width=True):
        goto_home()
        st.rerun()
        
    # NEW: Favorites navigation button in sidebar
    if st.button(f"❤️ My Favorites ({len(st.session_state.favorites)})", use_container_width=True):
        goto_favorites()
        st.rerun()

    st.markdown("---")
    st.markdown("### 🎬 Feed Settings")
    home_category = st.selectbox(
        "Browse Category",
        ["trending", "popular", "top_rated", "now_playing", "upcoming"],
        index=0,
    )
    grid_cols = st.slider("Grid Columns", min_value=3, max_value=8, value=6, step=1)
    
    st.markdown("---")
    st.caption("Powered by TMDB API")

# =============================
# MAIN APP
# =============================

if st.session_state.view == "home":
    st.title("🍿 Discover Movies")
    st.markdown("<div class='small-muted'>Find your next favorite movie. Search or browse categories.</div>", unsafe_allow_html=True)
    st.divider()

    # SEARCH SECTION
    typed = st.text_input("🔍 Search Movies", placeholder="e.g. Inception, The Dark Knight, Interstellar...")

    if typed.strip():
        if len(typed.strip()) < 2:
            st.caption("Type at least 2 characters...")
        else:
            with st.spinner("Searching database..."):
                data, err = api_get_json("/tmdb/search", params={"query": typed.strip()})

            if err or data is None:
                st.error(f"Search failed: {err}")
            else:
                suggestions, cards = parse_tmdb_search_to_cards(data, typed.strip(), limit=24)

                if suggestions:
                    labels = ["-- Select a movie to view details --"] + [s[0] for s in suggestions]
                    selected = st.selectbox("Top Matches", labels, index=0)

                    if selected != "-- Select a movie to view details --":
                        label_to_id = {s[0]: s[1] for s in suggestions}
                        st.toast("Loading movie details...", icon="⏳")
                        goto_details(label_to_id[selected])
                        st.rerun()
                else:
                    st.info("No exact matches found. Try another keyword.")

                st.markdown("### 🔎 Search Results")
                poster_grid(cards, cols=grid_cols, key_prefix="search_results")
        st.stop()

    # HOME FEED
    category_title = home_category.replace('_', ' ').title()
    st.markdown(f"### 🔥 Trending in {category_title}")

    with st.spinner(f"Loading {category_title} movies..."):
        home_cards, err = api_get_json("/home", params={"category": home_category, "limit": 24})
        
    if err or not home_cards:
        st.error(f"Home feed failed: {err or 'Unknown error'}")
        st.stop()

    poster_grid(home_cards, cols=grid_cols, key_prefix="home_feed")


# ==========================================================
# VIEW: FAVORITES
# ==========================================================
elif st.session_state.view == "favorites":
    st.title("❤️ My Favorites")
    st.markdown("<div class='small-muted'>Movies you have bookmarked for later.</div>", unsafe_allow_html=True)
    st.divider()
    
    fav_list = list(st.session_state.favorites.values())
    if not fav_list:
        st.info("You haven't saved any movies yet. Go to the Home feed to discover some!")
        if st.button("← Discover Movies"):
            goto_home()
            st.rerun()
    else:
        # Re-use the poster_grid to display favorite movies
        poster_grid(fav_list, cols=grid_cols, key_prefix="my_favorites")


# ==========================================================
# VIEW: DETAILS
# ==========================================================
elif st.session_state.view == "details":
    tmdb_id = st.session_state.selected_tmdb_id
    if not tmdb_id:
        st.warning("No movie selected.")
        if st.button("← Back to Home"):
            goto_home()
            st.rerun()
        st.stop()

    # Action Bar
    col1, col2 = st.columns([5, 1])
    with col2:
        if st.button("← Back", use_container_width=True):
            # If they came from favorites, you might want to route them back there, 
            # but routing to home is a safe default.
            goto_home()
            st.rerun()

    with st.spinner("Loading complete details..."):
        data, err = api_get_json(f"/movie/id/{tmdb_id}")
        
    if err or not data:
        st.error(f"Could not load details: {err or 'Unknown error'}")
        st.stop()

    # LAYOUT: Poster (Left) + Info (Right)
    left, right = st.columns([1, 2.5], gap="large")

    with left:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        if data.get("poster_url"):
            st.image(data["poster_url"], use_container_width=True)
        else:
            st.write("🖼️ No poster")
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        
        # TITLE AND FAVORITE BUTTON ROW
        t_col, fav_col = st.columns([3, 1])
        with t_col:
            st.markdown(f"<h1 style='margin-bottom:0;'>{data.get('title','')}</h1>", unsafe_allow_html=True)
        with fav_col:
            # NEW: Dynamic Favorite Toggle Button
            is_fav = tmdb_id in st.session_state.favorites
            btn_label = "💔 Remove" if is_fav else "❤️ Save"
            if st.button(btn_label, use_container_width=True):
                toggle_favorite(tmdb_id, data.get("title", "Untitled"), data.get("poster_url"))
                st.rerun()
        
        # Format Genres as UI badges
        genres = data.get("genres", [])
        if genres:
            genre_html = "".join([f"<span class='genre-badge'>{g['name']}</span>" for g in genres])
            st.markdown(f"<div style='margin-top:10px; margin-bottom:15px;'>{genre_html}</div>", unsafe_allow_html=True)

        # Professional Metrics Row
        m1, m2, m3 = st.columns(3)
        m1.metric("Rating ⭐️", f"{round(data.get('vote_average', 0), 1)} / 10")
        m2.metric("Runtime ⏳", f"{data.get('runtime', 'N/A')} min")
        m3.metric("Release 📅", data.get("release_date") or "N/A")
        
        st.markdown("### Overview")
        st.write(data.get("overview") or "No overview available for this title.")
        st.markdown("</div>", unsafe_allow_html=True)

    if data.get("backdrop_url"):
        with st.expander("🖼️ View Movie Backdrop", expanded=False):
            st.image(data["backdrop_url"], use_container_width=True)

    st.divider()
    st.markdown("## 🎯 You Might Also Like")

    # Recommendations Fetching
    title = (data.get("title") or "").strip()
    if title:
        with st.spinner("Finding the best recommendations..."):
            bundle, err2 = api_get_json("/movie/search", params={"query": title, "tfidf_top_n": 12, "genre_limit": 12})

        if not err2 and bundle:
            tab1, tab2 = st.tabs(["🧩 Similar Story (AI)", "🎭 Similar Genres"])
            
            with tab1:
                poster_grid(to_cards_from_tfidf_items(bundle.get("tfidf_recommendations")), cols=grid_cols, key_prefix="details_tfidf")
            
            with tab2:
                poster_grid(bundle.get("genre_recommendations", []), cols=grid_cols, key_prefix="details_genre")
        else:
            st.info("Loading Genre based recommendations...")
            genre_only, err3 = api_get_json("/recommend/genre", params={"tmdb_id": tmdb_id, "limit": 18})
            if not err3 and genre_only:
                poster_grid(genre_only, cols=grid_cols, key_prefix="details_genre_fallback")
            else:
                st.warning("No recommendations available right now.")

# =============================
# FOOTER
# =============================
st.markdown(
    """
    <div class="footer">
        Crafted with ❤️ using Streamlit & TMDB API <br/>
        © 2024 Movie Recommender Pro
    </div>
    """, 
    unsafe_allow_html=True
)