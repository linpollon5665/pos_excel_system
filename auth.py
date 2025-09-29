from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from logs import write_log
from users import validate_user

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        account = request.form.get('account', '').strip()
        password = request.form.get('password', '').strip()

        # 檢查空白字元
        if not account or not password:
            flash('請輸入帳號與密碼', 'danger')
            return redirect(url_for('auth.login'))

        if ' ' in account or ' ' in password:
            flash('帳號與密碼不能包含空白字元', 'danger')
            return redirect(url_for('auth.login'))

        # 驗證帳密
        user = validate_user(account, password)
        if not user:
            flash('帳號或密碼錯誤', 'danger')
            return redirect(url_for('auth.login'))

        # 登入成功，設定 session
        session['account'] = user['帳號']
        session['role'] = user['權限']
        session['name'] = user['姓名']

        # 寫入登入操作紀錄
        write_log(session['account'], session['name'], "使用者登入")

        flash('登入成功', 'success')
        return redirect(url_for('main.index'))

    return render_template('login.html')


@auth_bp.route('/logout')
def logout():
    # 寫入登出操作紀錄（登出前要先取得 session 內資料）
    account = session.get('account', '未知')
    name = session.get('name', '未知')
    write_log(account, name, "使用者登出")

    session.clear()
    flash('已登出', 'info')
    return redirect(url_for('auth.login'))
