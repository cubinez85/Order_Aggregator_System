from flask import Blueprint, jsonify, request
from flask_login import login_required
from app import db
from app.models import Order, Log
from datetime import datetime

bp = Blueprint('api', __name__)

@bp.route('/health')
def health_check():
    """Проверка работоспособности API"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.utcnow().isoformat(),
        'service': 'order-aggregator'
    })

@bp.route('/orders', methods=['GET'])
@login_required
def get_orders():
    """Получение списка заказов (API)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    
    orders = Order.query.order_by(
        Order.processed_at.desc()
    ).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'orders': [{
            'id': o.id,
            'order_number': o.order_number,
            'platform': o.platform,
            'customer_name': o.customer_name,
            'total_amount': o.total_amount,
            'status': o.status,
            'order_date': o.order_date.isoformat() if o.order_date else None,
            'processed_at': o.processed_at.isoformat() if o.processed_at else None
        } for o in orders.items],
        'total': orders.total,
        'pages': orders.pages,
        'current_page': orders.page
    })

@bp.route('/logs', methods=['GET'])
@login_required
def get_logs():
    """Получение логов (API)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)
    level = request.args.get('level')
    
    query = Log.query
    
    if level:
        query = query.filter_by(level=level)
    
    logs = query.order_by(
        Log.timestamp.desc()
    ).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'logs': [{
            'id': l.id,
            'timestamp': l.timestamp.isoformat() if l.timestamp else None,
            'source': l.source,
            'event_type': l.event_type,
            'level': l.level,
            'message': l.message
        } for l in logs.items],
        'total': logs.total,
        'pages': logs.pages,
        'current_page': logs.page
    })
