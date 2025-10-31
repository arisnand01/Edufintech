
from flask import Flask, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta, time
import os, jwt, uuid, io, traceback
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import requests
from twilio.rest import Client
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

load_dotenv()
app = Flask(__name__, static_folder='../frontend-react/dist', static_url_path='/')
SECRET_KEY = os.getenv('SECRET_KEY', 'devsecret')
app.config['SECRET_KEY'] = SECRET_KEY
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///data.db')
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')
app.config['BACKUP_FOLDER'] = os.path.join(os.getcwd(), '..', 'backups')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['BACKUP_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.String(50), default='orang_tua')  # admin, bendahara, orang_tua, auditor
    password = db.Column(db.String(200), nullable=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20))  # income/expense
    amount = db.Column(db.Integer)
    category = db.Column(db.String(120))
    receipt = db.Column(db.String(300))
    status = db.Column(db.String(20), default='PENDING')  # PENDING, APPROVED, REJECTED, PAID
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    action = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Auth
def create_token(user):
    payload = {'sub': user.id, 'role': user.role, 'exp': datetime.utcnow() + timedelta(days=7)}
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

def decode_token(token):
    return jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])

def auth_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        token = None
        auth = request.headers.get('Authorization','')
        if auth.startswith('Bearer '): token = auth.split(' ')[1]
        if not token:
            return jsonify({'error':'token required'}),401
        try:
            payload = decode_token(token)
            user = User.query.get(payload['sub'])
            if not user:
                return jsonify({'error':'invalid user'}),401
            request.user = user
        except Exception as e:
            return jsonify({'error':'invalid token', 'msg':str(e)}),401
        return f(*args, **kwargs)
    return wrapper

def role_required(roles):
    from functools import wraps
    if isinstance(roles, str):
        allowed = [roles]
    else:
        allowed = roles
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            token = None
            auth = request.headers.get('Authorization','')
            if auth.startswith('Bearer '): token = auth.split(' ')[1]
            if not token:
                return jsonify({'error':'token required'}),401
            try:
                payload = decode_token(token)
                user = User.query.get(payload['sub'])
                if not user or user.role not in allowed:
                    return jsonify({'error':'forbidden','allowed':allowed}),403
                request.user = user
            except Exception as e:
                return jsonify({'error':'invalid token', 'msg':str(e)}),401
            return f(*args, **kwargs)
        return wrapper
    return decorator

# Routes
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json or {}
    username = data.get('username'); password = data.get('password'); role = data.get('role','orang_tua')
    if not username or not password:
        return jsonify({'error':'username & password required'}),400
    if User.query.filter_by(username=username).first():
        return jsonify({'error':'user exists'}),400
    hashed = generate_password_hash(password)
    u = User(username=username, password=hashed, role=role)
    db.session.add(u); db.session.commit()
    token = create_token(u)
    return jsonify({'token':token, 'role':u.role})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = data.get('username'); password = data.get('password')
    u = User.query.filter_by(username=username).first()
    if not u or not check_password_hash(u.password, password):
        return jsonify({'error':'invalid'}),401
    return jsonify({'token': create_token(u), 'role': u.role})

@app.route('/api/transactions', methods=['POST'])
@auth_required
def add_transaction():
    ttype = request.form.get('type')
    try:
        amount = int(request.form.get('amount') or 0)
    except:
        amount = 0
    category = request.form.get('category')
    receipt_file = request.files.get('receipt')
    filename = None
    if receipt_file:
        fn = secure_filename(receipt_file.filename)
        unique = f"{uuid.uuid4().hex}_{fn}"
        path = os.path.join(app.config['UPLOAD_FOLDER'], unique)
        receipt_file.save(path)
        filename = unique
    tx = Transaction(type=ttype, amount=amount, category=category, receipt=filename, status='PENDING')
    db.session.add(tx); db.session.commit()
    # log
    log = ActivityLog(user_id=request.user.id, action=f"Created transaction {tx.id} ({ttype} Rp{amount})")
    db.session.add(log); db.session.commit()
    return jsonify({'ok':True, 'tx_id': tx.id})

@app.route('/api/transactions/list')
@auth_required
def list_transactions():
    qs = Transaction.query.order_by(Transaction.created_at.desc()).limit(500).all()
    return jsonify([{'id':t.id,'type':t.type,'amount':t.amount,'category':t.category,'status':t.status,'created_at':t.created_at.strftime('%Y-%m-%d %H:%M')} for t in qs])

@app.route('/api/transactions/approve/<int:tx_id>', methods=['POST'])
@role_required(['admin','auditor'])
def approve_transaction(tx_id):
    tx = Transaction.query.get(tx_id)
    if not tx:
        return jsonify({'error':'not found'}),404
    tx.status = 'APPROVED'
    db.session.commit()
    log = ActivityLog(user_id=request.user.id, action=f"Approved transaction {tx.id}")
    db.session.add(log); db.session.commit()
    return jsonify({'ok':True})

@app.route('/api/transactions/reject/<int:tx_id>', methods=['POST'])
@role_required(['admin','auditor'])
def reject_transaction(tx_id):
    tx = Transaction.query.get(tx_id)
    if not tx:
        return jsonify({'error':'not found'}),404
    reason = request.json.get('reason') if request.json else None
    tx.status = 'REJECTED'
    db.session.commit()
    log = ActivityLog(user_id=request.user.id, action=f"Rejected transaction {tx.id} Reason:{reason or '-'}")
    db.session.add(log); db.session.commit()
    return jsonify({'ok':True})

# Export helpers
def generate_excel(transactions):
    df = pd.DataFrame(transactions)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Transactions')
    output.seek(0)
    return output

def generate_pdf(transactions):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    c.setFont('Helvetica', 12)
    y = height - 40
    c.drawString(40, y, "EduFintech - Laporan Transaksi")
    y -= 24
    for t in transactions:
        line = f"{t['created_at']} | {t['type']} | Rp {t['amount']} | {t['category']} | {t.get('status','')}"
        c.drawString(40, y, line)
        y -= 16
        if y < 60:
            c.showPage()
            c.setFont('Helvetica', 12)
            y = height - 40
    c.save()
    buffer.seek(0)
    return buffer

@app.route('/api/export/excel')
@role_required(['admin','bendahara','auditor'])
def export_excel():
    qs = Transaction.query.order_by(Transaction.created_at.desc()).all()
    txs = [{'created_at':t.created_at.strftime('%Y-%m-%d %H:%M'), 'type':t.type, 'amount':t.amount, 'category':t.category, 'status':t.status} for t in qs]
    output = generate_excel(txs)
    return send_file(output, download_name='transactions.xlsx', as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/export/pdf')
@role_required(['admin','bendahara','auditor'])
def export_pdf():
    qs = Transaction.query.order_by(Transaction.created_at.desc()).all()
    txs = [{'created_at':t.created_at.strftime('%Y-%m-%d %H:%M'), 'type':t.type, 'amount':t.amount, 'category':t.category, 'status':t.status} for t in qs]
    output = generate_pdf(txs)
    return send_file(output, download_name='transactions.pdf', as_attachment=True, mimetype='application/pdf')

# Backup & notifications
def send_backup_mail_and_whatsapp():
    try:
        qs = Transaction.query.order_by(Transaction.created_at.desc()).all()
        txs = [{'created_at':t.created_at.strftime('%Y-%m-%d %H:%M'), 'type':t.type, 'amount':t.amount, 'category':t.category, 'status':t.status} for t in qs]
        excel_io = generate_excel(txs)
        excel_io.seek(0)
        filename = f"backup_transactions_{datetime.utcnow().strftime('%Y%m%d%H%M')}.xlsx"
        path = os.path.join(app.config['BACKUP_FOLDER'], filename)
        with open(path, 'wb') as f:
            f.write(excel_io.read())
        # reset pointer and prepare upload
        excel_io.seek(0)

        # Mailgun send
        MAILGUN_API_KEY = os.getenv('MAILGUN_API_KEY')
        MAILGUN_DOMAIN = os.getenv('MAILGUN_DOMAIN')
        ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@example.com')
        result = {}
        if MAILGUN_API_KEY and MAILGUN_DOMAIN:
            files = [('attachment', (filename, excel_io.read()))]
            data = {
                'from': f'EduFintech Backup <backup@{MAILGUN_DOMAIN}>',
                'to': [ADMIN_EMAIL],
                'subject': 'EduFintech - Scheduled Backup',
                'text': 'This is an automated backup of transactions.'
            }
            resp = requests.post(f'https://api.mailgun.net/v3/{MAILGUN_DOMAIN}/messages', auth=('api', MAILGUN_API_KEY), data=data, files=files)
            result['mailgun_status'] = resp.status_code
            result['mailgun_text'] = resp.text
        else:
            result['mailgun'] = 'not configured'

        # Twilio WhatsApp notification
        TW_ACCOUNT = os.getenv('TWILIO_ACCOUNT_SID')
        TW_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
        TW_FROM = os.getenv('TWILIO_WHATSAPP_FROM')
        TO_WHATSAPP = os.getenv('ADMIN_WHATSAPP_TO')
        if TW_ACCOUNT and TW_TOKEN and TW_FROM and TO_WHATSAPP:
            client = Client(TW_ACCOUNT, TW_TOKEN)
            try:
                message = client.messages.create(
                    body=f"EduFintech: Backup sent to {ADMIN_EMAIL}. File: {filename}",
                    from_=TW_FROM,
                    to=TO_WHATSAPP
                )
                result['whatsapp'] = {'sid': message.sid, 'status': message.status}
            except Exception as e:
                result['whatsapp_error'] = str(e)
        else:
            result['whatsapp'] = 'not configured'

        print('Backup job result:', result)
        # log activity
        log = ActivityLog(user_id=0, action=f"Scheduled backup created {filename}")
        db.session.add(log); db.session.commit()
    except Exception as e:
        print('Backup job failed', traceback.format_exc())

@app.route('/api/backup/send', methods=['POST'])
@role_required(['admin','bendahara'])
def send_backup_manual():
    send_backup_mail_and_whatsapp()
    return jsonify({'ok':True})

# Midtrans integration (simple create charge using server key)
@app.route('/api/payments/create', methods=['POST'])
@auth_required
def create_payment():
    data = request.json or {}
    amount = int(data.get('amount') or 0)
    order_id = data.get('order_id') or f"order-{uuid.uuid4().hex[:8]}"
    # Midtrans Snap API (server side create transaction)
    MID_KEY = os.getenv('MIDTRANS_SERVER_KEY')
    if not MID_KEY:
        return jsonify({'error':'midtrans not configured'}), 500
    url = "https://api.sandbox.midtrans.com/v2/charge"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": "Basic " + (MID_KEY.encode('ascii').hex())  # placeholder; user must base64 encode server key in production
    }
    # NOTE: The header above is a placeholder—user should base64 encode server key. Here we'll send minimal payload for demonstration.
    payload = {
        "payment_type": "bank_transfer",
        "transaction_details": {"order_id": order_id, "gross_amount": amount},
        "bank_transfer": {"bank": "bca"}
    }
    try:
        resp = requests.post(url, json=payload, headers={"Content-Type":"application/json"}, auth=(MID_KEY, ''))
        return jsonify({'midtrans_status': resp.status_code, 'midtrans_response': resp.json()})
    except Exception as e:
        return jsonify({'error':'midtrans request failed', 'msg': str(e)}),500

# Serve frontend
@app.route('/')
def index():
    return app.send_static_file('index.html')

# Scheduler setup
def setup_scheduler():
    scheduler = BackgroundScheduler()
    # read backup times from env BACKUP_TIMES e.g. "02:00,12:00,18:00"
    times_env = os.getenv('BACKUP_TIMES', '02:00,12:00,18:00')
    times = [t.strip() for t in times_env.split(',') if t.strip()]
    for t in times:
        hh, mm = t.split(':')
        # schedule daily at hh:mm
        trigger = CronTrigger(hour=int(hh), minute=int(mm))
        scheduler.add_job(send_backup_mail_and_whatsapp, trigger)
    scheduler.start()
    print("Scheduler started with times:", times)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    setup_scheduler()
    app.run(host='0.0.0.0', port=5000)
