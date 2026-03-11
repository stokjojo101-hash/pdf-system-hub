from flask import Blueprint, render_template, request, send_file, redirect
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from io import BytesIO
import re
import json
import os

BASE_DIR = os.path.dirname(__file__)
JSON_PATH = os.path.join(BASE_DIR, "last_numbers.json")

def load_last_numbers():
    if not os.path.exists(JSON_PATH):
        return {
            "IK": "",
            "IV": "",
            "IC": "",
            "IB": "",
            "ID": "",
            "IZ": "",
            "IM": "",
            "IS": "",
            "IF": ""
        }
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_last_number(prefix, number):
    data = load_last_numbers()
    data[prefix] = number
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


print_system = Blueprint(
    "print_system",
    __name__,
    template_folder="templates",
    static_folder="static"
)


uploaded_files_cache = []

def create_overlay(text_lines, width, height, font_size, pos_x, pos_y, bold):
    packet = BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height))
    font_name = "Helvetica-Bold" if bold else "Helvetica"
    c.setFont(font_name, font_size)

    line_spacing = font_size * 1.3
    current_y = height - pos_y

    for line in text_lines:
        c.drawString(pos_x, current_y, line)
        current_y -= line_spacing

    c.save()
    packet.seek(0)
    return PdfReader(packet)


@print_system.route("/", methods=["GET", "POST"])
def index():
    global uploaded_files_cache
    file_info = []

    if request.method == "POST":

        files = request.files.getlist("pdfs")

        # ถ้าไม่ได้เลือกไฟล์ → อย่าไปล้าง cache
        if not files or files[0].filename == "":
            # แค่แสดงของเดิม
            pass
        else:
            # มีไฟล์ใหม่จริง → ล้าง cache แล้วโหลดใหม่
            uploaded_files_cache = []

            for idx, file in enumerate(files, start=1):
                file_bytes = file.read()

                if not file_bytes:
                    continue

                reader = PdfReader(BytesIO(file_bytes))
                total_pages = len(reader.pages)

                uploaded_files_cache.append({
                    "name": file.filename,
                    "bytes": file_bytes
                })

    # สร้าง file_info จาก cache เสมอ
    for idx, file_obj in enumerate(uploaded_files_cache, start=1):

        reader = PdfReader(BytesIO(file_obj["bytes"]))
        total_pages = len(reader.pages)

        file_info.append({
            "index": idx,
            "name": file_obj["name"],
            "pages": total_pages
        })

    last_numbers = load_last_numbers()
    return render_template("index.html", file_info=file_info, last_numbers=last_numbers)


@print_system.route("/process", methods=["POST"])
def process():
    global uploaded_files_cache

    files = uploaded_files_cache

    # 🔴 ถ้ายังไม่มีไฟล์เลย
    if not files:
        return """
        <script>
            alert('กรุณากดแสดงลำดับไฟล์ก่อน');
            window.location.href = '/';
        </script>
        """



    start_code = request.form["start_code"].strip()

    font_size = int(request.form["font_size"])
    pos_x = int(request.form["pos_x"])
    pos_y = int(request.form["pos_y"])
    bold = request.form.get("bold")

    selected_sets = request.form.getlist("sets")
    if not selected_sets:
        selected_sets = ["1"]  # กันกรณีไม่ติ๊กอะไรเลย

    no_run = request.form.get("no_run")
    page_config_raw = request.form.get("page_config", "").strip()

    # ---- แยก prefix + number ----
    match = re.search(r'(\D+)(\d+)', start_code)
    if not match:
        return "รูปแบบรหัสไม่ถูกต้อง เช่น IS6902001"

    prefix = match.group(1)
    number = int(match.group(2))

    # ---- Parse Advanced Multi-file ----
    # รูปแบบ: 1:2=skip,4=4 | 2:1=4,3=skip
    file_page_config = {}

    if page_config_raw:
        file_parts = page_config_raw.split("|")
        for part in file_parts:
            if ":" in part:
                file_num, rules = part.split(":", 1)
                try:
                    file_num = int(file_num.strip())
                except:
                    continue

                page_rules = {}
                for rule in rules.split(","):
                    if "=" in rule:
                        page, action = rule.split("=")
                        try:
                            page = int(page.strip())
                            action = action.strip().lower()
                            page_rules[page] = action
                        except:
                            continue

                file_page_config[file_num] = page_rules

    writer = PdfWriter()

    # ---- วนไฟล์ (นับตามลำดับอัปโหลด) ----
    for file_index, file in enumerate(files, start=1):

        file_bytes = file["bytes"]

        temp_reader = PdfReader(BytesIO(file_bytes))
        total_pages = len(temp_reader.pages)

        current_file_config = file_page_config.get(file_index, {})

        # ---- วนหน้า ----
        for page_index in range(total_pages):
            page_number_real = page_index + 1

            # ---- เช็ค Advanced ----
            if page_number_real in current_file_config:
                action = current_file_config[page_number_real]

                if action == "skip":
                    continue
                else:
                    try:
                        sets_to_use = list(range(1, int(action) + 1))
                    except:
                        sets_to_use = [int(s) for s in selected_sets]
            else:
                sets_to_use = [int(s) for s in selected_sets]

            current_number_text = f"{prefix}{number}"

            # ---- วนชุด ----
            for set_index in sets_to_use:

                reader = PdfReader(BytesIO(file_bytes))
                page = reader.pages[page_index]

                width = float(page.mediabox.width)
                height = float(page.mediabox.height)

                if set_index == 1:
                    lines = ["HP", current_number_text]
                elif set_index == 2:
                    lines = [current_number_text]
                else:
                    lines = []

                if lines:
                    overlay_pdf = create_overlay(
                        lines,
                        width,
                        height,
                        font_size,
                        pos_x,
                        pos_y,
                        bold
                    )
                    page.merge_page(overlay_pdf.pages[0])

                writer.add_page(page)

            if not no_run:
                number += 1

    save_last_number(prefix, f"{prefix}{number-1}")
    output = BytesIO()
    writer.write(output)
    output.seek(0)

    return send_file(output, mimetype="application/pdf", as_attachment=False)

@print_system.route("/preview/<int:file_index>")
def preview(file_index):
    global uploaded_files_cache

    if file_index - 1 < 0 or file_index - 1 >= len(uploaded_files_cache):
        return "ไม่พบไฟล์"

    file_bytes = uploaded_files_cache[file_index - 1]["bytes"]

    return send_file(
        BytesIO(file_bytes),
        mimetype="application/pdf",
        as_attachment=False
    )

@print_system.route("/clear")
def clear_files():
    global uploaded_files_cache
    uploaded_files_cache = []
    return redirect("/")
