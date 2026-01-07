from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from app import db
from app.models import User, Order

admin = Admin(name='Admin', template_mode='bootstrap3')

def init_admin(app):
    admin.init_app(app)
    
    class UserView(ModelView):
        column_list = ['id', 'username', 'email', 'is_admin']
    
    class OrderView(ModelView):
        column_list = ['id', 'order_number', 'platform', 'customer_name', 'total_amount']
        column_searchable_list = ['order_number', 'customer_name']
    
    admin.add_view(UserView(User, db.session, name='Users'))
    admin.add_view(OrderView(Order, db.session, name='Orders'))
    
    return admin
