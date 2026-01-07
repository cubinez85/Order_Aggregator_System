"""
Админка Order Aggregator - с кнопками отправки в Битрикс
"""
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from flask_admin.actions import ActionsMixin
from flask import redirect, url_for, flash, request
from app import db
import traceback
from datetime import datetime

# Создаем admin
admin = Admin(
    name="Order Aggregator",
    template_mode="bootstrap3",
    url="/admin"
)

def send_order_to_bitrix(order):
    """Функция отправки одного заказа в Битрикс"""
    from app.services.bitrix24_simple import Bitrix24SimpleService
    
    bitrix_service = Bitrix24SimpleService()
    
    if not bitrix_service.is_configured():
        return False, "BITRIX24_WEBHOOK_URL не настроен"
    
    try:
        success, message = bitrix_service.send_order(order)
        
        if success:
            # Обновляем заказ
            order.bitrix_deal_id = message.split('#')[-1] if '#' in message else None
            order.bitrix_sent = True
            order.bitrix_sent_at = datetime.now()
            order.bitrix_error = None
            order.status = 'sent_to_bitrix'
            return True, f"Успешно: {message}"
        else:
            order.bitrix_error = message
            order.bitrix_attempts = (order.bitrix_attempts or 0) + 1
            order.bitrix_last_attempt = datetime.now()
            return False, f"Ошибка: {message}"
            
    except Exception as e:
        error_msg = f"Исключение при отправке: {str(e)}"
        order.bitrix_error = error_msg
        order.bitrix_attempts = (order.bitrix_attempts or 0) + 1
        order.bitrix_last_attempt = datetime.now()
        return False, error_msg

# Кастомные View
class UserView(ModelView):
    column_list = ["id", "username", "email", "is_admin", "created_at"]
    column_searchable_list = ["username", "email"]
    can_create = False
    can_delete = False

class OrderView(ModelView, ActionsMixin):
    column_list = ["id", "order_number", "platform", "customer_name", "total_amount", 
                   "status", "order_date", "bitrix_sent", "bitrix_deal_id", "actions"]
    column_searchable_list = ["order_number", "customer_name", "platform", "customer_email"]
    column_filters = ["platform", "status", "bitrix_sent"]
    page_size = 50

    column_labels = {
        "order_number": "Номер заказа",
        "platform": "Платформа",  # Исправлена кодировка
        "customer_name": "Клиент",
        "total_amount": "Сумма",
        "status": "Статус",
        "order_date": "Дата",
        "bitrix_sent": "Отправлен в Битрикс",
        "bitrix_deal_id": "ID сделки",
        "actions": "Действия"
    }

    # Форматируем колонку действий
    def _format_actions(self, context, model, name):
        if model.bitrix_sent:
            if model.bitrix_deal_id:
                return f'<span class="badge bg-success">Отправлен #{model.bitrix_deal_id}</span>'
            else:
                return '<span class="badge bg-success">Отправлен</span>'
        else:
            url = url_for('.send_to_bitrix_view', id=model.id)
            confirm_msg = f"Отправить заказ {model.order_number} в Битрикс?"
            return f'''<a href="{url}" class="btn btn-sm btn-primary" onclick="return confirm('{confirm_msg}')">
                      <i class="glyphicon glyphicon-send"></i> Отправить
                   </a>'''

    column_formatters = {
        'actions': _format_actions
    }

    # Действие для массовой отправки
    @action('send_to_bitrix', 'Отправить в Битрикс', 'Отправить выбранные заказы в Битрикс24?')
    def action_send_to_bitrix(self, ids):
        """Действие для отправки выбранных заказов в Битрикс"""
        from app.models import Order
        
        try:
            # Получаем выбранные заказы
            orders = Order.query.filter(Order.id.in_(ids)).all()
            
            results = {
                'success': 0,
                'failed': 0,
                'messages': []
            }
            
            for order in orders:
                if order.bitrix_sent:
                    results['messages'].append(f"{order.order_number}: Уже отправлен ранее")
                    results['failed'] += 1
                    continue
                
                success, message = send_order_to_bitrix(order)
                
                if success:
                    results['success'] += 1
                    results['messages'].append(f"✓ {order.order_number}: {message}")
                else:
                    results['failed'] += 1
                    results['messages'].append(f"✗ {order.order_number}: {message}")
            
            # Сохраняем изменения
            db.session.commit()
            
            # Логируем результат
            try:
                from app.models import Log
                log_entry = Log(
                    timestamp=datetime.utcnow(),
                    source='admin',
                    event_type='bitrix_batch_send',
                    level='info',
                    message=f"Массовая отправка: {results['success']} успешно, {results['failed']} с ошибками",
                    details={
                        'success_count': results['success'],
                        'failed_count': results['failed'],
                        'order_ids': ids
                    }
                )
                db.session.add(log_entry)
                db.session.commit()
            except:
                pass
            
            # Показываем результаты
            success_msg = f"Отправлено в Битрикс: {results['success']} успешно"
            if results['failed'] > 0:
                success_msg += f", {results['failed']} с ошибками"
            
            flash(success_msg, 'success' if results['failed'] == 0 else 'warning')
            
            # Показываем первые 5 сообщений
            for msg in results['messages'][:5]:
                flash_class = 'info' if '✓' in msg or 'Уже отправлен' in msg else 'error'
                flash(msg, flash_class)
            
            if len(results['messages']) > 5:
                flash(f"... и еще {len(results['messages']) - 5} сообщений", 'info')
                
        except Exception as e:
            flash(f"Ошибка при обработке: {str(e)}", 'error')
            db.session.rollback()
        
        return redirect(request.referrer or url_for('admin.index'))

def init_admin(app):
    """Инициализация админки"""
    admin.init_app(app)

    # Импортируем модели ВНУТРИ функции
    from app.models import User, Order, Log

    # Импортируем LogView
    from .logs import LogView

    # Создаем кастомный OrderView с дополнительными маршрутами
    class CustomOrderView(OrderView):
        
        @app.route('/admin/order/send_to_bitrix/<int:id>')
        def send_to_bitrix_view(id):
            """Обработчик для кнопки отправки одного заказа"""
            try:
                order = Order.query.get_or_404(id)
                
                if order.bitrix_sent:
                    flash(f"Заказ {order.order_number} уже был отправлен в Битрикс", 'warning')
                    return redirect(request.referrer or url_for('admin.index'))
                
                success, message = send_order_to_bitrix(order)
                
                if success:
                    db.session.commit()
                    
                    # Логируем успех
                    try:
                        log_entry = Log(
                            timestamp=datetime.utcnow(),
                            source='admin',
                            event_type='bitrix_send',
                            level='success',
                            message=f"Заказ {order.order_number} отправлен в Битрикс",
                            details={
                                'deal_id': order.bitrix_deal_id,
                                'order_id': order.id,
                                'order_number': order.order_number
                            },
                            order_id=order.id
                        )
                        db.session.add(log_entry)
                        db.session.commit()
                    except:
                        pass
                    
                    flash(f"✓ Заказ {order.order_number} успешно отправлен в Битрикс", 'success')
                else:
                    db.session.commit()
                    
                    # Логируем ошибку
                    try:
                        log_entry = Log(
                            timestamp=datetime.utcnow(),
                            source='admin',
                            event_type='bitrix_send',
                            level='error',
                            message=f"Ошибка отправки заказа {order.order_number}",
                            details={
                                'error': message,
                                'order_id': order.id,
                                'order_number': order.order_number
                            },
                            order_id=order.id
                        )
                        db.session.add(log_entry)
                        db.session.commit()
                    except:
                        pass
                    
                    flash(f"✗ Ошибка отправки заказа {order.order_number}: {message}", 'error')
                    
            except Exception as e:
                flash(f"✗ Ошибка: {str(e)}", 'error')
                db.session.rollback()
            
            return redirect(request.referrer or url_for('admin.index'))

    # Добавляем View
    admin.add_view(UserView(User, db.session, name="Пользователи", endpoint="admin_user"))
    admin.add_view(CustomOrderView(Order, db.session, name="Заказы", endpoint="admin_order"))
    admin.add_view(LogView(Log, db.session, name="Логи", endpoint="admin_logs"))

    return admin
