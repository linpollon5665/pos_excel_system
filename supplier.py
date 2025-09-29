import os
import pandas as pd
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from logs import write_log

supplier_bp = Blueprint("supplier", __name__)

DATA_DIR = "data"
SUPPLIER_PATH = os.path.join(DATA_DIR, "供應商資料.xlsx")
SUPPLIER_COLUMNS = ["ID", "供應商名稱", "統一編號", "電話", "傳真(FAX)", "地址", "備註"]

def ensure_file():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(SUPPLIER_PATH):
        pd.DataFrame(columns=SUPPLIER_COLUMNS).to_excel(SUPPLIER_PATH, index=False)

def read_file():
    ensure_file()
    return pd.read_excel(SUPPLIER_PATH, dtype=str)

def write_file(df):
    df.to_excel(SUPPLIER_PATH, index=False)

@supplier_bp.route("/supplier", methods=["GET", "POST"])
def view():
    if "account" not in session:
        flash("請先登入")
        return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
        flash("只有管理員可以查詢供應商資料")
        return redirect(url_for("main.index"))

    ensure_file()
    df = read_file()

    keyword = request.args.get("keyword", "").strip()
    if keyword:
        df = df[df.apply(lambda row: keyword in row.to_string(), axis=1)]

    if request.method == "POST":
        form_id = request.form.get("ID")
        df_all = read_file()

        def supplier_summary(row):
            # 產生簡短摘要，方便記錄變動內容
            return (f"名稱: {row['供應商名稱']}, 統編: {row['統一編號']}, "
                    f"電話: {row['電話']}, 傳真: {row['傳真(FAX)']}, 地址: {row['地址']}, 備註: {row['備註']}")

        if form_id:  # 編輯
            idx = df_all[df_all["ID"].astype(str) == form_id].index
            if not idx.empty:
                i = idx[0]
                old_data = df_all.loc[i].copy()
                df_all.at[i, "供應商名稱"] = request.form["供應商名稱"]
                df_all.at[i, "統一編號"] = request.form["統一編號"]
                df_all.at[i, "電話"] = request.form["電話"]
                df_all.at[i, "傳真(FAX)"] = request.form["傳真(FAX)"]
                df_all.at[i, "地址"] = request.form["地址"]
                df_all.at[i, "備註"] = request.form["備註"]
                flash("供應商資料已更新")

                new_data = df_all.loc[i]
                log_action = (f"編輯供應商 ID={form_id}，"
                              f"舊資料[{supplier_summary(old_data)}]，"
                              f"新資料[{supplier_summary(new_data)}]")
                write_log(session.get('account'), session.get('name'), log_action)
        else:  # 新增
            new_id = 1 if df_all.empty else df_all["ID"].astype(int).max() + 1
            new_data = {
                "ID": new_id,
                "供應商名稱": request.form["供應商名稱"],
                "統一編號": request.form["統一編號"],
                "電話": request.form["電話"],
                "傳真(FAX)": request.form["傳真(FAX)"],
                "地址": request.form["地址"],
                "備註": request.form["備註"]
            }
            df_all = pd.concat([df_all, pd.DataFrame([new_data])], ignore_index=True)
            flash("新增供應商成功")

            log_action = f"新增供應商 ID={new_id}，資料[{supplier_summary(new_data)}]"
            write_log(session.get('account'), session.get('name'), log_action)

        write_file(df_all)
        return redirect(url_for("supplier.view"))

    return render_template("admin/supplier.html",
                           manufacturers=df.to_dict(orient="records"),
                           keyword=keyword)

@supplier_bp.route("/supplier/delete/<int:mid>")
def delete(mid):
    df = read_file()
    idx = df[df["ID"].astype(int) == mid].index
    if not idx.empty:
        deleted_data = df.loc[idx[0]]
        df = df.drop(idx).reset_index(drop=True)
        df["ID"] = range(1, len(df) + 1)
        write_file(df)
        flash("供應商資料已刪除")

        def supplier_summary(row):
            return (f"名稱: {row['供應商名稱']}, 統編: {row['統一編號']}, "
                    f"電話: {row['電話']}, 傳真: {row['傳真(FAX)']}, 地址: {row['地址']}, 備註: {row['備註']}")

        log_action = f"刪除供應商 ID={mid}，資料[{supplier_summary(deleted_data)}]"
        write_log(session.get('account'), session.get('name'), log_action)

    return redirect(url_for("supplier.view"))