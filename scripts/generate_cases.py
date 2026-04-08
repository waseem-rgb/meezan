from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

# Arabic font (macOS built-in)
FONT_PATH = "/System/Library/Fonts/Supplemental/Diwan Thuluth.ttf"
pdfmetrics.registerFont(TTFont("Arabic", FONT_PATH))

# Styles
title_style = ParagraphStyle(
    "Title",
    fontName="Arabic",
    fontSize=18,
    spaceAfter=20,
)

heading = ParagraphStyle(
    "Heading",
    fontName="Arabic",
    fontSize=14,
    spaceAfter=6,
)

body = ParagraphStyle(
    "Body",
    fontName="Arabic",
    fontSize=12,
    spaceAfter=6,
)

cases = [
    ("UAE-CASE-0011", "نزاع عقد مقاولة"),
    ("UAE-CASE-0012", "مطالبة تعويض تأخير مشروع"),
    ("UAE-CASE-0013", "فسخ عقد بيع"),
    ("UAE-CASE-0014", "نزاع شراكة تجارية"),
    ("UAE-CASE-0015", "دعوى إخلاء"),
    ("UAE-CASE-0016", "مطالبة أتعاب"),
    ("UAE-CASE-0017", "مسؤولية تقصيرية"),
    ("UAE-CASE-0018", "نزاع توريد"),
    ("UAE-CASE-0019", "دعوى ضمان"),
    ("UAE-CASE-0020", "نزاع خدمات استشارية"),
]

BASE_DIR = "backend/app/storage/cases"

def build_case(case_id, title):
    case_dir = os.path.join(BASE_DIR, case_id)
    os.makedirs(case_dir, exist_ok=True)

    filename = os.path.join(case_dir, f"{case_id}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4)

    elements = []

    elements.append(Paragraph("محكمة افتراضية — دائرة مدنية", title_style))
    elements.append(Paragraph(f"رقم القضية: {case_id}", body))
    elements.append(Paragraph(f"موضوع الدعوى: {title}", body))
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("أولاً: الوقائع", heading))
    elements.append(Paragraph(
        "تتلخص وقائع الدعوى في أن المدعي أقام دعواه طالباً إلزام المدعى عليه بتنفيذ التزاماته التعاقدية، "
        "مبيناً أنه قد أخل بشروط العقد المبرم بين الطرفين، مما ترتب عليه أضرار مالية.",
        body
    ))

    elements.append(Paragraph("ثانياً: طلبات الأطراف", heading))
    elements.append(Paragraph(
        "طلب المدعي الحكم بإلزام المدعى عليه بسداد المبالغ المطالب بها، مع الفوائد القانونية. "
        "في المقابل دفع المدعى عليه بعدم صحة المطالبة وتمسك بتنفيذ التزاماته.",
        body
    ))

    elements.append(Paragraph("ثالثاً: دفاع المدعى عليه", heading))
    elements.append(Paragraph(
        "تمسك المدعى عليه بأن التأخير أو الإخلال يرجع إلى أسباب خارجة عن إرادته، "
        "وطلب رفض الدعوى لعدم قيام الدليل.",
        body
    ))

    elements.append(Paragraph("رابعاً: الأسباب", heading))
    elements.append(Paragraph(
        "وحيث إن المحكمة اطمأنت إلى ما قدم من مستندات، وثبت لديها قيام العلاقة التعاقدية "
        "وثبوت الإخلال محل النزاع.",
        body
    ))

    elements.append(Paragraph("خامساً: الحكم", heading))
    elements.append(Paragraph(
        "حكمت المحكمة بإلزام المدعى عليه بالطلبات المبينة، ورفض ما عدا ذلك من طلبات.",
        body
    ))

    # Repeat content → multi-page PDF
    for _ in range(25):
        elements.append(Paragraph(
            "وتؤكد المحكمة أن الفصل في النزاع جاء استناداً إلى الأدلة والمستندات المقدمة في ملف الدعوى.",
            body
        ))

    doc.build(elements)
    print(f"Generated {filename}")

if __name__ == "__main__":
    for cid, title in cases:
        build_case(cid, title)

