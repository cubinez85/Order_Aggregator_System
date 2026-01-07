# app/excel_processor.py
import os
import pandas as pd
from datetime import datetime
import traceback

def process_excel_file(filepath, email_info=None):
    """Обработка Excel файла с заказами"""
    try:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 🔍 Обработка Excel файла: {filepath}")

        # Проверяем существование файла
        if not os.path.exists(filepath):
            print(f"❌ Файл не найден: {filepath}")
            return {'success': False, 'error': 'File not found'}

        # Читаем Excel файл
        try:
            df = pd.read_excel(filepath, engine='openpyxl')
        except Exception as e:
            print(f"❌ Ошибка чтения Excel: {e}")
            return {'success': False, 'error': f'Excel read error: {e}'}

        print(f"📊 Прочитано строк: {len(df)}")
        print(f"📋 Колонки: {list(df.columns)}")

        # Создаем Flask контекст для работы с БД
        from app import create_app, db
        from app.models import Order
        
        app = create_app('production')
        orders_added = 0
        
        with app.app_context():
            for index, row in df.iterrows():
                try:
                    # Получаем основные данные
                    order_number = None
                    customer_name = None
                    platform = None
                    total_amount = 0.0
                    
                    # Поиск номера заказа
                    for col in ['Номер заказа', 'Order Number', 'order_number', 'OrderNumber', 'Номер']:
                        if col in row and pd.notna(row[col]):
                            order_number = str(row[col]).strip()
                            break
                    
                    # Поиск имени клиента
                    for col in ['Клиент', 'Customer', 'client', 'customer_name', 'Customer Name', 'Имя клиента']:
                        if col in row and pd.notna(row[col]):
                            customer_name = str(row[col]).strip()
                            break
                    
                    # Поиск платформы
                    for col in ['Платформа', 'Platform', 'platform', 'source', 'Источник']:
                        if col in row and pd.notna(row[col]):
                            platform = str(row[col]).strip()
                            break
                    
                    # Поиск суммы
                    for col in ['Сумма заказа', 'Сумма', 'Amount', 'amount', 'total', 'Sum', 'Total Amount', 'Итого']:
                        if col in row and pd.notna(row[col]):
                            try:
                                amount_str = str(row[col]).replace(',', '.').strip()
                                total_amount = float(amount_str)
                            except:
                                total_amount = 0.0
                            break
                    
                    # Если не нашли обязательные поля
                    if not order_number or not customer_name:
                        print(f"   ⚠️  Строка {index}: пропущена - нет номера заказа или клиента")
                        continue
                    
                    # Проверяем, существует ли уже такой заказ
                    existing = Order.query.filter_by(order_number=order_number).first()
                    if existing:
                        print(f"   ⚠️  Заказ {order_number} уже существует, пропускаем")
                        continue
                    
                    # Создаем новый заказ с правильными полями модели Order
                    order = Order(
                        order_number=order_number,
                        platform=platform or 'Не указано',
                        customer_name=customer_name,
                        total_amount=total_amount or 0.0,
                        status='new',
                        currency='RUB'
                    )
                    
                    # Дополнительные поля
                    # Дата заказа
                    for date_col in ['Дата заказа', 'Order Date', 'Дата', 'Date']:
                        if date_col in row and pd.notna(row[date_col]):
                            try:
                                date_str = str(row[date_col]).strip()
                                if ' ' in date_str:
                                    order.order_date = datetime.strptime(date_str, '%Y-%m-%d %H:%M')
                                else:
                                    order.order_date = datetime.strptime(date_str, '%Y-%m-%d')
                            except Exception as date_error:
                                print(f"   ⏰ Ошибка парсинга даты: {date_error}")
                            break
                    
                    # Телефон
                    for phone_col in ['Телефон', 'Phone', 'Телефон клиента', 'Номер телефона']:
                        if phone_col in row and pd.notna(row[phone_col]):
                            order.customer_phone = str(row[phone_col]).strip()
                            break
                    
                    # Email
                    for email_col in ['Email', 'E-mail', 'Почта', 'Email клиента']:
                        if email_col in row and pd.notna(row[email_col]):
                            order.customer_email = str(row[email_col]).strip()
                            break
                    
                    # Адрес доставки
                    for addr_col in ['Адрес доставки', 'Адрес', 'Delivery Address', 'Address']:
                        if addr_col in row and pd.notna(row[addr_col]):
                            order.delivery_address = str(row[addr_col]).strip()
                            break
                    
                    # Статус
                    for status_col in ['Статус', 'Status', 'Статус заказа']:
                        if status_col in row and pd.notna(row[status_col]):
                            order.status = str(row[status_col]).strip()
                            break
                    
                    # Сохраняем сырые данные
                    try:
                        order.raw_data = row.to_dict()
                    except:
                        pass
                    
                    db.session.add(order)
                    orders_added += 1
                    
                    print(f"   ✅ Добавлен заказ: {order_number} - {customer_name}")
                    
                    if orders_added % 10 == 0:
                        db.session.commit()
                        print(f"   💾 Промежуточное сохранение: {orders_added} заказов...")
                        
                except Exception as row_error:
                    print(f"   ⚠️  Ошибка в строке {index}: {row_error}")
                    continue
            
            # Финальный коммит
            if orders_added > 0:
                db.session.commit()
                print(f"   💾 Финальное сохранение: {orders_added} заказов")
            else:
                print(f"   ℹ️  Нет новых заказов для сохранения")
        
        return {'success': True, 'orders_count': orders_added}
        
    except Exception as e:
        print(f"❌ Ошибка обработки Excel файла: {e}")
        traceback.print_exc()
        return {'success': False, 'error': str(e)}
