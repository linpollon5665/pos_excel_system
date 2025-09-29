import os
import shutil
import zipfile
from datetime import datetime
from flask import Blueprint, render_template, send_file, request, redirect, url_for, flash
from werkzeug.utils import secure_filename

from logs import write_log

systemback_bp = Blueprint("systemback", __name__)

DATA_FOLDER = os.path.join(os.getcwd(), "data")
BACKUP_FOLDER = os.path.join(os.getcwd(), "backup_temp")  # 臨時壓縮檔位置
os.makedirs(BACKUP_FOLDER, exist_ok=True)

@systemback_bp.route("/systemback")
def view():
    return render_template("systemback.html")

# 備份功能
@systemback_bp.route("/systemback/backup")
def backup():
    try:
        # 檔名格式：data_backup_YYYYMMDD.zip
        date_str = datetime.now().strftime("%Y%m%d")
        zip_filename = f"data_backup_{date_str}.zip"
        zip_path = os.path.join(BACKUP_FOLDER, zip_filename)

        # 如果已存在舊檔案就刪除
        if os.path.exists(zip_path):
            os.remove(zip_path)

        # 壓縮 /data 資料夾
        shutil.make_archive(zip_path.replace(".zip", ""), 'zip', DATA_FOLDER)

        # 呼叫寫入日誌，使用 session 或其他方式取得帳號姓名
        account = None
        name = None
        if 'account' in request.cookies:
            account = request.cookies.get('account')
        # 這邊你可以改成從 session 取，示範如下：
        from flask import session
        account = session.get('account', 'unknown')
        name = session.get('name', 'unknown')

        write_log(account, name, "系統備份成功")

        # 提供下載
        return send_file(zip_path, as_attachment=True)

    except Exception as e:
        flash(f"備份失敗：{e}", "danger")
        return redirect(url_for("systemback.view"))

# 還原功能
@systemback_bp.route("/systemback/restore", methods=["POST"])
def restore():
    try:
        if "file" not in request.files:
            flash("沒有選擇檔案", "danger")
            return redirect(url_for("systemback.view"))

        file = request.files["file"]
        if file.filename == "":
            flash("沒有選擇檔案", "danger")
            return redirect(url_for("systemback.view"))

        filename = secure_filename(file.filename)
        upload_path = os.path.join(BACKUP_FOLDER, filename)
        file.save(upload_path)

        # 解壓縮到 /data
        with zipfile.ZipFile(upload_path, 'r') as zip_ref:
            zip_ref.extractall(DATA_FOLDER)
        # 寫入日誌
        from flask import session
        account = session.get('account', 'unknown')
        name = session.get('name', 'unknown')
        write_log(account, name, "系統還原成功")

        flash("還原完成", "success")
        return redirect(url_for("systemback.view"))

    except Exception as e:
        flash(f"還原失敗：{e}", "danger")
        return redirect(url_for("systemback.view"))
