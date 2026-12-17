# 台股選股程式（GitHub 網頁版）

靜態網頁，資料日期 2026-12-16，資料不會自動更新。內容：49 條選股條件（名稱、公式、照片原編號）、第 11／12／45／46／48 條名單、同時符合多條條件的股票置頂，名單可搜尋、排序。僅呈現篩選結果，不構成買賣建議。

## 上傳步驟（自己上傳到 GitHub Pages）

1. 登入 GitHub，右上角「＋」→「New repository」。
2. Repository name 取一個英文名字（例如 `taiwan-stock-screener`），選 **Public**（公開），按「Create repository」。
3. 在新倉庫頁面按「uploading an existing file」或「Add file」→「Upload files」，把解壓縮出來的 **index.html** 和 **data.json** 兩個檔案拖進去（README.md 可傳可不傳），按「Commit changes」。
4. 進倉庫的「Settings」→ 左邊選單「Pages」。
5. 「Build and deployment」→ Source 選「Deploy from a branch」，Branch 選 **main**、資料夾選「/ (root)」，按「Save」。
6. 等 1–2 分鐘，重新整理 Pages 設定頁，會出現網址，格式是：
   `https://你的帳號.github.io/倉庫名/`
   打開就是選股網頁，手機也能看，可以把網址傳給朋友。

注意：免費版 GitHub Pages 是公開的，任何人有連結都能看。裡面只有選股條件和公開股價資料，沒有個人資料。

## 之後更新資料

1. 跟小礦說「更新 GitHub 版資料」，小礦會給你一份新的 **data.json**（資料日期會更新）。
2. 到倉庫頁面「Add file」→「Upload files」，上傳新的 data.json，GitHub 會問是否覆蓋，按「Commit changes」。
3. 等 1–2 分鐘，網頁就是新資料，網址不變。index.html 不用重傳。
