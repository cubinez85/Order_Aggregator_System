#!/usr/bin/env python3
"""
Финальный простой email checker - работает без сложных импортов
"""
import os
import sys
import time
import traceback
import imaplib
import email
import json
import hashlib
from email.header import decode_header
from datetime import datetime
from dotenv import load_dotenv

# Загружаем .env
load_dotenv()

def log(msg):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {msg}")
    sys.stdout.flush()

class SimpleEmailChecker:
    def __init__(self):
        self.processed_file = '/var/www/order_aggregator/input_files/processed_emails.json'
        self.processed_emails = self.load_processed()

        # Настройки из .env
        self.mail_server = os.getenv('MAIL_SERVER', '95.174.94.246')
        self.mail_user = os.getenv('MAIL_DEFAULT_SENDER', 'cubinez85@cubinez.ru')
        self.mail_password = os.getenv('MAIL_PASSWORD', '')

        log(f"📧 Сервер: {self.mail_server}")
        log(f"📧 Пользователь: {self.mail_user}")
        if self.mail_password:
            log(f"🔐 Пароль: {'*' * len(self.mail_password)}")
        else:
            log("❌ ОШИБКА: Пароль не найден! Проверьте .env файл")

        # Папки
        self.pending_dir = '/var/www/order_aggregator/input_files/pending'
        self.processed_dir = '/var/www/order_aggregator/input_files/processed'
        self.failed_dir = '/var/www/order_aggregator/input_files/failed'
        
        # Создаем папки
        os.makedirs(self.pending_dir, exist_ok=True)
        os.makedirs(self.processed_dir, exist_ok=True)
        os.makedirs(self.failed_dir, exist_ok=True)

    def load_processed(self):
        if os.path.exists(self.processed_file):
            try:
                with open(self.processed_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_processed(self):
        try:
            with open(self.processed_file, 'w') as f:
                json.dump(self.processed_emails, f, indent=2)
        except Exception as e:
            log(f"❌ Ошибка сохранения processed emails: {e}")

    def move_file(self, filepath, destination_dir, filename):
        """Перемещает файл в указанную папку"""
        try:
            dest_path = os.path.join(destination_dir, filename)
            os.rename(filepath, dest_path)
            return True
        except Exception as e:
            log(f"   ⚠️  Ошибка перемещения файла: {e}")
            return False

    def process_csv_file(self, filepath):
        """Обработка CSV файла"""
        try:
            log(f"   📊 Чтение CSV файла...")
            import pandas as pd
            from app import create_app, db
            from app.models import Order
            
            # Пробуем разные разделители и кодировки
            try:
                df = pd.read_csv(filepath, encoding='utf-8-sig')  # utf-8-sig для BOM
            except:
                try:
                    df = pd.read_csv(filepath, encoding='utf-8-sig', sep=';')
                except Exception as e:
                    return {'success': False, 'error': f'Ошибка чтения CSV: {e}'}
            
            log(f"   📊 Прочитано строк: {len(df)}")
            
            if len(df) == 0:
                return {'success': False, 'error': 'Файл пуст'}
            
            # Показываем доступные колонки для отладки
            log(f"   📋 Колонки в файле: {list(df.columns)}")
            
            # Создаем Flask контекст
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
                        
                        # Поиск суммы (используем total_amount из модели)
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
                            log(f"   ⚠️  Строка {index}: пропущена - нет номера заказа или клиента")
                            log(f"   📍 Данные строки: {dict(row)}")
                            continue
                        
                        # Проверяем, существует ли уже такой заказ
                        existing = Order.query.filter_by(order_number=order_number).first()
                        if existing:
                            log(f"   ⚠️  Заказ {order_number} уже существует, пропускаем")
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
                        
                        # Опционально: дополнительные поля из CSV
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
                                    log(f"   ⏰ Ошибка парсинга даты: {date_error}")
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
                        
                        # Сохраняем сырые данные для отладки
                        try:
                            order.raw_data = row.to_dict()
                        except:
                            pass
                        
                        db.session.add(order)
                        orders_added += 1
                        
                        log(f"   ✅ Добавлен заказ: {order_number} - {customer_name}")
                        
                        if orders_added % 10 == 0:  # Коммитим каждые 10 записей
                            db.session.commit()
                            log(f"   💾 Промежуточное сохранение: {orders_added} заказов...")
                            
                    except Exception as row_error:
                        log(f"   ⚠️  Ошибка в строке {index}: {row_error}")
                        traceback.print_exc()
                        continue
                
                # Финальный коммит
                if orders_added > 0:
                    db.session.commit()
                    log(f"   💾 Финальное сохранение: {orders_added} заказов")
                else:
                    log(f"   ℹ️  Нет новых заказов для сохранения")
            
            return {'success': True, 'orders_count': orders_added}
            
        except ImportError as e:
            return {'success': False, 'error': f'Ошибка импорта: {str(e)}'}
        except Exception as e:
            return {'success': False, 'error': f'Ошибка обработки CSV: {str(e)}'}

    def check_emails_once(self):
        """Одна проверка почты"""
        try:
            if not self.mail_password:
                log("❌ Не могу проверить почту: пароль не указан")
                return False

            log("🔌 Подключаюсь к почтовому серверу...")

            # Подключаемся
            mail = imaplib.IMAP4_SSL(self.mail_server, 993, timeout=30)
            log("   ✅ Подключение установлено")

            # Аутентифицируемся
            mail.login(self.mail_user, self.mail_password)
            log("   🔐 Аутентификация успешна")

            # Выбираем INBOX
            mail.select('INBOX')
            log("   📬 INBOX выбран")

            # Ищем все письма
            status, messages = mail.search(None, 'ALL')

            if status == 'OK' and messages[0]:
                email_ids = messages[0].split()
                log(f"📭 Всего писем в ящике: {len(email_ids)}")

                new_emails_found = 0

                for e_id in email_ids:
                    email_id_str = e_id.decode()

                    try:
                        # Не помечаем как прочитанное
                        status, msg_data = mail.fetch(e_id, '(BODY.PEEK[])')

                        if status == 'OK':
                            msg = email.message_from_bytes(msg_data[0][1])

                            # Создаем хэш письма
                            email_hash = hashlib.md5(
                                f"{email_id_str}_{msg.get('Message-ID', '')}_{msg.get('Date', '')}".encode()
                            ).hexdigest()

                            # Пропускаем уже обработанные
                            if email_hash in self.processed_emails:
                                continue

                            # Получаем тему
                            subject, encoding = decode_header(msg.get('Subject', ''))[0]
                            if isinstance(subject, bytes):
                                subject = subject.decode(encoding or 'utf-8')

                            # Ищем вложения
                            attachments = []
                            for part in msg.walk():
                                filename = part.get_filename()
                                if filename:
                                    filename, encoding = decode_header(filename)[0]
                                    if isinstance(filename, bytes):
                                        filename = filename.decode(encoding or 'utf-8')

                                    if filename.lower().endswith(('.csv', '.xlsx', '.xls')):
                                        # Сохраняем файл
                                        os.makedirs(self.pending_dir, exist_ok=True)

                                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                                        safe_filename = f"{timestamp}_{email_id_str}_{filename}"
                                        filepath = os.path.join(self.pending_dir, safe_filename)

                                        with open(filepath, 'wb') as f:
                                            f.write(part.get_payload(decode=True))

                                        log(f"💾 Сохранен файл: {filename}")
                                        log(f"   📁 Путь: {filepath}")

                                        attachments.append({
                                            'filename': filename,
                                            'filepath': filepath
                                        })

                            if attachments:
                                new_emails_found += 1
                                log(f"📧 НОВОЕ ПИСЬМО: {subject[:50]}...")
                                log(f"   📎 Вложения: {[a['filename'] for a in attachments]}")

                                # Сохраняем как обработанное
                                self.processed_emails[email_hash] = {
                                    'id': email_id_str,
                                    'subject': subject,
                                    'date': msg.get('Date', ''),
                                    'processed_at': datetime.now().isoformat(),
                                    'attachments': [a['filename'] for a in attachments]
                                }

                    except Exception as e:
                        log(f"   ⚠️ Ошибка обработки письма {email_id_str}: {e}")

                if new_emails_found:
                    self.save_processed()
                    log(f"✅ Обработано новых писем: {new_emails_found}")
                else:
                    log("📭 Новых писем с вложениями не найдено")
            else:
                log("📭 В ящике нет писем")

            mail.logout()
            log("👋 Отключился от сервера")
            return True

        except imaplib.IMAP4.error as e:
            log(f"❌ Ошибка IMAP: {e}")
            return False
        except Exception as e:
            log(f"❌ Общая ошибка: {e}")
            traceback.print_exc()
            return False

    def process_saved_files(self):
        """Обработка сохраненных файлов"""
        if not os.path.exists(self.pending_dir):
            log(f"ℹ️  Папка pending не существует: {self.pending_dir}")
            return

        files = os.listdir(self.pending_dir)
        if not files:
            log(f"ℹ️  В папке pending нет файлов")
            return

        log(f"🔍 Найдено {len(files)} файлов в папке pending")

        for filename in files:
            filepath = os.path.join(self.pending_dir, filename)

            try:
                if filename.lower().endswith('.csv'):
                    log(f"📄 Обрабатываю CSV: {filename}")
                    
                    # Обрабатываем CSV
                    result = self.process_csv_file(filepath)
                    
                    if result.get('success'):
                        log(f"   ✅ Успешно обработано: {result.get('orders_count', 0)} заказов")
                        # Перемещаем в processed
                        if self.move_file(filepath, self.processed_dir, filename):
                            log(f"   📂 Файл перемещен в processed")
                    else:
                        log(f"   ❌ Ошибка: {result.get('error', 'Unknown error')}")
                        # Перемещаем в failed
                        if self.move_file(filepath, self.failed_dir, filename):
                            log(f"   📂 Файл перемещен в failed")

                elif filename.lower().endswith(('.xlsx', '.xls')):
                    log(f"📊 Обрабатываю Excel: {filename}")

                    try:
                        from app.excel_processor import process_excel_file

                        # Запускаем обработку
                        result = process_excel_file(filepath, email_info=None)

                        if result.get('success'):
                            log(f"   ✅ Успешно обработано: {result.get('orders_count', 0)} заказов")
                            # Перемещаем в processed
                            if self.move_file(filepath, self.processed_dir, filename):
                                log(f"   📂 Файл перемещен в processed")
                        else:
                            log(f"   ❌ Ошибка: {result.get('error', 'Unknown error')}")
                            # Перемещаем в failed
                            if self.move_file(filepath, self.failed_dir, filename):
                                log(f"   📂 Файл перемещен в failed")

                    except ImportError as e:
                        log(f"   ⚠️  Ошибка импорта: {str(e)}")
                        log(f"   📋 Установите модули: pip install pandas openpyxl")
                        if self.move_file(filepath, self.failed_dir, filename):
                            log(f"   📂 Файл перемещен в failed")

                    except Exception as e:
                        log(f"   ❌ Ошибка обработки Excel: {str(e)}")
                        traceback.print_exc()
                        if self.move_file(filepath, self.failed_dir, filename):
                            log(f"   📂 Файл перемещен в failed")

                else:
                    log(f"⚠️  Неподдерживаемый формат файла: {filename}")
                    if self.move_file(filepath, self.failed_dir, filename):
                        log(f"   📂 Файл перемещен в failed")

            except Exception as e:
                log(f"❌ Ошибка обработки файла {filename}: {e}")
                traceback.print_exc()
                try:
                    if os.path.exists(filepath):
                        if self.move_file(filepath, self.failed_dir, filename):
                            log(f"   📂 Файл перемещен в failed")
                except:
                    pass

    def run(self):
        """Основной цикл"""
        log("🚀 SIMPLE EMAIL CHECKER ЗАПУЩЕН!")
        log("=" * 50)

        check_interval = 60  # 1 минута для теста

        while True:
            try:
                log(f"\n🔄 Начинаю проверку...")
                success = self.check_emails_once()

                # Всегда обрабатываем сохраненные файлы
                self.process_saved_files()
                
                if success:
                    log(f"✅ Проверка почты завершена")
                else:
                    log(f"⚠️  Проверка почты завершена с ошибками")

                log(f"⏰ Следующая проверка через {check_interval} секунд")

                # Ждем
                for i in range(check_interval):
                    time.sleep(1)

            except KeyboardInterrupt:
                log("\n🛑 Остановлено пользователем")
                break
            except Exception as e:
                log(f"💀 Критическая ошибка в основном цикле: {e}")
                traceback.print_exc()
                time.sleep(60)

def main():
    checker = SimpleEmailChecker()
    checker.run()

if __name__ == "__main__":
    main()
