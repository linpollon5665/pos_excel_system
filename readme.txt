pip install Flask pandas openpyxl

pip install -r requirements.txt

啟動虛擬環境
.venv\Scripts\activate

加上write_log(細一點)並在修改過的地方加上註解

pyinstaller --onefile --add-data "static/fonts/msjh.ttf;static/fonts" --add-data "templates;templates" --add-data "data;data" --add-data "static;static" main.py

pos_excel_system/
├── main.py                 # 主程式，負責啟動 Flask app，註冊 Blueprint，整合功能(啟動檢查是否有 data/ 、使用者資料.xlsx、商品庫存.xlsx、銷貨紀錄.xlsx、進貨紀錄.xlsx、分類.xlsx，若沒有則自動建立並產生欄位)
├── init_data.py            # 初始化資料夾與 Excel 檔案
├── auth.py                 # 登入 / 登出邏輯
├── main_routes.py          # 首頁與 admin 管理頁
├── stock.py                # 庫存紀錄：增刪查改商品，存取 '庫存紀錄..xlsx'
├── sales.py                # 銷售管理：銷貨紀錄增刪查改，存取 '銷貨紀錄.xlsx'
├── purchases.py            # 進貨管理：進貨紀錄增刪查改，存取 '進貨紀錄.xlsx'
├── users.py                # 使用者管理：登入驗證、使用者資料增刪改查，存取 '使用者資料.xlsx'
├── data/                   # 資料夾，存放 Excel 檔案
│   ├── 使用者資料.xlsx      # 使用者資訊，欄位：ID、姓名、帳號、密碼(明碼)、電話、性別(男、女)、權限(user、admin)
│   ├── 庫存紀錄.xlsx        # 庫存紀錄，欄位：ID、品名、分類(讀取分類.xlsx下拉式選單)、單位、單價、數量、總價、備註(可不輸入)
│   ├── 銷貨紀錄.xlsx        # 銷貨紀錄，欄位：ID、銷貨單號(年日期0000001)、日期時間、客戶名稱、品名、數量、單價、單位、總價、備註(可不輸入)
│   ├── 進貨紀錄.xlsx        # 進貨紀錄，欄位：ID、日期時間、供應商名稱、品名、數量、單價、單位、總價、備註(可不輸入)
│   └── 分類.xlsx            # 庫存商品分類，欄位：ID、分類
├── templates/              # HTML 模板
│   ├── base.html           # 基底模板，包含 navbar、footer、CSS/JS 引用
│   ├── dashboard.html      # 首頁，儀表板或選單
│   ├── admin_page.html     # 管理員專區頁面(儀錶板 顯示操作紀錄卡片、使用者管理卡片)
│   ├── user_manage.html    # 使用者管理（新增/編輯/刪除/查詢 使用者資料.xlsx ，權限 admin才能查看）
│   ├── sales_pdf.html      # PDF模板
│   ├── stock.html          # 庫存查詢頁面（商品列表 庫存紀錄.xlsx）
│   ├── purchase.html       # 進貨頁面（新增/編輯/刪除/查詢 寫入庫存紀錄..xlsx）
│   ├── sale_add.html       # 銷貨頁面（新增/編輯/刪除/查詢 先讀取庫存紀錄..xlsx）
│   ├── privacy.html        # 隱私權政策頁面
│   ├── terms.html          # 服務條款頁面
│   ├── logs.html           # 操作紀錄查詢(權限 admin才能查看)
│   └── login.html          # 使用者登入頁面
├── static/                 # 靜態資源 (CSS、JS、圖片等)
│   └── style.css           # 全站共用 CSS (可用 Bootstrap 或自訂)
├── requirements.txt        # Python 依賴套件清單（flask、pandas、openpyxl 等）
└── readme.txt              # 檔案結構說明檔txt
'報表統計.xlsx': ['日期時間', '庫存筆數', '庫存加總', '銷貨筆數', '銷貨加總', '毛利'],

我想每天下午(可手動選擇時間、選擇後每天都照這時間執行)讀取 庫存紀錄.xlsx 筆數、所有的總價加總，銷貨明細.xlsx 筆數、所有的總價加總(顯示在report.html)，然後自動檢查建立寫入 報表統計_年月.xlsx(欄位：日期(自動產生)、庫存筆數、庫存加總、銷貨筆數、銷貨加總、毛利)。

美化排版顏色、響應式排版、手機、Bootstrap 、按鈕卡片風格
卡片大一點、立體一點、加淺色系顏色
加入按鈕 hover 動畫、卡片浮動效果
把 main.py 拆成 Blueprint 架構


只限admin才能開啟
# 🔹 權限檢查
    if "account" not in session:
       flash("請先登入")
      return redirect(url_for("auth.login"))

    if session.get("role") != "admin":
      flash("只有管理員可以刪除公司資料")
     return redirect(url_for("main.index"))

幫我 直接整合好完整的 sales.py 版本

錯誤訊息會用 Bootstrap Modal 小視窗顯示

應收帳款、應付帳款管理。

銷售報表：依商品、客戶、時間統計銷售額。

進貨報表：依供應商、商品、時間統計進貨額。

毛利分析：銷售額 – 成本。


使用者資料.xlsx
ID	姓名	帳號	密碼	電話	性別	權限
自動編號	使用者名稱	登入帳號	明碼密碼	手機	男/女	user/admin

庫存紀錄..xlsx
ID	品名	分類	單位	單價	數量	總價	備註

銷貨紀錄.xlsx
ID	銷貨單號	日期時間	客戶名稱	品名	數量	單價	單位	總價	備註
'銷貨紀錄.xlsx': ['ID', '銷貨單號', '日期時間', '客戶名稱', '品名', '數量', '單價', '單位', '總價', '備註'],

進貨紀錄.xlsx
ID	日期時間	供應商名稱	品名	數量	單價	單位	總價	備註

分類.xlsx
ID	分類
自動編號	類別名稱（如 食品、日用品等）

1. main.py
建立 Flask app 實例

載入與註冊 Blueprint（users、stock、sales、purchases）

設定全域錯誤處理、登入驗證攔截器（@app.before_request）

啟動伺服器

2. users.py
使用者登入、登出功能

使用者資料管理（新增、刪除、修改權限）

密碼儲存要加密（bcrypt 或 werkzeug.security）

權限控管：管理員 vs 一般使用者

使用 Excel (使用者資料.xlsx) 作為資料庫，讀取與更新

3. stock.py
商品新增、修改、刪除功能

庫存數量管理（修改商品數量時，同步更新庫存）

讀寫 商庫存紀錄..xlsx

庫存查詢、顯示目前所有商品及庫存狀態

安全庫存警示功能（可選）

4. sales.py
新增銷貨紀錄（自動產生銷貨單號）

銷貨紀錄查詢（依條件篩選，如日期、商品、客戶等）

刪除銷貨紀錄（管理員權限）

更新庫存數量（銷貨出庫時庫存減少）

讀寫 銷貨紀錄.xlsx

5. purchases.py
新增進貨紀錄（自動產生進貨單號）

進貨紀錄查詢

更新庫存數量（進貨入庫時庫存增加）

讀寫 進貨紀錄.xlsx

6. templates/
使用 Bootstrap 5 製作響應式頁面

base.html 包含 navbar 與共用樣式

各頁面擴展 base.html，並以 block 定義各自內容

確保表格、表單、按鈕統一風格且手機友好

7. static/
儲存所有靜態檔案

建議用 Bootstrap CDN，搭配少量自訂 CSS 調整配色、字型、按鈕樣式等

進階建議
Excel 檔案存取：
使用 pandas 讀取與寫入 Excel，但要注意同時存取時的檔案鎖定問題，避免資料衝突

資料驗證與錯誤處理：
表單輸入需驗證（數字、必填欄位等），後端也要檢查並給予友善錯誤訊息

安全性：
使用者密碼需加密存放，登入時比對加密後密碼
權限管理嚴格區分，不允許普通使用者執行管理員操作

API 設計：
後端建議分 Blueprint 管理，API 回傳 JSON，前端用 JavaScript 非同步更新（如修改權限、刪除）更流暢

日誌與操作紀錄：
可考慮紀錄管理員操作日誌，方便稽核




