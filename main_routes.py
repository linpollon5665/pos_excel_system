from flask import Blueprint, render_template, redirect, url_for, session
import json
import os

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    print(session)

    if 'account' in session:
        # 嘗試讀取跑馬燈內容
        marquee_messages = []
        try:
            marquee_path = os.path.join('data', 'marquee.json')
            if os.path.exists(marquee_path):
                with open(marquee_path, 'r', encoding='utf-8') as f:
                    marquee_messages = json.load(f)
        except Exception as e:
            print("讀取 marquee.json 發生錯誤：", e)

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
