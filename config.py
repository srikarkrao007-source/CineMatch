import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = 'movie-secret-key-2025'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'movies.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False