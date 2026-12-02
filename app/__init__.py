from flask import Flask
from flask_migrate import Migrate
from flask_wtf import CSRFProtect
from .config.config import Config
from .database.models import db

csrf = CSRFProtect()

def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_object(Config)

    db.init_app(app)
    csrf.init_app(app)
    migrate = Migrate(app, db)

    # Register blueprints here later

    return app