"""
Order Aggregator Application - рабочая версия
"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# Initialize extensions
db = SQLAlchemy()
login_manager = LoginManager()

def create_app(config_name=None):
    """Application factory"""
    app = Flask(__name__)
    
    # Базовая конфигурация
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production-123')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL',
        'postgresql://develop_user:W7Nvro_zPu@localhost:5432/order_aggregator_db'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # Важно для сессий
    app.config['SESSION_COOKIE_SECURE'] = False  # True в production с HTTPS
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    
    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Пожалуйста, войдите для доступа к этой странице.'
    login_manager.login_message_category = 'warning'
    
    # User loader
    @login_manager.user_loader
    def load_user(user_id):
        from app.models.user import User
        return User.query.get(int(user_id))
    
    # Simple routes
    @app.route('/')
    def index():
        return '''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Order Aggregator</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        </head>
        <body class="bg-light">
            <div class="container mt-5">
                <div class="row justify-content-center">
                    <div class="col-md-8">
                        <div class="card">
                            <div class="card-header bg-primary text-white">
                                <h3 class="mb-0">Order Aggregator System</h3>
                            </div>
                            <div class="card-body text-center">
                                <p class="lead">Система агрегации и обработки заказов</p>
                                <div class="mt-4">
                                    <a href="/admin/" class="btn btn-primary btn-lg me-3">
                                        Админ панель
                                    </a>
                                    <a href="/auth/login" class="btn btn-outline-primary btn-lg">
                                        Войти
                                    </a>
                                </div>
                            </div>
                            <div class="card-footer text-muted text-center">
                                <small>Требуется авторизация для доступа к админ-панели</small>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </body>
        </html>
        '''
    
    @app.route('/debug')
    def debug():
        from flask_login import current_user
        auth_status = "Аутентифицирован" if current_user.is_authenticated else "Не аутентифицирован"
        username = current_user.username if current_user.is_authenticated else "Гость"
        return f'''
        <h1>Debug Info</h1>
        <p>App is running</p>
        <p>Пользователь: {username} ({auth_status})</p>
        <p>Is admin: {current_user.is_admin if current_user.is_authenticated else 'N/A'}</p>
        <p><a href="/admin/">Попробовать админку</a></p>
        <p><a href="/auth/login">Войти</a></p>
        <p><a href="/auth/logout">Выйти</a></p>
        '''
    
    # Register auth blueprint
    from app.auth import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')
    
    with app.app_context():
        # Create tables
        from app.models.user import User
        from app.models.order import Order
        
        db.create_all()
        print("[APP] Database tables created/verified")
        
        # Create admin user if needed
        if User.query.count() == 0:
            admin_user = User(
                username='admin',
                email='admin@example.com',
                is_admin=True,
                is_active=True
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            print("[APP] Created admin user")
        
        # Initialize admin
        try:
            from app.admin import init_admin
            init_admin(app)
            print("[APP] Admin panel initialized")
        except Exception as e:
            print(f"[APP] Admin error: {e}")
            import traceback
            traceback.print_exc()
    
    return app
