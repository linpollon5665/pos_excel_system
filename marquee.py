from flask import Blueprint, render_template, request, redirect, session, url_for, flash
import json
import os

from logs import write_log

marquee_bp = Blueprint("marquee", __name__, template_folder="templates")

DATA_FILE = "data/marquee.json"

# 確保資料夾與檔案存在
if not os.path.exists("data"):
    os.makedirs("data")
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False)


@marquee_bp.route("/marquee", methods=["GET", "POST"])
def view():
    if request.method == "POST":
        # 只保留 10 筆非空訊息
        messages = [request.form.get(f"msg{i}", "").strip() for i in range(1, 11)]
        messages = [msg for msg in messages if msg]

        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)

        # 寫入 log
        user_account = session.get("account", "未知")
        user_name = session.get("name", "未知")
        log_msg = f"更新跑馬燈訊息：{messages}"
        write_log(user_account, user_name, log_msg)

        flash("跑馬燈訊息已更新", "success")
        return redirect(url_for("marquee.view"))

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        messages = json.load(f)

    return render_template("marquee.html", messages=messages)

@marquee_bp.route("/get_marquee")
def get_marquee():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        messages = json.load(f)
    return {"messages": messages}
