code = """import pandas as pd
import requests
import time
import json
from app import app
from models import db, Movie, Rating, User

TMDB_API_KEY = 'paste_your_tmdb_api_key_here'
TMDB_BASE    = 'https://api.themoviedb.org/3'
POSTER_BASE  = 'https://image.tmdb.org/t/p/w500'

LANG_MAP = {
    'en': 'English', 'hi': 'Hindi',  'ko': 'Korean',
    'ja': 'Japanese','fr': 'French',  'es': 'Spanish',
    'te': 'Telugu',  'ta': 'Tamil',   'de': 'German',
}


def fetch_tmdb_details(tmdb_id):
    try:
        url    = f'{TMDB_BASE}/movie/{tmdb_id}'
        params = {'api_key': TMDB_API_KEY, 'append_to_response': 'credits'}
        r      = requests.get(url, params=params, timeout=5)
        if r.status_code != 200:
            return None
        data = r.json()

        director = ''
        for person in data.get('credits', {}).get('crew', []):
            if person.get('job') == 'Director':
                director = person.get('name', '')
                break

        cast = ', '.join([
            c.get('name', '')
            for c in data.get('credits', {}).get('cast', [])[:3]
        ])

        genres    = [g['name'] for g in data.get('genres', [])]
        genre_str = ','.join(genres) if genres else 'Unknown'

        poster_path = data.get('poster_path')
        poster_url  = f'{POSTER_BASE}{poster_path}' if poster_path else None

        release  = data.get('release_date', '2000-01-01')
        year     = int(release[:4]) if release else 2000

        lang_code = data.get('original_language', 'en')
        language  = LANG_MAP.get(lang_code, lang_code.capitalize())

        return {
            'description': data.get('overview', ''),
            'director':    director or 'Unknown',
            'cast':        cast     or 'Unknown',
            'genre':       genre_str,
            'language':    language,
            'poster_url':  poster_url,
            'year':        year,
        }
    except Exception as e:
        print(f'  TMDB error for id {tmdb_id}: {e}')
        return None


# ── PART 1: MovieLens (English movies) ────────────────────────────────────
def seed_movielens():
    print('\\n--- Part 1: Loading MovieLens (English movies) ---')
    try:
        movies_df  = pd.read_csv('ml-latest-small/movies.csv')
        ratings_df = pd.read_csv('ml-latest-small/ratings.csv')
        links_df   = pd.read_csv('ml-latest-small/links.csv')
    except FileNotFoundError:
        print('ml-latest-small folder not found - skipping.')
        return {}, {}

    merged = movies_df.merge(links_df, on='movieId', how='left')
    merged = merged.dropna(subset=['tmdbId'])
    merged['tmdbId'] = merged['tmdbId'].astype(int)

    top_ids = (ratings_df.groupby('movieId')
                         .size()
                         .sort_values(ascending=False)
                         .head(100)
                         .index.tolist())

    merged = merged[merged['movieId'].isin(top_ids)]
    print(f'Fetching {len(merged)} English movies from TMDB...')

    movielens_to_db = {}
    saved_tmdb_ids  = set()

    for i, (_, row) in enumerate(merged.iterrows()):
        tmdb_id = int(row['tmdbId'])
        ml_id   = int(row['movieId'])
        title   = row['title'].rsplit('(', 1)[0].strip()

        print(f'  [{i+1}/{len(merged)}] {title}')

        details = fetch_tmdb_details(tmdb_id)

        if details:
            movie = Movie(
                title       = title,
                genre       = details['genre'],
                language    = details['language'],
                year        = details['year'],
                director    = details['director'],
                cast        = details['cast'],
                description = details['description'] or title,
                poster_url  = details['poster_url'],
                avg_rating  = 0.0,
            )
        else:
            movie = Movie(
                title       = title,
                genre       = row['genres'].replace('|', ','),
                language    = 'English',
                year        = 2000,
                director    = 'Unknown',
                cast        = 'Unknown',
                description = title,
                poster_url  = None,
                avg_rating  = 0.0,
            )

        db.session.add(movie)
        db.session.flush()
        movielens_to_db[ml_id] = movie.id
        saved_tmdb_ids.add(tmdb_id)
        time.sleep(0.05)

    db.session.commit()
    print(f'Part 1 done - saved {len(movielens_to_db)} English movies.')

    # Seed ratings from MovieLens
    print('Adding MovieLens ratings...')
    ratings_df = ratings_df[ratings_df['movieId'].isin(top_ids)]
    user_map   = {}

    for uid in ratings_df['userId'].unique():
        user = User(
            session_id      = f'ml_user_{uid}',
            preferred_genre = 'Action',
            preferred_lang  = 'English',
        )
        db.session.add(user)
        db.session.flush()
        user_map[int(uid)] = user.id
    db.session.commit()

    batch = []
    for _, row in ratings_df.iterrows():
        uid   = int(row['userId'])
        mid   = int(row['movieId'])
        score = max(1, min(5, round(float(row['rating']))))
        if uid in user_map and mid in movielens_to_db:
            batch.append(Rating(
                user_id  = user_map[uid],
                movie_id = movielens_to_db[mid],
                score    = score,
            ))
        if len(batch) >= 500:
            db.session.add_all(batch)
            db.session.commit()
            batch = []
    if batch:
        db.session.add_all(batch)
        db.session.commit()

    # Update average ratings
    for ml_mid, db_mid in movielens_to_db.items():
        subset = ratings_df[ratings_df['movieId'] == ml_mid]['rating']
        if len(subset) > 0:
            movie = Movie.query.get(db_mid)
            if movie:
                movie.avg_rating = round(float(subset.mean()), 2)
    db.session.commit()

    return movielens_to_db, saved_tmdb_ids


# ── PART 2: Kaggle TMDB CSV (multilingual movies) ─────────────────────────
def seed_kaggle(saved_tmdb_ids):
    print('\\n--- Part 2: Loading Kaggle TMDB CSV (multilingual movies) ---')
    try:
        movies_df  = pd.read_csv('tmdb_5000_movies.csv')
        credits_df = pd.read_csv('tmdb_5000_credits.csv')
    except FileNotFoundError:
        print('Kaggle CSV files not found - skipping Part 2.')
        print('Download from kaggle.com/datasets/tmdb/tmdb-movie-metadata')
        return

    credits_df = credits_df.rename(columns={'movie_id': 'id'})
    df = movies_df.merge(
        credits_df[['id', 'cast', 'crew']], on='id', how='left')

    count = 0
    skipped = 0

    for _, row in df.iterrows():
        tmdb_id = int(row['id'])

        # Skip if already added from MovieLens
        if tmdb_id in saved_tmdb_ids:
            skipped += 1
            continue

        title = str(row['title'])

        # Language
        lang_code = str(row.get('original_language', 'en'))
        language  = LANG_MAP.get(lang_code, lang_code.capitalize())

        # Director from crew JSON
        director = 'Unknown'
        try:
            crew_list = json.loads(row.get('crew', '[]'))
            for person in crew_list:
                if person.get('job') == 'Director':
                    director = person.get('name', 'Unknown')
                    break
        except Exception:
            pass

        # Cast from cast JSON
        cast_str = 'Unknown'
        try:
            cast_list = json.loads(row.get('cast', '[]'))[:3]
            cast_str  = ', '.join([c.get('name', '') for c in cast_list])
        except Exception:
            pass

        # Genres
        genre_str = 'Unknown'
        try:
            genre_list = json.loads(row.get('genres', '[]'))
            genre_str  = ','.join([g['name'] for g in genre_list])
        except Exception:
            pass

        # Poster
        poster_path = row.get('poster_path')
        poster_url  = f'{POSTER_BASE}{poster_path}' if pd.notna(
            poster_path) and poster_path else None

        # Year
        release = str(row.get('release_date', '2000'))
        try:
            year = int(release[:4])
        except Exception:
            year = 2000

        # Average rating (TMDB uses 0-10, convert to 0-5)
        try:
            avg = round(float(row.get('vote_average', 0)) / 2, 2)
        except Exception:
            avg = 0.0

        description = str(row.get('overview', title))

        movie = Movie(
            title       = title,
            genre       = genre_str,
            language    = language,
            year        = year,
            director    = director,
            cast        = cast_str,
            description = description,
            poster_url  = poster_url,
            avg_rating  = avg,
        )
        db.session.add(movie)
        saved_tmdb_ids.add(tmdb_id)
        count += 1

        if count % 200 == 0:
            db.session.commit()
            print(f'  Saved {count} movies from Kaggle...')

    db.session.commit()
    print(f'Part 2 done - saved {count} movies from Kaggle ({skipped} skipped as duplicates).')


# ── PART 3: Extra multilingual from TMDB API ──────────────────────────────
def seed_extra_languages(saved_tmdb_ids):
    print('\\n--- Part 3: Fetching Telugu, Hindi, Korean, Japanese from TMDB API ---')

    target_langs = ['te', 'hi', 'ko', 'ja']
    total_saved  = 0

    for lang_code in target_langs:
        lang_name = LANG_MAP.get(lang_code, lang_code)
        print(f'\\n  Fetching {lang_name} movies...')
        saved = 0

        for page in range(1, 4):
            try:
                url    = f'{TMDB_BASE}/discover/movie'
                params = {
                    'api_key':                TMDB_API_KEY,
                    'with_original_language': lang_code,
                    'sort_by':                'popularity.desc',
                    'page':                   page,
                }
                r = requests.get(url, params=params, timeout=5)
                if r.status_code != 200:
                    continue

                for item in r.json().get('results', []):
                    tmdb_id = item.get('id')
                    if not tmdb_id or tmdb_id in saved_tmdb_ids:
                        continue

                    title   = item.get('title', 'Unknown')
                    details = fetch_tmdb_details(tmdb_id)

                    if details:
                        movie = Movie(
                            title       = title,
                            genre       = details['genre'],
                            language    = details['language'],
                            year        = details['year'],
                            director    = details['director'],
                            cast        = details['cast'],
                            description = details['description'] or title,
                            poster_url  = details['poster_url'],
                            avg_rating  = 0.0,
                        )
                        db.session.add(movie)
                        saved_tmdb_ids.add(tmdb_id)
                        saved += 1
                        print(f'    [{saved}] {title}')

                    time.sleep(0.08)

                db.session.commit()
                time.sleep(0.2)

            except Exception as e:
                print(f'  Error on page {page}: {e}')

        total_saved += saved
        print(f'  Saved {saved} {lang_name} movies.')

    print(f'Part 3 done - {total_saved} extra multilingual movies added.')


# ── MAIN ──────────────────────────────────────────────────────────────────
with app.app_context():
    db.create_all()

    if Movie.query.count() > 0:
        print(f'Database already has {Movie.query.count()} movies.')
        print('Delete movies.db and run again to re-seed.')
    else:
        # Part 1 - MovieLens English movies + ratings
        movielens_map, saved_tmdb_ids = seed_movielens()

        # Part 2 - Kaggle TMDB CSV (all languages)
        seed_kaggle(saved_tmdb_ids)

        # Part 3 - Extra Telugu, Hindi, Korean, Japanese from TMDB API
        seed_extra_languages(saved_tmdb_ids)

        # Final summary
        print('\\n========== FINAL DATABASE SUMMARY ==========')
        total = Movie.query.count()
        print(f'Total movies: {total}')
        from sqlalchemy import func
        langs = db.session.query(
            Movie.language,
            func.count(Movie.language)
        ).group_by(Movie.language).all()
        print('Movies by language:')
        for lang, count in sorted(langs, key=lambda x: -x[1]):
            print(f'  {lang}: {count} movies')
        print('============================================')
        print('Database is ready!')
"""

with open('seed_movies.py', 'w') as f:
    f.write(code)

print('seed_movies.py written successfully!')