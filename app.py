from flask import Flask, render_template, request, session, redirect, url_for
from config import Config
from models import db, Movie, User, Rating, Wishlist
from recommender import get_recommendations, get_similar_movies
import uuid

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

with app.app_context():
    db.create_all()


def get_or_create_user():
    if 'user_session' not in session:
        session['user_session'] = str(uuid.uuid4())
    sid  = session['user_session']
    user = User.query.filter_by(session_id=sid).first()
    if not user:
        user = User(session_id=sid)
        db.session.add(user)
        db.session.commit()
    return user


@app.route('/', methods=['GET', 'POST'])
def index():
    genres = ['Action', 'Comedy', 'Drama', 'Sci-Fi', 'Thriller',
              'Romance', 'Animation', 'Crime', 'Biography', 'Fantasy']
    languages = ['Any', 'English', 'Hindi', 'Telugu',
                 'Korean', 'Japanese', 'Tamil', 'French']

    if request.method == 'POST':
        genre = request.form.get('genre', 'Action')
        lang  = request.form.get('language', 'Any')
        user  = get_or_create_user()
        user.preferred_genre = genre
        user.preferred_lang  = lang
        db.session.commit()
        return redirect(url_for('recommendations', genre=genre, lang=lang))

    return render_template('index.html', genres=genres, languages=languages)


@app.route('/recommendations')
def recommendations():
    from models import Wishlist
    genre        = request.args.get('genre', 'Action')
    lang         = request.args.get('lang', 'Any')
    movies       = get_recommendations(genre, lang, limit=10)
    user         = get_or_create_user()
    wishlist_ids = set(
        w.movie_id for w in Wishlist.query.filter_by(user_id=user.id).all()
    )
    return render_template('recommendations.html',
                           movies=movies, genre=genre, lang=lang,
                           wishlist_ids=wishlist_ids)


@app.route('/movie/<int:movie_id>')
def movie_detail(movie_id):
    from models import Wishlist
    movie        = Movie.query.get_or_404(movie_id)
    similar      = get_similar_movies(movie_id, limit=4)
    user         = get_or_create_user()
    user_rating  = Rating.query.filter_by(
        user_id=user.id, movie_id=movie_id).first()
    wishlist_ids = set(
        w.movie_id for w in Wishlist.query.filter_by(user_id=user.id).all()
    )
    return render_template('movie_detail.html',
                           movie=movie, similar=similar,
                           user_rating=user_rating,
                           wishlist_ids=wishlist_ids)


@app.route('/rate/<int:movie_id>', methods=['POST'])
def rate_movie(movie_id):
    score    = int(request.form.get('score', 3))
    user     = get_or_create_user()
    movie    = Movie.query.get_or_404(movie_id)
    existing = Rating.query.filter_by(user_id=user.id, movie_id=movie_id).first()
    if existing:
        existing.score = score
    else:
        db.session.add(Rating(user_id=user.id, movie_id=movie_id, score=score))
    all_r            = Rating.query.filter_by(movie_id=movie_id).all()
    movie.avg_rating = round(sum(r.score for r in all_r) / len(all_r), 2)
    db.session.commit()
    return redirect(url_for('movie_detail', movie_id=movie_id))
# ── Route: Add to wishlist ─────────────────────────────────────────────────
@app.route('/wishlist/add/<int:movie_id>', methods=['POST'])
def add_to_wishlist(movie_id):
    user  = get_or_create_user()
    movie = Movie.query.get_or_404(movie_id)

    # Check if already in wishlist
    existing = Wishlist.query.filter_by(
        user_id=user.id, movie_id=movie_id).first()

    if not existing:
        db.session.add(Wishlist(user_id=user.id, movie_id=movie_id))
        db.session.commit()

    # Go back to where user came from
    return redirect(request.referrer or url_for('index'))


# ── Route: Remove from wishlist ────────────────────────────────────────────
@app.route('/wishlist/remove/<int:movie_id>', methods=['POST'])
def remove_from_wishlist(movie_id):
    user = get_or_create_user()
    item = Wishlist.query.filter_by(
        user_id=user.id, movie_id=movie_id).first()

    if item:
        db.session.delete(item)
        db.session.commit()

    return redirect(request.referrer or url_for('wishlist_page'))


# ── Route: View wishlist page ──────────────────────────────────────────────
@app.route('/wishlist')
def wishlist_page():
    user   = get_or_create_user()
    items  = Wishlist.query.filter_by(user_id=user.id).all()
    movies = [item.movie for item in items]
    return render_template('wishlist.html', movies=movies)
@app.route('/search')
def search():
    from models import Wishlist
    query        = request.args.get('q', '').strip()
    movies       = []
    user         = get_or_create_user()
    wishlist_ids = set(
        w.movie_id for w in Wishlist.query.filter_by(user_id=user.id).all()
    )

    if query:
        movies = Movie.query.filter(
            db.or_(
                Movie.title.ilike(f'%{query}%'),
                Movie.genre.ilike(f'%{query}%'),
                Movie.director.ilike(f'%{query}%'),
                Movie.cast.ilike(f'%{query}%'),
                Movie.language.ilike(f'%{query}%'),
            )
        ).all()

        movies = [{
            'id':          m.id,
            'title':       m.title,
            'genre':       m.genre,
            'language':    m.language,
            'year':        m.year,
            'avg_rating':  m.avg_rating,
            'description': m.description,
            'poster_url':  m.poster_url,
        } for m in movies]

    return render_template('search.html',
                           movies=movies,
                           query=query,
                           wishlist_ids=wishlist_ids)


if __name__ == '__main__':
    app.run(debug=True)
