from flask import Blueprint, flash, redirect, render_template, request, session, url_for
import os
from datetime import datetime
import pandas as pd

DATA_DIR = 'data'
LOG_COLUMNS = ['ID', '日期時間', '帳號', '姓名', '操作']

logs_bp = Blueprint('logs', __name__)

def read_logs():
    all_logs = []
    if not os.path.exists(DATA_DIR):
        return pd.DataFrame(columns=LOG_COLUMNS)
    
    for fname in os.listdir(DATA_DIR):
        if fname.endswith('_操作紀錄.xlsx'):
            fpath = os.path.join(DATA_DIR, fname)
            try:
                df = pd.read_excel(fpath)
                all_logs.append(df)
            except Exception as e:
                print(f"讀取 {fname} 失敗: {e}")
    if all_logs:
        return pd.concat(all_logs, ignore_index=True)
    else:
        return pd.DataFrame(columns=LOG_COLUMNS)

def write_log(account, name, action):
    now = datetime.now()
    date_str = now.strftime('%Y-%m-%d')
    time_str = now.strftime('%Y-%m-%d %H:%M:%S')
    daily_log_file = os.path.join(DATA_DIR, f'{date_str}_操作紀錄.xlsx')

    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    if os.path.exists(daily_log_file):
        df = pd.read_excel(daily_log_file)
    else:
        df = pd.DataFrame(columns=LOG_COLUMNS)

    max_id = df['ID'].max()
    new_id = int(max_id) + 1 if pd.notna(max_id) else 1
    new_log = {
        'ID': new_id,
        '日期時間': time_str,
        '帳號': account,
        '姓名': name,
        '操作': action
    }

    df = pd.concat([df, pd.DataFrame([new_log])], ignore_index=True)
    df.to_excel(daily_log_file, index=False)

@logs_bp.route('/logs', methods=['GET'])
def view_logs():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以查詢紀錄")
        return redirect(url_for("main.index"))

    df = read_logs()

    account = request.args.get('account', '').strip()
    name = request.args.get('name', '').strip()
    action = request.args.get('action', '').strip()
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()

    if account:
        df = df[df['帳號'].astype(str).str.contains(account, case=False, na=False)]

    if name:
        df = df[df['姓名'].astype(str).str.contains(name, case=False, na=False)]

    if action:
        df = df[df['操作'].astype(str).str.contains(action, case=False, na=False)]

    try:
        if start_date:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            df = df[pd.to_datetime(df['日期時間']) >= start_dt]
        if end_date:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            df = df[pd.to_datetime(df['日期時間']) <= end_dt]
    except Exception as e:
        print(f"日期篩選錯誤: {e}")

    if not start_date and not end_date:
        today = datetime.now().date()
        df = df[pd.to_datetime(df['日期時間']).dt.date == today]

    df = df.sort_values(by='日期時間', ascending=False)

    logs = df.to_dict(orient='records')
    return render_template('logs.html', logs=logs)
