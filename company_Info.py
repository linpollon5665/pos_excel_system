import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from logs import write_log

company_info_bp = Blueprint("company_info", __name__)

DATA_DIR = "data"
COMPANY_FILE = os.path.join(DATA_DIR, "公司資訊.xlsx")
COMPANY_COLS = ["ID", "公司名稱", "統一編號", "電話", "傳真(FAX)", "地址"]

def ensure_file():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(COMPANY_FILE):
        pd.DataFrame(columns=COMPANY_COLS).to_excel(COMPANY_FILE, index=False)

def read_file():
    ensure_file()
    return pd.read_excel(COMPANY_FILE, dtype=str)

def write_file(df):
    df.to_excel(COMPANY_FILE, index=False)

def company_summary(row):
    return (f"公司名稱: {row['公司名稱']}, 統一編號: {row['統一編號']}, 電話: {row['電話']}, "
            f"傳真(FAX): {row['傳真(FAX)']}, 地址: {row['地址']}")

@company_info_bp.route("/company_info", methods=["GET", "POST"])
def view():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以新增編輯公司資料")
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
                df_all.at[i, "公司名稱"] = request.form["公司名稱"]
                df_all.at[i, "統一編號"] = request.form["統一編號"]
                df_all.at[i, "電話"] = request.form["電話"]
                df_all.at[i, "傳真(FAX)"] = request.form["傳真(FAX)"]
                df_all.at[i, "地址"] = request.form["地址"]
                flash("公司資料已更新")

                new_data = df_all.loc[i]
                log_msg = (f"公司資料 編輯 ID={form_id}，"
                           f"舊資料[{company_summary(old_data)}]，"
                           f"新資料[{company_summary(new_data)}]")
                write_log(session.get('account'), session.get('name'), log_msg)
        else:  # 新增
            new_id = 1 if df_all.empty else df_all["ID"].astype(int).max() + 1
            new_data = {
                "ID": new_id,
                "公司名稱": request.form["公司名稱"],
                "統一編號": request.form["統一編號"],
                "電話": request.form["電話"],
                "傳真(FAX)": request.form["傳真(FAX)"],
                "地址": request.form["地址"]
            }
            df_all = pd.concat([df_all, pd.DataFrame([new_data])], ignore_index=True)
            flash("新增公司成功")

            log_msg = f"公司資料 新增 ID={new_id}，資料[{company_summary(new_data)}]"
            write_log(session.get('account'), session.get('name'), log_msg)

        write_file(df_all)
        return redirect(url_for("company_info.view"))

    return render_template("company_info.html",
                           companies=df.to_dict(orient="records"),
                           keyword=keyword)

@company_info_bp.route("/company_info/delete/<int:company_id>")
def delete(company_id):
    df = read_file()
    idx = df[df["ID"].astype(int) == company_id].index
    if not idx.empty:
        deleted_data = df.loc[idx[0]]
        df = df.drop(idx).reset_index(drop=True)
        df["ID"] = range(1, len(df) + 1)
        write_file(df)
        flash("公司資料已刪除")

        log_msg = f"公司資料 刪除 ID={company_id}，資料[{company_summary(deleted_data)}]"
        write_log(session.get('account'), session.get('name'), log_msg)

    return redirect(url_for("company_info.view"))