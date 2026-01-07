"""
Аутентификация для админки - исправленная версия
"""
from flask import Blueprint, render_template_string, redirect, url_for, flash, request, get_flashed_messages
from flask_login import login_user, logout_user, login_required, current_user
from app.models.user import User
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # Если уже авторизован - редирект в админку
    if current_user.is_authenticated:
        return redirect(url_for('admin.index'))
    
    error_message = None
    success_message = None
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            error_message = 'Заполните все поля'
        else:
            user = User.query.filter_by(username=username).first()
            
            if user:
                if user.check_password(password):
                    if user.is_active:
                        login_user(user, remember=True)
                        
                        # Обновляем время последнего входа
                        user.last_login = datetime.utcnow()
                        from app import db
                        db.session.commit()
                        
                        flash('Вход выполнен успешно!', 'success')
                        next_page = request.args.get('next')
                        return redirect(next_page or url_for('admin.index'))
                    else:
                        error_message = 'Аккаунт отключен'
                else:
                    error_message = 'Неверный пароль'
            else:
                error_message = 'Пользователь не найден'
    
    # Получаем сообщения из flash
    messages = get_flashed_messages(with_categories=True)
    alert_html = ''
    for category, message in messages:
        alert_class = 'danger' if category == 'error' else 'success'
        alert_html += f'''
            <div class="alert alert-{alert_class} alert-dismissible fade show">
                {message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        '''
    
    if error_message:
        alert_html += f'''
            <div class="alert alert-danger alert-dismissible fade show">
                {error_message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        '''
    
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Вход в систему</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { background-color: #f8f9fa; }
            .login-container { max-width: 400px; margin: 100px auto; }
            .login-card { border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
            .form-control:focus { border-color: #0d6efd; box-shadow: 0 0 0 0.2rem rgba(13, 110, 253, 0.25); }
        </style>
    </head>
    <body>
        <div class="container login-container">
            <div class="card login-card">
                <div class="card-header bg-primary text-white text-center py-3">
                    <h4 class="mb-0">🔐 Вход в систему</h4>
                </div>
                <div class="card-body p-4">
                    <form method="POST">
                        <div class="mb-3">
                            <label for="username" class="form-label">Имя пользователя</label>
                            <input type="text" class="form-control" id="username" name="username" 
                                   placeholder="Введите имя пользователя" required autofocus>
                        </div>
                        <div class="mb-3">
                            <label for="password" class="form-label">Пароль</label>
                            <input type="password" class="form-control" id="password" name="password" 
                                   placeholder="Введите пароль" required>
                        </div>
                        <button type="submit" class="btn btn-primary w-100 btn-lg mt-3">
                            Войти
                        </button>
                    </form>
                    
                    ''' + alert_html + '''
                    
                </div>
                <div class="card-footer text-center text-muted py-3">
                    <small>Используйте: <strong>admin</strong> / <strong>admin123</strong></small>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    </body>
    </html>
    ''')

@auth_bp.route('/logout')
@login_required
def logout():
    username = current_user.username
    logout_user()
    flash(f'Пользователь {username} вышел из системы', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile')
@login_required
def profile():
    return f'''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Профиль</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    </head>
    <body class="bg-light">
        <div class="container mt-5">
            <div class="row justify-content-center">
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-header bg-primary text-white">
                            <h4 class="mb-0">👤 Профиль пользователя</h4>
                        </div>
                        <div class="card-body">
                            <h5 class="card-title">{current_user.username}</h5>
                            <p class="card-text"><strong>Email:</strong> {current_user.email}</p>
                            <p class="card-text"><strong>Роль:</strong> {"Администратор" if current_user.is_admin else "Пользователь"}</p>
                            <p class="card-text"><strong>Аккаунт создан:</strong> {current_user.created_at.strftime("%d.%m.%Y %H:%M")}</p>
                            
                            <div class="mt-4">
                                <a href="/admin/" class="btn btn-primary">Админ панель</a>
                                <a href="/auth/logout" class="btn btn-outline-secondary">Выйти</a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    '''
