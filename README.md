# Aero 系列新品資料整理（Week13 課堂範例1・04 工作交付）

主管交辦的新品宣傳資料整理：把散亂的產品文字檔統一格式、宣傳圖片轉 WebP、產品圖去背，再做一個展示頁試跑。

**請從 [`04 工作交付/00_交付說明.md`](04%20工作交付/00_交付說明.md) 開始看。**

## 目錄結構

| 資料夾 | 內容 |
|---|---|
| `01 workspace/` | 原檔：交辦說明 `introduction.md`、提醒 `notes.txt`、待辦 `tasks.txt` |
| `02 text_input/` | 原檔：10 份產品文字檔 |
| `03-1 conversion/` | 原檔：5 張場地照片 |
| `03-2 background-removal/` | 原檔：6 張產品照片 |
| `04 工作交付/` | **整理成果**：計畫、確認紀錄、待辦清單、產品文案、WebP 圖片、去背圖、展示頁、處理程式 |

`01`～`03` 是原始資料，沒有修改過（`04 工作交付/tools/原檔指紋.json` 記錄了每個檔案的 SHA-256）。

## 快速開始

- 看展示頁：雙擊 `04 工作交付/4_產品展示頁/index.html`。部署成網站時，最外層的 `index.html` 會自動跳到展示頁（Vercel 匯入時 Framework 選 Other，不用 build）
- 從原檔重新產生全部成果並檢查：

```bash
pip install pillow opencv-python numpy
python "04 工作交付/tools/pipeline.py" all
```

最後會印出檢查結果，包括原檔有沒有被改動、圖片尺寸、產品數量。
