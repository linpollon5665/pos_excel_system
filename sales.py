import os
import sys
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session
from datetime import datetime
import io
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
from logs import write_log

sales_bp = Blueprint("sales", __name__)
DATA_DIR = "data"

ORDER_FILE = os.path.join(DATA_DIR, "銷貨單.xlsx")
DETAIL_FILE = os.path.join(DATA_DIR, "銷貨明細.xlsx")
STOCK_FILE = os.path.join(DATA_DIR, "庫存紀錄.xlsx")
COMPANY_FILE = os.path.join(DATA_DIR, "公司資訊.xlsx")
CUSTOMER_FILE = os.path.join(DATA_DIR, "客戶資料.xlsx")
CLASS_FILE = os.path.join(DATA_DIR, "分類.xlsx")

ORDER_COLS = ["銷貨單號", "日期時間", "客戶名稱", "備註"]
DETAIL_COLS = ["銷貨單號", "項次", "分類", "品名", "數量", "單價", "單位", "總價"]
STOCK_COLS = ["ID", "品名", "分類", "單位", "單價", "數量", "總價", "備註"]
COMPANY_COLS = ["ID", "公司名稱", "統一編號", "電話", "傳真(FAX)", "地址"]
CUSTOMER_COLS = ["ID", "客戶名稱", "統一編號", "電話", "傳真(FAX)", "地址", "備註"]
CLASS_COLS = ["ID", "分類"]

def get_resource_path(relative_path):
    """取得資源檔案的正確路徑（開發環境 / 打包後都能用）"""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# 註冊中文字型（打包後也能找到）
font_path = get_resource_path(os.path.join("static", "fonts", "msjh.ttf"))
pdfmetrics.registerFont(TTFont("msjh", font_path))

def ensure_files():
    for file, cols in [(ORDER_FILE, ORDER_COLS), (DETAIL_FILE, DETAIL_COLS), (STOCK_FILE, STOCK_COLS)]:
        if not os.path.exists(file):
            pd.DataFrame(columns=cols).to_excel(file, index=False)

def read_orders(): 
    return pd.read_excel(ORDER_FILE, dtype=str)

def read_details():
    df = pd.read_excel(DETAIL_FILE, dtype=str)
    for col in ["數量", "單價"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    df["總價"] = df["數量"] * df["單價"]
    return df

def read_stock():
    df = pd.read_excel(STOCK_FILE, dtype=str)
    df["數量"] = pd.to_numeric(df["數量"], errors="coerce").fillna(0).astype(int)
    df["單價"] = pd.to_numeric(df["單價"], errors="coerce").fillna(0)
    return df

def read_classifications():
    if not os.path.exists(CLASS_FILE):
        pd.DataFrame(columns=CLASS_COLS).to_excel(CLASS_FILE, index=False)
    return pd.read_excel(CLASS_FILE, dtype=str)

def write_orders(df): df.to_excel(ORDER_FILE, index=False)
def write_details(df): df.to_excel(DETAIL_FILE, index=False)
def write_stock(df): df.to_excel(STOCK_FILE, index=False)

def generate_sales_no():
    df = read_orders()
    prefix = datetime.now().strftime("%Y%m")
    mask = df["銷貨單號"].astype(str).str.startswith(prefix)
    filtered = df[mask]
    seq = 1 if filtered.empty else int(filtered["銷貨單號"].astype(str).max()[-4:]) + 1
    return f"{prefix}{seq:04d}"

def update_stock(name, qty_diff, price, unit, cls=""):
    df = read_stock()
    idx = df[df["品名"] == name].index

    if qty_diff < 0:  # 銷貨
        if idx.empty:
            raise ValueError(f"商品「{name}」不存在庫存")
        i = idx[0]
        current_qty = int(df.at[i, "數量"])
        if current_qty + qty_diff < 0:
            raise ValueError(f"商品「{name}」庫存不足，目前庫存：{current_qty}")

        new_qty = current_qty + qty_diff
        if new_qty == 0:
            df = df.drop(i)
        else:
            df.at[i, "數量"] = new_qty
            df.at[i, "單價"] = price
            df.at[i, "總價"] = new_qty * price
    else:  # 進貨
        if idx.empty:
            new = {"ID": "", "品名": name, "分類": cls, "單位": unit,
                   "單價": price, "數量": qty_diff, "總價": qty_diff * price, "備註": ""}
            df = pd.concat([df, pd.DataFrame([new])], ignore_index=True)
        else:
            i = idx[0]
            df.at[i, "數量"] += qty_diff
            df.at[i, "單價"] = price
            df.at[i, "總價"] = df.at[i, "數量"] * df.at[i, "單價"]

    df["ID"] = range(1, len(df) + 1)
    write_stock(df)

def read_company_info():
    if not os.path.exists(COMPANY_FILE):
        df = pd.DataFrame([{
            "ID": 1,"公司名稱": "東亞科技有限公司","統一編號": "28825252","電話": "",
            "傳真(FAX)": "","地址": "台灣 台北市"}], columns=COMPANY_COLS)
        df.to_excel(COMPANY_FILE, index=False)
    else:
        df = pd.read_excel(COMPANY_FILE, dtype=str)
    return df.iloc[0].to_dict()

def read_customers():
    if not os.path.exists(CUSTOMER_FILE):
        pd.DataFrame(columns=CUSTOMER_COLS).to_excel(CUSTOMER_FILE, index=False)
    return pd.read_excel(CUSTOMER_FILE, dtype=str)

@sales_bp.route("/sales", methods=["GET", "POST"])
def view():
    ensure_files()

    # 日期篩選與關鍵字
    date_filter = request.args.get("date", "")
    keyword = request.args.get("keyword", "").strip()

    # POST 新增銷貨單
    if request.method == "POST":
        try:
            sales_no = generate_sales_no()
            customer = request.form.get("客戶名稱", "")
            note = request.form.get("備註", "")
            names = request.form.getlist("品名[]")
            classes = request.form.getlist("分類[]")
            qtys = request.form.getlist("數量[]")
            prices = request.form.getlist("單價[]")
            units = request.form.getlist("單位[]")

            if not names:
                flash("至少輸入一個品名")
                return redirect(url_for("sales.view"))

            stock_df = read_stock()
            for i, name in enumerate(names):
                qty = int(qtys[i])
                row = stock_df[stock_df["品名"] == name]
                if row.empty:
                    flash(f"商品「{name}」不存在庫存，請先進貨")
                    return redirect(url_for("sales.view"))
                if int(row.iloc[0]["數量"]) < qty:
                    flash(f"商品「{name}」庫存不足，庫存僅剩 {row.iloc[0]['數量']}")
                    return redirect(url_for("sales.view"))

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            orders_df, details_df = read_orders(), read_details()

            # 新增銷貨單
            orders_df = pd.concat([orders_df, pd.DataFrame([{
                "銷貨單號": sales_no, "日期時間": now, "客戶名稱": customer, "備註": note
            }])], ignore_index=True)

            # 新增明細
            for i, name in enumerate(names):
                qty, price, unit, cls = int(qtys[i]), float(prices[i]), units[i], classes[i]
                details_df = pd.concat([details_df, pd.DataFrame([{
                    "銷貨單號": sales_no, "項次": i+1, "分類": cls,
                    "品名": name, "數量": qty, "單價": price, "單位": unit, "總價": qty * price
                }])], ignore_index=True)
                update_stock(name, -qty, price, unit)

            write_orders(orders_df)
            write_details(details_df)

            # 寫入操作日誌
            user_account = session.get('account', '未知')
            user_name = session.get('name', '未知')
            log_items = ", ".join([f"{names[i]} x{qtys[i]}" for i in range(len(names))])
            write_log(user_account, user_name,
                      f"新增銷貨單 {sales_no} 客戶：{customer}，品項：{log_items}")
            flash("新增銷貨單成功")
        except ValueError as e:
            flash(str(e))
        except Exception as e:
            flash(f"新增失敗：{e}")
        return redirect(url_for("sales.view"))

    # GET 顯示銷貨紀錄
    orders_df = read_orders().sort_values("日期時間", ascending=False)
    details_df, stock_df = read_details(), read_stock()

    # 預設今天資料
    if not date_filter:
        today = datetime.today().strftime("%Y-%m-%d")
        orders_df = orders_df[orders_df["日期時間"].str.startswith(today)]
    else:
        orders_df = orders_df[orders_df["日期時間"].str.startswith(date_filter)]

    # 客戶名稱關鍵字篩選
    if keyword:
        orders_df = orders_df[orders_df["客戶名稱"].str.contains(keyword, na=False)]

    # 合併明細
    merged = []
    for _, order in orders_df.iterrows():
        items = details_df[details_df["銷貨單號"] == order["銷貨單號"]].sort_values("項次").to_dict(orient="records")
        merged.append({**order.to_dict(), "items": items})

    template = "admin/sales.html" if session.get("role") == "admin" else "sales.html"

    return render_template(template,
                           orders=merged,
                           stock_list=stock_df.to_dict(orient="records"),
                           classifications=read_classifications().to_dict(orient="records"),
                           sales_no=generate_sales_no(),
                           customers=read_customers().to_dict(orient="records"),
                           date_filter=date_filter,
                           keyword=keyword)


@sales_bp.route("/sales/edit/<sales_no>", methods=["POST"])
def edit_sales(sales_no):
    if session.get("role") != "admin":
        flash("❌ 你沒有修改權限")
        return redirect(url_for("sales.view"))
    try:
        details_df = read_details()
        old_items = details_df[details_df["銷貨單號"] == sales_no].to_dict(orient="records")
        details_df = details_df[details_df["銷貨單號"] != sales_no]

        names = request.form.getlist("品名[]")
        classes = request.form.getlist("分類[]")
        qtys = request.form.getlist("數量[]")
        prices = request.form.getlist("單價[]")
        units = request.form.getlist("單位[]")

        new_rows = []
        for i, name in enumerate(names):
            qty, price, unit, cls = int(qtys[i]), float(prices[i]), units[i], classes[i]
            new_rows.append({"銷貨單號": sales_no, "項次": i+1, "分類": cls,
                             "品名": name, "數量": qty, "單價": price, "單位": unit, "總價": qty*price})

        details_df = pd.concat([details_df, pd.DataFrame(new_rows)], ignore_index=True)
        write_details(details_df)
        # 記錄舊品項與新品項差異（簡易）
        user_account = session.get('account', '未知')
        user_name = session.get('name', '未知')
        old_summary = ", ".join([f"{item['品名']} x{item['數量']}" for item in old_items])
        new_summary = ", ".join([f"{names[i]} x{qtys[i]}" for i in range(len(names))])
        write_log(user_account, user_name,
                              f"編輯銷貨單 {sales_no}，原品項：{old_summary} → 新品項：{new_summary}")
        flash("銷貨單已更新")
    except Exception as e:
        flash(f"更新失敗：{e}")
    return redirect(url_for("sales.view"))

@sales_bp.route("/sales/delete/<sales_no>")
def delete_sales(sales_no):
    if session.get("role") != "admin":
        flash("❌ 你沒有刪除權限")
        return redirect(url_for("sales.view"))
    try:
        orders_df, details_df = read_orders(), read_details()
        deleted_items = details_df[details_df["銷貨單號"] == sales_no]

        for _, item in deleted_items.iterrows():
            update_stock(item["品名"], int(item["數量"]), float(item["單價"]), item["單位"], item.get("分類", ""))

        orders_df = orders_df[orders_df["銷貨單號"] != sales_no]
        details_df = details_df[details_df["銷貨單號"] != sales_no]

        write_orders(orders_df)
        write_details(details_df)
        user_account = session.get('account', '未知')
        user_name = session.get('name', '未知')
        deleted_summary = ", ".join([f"{item['品名']} x{item['數量']}" for _, item in deleted_items.iterrows()])
        write_log(user_account, user_name,
                              f"刪除銷貨單 {sales_no}，回補庫存品項：{deleted_summary}")
        flash("銷貨單已刪除，庫存已回補")
    except Exception as e:
        flash(f"刪除失敗：{e}")
    return redirect(url_for("sales.view"))

@sales_bp.route("/sales/pdf/<sales_no>")
def export_pdf(sales_no):
    company, orders_df, details_df = read_company_info(), read_orders(), read_details()
    order = orders_df[orders_df["銷貨單號"] == sales_no].iloc[0].to_dict()
    items = details_df[details_df["銷貨單號"] == sales_no].sort_values("項次").to_dict(orient="records")

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    c.setFont("msjh", 16)
    c.drawCentredString(width / 2, height - 50, "銷貨單")

    c.setFont("msjh", 12)
    c.drawString(50, height - 90, f"銷貨單號：{order['銷貨單號']}")
    c.drawString(50, height - 110, f"日期時間：{order['日期時間']}")
    c.drawString(50, height - 130, f"客戶名稱：{order['客戶名稱']}")
    note = order.get("備註", "")
    note = "" if pd.isna(note) else str(note)
    c.drawString(50, height - 150, f"備        註：{note}")


    table_data = [["項次", "分類", "品名", "數量", "單價", "單位", "總價"]]
    total = 0
    for item in items:
        total += float(item["總價"])
        table_data.append([
            str(item["項次"]), item.get("分類", ""), item["品名"],
            str(item["數量"]), str(item["單價"]), item["單位"], str(item["總價"])
        ])
    table_data.append(["合計", "", "", "", "", "", f"{total:.2f}"])

    table = Table(table_data, colWidths=[40, 60, 120, 50, 60, 50, 70])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "msjh"),
        ("FONTSIZE", (0, 0), (-1, -1), 12),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("BACKGROUND", (0, -1), (-1, -1), colors.whitesmoke),
        ("SPAN", (0, -1), (5, -1))
    ]))

    table_width, table_height = table.wrap(0, 0)
    x = 50
    y = height - 200 - table_height
    table.wrapOn(c, width, height)
    table.drawOn(c, x, y)

    c.setFont("msjh", 12)
    bottom_margin = 40
    line_height = 15
    base_y = bottom_margin + line_height * 4

    c.drawString(50, base_y, f"公司名稱：{company.get('公司名稱', '')}")
    c.drawString(50, base_y - line_height, f"統一編號：{company.get('統一編號', '')}")
    c.drawString(50, base_y - line_height * 2, f"電話：{company.get('電話', '')}    傳真(FAX)：{company.get('傳真(FAX)', '')}")
    c.drawString(50, base_y - line_height * 3, f"地址：{company.get('地址', '')}")

    c.showPage()
    c.save()
    buffer.seek(0)

    return send_file(buffer, as_attachment=False,
                     download_name=f"{sales_no}.pdf",
                     mimetype="application/pdf")
