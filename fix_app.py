code = """from flask import Flask, render_template, request, session, redirect, url_for
from config import Config
from models import db, Movie, User, Rating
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
    genre  = request.args.get('genre', 'Action')
    lang   = request.args.get('lang', 'Any')
    movies = get_recommendations(genre, lang, limit=10)
    return render_template('recommendations.html', movies=movies, genre=genre, lang=lang)


@app.route('/movie/<int:movie_id>')
def movie_detail(movie_id):
    movie       = Movie.query.get_or_404(movie_id)
    similar     = get_similar_movies(movie_id, limit=4)
    user        = get_or_create_user()
    user_rating = Rating.query.filter_by(user_id=user.id, movie_id=movie_id).first()
    return render_template('movie_detail.html', movie=movie, similar=similar, user_rating=user_rating)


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


if __name__ == '__main__':
    app.run(debug=True)
"""

with open('app.py', 'w') as f:
    f.write(code)

print('app.py written successfully!')