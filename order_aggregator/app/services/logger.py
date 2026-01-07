from app import db
from app.models import Log
from datetime import datetime

def log_to_db(source, event_type, level, message, details=None, order_id=None):
    """Запись лога в базу данных"""
    try:
        log_entry = Log(
            timestamp=datetime.utcnow(),
            source=source,
            event_type=event_type,
            level=level,
            message=message,
            details=details or {},
            order_id=order_id
        )
        db.session.add(log_entry)
        db.session.commit()
        return log_entry.id
    except Exception as e:
        # Fallback: запись в файл если БД недоступна
        try:
            with open('/var/www/order_aggregator/logs/fallback.log', 'a') as f:
                f.write(f"{datetime.utcnow().isoformat()} [{level.upper()}] {source}.{event_type}: {message}\n")
                if details:
                    f.write(f"  Details: {details}\n")
        except:
            pass
        return None
