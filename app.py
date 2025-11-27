from flask import Flask
from flask_login import LoginManager
from config import Config
from models import db, User
from routes import main, auth

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize extensions
    db.init_app(app)
    
    # Initialize Flask-Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please login to access this page.'
    login_manager.login_message_category = 'info'
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    # Register blueprints
    app.register_blueprint(main)
    app.register_blueprint(auth, url_prefix='/auth')
    
    # Create database tables
    with app.app_context():
        db.create_all()
    
    # Context processor for templates
    @app.context_processor
    def inject_config():
        return {
            'faucet_name': Config.FAUCET_NAME,
            'supported_currencies': Config.SUPPORTED_CURRENCIES
        }
    
    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)


