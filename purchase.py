import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime

from logs import write_log

purchase_bp = Blueprint('purchase', __name__)

DATA_DIR = 'data'
FILE_NAME = '進貨紀錄.xlsx'
FILE_PATH = os.path.join(DATA_DIR, FILE_NAME)

PURCHASE_COLUMNS = ['ID', '日期時間', '分類', '供應商名稱', '品名', '數量', '單價', '單位', '總價', '備註']
STOCK_PATH = os.path.join(DATA_DIR, '庫存紀錄.xlsx')
STOCK_COLUMNS = ['ID', '品名', '分類', '單位', '單價', '數量', '總價', '備註']
SORT_PATH = os.path.join(DATA_DIR, '分類.xlsx')
SORT_COLUMNS = ['ID', '分類']
SUPPLIER_PATH = os.path.join(DATA_DIR, "供應商資料.xlsx")
SUPPLIER_COLUMNS = ["ID", "供應商名稱", "統一編號", "電話", "傳真(FAX)", "地址", "備註"]

def read_data():
    if not os.path.exists(FILE_PATH):
        df = pd.DataFrame(columns=PURCHASE_COLUMNS)
        df.to_excel(FILE_PATH, index=False)
    df = pd.read_excel(FILE_PATH, dtype={'ID': int, '數量': int, '單價': float, '總價': float})

    # 安全轉換
    df['數量'] = pd.to_numeric(df['數量'], errors='coerce').fillna(0).astype(int)
    df['單價'] = pd.to_numeric(df['單價'], errors='coerce').fillna(0.0)
    df['總價'] = df['數量'] * df['單價']
    return df

def read_categories():
    if not os.path.exists(SORT_PATH):
        df = pd.DataFrame(columns=SORT_COLUMNS)
        df.to_excel(SORT_PATH, index=False)
    df = pd.read_excel(SORT_PATH)
    return df['分類'].dropna().tolist()


def write_data(df):
    df.to_excel(FILE_PATH, index=False)

def reorder_and_save(df):
    df = df.reset_index(drop=True)
    df['ID'] = df.index + 1
    df['總價'] = df['數量'] * df['單價']
    write_data(df)

def update_stock(name, qty, price, unit, note="", category=""):
    if not os.path.exists(STOCK_PATH):
        stock_df = pd.DataFrame(columns=STOCK_COLUMNS)
    else:
        stock_df = pd.read_excel(STOCK_PATH, dtype=str)

    # 🔹 如果是新增 (qty > 0) 且庫存已有相同品名 → 阻止新增
    if qty > 0 and not stock_df[stock_df["品名"] == name].empty:
        raise ValueError(f"庫存品名重複：{name}")

    # 補齊欄位
    for col in STOCK_COLUMNS:
        if col not in stock_df.columns:
            stock_df[col] = ""

    new_record = {
        "ID": "",
        "品名": name,
        "分類": category,
        "單位": unit,
        "單價": price,
        "數量": qty,
        "總價": qty * price,
        "備註": note
    }

    stock_df = pd.concat([stock_df, pd.DataFrame([new_record])], ignore_index=True)

    stock_df = stock_df.reset_index(drop=True)
    stock_df["ID"] = stock_df.index + 1
    stock_df = stock_df[STOCK_COLUMNS]
    stock_df.to_excel(STOCK_PATH, index=False)

def read_suppliers():
    if not os.path.exists(SUPPLIER_PATH):
        df = pd.DataFrame(columns=SUPPLIER_COLUMNS)
        df.to_excel(SUPPLIER_PATH, index=False)
    df = pd.read_excel(SUPPLIER_PATH)
    return df["供應商名稱"].dropna().tolist()

@purchase_bp.route('/purchase', methods=['GET'])
def view():
    df = read_data()
    keyword = request.args.get('keyword', '').strip()
    date_filter = request.args.get('date', '').strip()  # 可用於手動查特定日期
    categories = read_categories()  # 讀取分類
    suppliers = read_suppliers()

    # 如果使用者沒輸入 date，就自動只顯示今天
    if not date_filter:
        today = datetime.today().strftime("%Y-%m-%d")
        df = df[df['日期時間'].str.startswith(today)]
    else:
        df = df[df['日期時間'].str.startswith(date_filter)]

    if keyword:
        df = df[df['品名'].str.contains(keyword, na=False) | df['供應商名稱'].str.contains(keyword, na=False)]

    df = df.sort_values(by='ID').reset_index(drop=True)
    df['ID'] = df.index + 1
    purchases = df.to_dict(orient='records')

    if 'account' in session and 'name' in session:
        condition = f"查詢進貨資料（關鍵字：{keyword}，日期：{date_filter if date_filter else '今天'}）" \
                    if keyword or date_filter else "查詢今日進貨資料"
        write_log(session['account'], session['name'], condition)

    # 判斷權限
    if session.get('role') == 'admin':
        return render_template('admin/purchase.html', purchases=purchases, categories=categories, suppliers=suppliers)
    else:
        return render_template('purchase.html', purchases=purchases, categories=categories, suppliers=suppliers)

@purchase_bp.route("/purchase/add", methods=["POST"])
def add():
    try:
        category = request.form.get("分類", "").strip()
        supplier = request.form.get("供應商名稱", "").strip()
        name = request.form.get("品名", "").strip()
        qty = int(request.form.get("數量", "0"))
        price = float(request.form.get("單價", "0"))
        unit = request.form.get("單位", "").strip()
        note = request.form.get("備註", "").strip()
    except Exception:
        flash("輸入資料格式錯誤")
        return redirect(url_for("purchase.view"))

    try:
        update_stock(name, qty, price, unit, note, category)  # 🔹 這裡會檢查重複
    except ValueError as e:
        flash(str(e))  # 顯示「庫存品名重複：XXX」
        return redirect(url_for("purchase.view"))

    df = read_data()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = {
        "ID": 0,
        "日期時間": now,
        "分類": category,
        "供應商名稱": supplier,
        "品名": name,
        "數量": qty,
        "單價": price,
        "單位": unit,
        "總價": qty * price,
        "備註": note
    }

    df = pd.concat([pd.DataFrame([record]), df], ignore_index=True)
    reorder_and_save(df)

    if "account" in session and "name" in session:
        action = f"新增進貨：（供應商名稱：{supplier}, 分類：{category}, 品名：{name}, 數量：{qty}, 單價：{price}, 單位：{unit}, 備註：{note}）"
        write_log(session["account"], session["name"], action)

    flash("新增進貨成功")
    return redirect(url_for("purchase.view"))


@purchase_bp.route("/purchase/edit/<int:edit_id>", methods=["POST"])
def edit(edit_id):
    df = read_data()
    idx = df[df["ID"] == edit_id].index
    if idx.empty:
        flash("找不到要編輯的資料")
        return redirect(url_for("purchase.view"))

    i = idx[0]
    old_row = df.loc[i]
    old_qty = old_row["數量"]
    old_name = old_row["品名"]

    try:
        category = request.form.get("分類", "").strip()
        supplier = request.form.get("供應商名稱", "").strip()
        name = request.form.get("品名", "").strip()
        qty = int(request.form.get("數量", "0"))
        price = float(request.form.get("單價", "0"))
        unit = request.form.get("單位", "").strip()
        note = request.form.get("備註", "").strip()
    except Exception:
        flash("輸入資料格式錯誤")
        return redirect(url_for("purchase.view"))

    try:
        if name != old_name:
            update_stock(old_name, -old_qty, old_row["單價"], old_row["單位"], old_row.get("備註", ""), old_row["分類"])
            update_stock(name, qty, price, unit, note, category)
        else:
            qty_diff = qty - old_qty
            update_stock(name, qty_diff, price, unit, note, category)
    except ValueError as e:
        flash(str(e))  # 會顯示「庫存品名重複」
        return redirect(url_for("purchase.view"))

    df.at[i, "分類"] = category
    df.at[i, "供應商名稱"] = supplier
    df.at[i, "品名"] = name
    df.at[i, "數量"] = qty
    df.at[i, "單價"] = price
    df.at[i, "單位"] = unit
    df.at[i, "備註"] = note
    df.at[i, "總價"] = qty * price

    reorder_and_save(df)
    flash("編輯成功")
    return redirect(url_for("purchase.view"))


@purchase_bp.route('/purchase/delete/<int:delete_id>', methods=['POST'])
def delete(delete_id):
    df = read_data()
    idx = df[df['ID'] == delete_id].index
    if idx.empty:
        flash('找不到要刪除的資料')
        return redirect(url_for('purchase.view'))

    i = idx[0]
    row = df.loc[i]
    update_stock(row['品名'], -row['數量'], row['單價'], row['單位'])

    df = df.drop(i).reset_index(drop=True)
    reorder_and_save(df)
    if 'account' in session and 'name' in session:
        action = f"刪除進貨 ID:{delete_id}（品名：{row['品名']}，數量：{row['數量']}）"
        write_log(session['account'], session['name'], action)
    flash('刪除成功')
    return redirect(url_for('purchase.view'))
