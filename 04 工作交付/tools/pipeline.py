"""Aero 系列新品資料整理：一支程式跑完全部步驟。

用法（在 Week13課堂範例1/ 底下執行）：
    python "04 工作交付/tools/pipeline.py" all
    python "04 工作交付/tools/pipeline.py" text      # 只跑某一步
可以用的步驟：snapshot text webp cutout page check all
原始資料夾不在上一層時，加 --src <放 01～03 的資料夾>。

需要：Python 3.9 以上，pip install pillow opencv-python numpy
"""
import argparse
import csv
import hashlib
import json
import re
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent          # 04 工作交付/
TOOLS = OUT / "tools"
SOURCE_DIRS = ["01 workspace", "02 text_input", "03-1 conversion", "03-2 background-removal"]

# 去背圖對應的產品編號（03-2 的檔名沒有編號，照產品名稱對）
CUTOUT_OF = {"P101": "mouse", "P102": "presenter", "P201": "usb-drive",
             "P301": "headset", "P401": "laptop", "P403": "glass-bottle"}
VENUE_NAME = {"classroom-101": "一般教室 101", "classroom-102": "一般教室 102",
              "meeting-room-201": "會議室 201", "computer-room-301": "電腦教室 301",
              "lecture-hall-401": "演講廳 401"}
WEBP_SIZES = {"1280": 1280, "320": 320}                 # 資料夾名稱: 最長邊（notes.txt）


def log(step, msg):
    print(f"[{step}] {msg}")


# ---------------------------------------------------------------- 0. 原檔指紋
def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprints(src):
    return {str(p.relative_to(src)).replace("\\", "/"): sha256(p)
            for d in SOURCE_DIRS for p in sorted((src / d).rglob("*")) if p.is_file()}


def step_snapshot(src):
    fp = fingerprints(src)
    (TOOLS / "原檔指紋.json").write_text(json.dumps(fp, ensure_ascii=False, indent=2), encoding="utf-8")
    log("snapshot", f"記錄 {len(fp)} 個原檔的 SHA-256")


# ---------------------------------------------------------------- 1. 產品文案
FIELD_ALIAS = {"product": "編號", "id": "編號", "name": "名稱", "category": "分類",
               "price": "定價", "feature": "特色", "features": "特色"}
FIELD_LINE = re.compile(r"^(?P<key>[^:：=|]+?)\s*[:：=|]\s*(?P<val>.+)$")


def read_fields(path):
    fields = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = FIELD_LINE.match(raw.strip())
        if m:
            key = m["key"].strip()
            fields[FIELD_ALIAS.get(key.lower(), key)] = m["val"].strip()
    # 旗艦無線耳機.txt：沒有編號欄，編號寫在名稱後面的括號裡
    m = re.match(r"^(?P<name>.+?)\s*[（(](?P<id>P\d{3})[）)]$", fields.get("名稱", ""))
    if m and "編號" not in fields:
        fields["編號"], fields["名稱"] = m["id"], m["name"]
    return fields


def to_price(text):
    m = re.search(r"\d[\d,]*", text or "")
    return int(m.group().replace(",", "")) if m else None


def to_features(text):
    if not text:
        return []
    text = text.rstrip("。")
    text = re.sub(r"^主打", "", text)
    text = re.sub(r"[，,]\s*另外", "、", text)
    return [t.strip() for t in re.split(r"[、，,]", text) if t.strip()]


def merge_features(old, new):
    """P401 有兩份：同一件事取寫得比較完整的那個（「原廠保護套」→「隨貨附贈原廠保護套」）。"""
    result = list(old)
    for f in new:
        same = [i for i, o in enumerate(result) if o in f or f in o]
        if not same:
            result.append(f)
        elif len(f) > len(result[same[0]]):
            result[same[0]] = f
    return result


def step_text(src):
    folder = src / "02 text_input"
    files = sorted(folder.glob("*.txt"))
    products, issues = {}, []
    for f in files:
        rec = read_fields(f)
        pid = rec["編號"]
        feats = to_features(rec.get("特色"))
        if pid in products:
            p = products[pid]
            p["特色"] = merge_features(p["特色"], feats)
            p["來源檔案"].append(f.name)
            issues.append(f"{pid} 出現在兩份檔案，已合併成一筆")
            continue
        products[pid] = {"編號": pid, "名稱": rec.get("名稱"), "分類": rec.get("分類"),
                         "定價": to_price(rec.get("定價")), "特色": feats,
                         "狀態": "已確認", "備註": [], "圖片": None, "來源檔案": [f.name]}

    # 01 workspace 裡提到要確認的事
    products["P301"]["備註"].append("早鳥定價尚未確認，目前先用檔案上的 3990（notes.txt）")
    products["P403"]["備註"] += ["定價待確認", "原檔沒有分類和特色",
                                 "是否放進首波型錄尚未確認（tasks.txt）"]
    for pid, p in products.items():
        if p["備註"]:
            p["狀態"] = "需確認"
        if pid in CUTOUT_OF:
            p["圖片"] = f"{CUTOUT_OF[pid]}.png"
        else:
            p["備註"].append("沒有產品照片")

    items = [products[k] for k in sorted(products)]
    dst = OUT / "1_產品文案"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "products.json").write_text(json.dumps(
        {"專案": "Aero 系列辦公周邊", "整理日期": date.today().isoformat(),
         "原始檔案數": len(files), "產品數": len(items), "產品": items},
        ensure_ascii=False, indent=2), encoding="utf-8")

    # CSV：給主管用 Excel 開，加 BOM 才不會亂碼
    with open(dst / "產品文案.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["編號", "名稱", "分類", "定價", "特色", "狀態", "備註", "來源檔案"])
        for p in items:
            w.writerow([p["編號"], p["名稱"], p["分類"] or "", p["定價"] if p["定價"] is not None else "待確認",
                        "、".join(p["特色"]), p["狀態"], "；".join(p["備註"]), "、".join(p["來源檔案"])])

    # Markdown：一項產品一段，方便直接複製當宣傳文案
    md = ["# Aero 系列產品文案（統一格式）", "",
          f"原始文字檔 {len(files)} 份，整理成 {len(items)} 項產品。"
          "每項都用同樣 6 個欄位：編號、名稱、分類、定價、特色、狀態。", "",
          "| 編號 | 名稱 | 分類 | 定價 | 狀態 |", "|---|---|---|--:|---|"]
    for p in items:
        price = f"{p['定價']:,} 元" if p["定價"] is not None else "待確認"
        md.append(f"| {p['編號']} | {p['名稱']} | {p['分類'] or '—'} | {price} | {p['狀態']} |")
    md.append("")
    for p in items:
        price = f"{p['定價']:,} 元" if p["定價"] is not None else "待確認"
        md += [f"## {p['編號']}　{p['名稱']}", "",
               f"- **分類**：{p['分類'] or '（原檔沒寫）'}",
               f"- **定價**：{price}",
               f"- **特色**：{'、'.join(p['特色']) or '（原檔沒寫）'}",
               f"- **狀態**：{p['狀態']}"]
        md += [f"  - {n}" for n in p["備註"]]
        md += [f"- **來源**：{'、'.join('`' + s + '`' for s in p['來源檔案'])}", ""]
    (dst / "產品文案.md").write_text("\n".join(md), encoding="utf-8")
    log("text", f"{len(files)} 份 txt → {len(items)} 項產品；" + "；".join(sorted(set(issues))))


# ---------------------------------------------------------------- 2. WebP 轉檔
def step_webp(src):
    from PIL import Image, ImageOps
    folder = src / "03-1 conversion"
    dst = OUT / "2_宣傳圖片_WebP"
    rows = []
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        with Image.open(f) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            row = {"檔名": f.name, "原尺寸": f"{im.width}×{im.height}", "原大小": f.stat().st_size}
            for sub, edge in WEBP_SIZES.items():
                out = im.copy()
                scale = min(1.0, edge / max(out.size))         # 只縮小，不放大
                if scale < 1:
                    out = out.resize((round(out.width * scale), round(out.height * scale)), Image.LANCZOS)
                (dst / sub).mkdir(parents=True, exist_ok=True)
                target = dst / sub / f"{f.stem}.webp"
                out.save(target, "WEBP", quality=82 if sub == "1280" else 76, method=6)
                row[sub] = (f"{out.width}×{out.height}", target.stat().st_size)
            rows.append(row)

    def kb(n):
        return f"{n / 1024:,.0f} KB"
    total_in = sum(r["原大小"] for r in rows)
    total_out = sum(r[s][1] for r in rows for s in WEBP_SIZES)
    md = ["# 宣傳圖片規格表", "",
          "規格（`notes.txt`）：轉成 WebP，大圖最長邊 1280px，縮圖最長邊 320px，等比例縮放。", "",
          "| 原檔 | 原尺寸 | 原大小 | 大圖（1280/） | 縮圖（320/） | 說明 |", "|---|---|--:|---|---|---|"]
    for r in rows:
        note = []
        if max(map(int, r["原尺寸"].split("×"))) < 1280:
            note.append("原圖最長邊不到 1280，大圖保持原尺寸，不放大")
        w, h = map(int, r["原尺寸"].split("×"))
        if h > w:
            note.append("直式照片，最長邊是高")
        md.append(f"| `{r['檔名']}` | {r['原尺寸']} | {kb(r['原大小'])} | {r['1280'][0]}，{kb(r['1280'][1])} "
                  f"| {r['320'][0]}，{kb(r['320'][1])} | {'；'.join(note) or '—'} |")
    md += ["", f"合計：原檔 {kb(total_in)} → WebP 兩種尺寸共 {kb(total_out)}。", ""]
    (dst / "圖片規格.md").write_text("\n".join(md), encoding="utf-8")
    log("webp", f"{len(rows)} 張 × 2 種尺寸，{kb(total_in)} → {kb(total_out)}")


# ---------------------------------------------------------------- 3. 去背
def step_cutout(src):
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    folder = src / "03-2 background-removal"
    dst = OUT / "3_去背產品圖"
    dst.mkdir(parents=True, exist_ok=True)

    def load(name):  # cv2.imread 不吃中文路徑，改用 imdecode
        return cv2.imdecode(np.fromfile(str(folder / name), np.uint8), cv2.IMREAD_COLOR)

    def biggest(mask, keep=1, min_ratio=0.0):
        n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if n <= 1:
            return mask
        areas = stats[1:, cv2.CC_STAT_AREA]
        order = np.argsort(areas)[::-1][:keep]
        out = np.zeros_like(mask)
        for i in order:
            if areas[i] >= min_ratio * areas[order[0]]:
                out[lab == i + 1] = 255
        return out

    def fill_holes(mask):
        flood = mask.copy()
        cv2.floodFill(flood, np.zeros((mask.shape[0] + 2, mask.shape[1] + 2), np.uint8), (0, 0), 255)
        return mask | cv2.bitwise_not(flood)

    k = lambda n: np.ones((n, n), np.uint8)

    def white_bg(img):
        """白底深色產品：比背景暗很多的才算產品，淺灰陰影就不會被當成產品。"""
        L = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
        bg = np.median(np.concatenate([L[:8].ravel(), L[-8:].ravel()]))
        m = (L < bg - 120).astype(np.uint8) * 255
        m = fill_holes(biggest(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k(5))))
        return cv2.morphologyEx(m, cv2.MORPH_OPEN, k(3))

    def blue_bg(img):
        """藍底：背景和陰影都是很飽和的藍色，產品（黑色＋銀色）飽和度低。"""
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        m = ((hsv[:, :, 1] < 70) | (hsv[:, :, 2] < 60)).astype(np.uint8) * 255
        m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k(3)), cv2.MORPH_CLOSE, k(5))
        return biggest(m)

    def dark_on_texture(img):
        """耳機：全黑產品放在軟木塞上，取暗色區塊，留最大的幾塊（耳罩和線材）。"""
        v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 2]
        m = (v < 70).astype(np.uint8) * 255
        m = biggest(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k(5)), keep=3, min_ratio=0.02)
        return cv2.morphologyEx(m, cv2.MORPH_OPEN, k(2))

    def grabcut(rect, sure_fg):
        def run(img):
            m = np.zeros(img.shape[:2], np.uint8)
            bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
            cv2.grabCut(img, m, rect, bgd, fgd, 8, cv2.GC_INIT_WITH_RECT)
            x0, y0, x1, y1 = sure_fg
            m[y0:y1, x0:x1] = cv2.GC_FGD
            cv2.grabCut(img, m, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
            out = np.where((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
            return fill_holes(biggest(cv2.morphologyEx(out, cv2.MORPH_OPEN, k(3))))
        return run

    # notes.txt：先挑背景單純的產品（滑鼠、簡報筆、隨身碟）
    jobs = [
        ("第一批・背景單純", "mouse.jpg", white_bg, 3),
        ("第一批・背景單純", "presenter.jpg", white_bg, 3),
        ("第一批・背景單純", "usb-drive.png", blue_bg, 3),
        ("第二批・背景複雜", "headset.jpg", dark_on_texture, 3),
        ("第二批・背景複雜", "laptop.jpg", grabcut((30, 60, 320, 255), (90, 80, 260, 200)), 5),
        ("第二批・背景複雜", "glass-bottle.jpg", grabcut((128, 2, 135, 340), (155, 25, 205, 320)), 5),
    ]
    pairs = []
    for batch, name, method, blur in jobs:
        img = load(name)
        mask = cv2.GaussianBlur(method(img), (blur, blur), 0)   # 邊緣稍微羽化
        rgba = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        rgba[:, :, 3] = mask
        cv2.imencode(".png", rgba)[1].tofile(str(dst / f"{Path(name).stem}.png"))
        pairs.append((name, Image.open(dst / f"{Path(name).stem}.png").copy()))
        log("cutout", f"{batch}：{name} → {Path(name).stem}.png")

    # 去背對照.png：每一列 原圖｜放在白底｜放在深色底，方便看邊緣和殘留
    cell, pad, head = 240, 12, 34
    sheet = Image.new("RGB", (pad + 3 * (cell + pad), head + len(pairs) * (cell + pad) + pad), "#f2f2f2")
    draw = ImageDraw.Draw(sheet)
    font = None
    for f in ("C:/Windows/Fonts/msjh.ttc", "/System/Library/Fonts/PingFang.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        try:
            font = ImageFont.truetype(f, 16)
            break
        except OSError:
            continue
    titles = ["原圖", "放在白底", "放在深色底"] if font else ["original", "on white", "on dark"]
    for c, title in enumerate(titles):
        draw.text((pad + c * (cell + pad) + 8, 8), title, fill="#333", font=font)
    for r, (name, cut) in enumerate(pairs):
        y = head + r * (cell + pad)
        orig = Image.open(folder / name).convert("RGB").resize((cell, cell))
        cut = cut.resize((cell, cell))
        sheet.paste(orig, (pad, y))
        for c, bg in ((1, "#ffffff"), (2, "#2b2f36")):
            tile = Image.new("RGBA", (cell, cell), bg)
            tile.alpha_composite(cut)
            sheet.paste(tile.convert("RGB"), (pad + c * (cell + pad), y))
    sheet.save(dst / "去背對照.png")
    log("cutout", "對照圖 → 去背對照.png")


# ---------------------------------------------------------------- 4. 展示頁
def step_page(src):
    data = json.loads((OUT / "1_產品文案" / "products.json").read_text(encoding="utf-8"))
    from PIL import Image
    venues = []
    for f in sorted((OUT / "2_宣傳圖片_WebP" / "1280").glob("*.webp")):
        with Image.open(f) as im:
            venues.append({"名稱": VENUE_NAME.get(f.stem, f.stem), "檔名": f.name,
                           "寬": im.width, "高": im.height})
    data["場地"] = venues
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (TOOLS / "page_template.html").read_text(encoding="utf-8").replace("/*@@DATA@@*/null", payload)
    dst = OUT / "4_產品展示頁"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "index.html").write_text(html, encoding="utf-8")
    log("page", f"{len(data['產品'])} 項產品、{len(venues)} 張場地圖 → 4_產品展示頁/index.html")


# ---------------------------------------------------------------- 5. 檢查
def step_check(src):
    from PIL import Image
    ok = True

    def expect(cond, msg):
        nonlocal ok
        ok &= bool(cond)
        print(("  OK  " if cond else "  NG  ") + msg)

    fp_file = TOOLS / "原檔指紋.json"
    if fp_file.exists():
        before, now = json.loads(fp_file.read_text(encoding="utf-8")), fingerprints(src)
        expect(before == now, f"原檔 {len(now)} 個，SHA-256 與處理前相同（沒有被刪除或覆蓋）")
    data = json.loads((OUT / "1_產品文案" / "products.json").read_text(encoding="utf-8"))
    need = {"編號", "名稱", "分類", "定價", "特色", "狀態"}
    expect(data["原始檔案數"] == 10 and data["產品數"] == 9, "10 份文字檔 → 9 項產品")
    expect(all(need <= p.keys() for p in data["產品"]), "每項產品都有 6 個統一欄位")
    for sub, edge in WEBP_SIZES.items():
        files = sorted((OUT / "2_宣傳圖片_WebP" / sub).glob("*.webp"))
        sizes = []
        for f in files:
            with Image.open(f) as im:
                sizes.append((im.format, max(im.size)))
        expect(len(files) == 5 and all(fm == "WEBP" and e <= edge for fm, e in sizes),
               f"{sub}/：5 張 WebP，最長邊 {[e for _, e in sizes]}")
    cuts = sorted((OUT / "3_去背產品圖").glob("*.png"))
    cuts = [c for c in cuts if c.name != "去背對照.png"]
    modes = [Image.open(c).mode for c in cuts]
    expect(len(cuts) == 6 and set(modes) == {"RGBA"}, f"去背圖 {len(cuts)} 張，都是透明背景 RGBA")
    page = OUT / "4_產品展示頁" / "index.html"
    expect(page.exists() and "@@DATA@@" not in page.read_text(encoding="utf-8"), "展示頁已產生，資料已內嵌")
    print("全部通過" if ok else "有項目沒通過")
    return ok


STEPS = {"snapshot": step_snapshot, "text": step_text, "webp": step_webp,
         "cutout": step_cutout, "page": step_page, "check": step_check}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=[*STEPS, "all"])
    ap.add_argument("--src", type=Path, default=OUT.parent, help="放 01～03 資料夾的地方")
    a = ap.parse_args()
    src = a.src.resolve()
    missing = [d for d in SOURCE_DIRS if not (src / d).is_dir()]
    if missing:
        raise SystemExit(f"在 {src} 找不到：{'、'.join(missing)}；請用 --src 指定")
    for name in (STEPS if a.step == "all" else [a.step]):
        if a.step == "all" and name == "snapshot" and (TOOLS / "原檔指紋.json").exists():
            continue  # 已經有處理前的指紋，就不要用處理後的狀態蓋掉
        STEPS[name](src)
