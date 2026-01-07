"""
Упрощенный сервис для работы с Битрикс24
"""
import requests
import json
from datetime import datetime
import os

class Bitrix24SimpleService:
    def __init__(self, webhook_url=None):
        # Получаем URL из параметра или переменных окружения
        self.webhook_url = webhook_url or os.environ.get('BITRIX24_WEBHOOK_URL')
        if not self.webhook_url:
            print("⚠️  BITRIX24_WEBHOOK_URL не настроен")
            self.webhook_url = None
    
    def is_configured(self):
        """Проверка настройки сервиса"""
        return bool(self.webhook_url)
    
    def send_order(self, order):
        """Отправка одного заказа в Битрикс"""
        if not self.webhook_url:
            return False, "BITRIX24_WEBHOOK_URL не настроен в .env"
        
        try:
            # Подготовка данных для сделки
            deal_data = {
                'TITLE': f"Заказ {order.order_number}",
                'TYPE_ID': 'SALE',
                'STAGE_ID': 'NEW',
                'CURRENCY_ID': order.currency or 'RUB',
                'OPPORTUNITY': float(order.total_amount),
                'COMMENTS': self._prepare_comments(order),
                'SOURCE_DESCRIPTION': f"Платформа: {order.platform}",
                'UF_CRM_ORDER_NUMBER': order.order_number,
            }
            
            # Отправка запроса
            response = requests.post(
                f"{self.webhook_url}/crm.deal.add",
                json={'fields': deal_data},
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if 'result' in result:
                    deal_id = result['result']
                    return True, f"Создана сделка #{deal_id}"
                else:
                    error = result.get('error_description', 'Неизвестная ошибка')
                    return False, f"API ошибка: {error}"
            else:
                return False, f"HTTP ошибка: {response.status_code}"
                
        except requests.exceptions.RequestException as e:
            return False, f"Ошибка сети: {str(e)}"
        except Exception as e:
            return False, f"Неожиданная ошибка: {str(e)}"
    
    def send_orders_batch(self, orders):
        """Массовая отправка заказов"""
        if not self.webhook_url:
            return {'success': 0, 'failed': len(orders), 'errors': ['BITRIX24_WEBHOOK_URL не настроен']}
        
        results = {
            'success': 0,
            'failed': 0,
            'errors': []
        }
        
        for order in orders:
            if order.bitrix_sent:
                results['errors'].append(f"{order.order_number}: Уже отправлен")
                continue
            
            success, message = self.send_order(order)
            
            if success:
                results['success'] += 1
                # Обновляем заказ
                from app import db
                order.bitrix_deal_id = message.split('#')[-1] if '#' in message else None
                order.bitrix_sent = True
                order.bitrix_sent_at = datetime.now()
                order.bitrix_error = None
                order.status = 'sent_to_bitrix'
            else:
                results['failed'] += 1
                order.bitrix_error = message
                order.bitrix_attempts = (order.bitrix_attempts or 0) + 1
                order.bitrix_last_attempt = datetime.now()
                results['errors'].append(f"{order.order_number}: {message}")
        
        # Сохраняем изменения
        from app import db
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            results['errors'].append(f"Ошибка сохранения: {str(e)}")
        
        return results
    
    def _prepare_comments(self, order):
        """Подготовка комментария"""
        parts = []
        parts.append(f"Заказ: {order.order_number}")
        parts.append(f"Платформа: {order.platform}")
        parts.append(f"Клиент: {order.customer_name}")
        
        if order.customer_phone:
            parts.append(f"Телефон: {order.customer_phone}")
        if order.customer_email:
            parts.append(f"Email: {order.customer_email}")
        
        parts.append(f"Сумма: {order.total_amount} {order.currency or 'RUB'}")
        
        return "\\n".join(parts)
