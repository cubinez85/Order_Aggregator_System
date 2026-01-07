import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Безопасность
    SECRET_KEY = os.environ.get('SECRET_KEY')
    
    # База данных
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 300,
        'pool_pre_ping': True,
    }
    
    # Почта
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '95.174.94.246')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 25))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'false').lower() == 'true'
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'false').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'cubinez85@cubinez.ru')
    
    # Битрикс24
    BITRIX24_WEBHOOK_URL = os.environ.get('BITRIX24_WEBHOOK_URL')
    
    # Пути
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    INPUT_FILES_DIR = os.environ.get('INPUT_FILES_DIR', os.path.join(BASE_DIR, 'input_files'))
    OUTPUT_FILES_DIR = os.environ.get('OUTPUT_FILES_DIR', os.path.join(BASE_DIR, 'output_files'))
    LOG_DIR = os.environ.get('LOG_DIR', os.path.join(BASE_DIR, 'logs'))
    
    # Redis
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Настройки приложения
    DEBUG = os.environ.get('DEBUG', 'false').lower() == 'true'
    TESTING = False
    
    # Flask-Admin
    FLASK_ADMIN_SWATCH = 'cosmo'
    
    # Размер загружаемых файлов
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB
    
    @staticmethod
    def init_app(app):
        pass

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': ProductionConfig
}
