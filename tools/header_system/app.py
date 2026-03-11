from flask import Blueprint, request, render_template_string, send_file
import fitz
from datetime import datetime
import io
import os
import sys


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


header_system = Blueprint(
    "header_system",
    __name__,
    template_folder=resource_path("templates"),
    static_folder=resource_path("static")
)

# =========================
# 🔹 ตั้งชื่อ + สาขา
# =========================
NAME_MAP = {
    "โชไลฟ์": "ลส",
    "นุ๊ค": "ลส",
    "ปุ้ย": "ลส",
    "ฝัน": "ลส",
    "เตย": "ลส",
    "พิม": "ลส",
    "ตาล": "ลส",
    "เฟิร์น": "อบ",
    "วิว": "อบ",
    "ทิว": "รอ",
    "โอ": "รอ",
    "ปุ๊ก": "รอ",
    "ขวัญ": "รอ",
    "แนน": "รอ",
    "อั้ม": "รอ",
    "ต๋อม": "รอ",
    "มาย": "อด",
    "หนาม": "อด",
    "มีมี่": "กส",
    "พริ้ม": "กส",
    "จ๋า": "กส",
    "วาส": "ขก",
    "นุ่น": "ขก",
    "ปาย": "สค",
    "โช": "สค",
    "Melanie": "คท",
}

# สร้างลำดับหลังจาก NAME_MAP
name_order = {name: i for i, name in enumerate(NAME_MAP.keys())}

FONT_PATH = resource_path("Kanit-Regular.ttf")
last_pdf = None
total_pages = {}

HTML_PAGE = """
<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<title>PDF Auto Header</title>

<style>
body {
    margin: 0;
    font-family: 'Segoe UI', sans-serif;
    background: linear-gradient(135deg, #1f1f2e, #12121a);
    color: #eee;
    display: flex;
    justify-content: center;
    align-items: center;
    height: 100vh;
}

.container {
    background: rgba(255,255,255,0.05);
    padding: 40px;
    border-radius: 16px;
    width: 420px;
    box-shadow: 0 0 40px rgba(0,0,0,0.6);
    text-align: center;
}

h2 {
    margin-bottom: 25px;
    font-weight: 500;
    letter-spacing: 1px;
}

input[type="file"] {
    margin: 20px 0;
    padding: 10px;
    background: #2a2a3d;
    border: 1px solid #444;
    color: #ddd;
    border-radius: 8px;
    width: 100%;
}

button {
    background: linear-gradient(90deg, #7b68ee, #6a5acd);
    border: none;
    padding: 12px;
    width: 100%;
    color: white;
    font-size: 15px;
    border-radius: 8px;
    cursor: pointer;
    transition: 0.3s;
}

button:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(123,104,238,0.4);
}

.footer {
    margin-top: 20px;
    font-size: 12px;
    opacity: 0.6;
}
</style>
</head>

<body>
<div class="container">
    <h2>โปรแกรมสำหรับคนขี้เกียจ</h2>

    <form method="post" enctype="multipart/form-data">

    <input type="file" name="files" multiple>

    <br>

    <label>
    <input type="checkbox" name="first_page_only">
            ปริ้นเฉพาะหน้าแรกทุกไฟล์
    </label>

    <br><br>

    <input type="text" name="skip_pages"
    placeholder="หน้าที่ไม่ต้องปริ้น เช่น 2,4,7"
    style="width:95%; padding:12px; font-size:16px; border-radius:8px;">

    <br><br>

    <button type="submit">
            อัปโหลดและสร้างไฟล์
    </button>

    <br><br>

    <button type="submit" name="reset" value="1">
            รีเซ็ตตัวนับ
    </button>

    </form>

    <div class="footer">
        ระบบใส่ชื่อ + สาขา + วันที่อัตโนมัติ
    </div>

{% if summary %}

<h3 style="margin-top:30px;">สรุปจำนวนหน้า</h3>

<table style="width:100%; margin-top:10px; border-collapse:collapse;">
<tr>
<th style="border:1px solid #555; padding:8px;">เซลล์</th>
<th style="border:1px solid #555; padding:8px;">จำนวนหน้า</th>
</tr>

{% for name, pages in summary.items() %}
<tr>
<td style="border:1px solid #555; padding:8px;">{{name}}</td>
<td style="border:1px solid #555; padding:8px;">{{pages}}</td>
</tr>
{% endfor %}

</table>

{% endif %}

</div>

{% if pdf_ready %}
<script>
window.open("/pdf","_blank")
</script>
{% endif %}

</body>
</html>
"""

# =========================
# 🔎 หาเซลล์จากชื่อไฟล์
# =========================
def detect_sale(filename):

    filename = filename.lower()

    sorted_names = sorted(
        NAME_MAP.items(),
        key=lambda x: len(x[0]),
        reverse=True
    )

    best_pos = 9999
    best_name = None
    best_dept = None

    for name, dept in sorted_names:

        pos = filename.find(name.lower())

        if pos != -1 and pos < best_pos:
            best_pos = pos
            best_name = name
            best_dept = dept

    return best_name, best_dept


@header_system.route("/", methods=["GET", "POST"])
def index():

    global total_pages

    if request.form.get("reset"):
        total_pages = {}
        return render_template_string(HTML_PAGE)

    if request.method == "POST":

        files = request.files.getlist("files")
        first_page_only = request.form.get("first_page_only")
        skip = request.form.get("skip_pages")

        if not files:
            return "❌ กรุณาเลือกไฟล์"

        now = datetime.now()
        thai_year = (now.year + 543) % 100
        today = f"{now.day}/{now.month}/{thai_year:02d}"

        merged_doc = fitz.open()

        file_data = []
        not_found = []

        # =========================
        # อ่านชื่อเซลล์จากไฟล์
        # =========================
        for file in files:

            name, dept = detect_sale(file.filename)

            if not name:
                not_found.append(file.filename)
                continue

            file_data.append((name, dept, file))

        # =========================
        # เรียงตามชื่อเซลล์
        # =========================
        file_data.sort(key=lambda x: name_order.get(x[0], 999))

        # =========================
        # เริ่ม merge
        # =========================
        font = fitz.Font(fontfile=FONT_PATH)

        for name, dept, file in file_data:

            pdf_bytes = file.read()
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")

            pages = doc.page_count

            if name not in total_pages:
                total_pages[name] = 0

            total_pages[name] += pages

            header_text = f"{name} {dept} {today}"

            for page in doc:

                page.insert_font(
                    fontname="thai_font",
                    fontfile=FONT_PATH
                )

                text_width = font.text_length(header_text, fontsize=11)

                rect = fitz.Rect(
                    20,
                    6,
                    20 + text_width + 6,
                    6 + 15
                )

                page.draw_rect(
                    rect,
                    color=None,
                    fill=(1,1,1),
                    fill_opacity=0.9
                )

                page.insert_text(
                    (23,20),
                    header_text,
                    fontsize=11,
                    fontname="thai_font",
                    color=(0,0,0)
                )

            if first_page_only:
                merged_doc.insert_pdf(doc, from_page=0, to_page=0)
            else:
                merged_doc.insert_pdf(doc)

            doc.close()

        if not_found:
            return "❌ ไม่พบชื่อในไฟล์:<br>" + "<br>".join(not_found)

        output_stream = io.BytesIO()

        if skip:
            skip_pages = [int(x.strip())-1 for x in skip.split(",") if x.strip().isdigit()]
            for i in sorted(skip_pages, reverse=True):
                if i < merged_doc.page_count:
                    merged_doc.delete_page(i)

        merged_doc.save(output_stream)
        merged_doc.close()

        output_stream.seek(0)

        global last_pdf
        last_pdf = output_stream.getvalue()

        return render_template_string(
            HTML_PAGE,
            summary = dict(sorted(total_pages.items(), key=lambda x: name_order.get(x[0],999))),
            pdf_ready=True
        )

    return render_template_string(HTML_PAGE)

@header_system.route("/pdf")
def open_pdf():
    global last_pdf

    if not last_pdf:
        return "ยังไม่มี PDF"

    return send_file(
        io.BytesIO(last_pdf),
        mimetype="application/pdf"
    )
