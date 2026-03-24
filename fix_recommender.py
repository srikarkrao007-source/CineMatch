code = """import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from models import Movie


def build_features(movie):
    return f"{movie.genre} {movie.director} {movie.cast} {movie.language}"


def get_recommendations(preferred_genre, preferred_lang, limit=10):
    movies = Movie.query.all()
    if not movies:
        return []

    data = [{
        'id':          m.id,
        'title':       m.title,
        'features':    build_features(m),
        'year':        m.year,
        'avg_rating':  m.avg_rating,
        'description': m.description,
        'poster_url':  m.poster_url,
        'language':    m.language,
        'genre':       m.genre,
    } for m in movies]

    df     = pd.DataFrame(data)
    tfidf  = TfidfVectorizer(stop_words='english')
    matrix = tfidf.fit_transform(df['features'])

    user_query  = f"{preferred_genre} {preferred_lang}"
    user_vec    = tfidf.transform([user_query])
    scores      = cosine_similarity(user_vec, matrix).flatten()
    df['score'] = scores

    # Only filter by language if user picked something specific
    # AND that language actually exists in the database
    if preferred_lang and preferred_lang != 'Any':
        lang_lower    = preferred_lang.lower()
        df_filtered   = df[df['language'].str.lower() == lang_lower]

        # If filtered result is empty fall back to full list
        if len(df_filtered) == 0:
            print(f"No movies found for language '{preferred_lang}', showing all languages.")
        else:
            df = df_filtered

    df = df.sort_values(by=['score', 'avg_rating'], ascending=False)
    return df.head(limit).to_dict('records')


def get_similar_movies(movie_id, limit=4):
    movies = Movie.query.all()
    if not movies:
        return []

    data = [{
        'id':          m.id,
        'title':       m.title,
        'features':    build_features(m),
        'genre':       m.genre,
        'year':        m.year,
        'avg_rating':  m.avg_rating,
        'description': m.description,
        'poster_url':  m.poster_url,
    } for m in movies]

    df     = pd.DataFrame(data)
    tfidf  = TfidfVectorizer(stop_words='english')
    matrix = tfidf.fit_transform(df['features'])

    idx_list = df.index[df['id'] == movie_id].tolist()
    if not idx_list:
        return []

    scores      = cosine_similarity(matrix[idx_list[0]], matrix).flatten()
    df['score'] = scores
    df          = df[df['id'] != movie_id].sort_values('score', ascending=False)
    return df.head(limit).to_dict('records')
"""


with open('recommender.py', 'w') as f:
    f.write(code)

print('recommender.py written successfully!')
