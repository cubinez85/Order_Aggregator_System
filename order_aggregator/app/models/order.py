"""
Модель заказа
Обновлена для соответствия существующей структуре базы данных
"""
from datetime import datetime
from app import db
import json

class Order(db.Model):
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    platform = db.Column(db.String(50), nullable=False, index=True)
    source_type = db.Column(db.String(20))

    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime)

    total_amount = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(3), default='RUB')
    payment_method = db.Column(db.String(50))

    # Данные клиента
    customer_name = db.Column(db.String(200))
    customer_phone = db.Column(db.String(50))
    customer_email = db.Column(db.String(120))
    delivery_address = db.Column(db.Text)

    # Статус
    status = db.Column(db.String(50), default='pending', index=True)
    
    # Битрикс24 интеграция
    bitrix_deal_id = db.Column(db.String(100))
    bitrix_contact_id = db.Column(db.String(100))
    bitrix_sent = db.Column(db.Boolean, default=False, index=True)
    bitrix_sent_at = db.Column(db.DateTime)
    bitrix_error = db.Column(db.Text)
    bitrix_attempts = db.Column(db.Integer, default=0)
    bitrix_last_attempt = db.Column(db.DateTime)
    
    comments = db.Column(db.Text)

    # JSON данные
    raw_data = db.Column(db.JSON)
    items_json = db.Column(db.JSON)

    def __repr__(self):
        return f'<Order {self.order_number} from {self.platform}>'

    # Свойство для обратной совместимости с кодом, который ожидает order_id
    @property
    def order_id(self):
        return self.order_number

    # Свойство для получения items из items_json
    @property
    def items(self):
        if self.items_json:
            try:
                return json.dumps(self.items_json, ensure_ascii=False, indent=2)
            except:
                return str(self.items_json)
        return ''

    # Свойство для получения отформатированного адреса
    @property
    def customer_address(self):
        return self.delivery_address or ''
    
    # Свойства для статуса Битрикс
    @property
    def bitrix_status(self):
        """Текстовое представление статуса отправки в Битрикс"""
        if self.bitrix_sent:
            return 'sent'
        elif self.bitrix_error:
            return 'error'
        else:
            return 'pending'
    
    @property
    def can_send_to_bitrix(self):
        """Можно ли отправить в Битрикс"""
        return not self.bitrix_sent or (self.bitrix_error and self.bitrix_attempts < 3)
    
    def mark_bitrix_sent(self, deal_id=None, contact_id=None):
        """Пометить как отправленное в Битрикс"""
        self.bitrix_sent = True
        self.bitrix_sent_at = datetime.now()
        self.bitrix_error = None
        if deal_id:
            self.bitrix_deal_id = deal_id
        if contact_id:
            self.bitrix_contact_id = contact_id
        self.status = 'sent_to_bitrix'
    
    def mark_bitrix_error(self, error_message):
        """Пометить ошибку отправки в Битрикс"""
        self.bitrix_sent = False
        self.bitrix_error = error_message
        self.bitrix_attempts = (self.bitrix_attempts or 0) + 1
        self.bitrix_last_attempt = datetime.now()
        self.status = 'bitrix_error'
