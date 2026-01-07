"""
Log model for system events
"""
from datetime import datetime
from app import db

class Log(db.Model):
    __tablename__ = 'logs'

    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    source = db.Column(db.String(100), nullable=False)  # 'admin', 'api', 'parser', etc.
    event_type = db.Column(db.String(50), nullable=False)  # 'bitrix_send', 'order_import', etc.
    level = db.Column(db.String(20), nullable=False)  # 'info', 'warning', 'error', 'success'
    message = db.Column(db.Text, nullable=False)
    details = db.Column(db.JSON, nullable=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=True)

    # Relationship
    order = db.relationship('Order', backref=db.backref('logs', lazy=True))

    def __repr__(self):
        return f'<Log {self.id} [{self.level}] {self.source}.{self.event_type}>'

    def to_dict(self):
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'source': self.source,
            'event_type': self.event_type,
            'level': self.level,
            'message': self.message,
            'details': self.details,
            'order_id': self.order_id
        }
