from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Movie(db.Model):
    __tablename__ = 'movies'

    id          = db.Column(db.Integer, primary_key=True)
    title       = db.Column(db.String(200), nullable=False)
    genre       = db.Column(db.String(100), nullable=False)
    language    = db.Column(db.String(50),  nullable=False)
    year        = db.Column(db.Integer,     nullable=False)
    director    = db.Column(db.String(100), nullable=False)
    cast        = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text,        nullable=False)
    poster_url  = db.Column(db.String(500), nullable=True)
    avg_rating  = db.Column(db.Float,       default=0.0)

    ratings = db.relationship('Rating', backref='movie', lazy=True)

    def __repr__(self):
        return f'<Movie {self.title}>'


class User(db.Model):
    __tablename__ = 'users'

    id              = db.Column(db.Integer, primary_key=True)
    session_id      = db.Column(db.String(100), unique=True, nullable=False)
    preferred_genre = db.Column(db.String(100), nullable=True)
    preferred_lang  = db.Column(db.String(50),  nullable=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    ratings = db.relationship('Rating', backref='user', lazy=True)


class Rating(db.Model):
    __tablename__ = 'ratings'

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'),  nullable=False)
    movie_id   = db.Column(db.Integer, db.ForeignKey('movies.id'), nullable=False)
    score      = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
class Wishlist(db.Model):
    __tablename__ = 'wishlist'

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'),  nullable=False)
    movie_id   = db.Column(db.Integer, db.ForeignKey('movies.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    movie = db.relationship('Movie', backref='wishlisted_by', lazy=True)
    user  = db.relationship('User',  backref='wishlist',      lazy=True)
