import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, session, url_for, flash

from logs import write_log

classification_bp = Blueprint('classification', __name__)
CATEGORY_PATH = os.path.join('data', '分類.xlsx')
CATEGORY_COLUMNS = ['ID', '分類']

def read_categories():
    if not os.path.exists(CATEGORY_PATH):
        df = pd.DataFrame(columns=CATEGORY_COLUMNS)
        df.to_excel(CATEGORY_PATH, index=False)
    else:
        df = pd.read_excel(CATEGORY_PATH, dtype=str)
    return df

def write_categories(df):
    df = df.reset_index(drop=True)
    df['ID'] = range(1, len(df) + 1)  # 重新編號從 1 開始
    df.to_excel(CATEGORY_PATH, index=False)

@classification_bp.route('/classification', methods=['GET'])
def view():
    df = read_categories()
    keyword = request.args.get('keyword', '').strip()
    if keyword:
        df = df[df['分類'].str.contains(keyword, na=False)]
    categories = df.to_dict(orient='records')
    return render_template('classification.html', categories=categories)

@classification_bp.route('/classification/add', methods=['POST'])
def add():
    df = read_categories()
    new_cat = request.form['分類'].strip()
    if not new_cat:
        flash('分類名稱不能為空')
        return redirect(url_for('classification.view'))

    if new_cat in df['分類'].values:
        flash('分類名稱已存在')
        return redirect(url_for('classification.view'))

    new_row = {'ID': '', '分類': new_cat}  # ID 之後統一由 write_categories 排序
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    write_categories(df)
    # 【修改處】新增分類時，寫入詳細操作日誌
    if 'account' in session and 'name' in session:
        log_msg = f"使用者[{session['account']} - {session['name']}] 新增分類：「{new_cat}」"
        write_log(session['account'], session['name'], log_msg)
    flash('新增分類成功')
    return redirect(url_for('classification.view'))

@classification_bp.route('/classification/edit/<int:id>', methods=['POST'])
def edit(id):
    df = read_categories()
    idx = df.index[df['ID'].astype(int) == id].tolist()
    if not idx:
        flash('找不到該分類')
        return redirect(url_for('classification.view'))

    new_cat = request.form['分類'].strip()
    if not new_cat:
        flash('分類名稱不能為空')
        return redirect(url_for('classification.view'))
    old_cat = df.at[idx[0], '分類']
    df.at[idx[0], '分類'] = new_cat
    write_categories(df)
    # 【修改處】修改分類時，寫入詳細操作日誌，記錄前後名稱及分類ID
    if 'account' in session and 'name' in session:
        log_msg = (f"使用者[{session['account']} - {session['name']}] 修改分類 ID:{id} "
                   f"從「{old_cat}」變更為「{new_cat}」")
        write_log(session['account'], session['name'], log_msg)
    flash('分類修改成功')
    return redirect(url_for('classification.view'))

@classification_bp.route('/classification/delete/<int:id>', methods=['GET'])
def delete(id):
    df = read_categories()
    target = df[df['ID'].astype(int) == id]
    if target.empty:
        flash('找不到該分類')
        return redirect(url_for('classification.view'))

    cat_name = target.iloc[0]['分類']
    df = df[df['ID'].astype(int) != id]
    write_categories(df)

    # 【修改處】刪除分類時，寫入詳細操作日誌，記錄被刪除分類名稱與ID
    if 'account' in session and 'name' in session:
        log_msg = f"使用者[{session['account']} - {session['name']}] 刪除分類 ID:{id}，名稱：「{cat_name}」"
        write_log(session['account'], session['name'], log_msg)

    flash('刪除成功')
    return redirect(url_for('classification.view'))
