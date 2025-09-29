import sys
import os
import json
from flask import Flask, Blueprint, render_template, redirect, url_for, session

# ====== 匯入藍圖 ======
from auth import auth_bp
from users import users_bp
from logs import logs_bp
from purchase import purchase_bp
from stock import stock_bp
from classification import classification_bp
from sales import sales_bp
from company_Info import company_info_bp
from manufacturer_Info import manufacturer_info_bp
from supplier import supplier_bp
from report import report_bp
from marquee import marquee_bp
from systemback import systemback_bp
from init_data import initialize_all

# ====== 資源路徑函數 (支援開發模式與打包模式) ======
def resource_path(relative_path):
    """取得資源的正確路徑（支援 exe 與原始碼模式）"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# ====== 基本資料夾設定 ======
DATA_DIR = resource_path('data')
LOG_FILE = os.path.join(DATA_DIR, '操作紀錄.xlsx')
LOG_COLUMNS = ['ID', '日期時間', '帳號', '姓名', '操作']

# ====== 初始化 Flask App ======
template_folder = resource_path("templates")
static_folder = resource_path("static")
app = Flask(__name__, template_folder=template_folder, static_folder=static_folder)
app.secret_key = 'your_secret_key'  # session 使用的密鑰

# ====== 初始化資料 ======
initialize_all()

# ================== Main Routes ==================
main_bp = Blueprint('main', __name__)
MARQUEE_FILE = os.path.join(DATA_DIR, "marquee.json")

def get_marquee_messages():
    try:
        with open(MARQUEE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []

@main_bp.route('/')
def index():
    marquee_messages = get_marquee_messages()

    if 'account' in session:
        return render_template('dashboard.html', marquee_messages=marquee_messages)
    else:
        return redirect(url_for('auth.login'))

@main_bp.route('/admin')
def admin_page():
    return render_template('admin/admin.html')

@main_bp.route("/privacy")
def privacy():
    return render_template("privacy.html")

@main_bp.route("/terms")
def terms():
    return render_template("terms.html")

@app.context_processor
def inject_marquee_messages():
    return dict(marquee_messages=get_marquee_messages())

# ====== 註冊 Blueprint ======
app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(users_bp, url_prefix='/users')
app.register_blueprint(main_bp)  # ← 合併後依然註冊
app.register_blueprint(logs_bp)
app.register_blueprint(purchase_bp)
app.register_blueprint(stock_bp)
app.register_blueprint(classification_bp)
app.register_blueprint(sales_bp)
app.register_blueprint(company_info_bp)
app.register_blueprint(manufacturer_info_bp)
app.register_blueprint(supplier_bp)
app.register_blueprint(report_bp)
app.register_blueprint(marquee_bp)
app.register_blueprint(systemback_bp)

# ====== 主程式入口 ======
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
