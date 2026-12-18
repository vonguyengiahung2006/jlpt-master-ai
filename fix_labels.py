import json
import re
from collections import Counter

# Đổi tên file cho khớp với file JSON đang có trong thư mục của bạn
INPUT_FILE = "jlpt_master_database.json"
OUTPUT_FILE = "jlpt_master_database.json"

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

before_stats = Counter(q.get("skill", "unknown") for q in data)
fixed_count = 0

for q in data:
    old_skill = q.get("skill", "")
    passage = q.get("passage", "").strip()
    question = q.get("question", "").strip()
    options = q.get("options", [])
    options_text = " ".join(options)

    # 1. CÓ ĐOẠN VĂN DÀI (passage) -> Chỉ có thể là Ngữ pháp đục lỗ hoặc Đọc hiểu
    if len(passage) > 40:
        # Nếu đoạn văn hoặc câu hỏi có ô trống đánh số dạng ( 18 ), [ 18 ], 【 18 】 -> Ngữ pháp đục lỗ đoạn văn
        if re.search(r'[\(\[（【]\s*\d{1,2}\s*[\)\]）】]', passage + question):
            new_skill = "grammar"
        else:
            new_skill = "reading"

    # 2. KHÔNG CÓ ĐOẠN VĂN DÀI (Câu đơn lẻ)
    else:
        # Có dấu sao ★ -> Ngữ pháp sắp xếp câu
        if "★" in question or "☆" in question:
            new_skill = "grammar"
        # Câu hỏi tìm nghĩa đồng nghĩa (câu đề có dấu ＝ hoặc ～) -> Từ vựng
        elif "＝" in question or "～" in question:
            new_skill = "vocab"
        # Có từ gạch chân <u>...</u>: nếu 4 đáp án ngắn (cách đọc Hiragana/Kanji) -> Từ vựng
        elif "<u>" in question and all(len(opt.strip()) <= 12 for opt in options):
            new_skill = "vocab"
        # Câu có chỗ trống ( ) hoặc （ ） nhưng không có <u> -> thường là Ngữ pháp điền trợ từ/mẫu câu
        # (Trừ các câu chọn từ vựng điền trống có 4 đáp án là từ vựng đơn lẻ)
        elif re.search(r'[\(（]\s*[\)）]', question) and old_skill == "grammar":
            new_skill = "grammar"
        else:
            new_skill = old_skill if old_skill in ["vocab", "grammar"] else "vocab"

    if new_skill != old_skill:
        q["skill"] = new_skill
        fixed_count += 1

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

after_stats = Counter(q.get("skill", "unknown") for q in data)

print(f"✅ Đã kiểm tra tổng cộng {len(data)} câu và sửa lại nhãn cho {fixed_count} câu!")
print(f"📊 Trước khi sửa : Từ vựng = {before_stats['vocab']} | Ngữ pháp = {before_stats['grammar']} | Đọc hiểu = {before_stats['reading']}")
print(f"📊 Sau khi sửa   : Từ vựng = {after_stats['vocab']} | Ngữ pháp = {after_stats['grammar']} | Đọc hiểu = {after_stats['reading']}")