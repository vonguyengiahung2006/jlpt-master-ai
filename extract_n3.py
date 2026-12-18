import os
import re
import json
import time
from pathlib import Path
from typing import List, Literal
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# ================= CẤU HÌNH CHUNG =================
API_KEY = "AQ.Ab8RN6IDpsHvDUVbVNG387cpr2zWphCQ4gncCUhAg8wsDCN_Eg"          # Dán API Key của bạn vào đây
ROOT_FOLDER = "JLPT_N3"          # Thư mục mẹ chứa tất cả các thư mục N5..N1
OUTPUT_FILE = "jlpt_master_database.json"
CHECKPOINT_FILE = "processed_folders.json"
MODEL_NAME = "gemini-3.8-flash"
# ==================================================

client = genai.Client(api_key=API_KEY)

class JLPTQuestion(BaseModel):
    level: Literal["N5", "N4", "N3", "N2", "N1"] = Field(
        description="Cấp độ JLPT của câu hỏi (N5, N4, N3, N2, hoặc N1)"
    )
    skill: Literal["vocab", "grammar", "reading"] = Field(
        description="vocab: Từ vựng/Kanji, grammar: Ngữ pháp/Sắp xếp ★/Đục lỗ đoạn văn, reading: Đọc hiểu"
    )
    passage: str = Field(
        default="",
        description="Đoạn văn đầy đủ (bắt buộc điền cho TẤT CẢ câu hỏi thuộc bài đọc hiểu hoặc đục lỗ đoạn văn)"
    )
    question: str = Field(
        description="Nội dung câu hỏi. Bọc từ gạch chân bằng thẻ <u>từ</u>. Giữ nguyên ký hiệu ★ nếu là câu sắp xếp"
    )
    options: List[str] = Field(description="Đúng 4 phương án trả lời (đã loại bỏ số thứ tự 1, 2, 3, 4 ở đầu)")
    correctIndex: int = Field(description="Chỉ số đáp án đúng (0, 1, 2, hoặc 3) đối chiếu từ file đáp án")
    source: str = Field(description="Tên kỳ thi / năm thi (VD: N3 T7-2021, N2 T12-2023)")

class ExamExtraction(BaseModel):
    questions: List[JLPTQuestion]

def detect_level_from_path(folder: Path, files: List[Path]) -> str:
    """Tự động dò cấp độ N1-N5 từ tên thư mục cha/con hoặc tên file PDF."""
    search_text = f"{folder.parent.name} {folder.name} " + " ".join(f.stem for f in files)
    match = re.search(r'\b(N[1-5])\b', search_text, re.IGNORECASE)
    if match:
        return match.group(1).upper()
    return "AUTO"

def classify_pdfs_in_folder(folder: Path):
    """Phân loại file PDF hỗ trợ tên tiếng Việt có dấu, tiếng Nhật và tiếng Anh."""
    exam_files = []
    answer_files = []
    
    listening_kw = ["choukai", "listening", "聴解", "audio", "nghe"]
    answer_kw = ["kaitou", "answer", "dapan", "dap_an", "đáp án", "key", "解答", "正解", "ans"]

    for pdf in sorted(folder.glob("*.pdf")):
        name = pdf.stem.lower()
        if any(k in name for k in listening_kw):
            continue
        if any(k in name for k in answer_kw):
            answer_files.append(pdf)
        else:
            exam_files.append(pdf)
            
    return exam_files, answer_files

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_checkpoint(done_folders):
    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(list(done_folders), f, ensure_ascii=False, indent=2)

def upload_pdf_safe(pdf_path: Path):
    """Upload file PDF qua binary stream để tránh lỗi Unicode/ASCII trên Windows."""
    with open(pdf_path, "rb") as f:
        return client.files.upload(
            file=f,
            config=types.UploadFileConfig(mime_type="application/pdf")
        )

def process_all_archives(root_dir: str):
    root_path = Path(root_dir)
    if not root_path.exists():
        print(f"⚠️ Không tìm thấy thư mục '{root_dir}'. Hãy tạo thư mục này và chép đề vào nhé!")
        return

    folders = [root_path] + [p for p in root_path.rglob("*") if p.is_dir()]
    done_folders = load_checkpoint()
    
    all_questions = []
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            all_questions = json.load(f)

    for folder in folders:
        folder_key = str(folder.resolve())
        if folder_key in done_folders:
            continue

        exam_files, answer_files = classify_pdfs_in_folder(folder)
        if not exam_files:
            if answer_files:
                print(f"\n⏭️ Bỏ qua thư mục [{folder.name}] vì chỉ có file đáp án, thiếu file đề.")
            continue

        detected_level = detect_level_from_path(folder, exam_files)
        print(f"\n📂 Đang xử lý thư mục: [{folder.name}] (Cấp độ nhận diện: {detected_level})")
        print(f"   - File đề ({len(exam_files)}): {[f.name for f in exam_files]}")
        print(f"   - File đáp án ({len(answer_files)}): {[f.name for f in answer_files]}")

        uploaded_handles = []
        try:
            contents = []
            for f in exam_files:
                up = upload_pdf_safe(f)
                uploaded_handles.append(up)
                contents.append(up)
            
            for f in answer_files:
                up = upload_pdf_safe(f)
                uploaded_handles.append(up)
                contents.append(up)

            level_instruction = (
                f"Cấp độ của đề này là {detected_level}."
                if detected_level != "AUTO"
                else "Hãy tự xác định chính xác cấp độ của đề thi (N5, N4, N3, N2, hoặc N1) dựa trên nội dung file PDF."
            )

            prompt = f"""
            Bạn được cung cấp các file PDF của một kỳ thi JLPT (Thư mục nguồn: "{folder.name}").
            {level_instruction}
            Trong đó có file ĐỀ THI và file ĐÁP ÁN (hoặc bảng đáp án ở cuối file).

            Nhiệm vụ: Trích xuất TOÀN BỘ câu hỏi trắc nghiệm JLPT và đối chiếu chính xác đáp án.
            BẮT BUỘC PHÂN LOẠI `skill` CHÍNH XÁC TUYỆT ĐỐI THEO TỪNG PHẦN THI:
            1. `vocab` (Từ vựng - 文字・語彙):
               - CHỈ DÀNH CHO các câu hỏi đơn lẻ thuộc phần 文字・語彙 (Cách đọc Kanji, Viết Kanji, Cấu tạo từ, Từ đồng nghĩa, Cách dùng từ trong câu đơn).
               - TUYỆT ĐỐI KHÔNG gắn `vocab` cho bất kỳ câu hỏi nào có đoạn văn dài (`passage`) hoặc thuộc phần đọc hiểu/ngữ pháp đoạn văn.
               - Bọc từ gạch chân bằng thẻ `<u>...</u>`.
            2. `grammar` (Ngữ pháp - 文法):
               - Gồm 3 dạng: Chọn ngữ pháp điền vào chỗ trống câu đơn; Sắp xếp câu có dấu sao `★` (giữ nguyên các dấu gạch chân và vị trí `★`); và Ngữ pháp đục lỗ trong đoạn văn (文章の文法 - điền từ/ngữ pháp vào các ô đánh số [19], [20] trong đoạn văn).
               - Với dạng đục lỗ đoạn văn, bắt buộc chép toàn bộ đoạn văn vào trường `passage`.
            3. `reading` (Đọc hiểu - 読解):
               - Gồm TẤT CẢ các bài đọc đoản văn, trung văn, trường văn và tìm kiếm thông tin (phần 読解).
               - Bắt buộc chép TOÀN BỘ bài đọc vào trường `passage` cho MỌI câu hỏi thuộc bài đọc đó để khi xáo trộn câu hỏi độc lập trên web không bị mất ngữ cảnh.
            4. CẤP ĐỘ (`level`): Điền đúng cấp độ N5, N4, N3, N2 hoặc N1.
            5. ĐỐI CHIẾU ĐÁP ÁN: Tìm đúng Mondai và số thứ tự câu trong file đáp án để điền `correctIndex` (0 tương ứng đáp án 1, 1 -> đáp án 2, 2 -> đáp án 3, 3 -> đáp án 4). Nếu câu nào thiếu trong bảng đáp án, hãy tự giải thật chính xác.
            6. Trường `source`: Ghi tên kỳ thi sạch đẹp dựa trên tên thư mục "{folder.name}" (VD: "N3 T7-2021").
            """
            contents.append(prompt)

           # 3. Gọi Gemini API (tự động chuyển sang model dự phòng nếu 503 quá tải hoặc 429 hết lượt)
            fallback_models = [MODEL_NAME, "gemini-3-flash-preview", "gemini-3.8-flash-lite", "gemini-3.5-flash-lite"]
            # Loại bỏ tên trùng lặp nhưng vẫn giữ nguyên thứ tự ưu tiên
            models_to_try = list(dict.fromkeys(fallback_models))
            
            response = None
            last_err = None
            for current_model in models_to_try:
                try:
                    response = client.models.generate_content(
                        model=current_model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=ExamExtraction,
                            temperature=0.1,
                        ),
                    )
                    if current_model != MODEL_NAME:
                        print(f"   🔄 Đã tự chuyển sang model dự phòng [{current_model}] và trích xuất thành công!")
                    break
                except Exception as api_err:
                    last_err = api_err
                    err_str = str(api_err)
                    if any(code in err_str for code in ["503", "500", "429", "404", "UNAVAILABLE", "RESOURCE_EXHAUSTED"]):
                        print(f"   ⚠️ Model [{current_model}] đang bận/hết lượt, đang tự động đổi sang model tiếp theo...")
                        time.sleep(10)
                        continue
                    else:
                        raise api_err

            if response is None:
                raise last_err

            result = json.loads(response.text)
            extracted = result.get("questions", [])

            for idx, q in enumerate(extracted):
                if detected_level != "AUTO":
                    q["level"] = detected_level
                q["id"] = f"{q['level']}_{folder.name}_{idx}_{int(time.time())}"
                all_questions.append(q)

            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                json.dump(all_questions, f, ensure_ascii=False, indent=2)
            
            done_folders.add(folder_key)
            save_checkpoint(done_folders)
            print(f"   ✅ Thành công: +{len(extracted)} câu {detected_level} (Tổng kho: {len(all_questions)} câu)")

        except Exception as e:
            print(f"   ❌ Lỗi ở thư mục [{folder.name}]: {e}")
        
        finally:
            for up in uploaded_handles:
                try:
                    client.files.delete(name=up.name)
                except:
                    pass
            time.sleep(3)

    print(f"\n🎉 HOÀN TẤT! Tổng cộng {len(all_questions)} câu hỏi đã sẵn sàng trong '{OUTPUT_FILE}'.")

if __name__ == "__main__":
    process_all_archives(ROOT_FOLDER)