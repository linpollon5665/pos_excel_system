import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from logs import write_log

manufacturer_info_bp = Blueprint("manufacturer_info", __name__)

DATA_DIR = "data"
MANUFACTURER_FILE = os.path.join(DATA_DIR, "客戶資料.xlsx")
MANUFACTURER_COLS = ["ID", "客戶名稱", "統一編號", "電話", "傳真(FAX)", "地址", "備註"]

def ensure_file():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(MANUFACTURER_FILE):
        pd.DataFrame(columns=MANUFACTURER_COLS).to_excel(MANUFACTURER_FILE, index=False)

def read_file():
    ensure_file()
    return pd.read_excel(MANUFACTURER_FILE, dtype=str)

def write_file(df):
    df.to_excel(MANUFACTURER_FILE, index=False)

def manufacturer_summary(row):
    return (f"客戶名稱: {row['客戶名稱']}, 統一編號: {row['統一編號']}, 電話: {row['電話']}, "
            f"傳真(FAX): {row['傳真(FAX)']}, 地址: {row['地址']}, 備註: {row['備註']}")

@manufacturer_info_bp.route("/manufacturer_info", methods=["GET", "POST"])
def view():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以查詢客戶資料")
        return redirect(url_for("main.index"))

    ensure_file()
    df = read_file()

    keyword = request.args.get("keyword", "").strip()
    if keyword:
        df = df[df.apply(lambda row: keyword in row.to_string(), axis=1)]

    if request.method == "POST":
        form_id = request.form.get("ID")
        df_all = read_file()

        if form_id:  # 編輯
            idx = df_all[df_all["ID"].astype(str) == form_id].index
            if not idx.empty:
                i = idx[0]
                old_data = df_all.loc[i].copy()
                df_all.at[i, "客戶名稱"] = request.form["客戶名稱"]
                df_all.at[i, "統一編號"] = request.form["統一編號"]
                df_all.at[i, "電話"] = request.form["電話"]
                df_all.at[i, "傳真(FAX)"] = request.form["傳真(FAX)"]
                df_all.at[i, "地址"] = request.form["地址"]
                df_all.at[i, "備註"] = request.form["備註"]
                flash("客戶資料已更新")

                new_data = df_all.loc[i]
                log_msg = (f"客戶資料 編輯 ID={form_id}，"
                           f"舊資料[{manufacturer_summary(old_data)}]，"
                           f"新資料[{manufacturer_summary(new_data)}]")
                write_log(session.get('account'), session.get('name'), log_msg)
        else:  # 新增
            new_id = 1 if df_all.empty else df_all["ID"].astype(int).max() + 1
            new_data = {
                "ID": new_id,
                "客戶名稱": request.form["客戶名稱"],
                "統一編號": request.form["統一編號"],
                "電話": request.form["電話"],
                "傳真(FAX)": request.form["傳真(FAX)"],
                "地址": request.form["地址"],
                "備註": request.form["備註"]
            }
            df_all = pd.concat([df_all, pd.DataFrame([new_data])], ignore_index=True)
            flash("新增客戶成功")

            log_msg = f"客戶資料 新增 ID={new_id}，資料[{manufacturer_summary(new_data)}]"
            write_log(session.get('account'), session.get('name'), log_msg)

        write_file(df_all)
        return redirect(url_for("manufacturer_info.view"))

    return render_template("admin/manufacturer_info.html",
                           manufacturers=df.to_dict(orient="records"),
                           keyword=keyword)

@manufacturer_info_bp.route("/manufacturer_info/delete/<int:mid>")
def delete(mid):
    df = read_file()
    idx = df[df["ID"].astype(int) == mid].index
    if not idx.empty:
        deleted_data = df.loc[idx[0]]
        df = df.drop(idx).reset_index(drop=True)
        df["ID"] = range(1, len(df) + 1)
        write_file(df)
        flash("客戶資料已刪除")

        log_msg = f"客戶資料 刪除 ID={mid}，資料[{manufacturer_summary(deleted_data)}]"
        write_log(session.get('account'), session.get('name'), log_msg)

    return redirect(url_for("manufacturer_info.view"))