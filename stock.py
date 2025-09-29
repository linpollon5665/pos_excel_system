import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from logs import write_log

stock_bp = Blueprint('stock', __name__)
STOCK_PATH = os.path.join('data', '庫存紀錄.xlsx')
CATEGORY_PATH = os.path.join('data', '分類.xlsx')

STOCK_COLUMNS = ['ID', '品名', '分類', '單位', '單價', '數量', '總價', '備註']
CATEGORY_COLUMNS = ['ID', '分類']


def read_stock():
    if not os.path.exists(STOCK_PATH):
        df = pd.DataFrame(columns=STOCK_COLUMNS)
        df.to_excel(STOCK_PATH, index=False)
    else:
        df = pd.read_excel(STOCK_PATH, dtype=str)

    # 補全欄位 & 資料類型修正
    for col in STOCK_COLUMNS:
        if col not in df.columns:
            df[col] = ''

    df['ID'] = pd.to_numeric(df['ID'], errors='coerce').fillna(0).astype(int)
    df['數量'] = pd.to_numeric(df['數量'], errors='coerce').fillna(0).astype(int)
    df['單價'] = pd.to_numeric(df['單價'], errors='coerce').fillna(0).astype(float)
    df['總價'] = df['單價'] * df['數量']
    df = df.fillna('')
    return df.sort_values(by='ID').reset_index(drop=True)


def write_stock(df):
    df.to_excel(STOCK_PATH, index=False)


def read_categories():
    if not os.path.exists(CATEGORY_PATH):
        df = pd.DataFrame(columns=CATEGORY_COLUMNS)
        df.to_excel(CATEGORY_PATH, index=False)
    else:
        df = pd.read_excel(CATEGORY_PATH, dtype=str)
    return df

def is_admin():
    return session.get("role") == "admin"

@stock_bp.route('/stock', methods=['GET'])
def view():
    df = read_stock()
    keyword = request.args.get('keyword', '').strip()
    if keyword:
        df = df[df['品名'].str.contains(keyword, na=False)]

    categories_df = read_categories()
    categories = categories_df['分類'].dropna().tolist()
    stocks = df.to_dict(orient='records')

    # 根據權限決定顯示哪個模板
    template = 'admin/stock.html' if is_admin() else 'stock.html'
    return render_template(template, stocks=stocks, categories=categories)

@stock_bp.route('/stock/add', methods=['POST'])
def add():
    if not is_admin():
        # 【修改】訊息更精準：區分新增權限與其他操作
        flash("沒有權限新增庫存")
        return redirect(url_for('stock.view'))

    df = read_stock()
    next_id = int(df['ID'].max()) + 1 if not df.empty else 1

    record = {
        'ID': next_id,
        '品名': request.form['品名'],
        '分類': request.form['分類'],
        '單位': request.form['單位'],
        '單價': float(request.form['單價']),
        '數量': int(request.form['數量']),
        '總價': float(request.form['單價']) * int(request.form['數量']),
        '備註': request.form.get('備註', '')
    }

    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    write_stock(df)

    # 【修改】增加分類、單位欄位紀錄，並調整訊息格式
    if 'account' in session and 'name' in session:
        action = (f"新增庫存：品名【{record['品名']}】，分類【{record['分類']}】，數量【{record['數量']}】，"
                  f"單價【{record['單價']}】，單位【{record['單位']}】，備註【{record['備註']}】")
        write_log(session['account'], session['name'], action)

    flash('✅ 新增庫存成功')
    return redirect(url_for('stock.view'))

@stock_bp.route('/stock/edit/<int:id>', methods=['POST'])
def edit(id):
    if not is_admin():
        # 【修改】訊息更精準
        flash("沒有權限編輯庫存")
        return redirect(url_for('stock.view'))

    df = read_stock()
    idx = df.index[df['ID'] == id].tolist()
    if not idx:
        flash('找不到此庫存紀錄')
        return redirect(url_for('stock.view'))

    idx = idx[0]
    old_row = df.loc[idx].copy()
    df.at[idx, '品名'] = request.form['品名']
    df.at[idx, '分類'] = request.form['分類']
    df.at[idx, '單位'] = request.form['單位']
    df.at[idx, '單價'] = float(request.form['單價'])
    df.at[idx, '數量'] = int(request.form['數量'])
    df.at[idx, '總價'] = df.at[idx, '單價'] * df.at[idx, '數量']
    df.at[idx, '備註'] = request.form.get('備註', '')

    write_stock(df)

    # 【修改】更完整紀錄修改前後資訊，包含分類與單位
    if 'account' in session and 'name' in session:
        action = (
            f"編輯庫存 ID:{id}，品名：{old_row['品名']} → {df.at[idx, '品名']}，"
            f"分類：{old_row['分類']} → {df.at[idx, '分類']}，"
            f"數量：{old_row['數量']} → {df.at[idx, '數量']}，"
            f"單價：{old_row['單價']} → {df.at[idx, '單價']}，"
            f"單位：{old_row['單位']} → {df.at[idx, '單位']}，"
            f"備註：{old_row['備註']} → {df.at[idx, '備註']}"
        )
        write_log(session['account'], session['name'], action)

    flash('✅ 修改庫存成功')
    return redirect(url_for('stock.view'))

@stock_bp.route('/stock/delete/<int:id>', methods=['GET'])
def delete(id):
    if not is_admin():
        # 【修改】訊息更精準
        flash("沒有權限刪除庫存")
        return redirect(url_for('stock.view'))

    df = read_stock()
    idx = df.index[df['ID'] == id].tolist()
    if not idx:
        flash('找不到此庫存紀錄')
        return redirect(url_for('stock.view'))

    deleted = df.loc[idx[0]].copy()
    df = df.drop(idx[0]).reset_index(drop=True)

    # 【修改】刪除後重新編號ID，並紀錄刪除的完整資訊（包含分類、單位）
    df['ID'] = df.index + 1

    write_stock(df)

    if 'account' in session and 'name' in session:
        action = (f"刪除庫存 ID:{id}，品名【{deleted['品名']}】，分類【{deleted['分類']}】，"
                  f"數量【{deleted['數量']}】，單價【{deleted['單價']}】，單位【{deleted['單位']}】，備註【{deleted['備註']}】")
        write_log(session['account'], session['name'], action)

    flash('刪除成功，ID 已重新排序')
    return redirect(url_for('stock.view'))