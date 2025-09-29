# report.py
import os
import pandas as pd
import sys
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, send_file
from datetime import datetime
from logs import write_log
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
from reportlab.pdfbase.ttfonts import TTFont
import io
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, SimpleDocTemplate, Paragraph, Spacer

report_bp = Blueprint("report", __name__, template_folder="templates")

DATA_DIR = "data"
SALES_ORDERS = os.path.join(DATA_DIR, "銷貨單.xlsx")
SALES_DETAILS = os.path.join(DATA_DIR, "銷貨明細.xlsx")
PURCHASES = os.path.join(DATA_DIR, "進貨紀錄.xlsx")
STOCK = os.path.join(DATA_DIR, "庫存紀錄.xlsx")

REPORT_COLS = ['日期', '庫存筆數', '庫存加總', '銷貨筆數', '銷貨加總', '毛利']

def get_resource_path(relative_path):
    """取得資源檔案的正確路徑（開發環境 / 打包後都能用）"""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# 註冊中文字型（打包後也能找到）
font_path = get_resource_path(os.path.join("static", "fonts", "msjh.ttf"))
pdfmetrics.registerFont(TTFont("msjh", font_path))

def safe_read_excel(path, **kwargs):
    if not os.path.exists(path):
        return pd.DataFrame()
    try:
        return pd.read_excel(path, **kwargs)
    except Exception:
        return pd.DataFrame()

def ensure_report_file(year, month):
    os.makedirs(DATA_DIR, exist_ok=True)
    filename = os.path.join(DATA_DIR, f"報表統計_{year:04d}_{month:02d}.xlsx")
    if not os.path.exists(filename):
        pd.DataFrame(columns=REPORT_COLS).to_excel(filename, index=False)
    return filename

def parse_datetime_series(df, col):
    if col in df.columns:
        return pd.to_datetime(df[col], errors="coerce")
    return pd.Series([], dtype='datetime64[ns]')

def compute_month_report(year, month):
    """回傳 dict:
       {
         'daily_rows': [ {'日期':..., '銷貨筆數':..., '銷貨加總':..., '毛利':...}, ... ],
         'summary': { 'stock_count':..., 'stock_total':..., 'sales_order_count':..., 'sales_total':..., 'gross_profit':... },
         'by_item': { item: {'sales_total':..., 'purchase_total':..., 'profit':...}, ... }
       }
    """
    # 讀檔
    orders = safe_read_excel(SALES_ORDERS, dtype=str)
    details = safe_read_excel(SALES_DETAILS, dtype=str)
    purchases = safe_read_excel(PURCHASES, dtype=str)
    stock = safe_read_excel(STOCK, dtype=str)

    # parse orders datetime
    orders_dt = parse_datetime_series(orders, "日期時間")
    orders["__dt"] = orders_dt

    # 篩選該年/月的銷貨單
    mask = (orders["__dt"].dt.year == year) & (orders["__dt"].dt.month == month)
    orders_month = orders[mask].copy()
    sales_order_count = len(orders_month["銷貨單號"].astype(str).unique())

    # 銷貨明細：取屬於該銷貨單的明細
    if not details.empty:
        details['銷貨單號'] = details['銷貨單號'].astype(str)
    else:
        details = pd.DataFrame(columns=['銷貨單號', '品名', '數量', '單價', '總價'])

    order_nos = orders_month['銷貨單號'].astype(str).unique().tolist()
    details_sel = details[details['銷貨單號'].isin(order_nos)].copy()

    # 確保總價可用
    if '總價' not in details_sel.columns:
        if '數量' in details_sel.columns and '單價' in details_sel.columns:
            details_sel['總價'] = pd.to_numeric(details_sel['數量'], errors='coerce').fillna(0) * pd.to_numeric(details_sel['單價'], errors='coerce').fillna(0)
        else:
            details_sel['總價'] = 0.0
    details_sel['總價'] = pd.to_numeric(details_sel['總價'], errors='coerce').fillna(0.0)

    sales_total = float(details_sel['總價'].sum())

    # 進貨總表
    if not purchases.empty:
        purchases['單價'] = pd.to_numeric(purchases['單價'], errors='coerce').fillna(0)
        if '總價' not in purchases.columns and '數量' in purchases.columns:
            purchases['總價'] = pd.to_numeric(purchases['數量'], errors='coerce').fillna(0) * purchases['單價']
        purchases['總價'] = pd.to_numeric(purchases.get('總價', 0.0), errors='coerce').fillna(0.0)
    else:
        purchases['總價'] = pd.Series(dtype=float)

    # 每個品名最後一筆進貨單價
    purchase_price_map = {}
    if not purchases.empty and '品名' in purchases.columns:
        for item, g in purchases.groupby('品名'):
            purchase_price_map[item] = g.iloc[-1]['單價']

    # 按品名彙總（銷貨與進貨）
    if '品名' not in details_sel.columns:
        details_sel['品名'] = ''
    if '品名' not in purchases.columns:
        purchases['品名'] = ''

    sales_by_item = details_sel.groupby('品名', dropna=False)['總價'].sum()
    purchase_by_item = purchases.groupby('品名', dropna=False)['總價'].sum()

    by_item = {}
    total_profit = 0.0
    for item, s in sales_by_item.items():
        s_total = float(s)
        p_total = float(purchase_by_item.get(item, 0.0))
        profit = 0.0
        qtys = details_sel[details_sel['品名'] == item]['數量'].astype(float).sum()
        cost_price = purchase_price_map.get(item, 0)
        profit = qtys * (s_total/qtys - cost_price) if qtys else 0.0
        by_item[item] = {
            'sales_total': s_total,
            'purchase_total': p_total,
            'profit': profit
        }
        total_profit += profit

    # 庫存總價（整體）
    if not stock.empty and '總價' in stock.columns:
        stock_total = float(pd.to_numeric(stock['總價'], errors='coerce').fillna(0.0).sum())
        stock_count = int(len(stock))
    else:
        stock_total = 0.0
        stock_count = 0

    # 每日統計（列出該月份有銷貨的每一天）
    orders_month['__date'] = orders_month['__dt'].dt.date
    daily_rows = []
    for date_value, grp in orders_month.groupby('__date'):
        day_order_nos = grp['銷貨單號'].astype(str).unique().tolist()
        day_details = details_sel[details_sel['銷貨單號'].isin(day_order_nos)].copy()

        if day_details.empty:
            day_sales_total = 0.0
            day_profit = 0.0
        else:
            day_details['數量'] = pd.to_numeric(day_details['數量'], errors='coerce').fillna(0)
            day_details['單價'] = pd.to_numeric(day_details['單價'], errors='coerce').fillna(0)
            if '總價' not in day_details.columns:
                day_details['總價'] = day_details['數量'] * day_details['單價']
            day_sales_total = float(day_details['總價'].sum())

            # 計算毛利：銷貨數量 × (銷貨單價 − 該品名最後一筆進貨單價)
            day_profit = 0.0
            for _, row in day_details.iterrows():
                item = row['品名']
                qty = row['數量']
                sell_price = row['單價']
                cost_price = purchase_price_map.get(item, 0)
                day_profit += qty * (sell_price - cost_price)

        daily_rows.append({
            '日期': date_value.strftime("%Y-%m-%d"),
            '銷貨筆數': int(len(day_order_nos)),
            '銷貨加總': float(day_sales_total),
            '毛利': float(day_profit)
        })

    # 組 summary
    summary = {
        'stock_count': int(stock_count),
        'stock_total': float(stock_total),
        'sales_order_count': int(sales_order_count),
        'sales_total': float(sales_total),
        'gross_profit': float(total_profit)
    }

    return {
        'daily_rows': sorted(daily_rows, key=lambda x: x['日期']),
        'summary': summary,
        'by_item': by_item
    }


@report_bp.route("/report", methods=["GET", "POST"])
def view():
    # 權限檢查
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))
    if session.get("role") != "admin":
        flash("只有管理員可以查詢月報表統計資料")
        return redirect(url_for("main.index"))

    now = datetime.now()
    current_year = now.year
    current_month = now.month

    # 取得使用者選擇
    if request.method == "POST":
        try:
            selected_year = int(request.form.get("year", current_year))
            selected_month = int(request.form.get("month", current_month))
        except Exception:
            selected_year, selected_month = current_year, current_month
    else:
        # 若透過 GET 可以帶 query string ?year= & month=
        try:
            selected_year = int(request.args.get("year", current_year))
            selected_month = int(request.args.get("month", current_month))
        except Exception:
            selected_year, selected_month = current_year, current_month

    # 計算報表
    result = compute_month_report(selected_year, selected_month)
    daily_rows = result['daily_rows']
    summary = result['summary']
    by_item = result['by_item']

    # 把每日統計寫入月報表檔（覆寫當日列）
    report_path = ensure_report_file(selected_year, selected_month)
    if os.path.exists(report_path):
        try:
            df_exist = pd.read_excel(report_path, dtype=str)
        except Exception:
            df_exist = pd.DataFrame(columns=REPORT_COLS)
    else:
        df_exist = pd.DataFrame(columns=REPORT_COLS)

    # 將 daily_rows 轉成 DataFrame，並用日期欄取代當日列
    df_daily = pd.DataFrame(daily_rows)
    if not df_daily.empty:
        # 加上庫存筆數與庫存加總（使用 summary 的值）
        df_daily['庫存筆數'] = summary['stock_count']
        df_daily['庫存加總'] = summary['stock_total']
        # 與現有檔合併：先刪除同日期列，再 append
        if '日期' in df_exist.columns:
            df_exist = df_exist[df_exist['日期'].isin(df_daily['日期']) == False]
        df_new = pd.concat([df_exist, df_daily[REPORT_COLS]], ignore_index=True).sort_values(by='日期')
    else:
        df_new = df_exist

    try:
        df_new.to_excel(report_path, index=False)
    except Exception as e:
        # 若寫檔失敗，不阻斷使用者查詢
        print(f"[WARN] 寫入報表檔失敗: {e}")

    # Chart 資料：以 daily_rows 作為 labels & sales/profit series
    chart_labels = [r['日期'] for r in daily_rows]
    chart_sales = [float(r['銷貨加總']) for r in daily_rows]
    chart_profits = [float(r['毛利']) for r in daily_rows]
    # stock_totals 這邊我們用每日相同的 stock_total（如需每日庫存快照需額外計算）
    chart_stock = [float(summary['stock_total']) for _ in daily_rows]

    # 寫入操作日誌（詳細一點）
    user_acc = session.get('account', '未知')
    user_name = session.get('name', '未知')
    write_log(user_acc, user_name, f"查詢月報表：{selected_year}年{selected_month}月（銷貨單數：{summary['sales_order_count']}，銷貨總額：{summary['sales_total']:.2f}，毛利：{summary['gross_profit']:.2f}）")

    # 傳遞到模板
    return render_template(
        "admin/report.html",
        selected_year=selected_year,
        selected_month=selected_month,
        months=range(1,13),
        summary=summary,
        daily_rows=daily_rows,
        by_item=by_item,
        chart_labels=chart_labels,
        chart_sales=chart_sales,
        chart_profits=chart_profits,
        chart_stock=chart_stock
    )

@report_bp.route('/export_pdf/<int:year>/<int:month>')
def export_pdf(year, month):
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.pagesizes import A4
    import io

    result = compute_month_report(year, month)
    summary = result['summary']
    daily_rows = result['daily_rows']
    by_item = result['by_item']

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)

    # 字型與樣式
    style_title = ParagraphStyle(name='Title', fontName='msjh', fontSize=20, leading=24, alignment=1, spaceAfter=12)  # 左對齊
    style_header = ParagraphStyle(name='Header', fontName='msjh', fontSize=12, leading=14, alignment=0, spaceAfter=6, textColor=colors.black)
    style_normal = ParagraphStyle(name='Normal', fontName='msjh', fontSize=10, leading=12, textColor=colors.black)
    style_wrap = ParagraphStyle(name='Wrap', fontName='msjh', fontSize=10, leading=12, textColor=colors.black)

    elements = []

    # 標題
    elements.append(Paragraph(f"{year} 年 {month} 月份 報表統計", style_title))

    # ================= Summary =================
    summary_table_data = [
        [Paragraph("庫存筆數", style_normal), summary['stock_count'],
         Paragraph("庫存總價", style_normal), f"{summary['stock_total']:.2f}"],
        [Paragraph("銷貨筆數", style_normal), summary['sales_order_count'],
         Paragraph("銷貨總額", style_normal), f"{summary['sales_total']:.2f}"],
        [Paragraph("毛利", style_normal), '', Paragraph(f"{summary['gross_profit']:.2f}", style_normal), '']
    ]
    t_summary = Table(summary_table_data, colWidths=[3*cm, 3*cm, 3*cm, 3*cm], hAlign='LEFT')
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,1), colors.lightblue),
        ('SPAN', (0,2), (1,2)),
        ('SPAN', (2,2), (3,2)),  # 這裡後面的格子放金額
        ('ALIGN', (1,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('FONTNAME', (0,0), (-1,-1), 'msjh'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('TEXTCOLOR', (0,0), (-1,1), colors.black),
    ]))
    elements.append(t_summary)
    elements.append(Spacer(1, 0.5*cm))

    # ================= 日別統計 =================
    elements.append(Paragraph("日別統計", style_header))
    table_data = [['日期', '銷貨筆數', '銷貨加總', '毛利']]
    for r in daily_rows:
        table_data.append([r['日期'], r['銷貨筆數'], f"{r['銷貨加總']:.2f}", f"{r['毛利']:.2f}"])

    col_widths = [4*cm, 3*cm, 4*cm, 4*cm]
    t_daily = Table(table_data, colWidths=col_widths, repeatRows=1, hAlign='LEFT')
    t_daily.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.black),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('FONTNAME', (0,0), (-1,-1), 'msjh'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(t_daily)
    elements.append(Spacer(1, 0.5*cm))

    # ================= 品項毛利明細 =================
    elements.append(Paragraph("按品項毛利明細", style_header))
    table_data2 = [['品名', '銷貨總額', '進貨總額', '毛利']]
    for item, v in by_item.items():
        table_data2.append([Paragraph(str(item), style_wrap),
                            f"{v['sales_total']:.2f}",
                            f"{v['purchase_total']:.2f}",
                            f"{v['profit']:.2f}"])

    col_widths2 = [6*cm, 3*cm, 3*cm, 3*cm]
    t2 = Table(table_data2, colWidths=col_widths2, repeatRows=1, hAlign='LEFT')
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.lightgreen),
        ('TEXTCOLOR', (0,0), (-1,0), colors.black),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('FONTNAME', (0,0), (-1,-1), 'msjh'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(t2)

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'報表_{year}_{month}.pdf',
        mimetype='application/pdf'
    )
