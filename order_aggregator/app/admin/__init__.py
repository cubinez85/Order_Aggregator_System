"""
Простая рабочая админка с аутентификацией
"""
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from flask import redirect, url_for, flash, request, Markup
from flask_login import current_user
from app import db
from datetime import datetime
from wtforms import validators

admin = Admin(name='Order Aggregator', template_mode='bootstrap3')

def send_order_to_bitrix(order):
    """Отправка заказа в Битрикс24"""
    try:
        from app.services.bitrix24_simple import Bitrix24SimpleService
        bitrix = Bitrix24SimpleService()
        
        if not bitrix.is_configured():
            return False, "BITRIX24_WEBHOOK_URL не настроен"
        
        success, message = bitrix.send_order(order)
        
        if success:
            order.bitrix_sent = True
            order.bitrix_sent_at = datetime.now()
            order.bitrix_deal_id = message.split('#')[-1] if '#' in message else None
            order.status = 'sent_to_bitrix'
            return True, message
        else:
            order.bitrix_error = message
            order.bitrix_attempts = (order.bitrix_attempts or 0) + 1
            order.bitrix_last_attempt = datetime.now()
            return False, message
    except Exception as e:
        return False, str(e)

class AuthModelView(ModelView):
    """Базовый класс с аутентификацией"""
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_admin
    
    def inaccessible_callback(self, name, **kwargs):
        flash('Требуется авторизация для доступа к этой странице', 'error')
        return redirect(url_for('auth.login'))

class UserView(AuthModelView):
    """Вью для пользователей"""
    column_list = ['id', 'username', 'email', 'is_admin', 'is_active', 'created_at']
    column_exclude_list = ['password_hash']
    can_create = True    # Разрешить создавать пользователей
    can_edit = True      # Разрешить редактировать
    can_delete = True    # Разрешить удалять
    
    # Какие поля можно редактировать
    form_columns = ['username', 'email', 'is_admin', 'is_active']
    
    # Форма для создания пользователя
    form_create_rules = ['username', 'email', 'is_admin', 'is_active']
    
    # Форма для редактирования пользователя
    form_edit_rules = ['email', 'is_admin', 'is_active']
    
    

class OrderView(AuthModelView):
    """Вью для заказов с кнопками отправки"""
    column_list = ['id', 'order_number', 'platform', 'customer_name', 
                   'total_amount', 'status', 'order_date', 'bitrix_sent', '_actions']
    
    column_labels = {
        'order_number': 'Номер заказа',
        'platform': 'Платформа',
        'customer_name': 'Клиент',
        'total_amount': 'Сумма',
        'status': 'Статус',
        'order_date': 'Дата',
        'bitrix_sent': 'Отправлен',
        '_actions': 'Действия'
    }
    
    column_searchable_list = ['order_number', 'customer_name', 'platform']
    column_filters = ['platform', 'status', 'bitrix_sent']
    page_size = 50
    
    # Форматируем колонку действий
    def _format_actions(self, context, model, name):
        if model.bitrix_sent:
            if model.bitrix_deal_id:
                return Markup(f'<span class="badge bg-success">#{model.bitrix_deal_id}</span>')
            return Markup('<span class="badge bg-success">✓</span>')
        else:
            url = url_for('send_order_view', id=model.id)
            return Markup(f'''
                <a href="{url}" 
                   class="btn btn-sm btn-primary" 
                   onclick="return confirm('Отправить заказ {model.order_number} в Битрикс?')">
                    📤 Отправить
                </a>
            ''')
    
    column_formatters = {
        '_actions': _format_actions
    }
    
    # Действие для массовой отправки
    from flask_admin.actions import action
    
    @action('send_to_bitrix', 'Отправить в Битрикс', 'Отправить выбранные заказы в Битрикс24?')
    def action_send_to_bitrix(self, ids):
        from app.models import Order
        
        try:
            orders = Order.query.filter(Order.id.in_(ids)).all()
            success_count = 0
            failed_count = 0
            
            for order in orders:
                if order.bitrix_sent:
                    flash(f'Заказ {order.order_number} уже отправлен', 'info')
                    continue
                    
                ok, msg = send_order_to_bitrix(order)
                if ok:
                    success_count += 1
                    flash(f'✓ Заказ {order.order_number} отправлен', 'success')
                else:
                    failed_count += 1
                    flash(f'✗ Заказ {order.order_number}: {msg}', 'error')
            
            db.session.commit()
            
            if success_count > 0 or failed_count > 0:
                flash(f'Итого: {success_count} отправлено, {failed_count} с ошибками', 
                      'success' if failed_count == 0 else 'warning')
                
        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')
            db.session.rollback()
        
        return redirect(request.referrer or url_for('admin.index'))

def init_admin(app):
    """Инициализация админки"""
    admin.init_app(app)
    
    # Импортируем модели
    from app.models.user import User
    from app.models.order import Order
    
    # Добавляем middleware для защиты главной страницы админки
    @app.before_request
    def protect_admin_index():
        # Если запрос к главной странице админки (/admin/)
        if request.path == '/admin/' or request.path == '/admin':
            # Проверяем аутентификацию
            if not current_user.is_authenticated or not current_user.is_admin:
                flash('Требуется авторизация для доступа к админ-панели', 'error')
                return redirect(url_for('auth.login'))
    
    # Добавляем маршрут для отправки одного заказа с проверкой аутентификации
    @app.route('/admin/send_order/<int:id>')
    def send_order_view(id):
        # Проверяем аутентификацию
        if not current_user.is_authenticated:
            flash('Требуется авторизация', 'error')
            return redirect(url_for('auth.login'))
        
        if not current_user.is_admin:
            flash('Доступ запрещен', 'error')
            return redirect(url_for('index'))
        
        from app.models import Order as OrderModel
        
        try:
            order = OrderModel.query.get_or_404(id)
            if order.bitrix_sent:
                flash(f'Заказ {order.order_number} уже отправлен', 'warning')
            else:
                success, message = send_order_to_bitrix(order)
                if success:
                    db.session.commit()
                    flash(f'✓ Заказ {order.order_number} отправлен в Битрикс', 'success')
                else:
                    flash(f'✗ Ошибка отправки {order.order_number}: {message}', 'error')
                        
        except Exception as e:
            flash(f'✗ Ошибка: {str(e)}', 'error')
            db.session.rollback()
        
        return redirect(request.referrer or url_for('admin.index'))
    
    # Добавляем вью
    admin.add_view(UserView(User, db.session, name='Пользователи'))
    admin.add_view(OrderView(Order, db.session, name='Заказы'))
    
    return admin
