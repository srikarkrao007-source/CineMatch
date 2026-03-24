import requests
import time
from app import app
from models import db, Movie

TMDB_API_KEY = 'ff7727df1f7fb4c71d1612405b0ffe41'   # paste your key here
TMDB_BASE    = 'https://api.themoviedb.org/3'
POSTER_BASE  = 'https://image.tmdb.org/t/p/w500'


def search_movie_poster(title, year):
    """Search TMDB for a movie by title and get its poster."""
    try:
        url    = f'{TMDB_BASE}/search/movie'
        params = {
            'api_key': TMDB_API_KEY,
            'query':   title,
            'year':    year,
        }
        r = requests.get(url, params=params, timeout=5)
        if r.status_code != 200:
            return None

        results = r.json().get('results', [])
        if not results:
            # Try without year filter
            params.pop('year')
            r = requests.get(url, params=params, timeout=5)
            results = r.json().get('results', [])

        if results:
            poster_path = results[0].get('poster_path')
            if poster_path:
                return f'{POSTER_BASE}{poster_path}'
        return None

    except Exception as e:
        print(f'  Error searching {title}: {e}')
        return None


with app.app_context():
    # Find all movies with no poster
    missing = Movie.query.filter(
        (Movie.poster_url == None) | (Movie.poster_url == '')
    ).all()

    print(f'Found {len(missing)} movies with no poster.')
    print('Fetching posters from TMDB...')

    fixed = 0
    for i, movie in enumerate(missing):
        print(f'  [{i+1}/{len(missing)}] {movie.title}')

        poster_url = search_movie_poster(movie.title, movie.year)

        if poster_url:
            movie.poster_url = poster_url
            fixed += 1
            print(f'    Found poster!')
        else:
            print(f'    No poster found.')

        # Save every 10 movies
        if (i + 1) % 10 == 0:
            db.session.commit()
            print(f'  Progress saved...')

        time.sleep(0.1)   # respect TMDB rate limit

    db.session.commit()
    print(f'\nDone! Fixed {fixed} out of {len(missing)} movies.')

    # Show remaining missing
    still_missing = Movie.query.filter(
        (Movie.poster_url == None) | (Movie.poster_url == '')
    ).count()
    print(f'Movies still without poster: {still_missing}')