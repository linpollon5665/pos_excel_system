from datetime import datetime
import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, session, url_for, flash

from logs import write_log

DATA_DIR = 'data'
USER_FILE = os.path.join(DATA_DIR, '使用者資料.xlsx')
USER_COLUMNS = ['ID', '姓名', '帳號', '密碼', '電話', '性別', '權限']

users_bp = Blueprint('users', __name__, template_folder='templates')

def ensure_user_file():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(USER_FILE):
        df = pd.DataFrame(columns=USER_COLUMNS)
        df.loc[0] = [1, '管理員', 'boss', '123456', '0900000000', '男', 'admin']
        df.to_excel(USER_FILE, index=False)

def read_users():
    ensure_user_file()
    return pd.read_excel(USER_FILE, dtype=str)

def write_users(df):
    df.to_excel(USER_FILE, index=False)

def validate_user(account, password):
    df = read_users()
    matched = df[(df['帳號'] == account) & (df['密碼'] == password)]
    if not matched.empty:
        return matched.iloc[0].to_dict()
    return None


@users_bp.route('/add', methods=['POST'])
def add_user():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以新增使用者資料")
        return redirect(url_for("main.index"))

    df = read_users()
    new_account = request.form['帳號']

    if (df['帳號'] == new_account).any():
        msg = '帳號已存在，請重新輸入'
        write_log(session.get('account', '未知'), session.get('name', '未知'),
                              f"錯誤：{msg} (帳號：{new_account})")
        flash(msg)
        return redirect(url_for('users.manage_users'))

    new_id = df['ID'].astype(int).max() + 1 if not df.empty else 1
    new_user = {
        'ID': new_id,
        '姓名': request.form['姓名'],
        '帳號': new_account,
        '密碼': request.form['密碼'],
        '電話': request.form['電話'],
        '性別': request.form['性別'],
        '權限': request.form['權限'],
    }
    df = pd.concat([df, pd.DataFrame([new_user])], ignore_index=True)
    write_users(df)

    log_msg = (f"新增使用者 ID={new_id}，資料[姓名:{new_user['姓名']}, 帳號:{new_user['帳號']}, 密碼:{new_user['密碼']}, "
           f"電話:{new_user['電話']}, 性別:{new_user['性別']}, 權限:{new_user['權限']}]")
    write_log(session.get('account', '未知'), session.get('name', '未知'), log_msg)
    flash('使用者已新增')
    return redirect(url_for('users.manage_users'))

@users_bp.route('/delete/<int:user_id>')
def delete_user(user_id):
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以刪除使用者資料")
        return redirect(url_for("main.index"))

    df = read_users()
    target = df[df['ID'].astype(int) == user_id]
    if target.empty:
        flash('使用者不存在')
        return redirect(url_for('users.manage_users'))

    deleted_user = target.iloc[0]
    if deleted_user['帳號'] == 'boss':
        flash('預設帳號不能刪除')
        return redirect(url_for('users.manage_users'))
    df = df[df['ID'].astype(int) != user_id]
    write_users(df)

    deleted_user = target.iloc[0]
    log_msg = (f"刪除使用者 ID={user_id}，資料[姓名:{deleted_user['姓名']}, 帳號:{deleted_user['帳號']}, 密碼:{deleted_user['密碼']}, "
           f"電話:{deleted_user['電話']}, 性別:{deleted_user['性別']}, 權限:{deleted_user['權限']}]")
    write_log(session.get('account', '未知'), session.get('name', '未知'), log_msg)

    flash('使用者已刪除')
    return redirect(url_for('users.manage_users'))


@users_bp.route('/', methods=['GET', 'POST'])
def manage_users():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以查詢使用者資料")
        return redirect(url_for("main.index"))

    df = read_users()
    
    query = request.args.get('query', '').strip()
    if query:
        df = df[df['姓名'].str.contains(query) | df['帳號'].str.contains(query)]

    users = df.to_dict(orient='records')
    edit_id = request.args.get('edit_id')
    edit_user = None
    if edit_id:
        edit_user = next((u for u in users if str(u['ID']) == edit_id), None)

    return render_template('user_manage.html', users=users, edit_user=edit_user)

@users_bp.route('/update/<int:user_id>', methods=['POST'])
def update_user(user_id):
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以更新使用者資料")
        return redirect(url_for("main.index"))

    df = read_users()
    idx = df.index[df['ID'].astype(int) == user_id].tolist()
    if not idx:
        flash('使用者不存在')
        return redirect(url_for('users.manage_users'))
    index = idx[0]

    old_user = df.loc[index].copy()

    # 更新欄位
    df.at[index, '姓名'] = request.form['姓名']
    df.at[index, '帳號'] = request.form['帳號']
    df.at[index, '密碼'] = request.form['密碼']
    df.at[index, '電話'] = request.form['電話']
    df.at[index, '性別'] = request.form['性別']
    df.at[index, '權限'] = request.form['權限']
    write_users(df)

    # 詳細紀錄編輯前後資料
    def user_summary(user):
        return (f"姓名:{user['姓名']}, 帳號:{user['帳號']}, 密碼:{user['密碼']}, 電話:{user['電話']}, "
                f"性別:{user['性別']}, 權限:{user['權限']}")

    new_user = df.loc[index]
    log_msg = (f"編輯使用者 ID={user_id}，"
               f"舊資料[{user_summary(old_user)}] → 新資料[{user_summary(new_user)}]")

    write_log(session.get('account', '未知'), session.get('name', '未知'), log_msg)

    flash('使用者已更新')
    return redirect(url_for('users.manage_users'))

@users_bp.route('/change_password', methods=['GET', 'POST'])
def change_password():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if request.method == 'POST':
        old_pwd = request.form['old_password']
        new_pwd = request.form['new_password']
        confirm_pwd = request.form['confirm_password']

        df = read_users()
        idx = df.index[df['帳號'] == session['account']].tolist()
        if not idx:
            flash("使用者不存在")
            return render_template("change_password.html", redirect_to=None)

        index = idx[0]
        current_pwd = df.at[index, '密碼']

        # 驗證舊密碼
        if old_pwd != current_pwd:
            flash("舊密碼錯誤")
            return render_template("change_password.html", redirect_to=None)

        # 確認新密碼一致
        if new_pwd != confirm_pwd:
            flash("新密碼與確認密碼不一致")
            return render_template("change_password.html", redirect_to=None)

        # 更新密碼
        df.at[index, '密碼'] = new_pwd
        write_users(df)

        log_msg = f"使用者 {session['account']} ({session.get('name')}) 變更密碼"
        write_log(session.get('account', '未知'), session.get('name', '未知'), log_msg)

        # 清除 session 讓使用者重新登入
        session.clear()
        flash("密碼已更新，請重新登入")
        return render_template("change_password.html", redirect_to=url_for("auth.login"))

    return render_template("change_password.html", redirect_to=None)
