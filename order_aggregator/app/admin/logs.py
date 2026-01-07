"""
View for logs in admin panel
"""
from flask_admin.contrib.sqla import ModelView

class LogView(ModelView):
    column_list = ["id", "timestamp", "source", "event_type", "level", "message", "order_id"]
    column_searchable_list = ["message", "source", "event_type"]
    column_filters = ["level", "source", "event_type"]
    page_size = 100
    can_create = False
    can_edit = False
    can_delete = True
    
    column_labels = {
        "timestamp": "Время",
        "source": "Источник",
        "event_type": "Тип события",
        "level": "Уровень",
        "message": "Сообщение",
        "order_id": "ID заказа"
    }
    
    # Форматируем сообщение для лучшего отображения
    def _format_message(self, context, model, name):
        short_msg = model.message[:100] + "..." if len(model.message) > 100 else model.message
        return f'<span title="{model.message}">{short_msg}</span>'
    
    column_formatters = {
        'message': _format_message
    }
