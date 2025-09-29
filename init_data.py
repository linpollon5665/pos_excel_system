from datetime import datetime
import os
import pandas as pd

now = datetime.now()
date_str = now.strftime('%Y-%m-%d')

DATA_DIR = 'data'
FILES = {
    '使用者資料.xlsx': ['ID', '姓名', '帳號', '密碼', '電話', '性別', '權限'],
    '庫存紀錄.xlsx': ['ID', '品名', '分類', '單位', '單價', '數量', '總價', '備註'],
    '銷貨單.xlsx': ['銷貨單號', '日期時間', '客戶名稱', '備註'],
    '銷貨明細.xlsx': ['銷貨單號', '項次', "分類", '品名', '數量', '單價', '單位', '總價'],
    '進貨紀錄.xlsx': ['ID', '日期時間', '分類', '供應商名稱', '品名', '數量', '單價', '單位', '總價', '備註'],
    '分類.xlsx': ['ID', '分類'],
    '操作紀錄.xlsx': ['ID', '日期時間', '帳號', '姓名', '操作'],
    '公司資訊.xlsx': ['ID', '公司名稱', '統一編號', '電話', '傳真(FAX)', '地址'],
    '客戶資料.xlsx': ['ID', '客戶名稱', '統一編號', '電話', '傳真(FAX)', '地址', '備註'],
    '供應商資料.xlsx': ['ID', '供應商名稱', '統一編號', '電話', '傳真(FAX)', '地址', '備註'],
    '{date_str}_操作紀錄.xlsx': ['ID', '日期時間', '帳號', '姓名', '操作'],
}

DEFAULT_USER = ['1', '管理者', 'boss', '123456', '0912345678', '男', 'admin']
DEFAULT_MANUFACTURER = ['1', '進貨沖銷', '000000', '0000000', '000000', '台灣', '進貨沖銷']

def initialize_all():
    os.makedirs(DATA_DIR, exist_ok=True)
    for filename, columns in FILES.items():
        # 如果檔名裡有 {date_str}，要用 format() 替換成當天日期字串
        real_filename = filename.format(date_str=date_str)
        path = os.path.join(DATA_DIR, real_filename)
        if not os.path.exists(path):
            df = pd.DataFrame(columns=columns)
            # 預設新增一筆管理者帳號
            if real_filename == '使用者資料.xlsx':
                df.loc[0] = DEFAULT_USER
            # 預設新增一筆進貨沖銷供應商
            elif real_filename == '客戶資料.xlsx':
                df.loc[0] = DEFAULT_MANUFACTURER
            df.to_excel(path, index=False)
