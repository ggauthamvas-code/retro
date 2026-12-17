import pandas as pd
import streamlit as st
from recommender import Recommender, GENRE_PER_GENRE

st.set_page_config(page_title='Movie Recommender', page_icon='🍿', layout='wide')

@st.cache_resource(show_spinner='Loading 20M ratings + item matrix (first run only)...')
def get_rec():
    return Recommender()

rec = get_rec()

st.title('🍿 Movie Recommender — MovieLens 20M')
st.caption(f'Candidate pool: **{rec.n_items:,}** movies with ≥200 ratings · '
           f'{len(rec.movies):,} movies in catalogue')

mode = st.sidebar.radio('Mode', ['👤 By User ID',
                                 '🎬 My favourite movies',
                                 '🎭 By genre'])

def show_results(results, score_label='Match score'):
    if not results:
        st.info('No recommendations for this input.')
        return
    df = pd.DataFrame([{'#': i + 1,
                        'Title': r['title'],
                        'Genres': r['genres'],
                        score_label: round(r['score'], 3)}
                       for i, r in enumerate(results)])
    st.dataframe(df, use_container_width=True, hide_index=True)


if mode.startswith('👤'):
    uid = st.number_input('User ID', min_value=1, value=1, step=1)
    
    # Initialize session state for user edits
    if 'edit_user_id' not in st.session_state or st.session_state.edit_user_id != uid:
        st.session_state.user_edits = {}
        st.session_state.edit_user_id = uid

    # --- EDIT RATINGS EXPANDER ---
    with st.expander("✏️ Edit this user's ratings (simulate new tastes)"):
        st.write("Type a movie name, give it a rating, and watch the recommendations adapt.")
        
        # Show current pending edits
        if st.session_state.user_edits:
            st.markdown("**Current Edits:**")
            for mid, r in list(st.session_state.user_edits.items()):
                title = rec.movies_by_id.loc[mid]['title']
                st.write(f"- *{title}*: **{r}** stars")
            if st.button("Clear all edits"):
                st.session_state.user_edits = {}
                st.rerun()
        
        # Form to add/update a rating
        with st.form("edit_rating_form"):
            col1, col2, col3 = st.columns([3, 2, 1])
            with col1:
                movie_query = st.text_input("Movie title (e.g., 'The Matrix')", label_visibility="collapsed", placeholder="Movie title...")
            with col2:
                new_rating = st.slider("Rating", 0.5, 5.0, 5.0, 0.5, label_visibility="collapsed")
            with col3:
                add_btn = st.form_submit_button("Rate")
                
            if add_btn and movie_query:
                matched, skipped = rec.resolve_titles(movie_query)
                if matched:
                    best_mid = matched[0]['movie_id']
                    st.session_state.user_edits[best_mid] = new_rating
                    st.success(f"Rated {matched[0]['title']} as {new_rating} stars!")
                    st.rerun()
                else:
                    st.error("Movie not found in catalog.")

    # --- SHOW RECOMMENDATIONS ---
    with st.spinner('Scoring...'):
        out = rec.recommend_for_user(int(uid), overrides=st.session_state.user_edits)
        
    if 'error' in out:
        st.error(out['error'])
    else:
        if out['top_genres']:
            st.markdown(f"**Favourite genres:** {', '.join(out['top_genres'])}")
        if out['five_star_titles']:
            st.markdown('**Loved movies:** ' + ' · '.join(out['five_star_titles']))
        st.subheader(f'Top picks for User {uid}')
        show_results(out['results'])

elif mode.startswith('🎬'):
    with st.form('favs'):
        txt = st.text_area('Your favourite movies, comma-separated',
                           'Toy Story, The Matrix, Inception, Pulp Fiction')
        go = st.form_submit_button('Get recommendations', type='primary')
    if go:
        if not txt.strip():
            st.warning('Enter at least one movie.')
        else:
            with st.spinner('Matching + scoring...'):
                out = rec.recommend_for_favourites(txt)
            if out['skipped']:
                st.warning('Not found: ' + ', '.join(out['skipped']))
            if out['out_of_pool']:
                st.info('Outside the popular pool (ignored): ' +
                        ', '.join(m['title'] for m in out['out_of_pool']))
            if out['in_pool']:
                st.markdown('**Using:** ' + ', '.join(m['title'] for m in out['in_pool']))
            st.subheader('Top picks from your favourites')
            show_results(out['results'])

else:
    with st.form('genre'):
        sel = st.multiselect('Pick genres', rec.known_genres,
                             default=['Action', 'Comedy'])
        go = st.form_submit_button(f'Get top {GENRE_PER_GENRE} per genre', type='primary')
    if go:
        if not sel:
            st.warning('Select at least one genre.')
        else:
            with st.spinner('Scoring per genre...'):
                out = rec.recommend_by_genre(', '.join(sel))
            for g in out['genres']:
                st.subheader(f'{g} — top {GENRE_PER_GENRE}')
                show_results(out['per_genre'][g])