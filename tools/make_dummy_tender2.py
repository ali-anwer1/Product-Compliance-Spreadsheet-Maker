"""Builds "Dummy Tender 2 - 86in Meeting Room Panels.pdf": a FICTIONAL client tender for the smartboard category.
Buyer, people, phone numbers, e-mail and reference numbers are invented. Needs reportlab + DejaVu fonts."""
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("DV", f"{FONT_DIR}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", f"{FONT_DIR}/DejaVuSans-Bold.ttf"))

body = ParagraphStyle("b", fontName="DV", fontSize=9.5, leading=13)
small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=11)
h1 = ParagraphStyle("h1", fontName="DVB", fontSize=15, leading=19, spaceAfter=4)
h2 = ParagraphStyle("h2", fontName="DVB", fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=5)
cell = ParagraphStyle("c", parent=body, fontSize=8.8, leading=11.5)
cellb = ParagraphStyle("cb", parent=cell, fontName="DVB")


def table(rows, widths):
    data = [[Paragraph(str(x), cellb if i == 0 else cell) for x in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDEBF7")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def footer(c, doc):
    c.saveState()
    c.setFont("DV", 7.5)
    c.drawString(18 * mm, 10 * mm, "MAJLIS DAERAH TANJUNG KHAYALAN · Ruj. Tender MDTK/ICT/T/2026/0457")
    c.drawRightString(192 * mm, 10 * mm, f"Page {doc.page}")
    c.restoreState()


def build(out: Path):
    s = []
    s.append(Paragraph("MAJLIS DAERAH TANJUNG KHAYALAN", h1))
    s.append(Paragraph("Jabatan Teknologi Maklumat<br/>Aras 3, Menara Khayalan, Jalan Pelangi 7, 81990 Tanjung Khayalan, "
                       "Johor<br/>Tel: 07-555 0192 · Faks: 07-555 0193 · E-mel: ict.tender@mdtk-khayalan.gov.my", body))
    s.append(Spacer(1, 6))
    s.append(Paragraph("TENDER SPECIFICATION – SUPPLY, DELIVERY AND INSTALLATION OF 12 UNITS OF 86-INCH INTERACTIVE "
                       "FLAT PANELS FOR MEETING ROOMS", h2))
    s.append(Paragraph("Tender reference: MDTK/ICT/T/2026/0457 · Closing date: 18 December 2026, 12:00 noon<br/>"
                       "Contact officer: Encik Nama bin Contoh, Pegawai Teknologi Maklumat (pegawai.ict@mdtk-khayalan.gov.my, "
                       "019-555 7781)", body))
    s.append(Spacer(1, 6))
    s.append(Paragraph("1. General", h2))
    s.append(Paragraph("1.1 The supplier shall supply, deliver, install and commission twelve (12) interactive flat "
                       "panels with slot-in PCs at the Council's meeting rooms. 1.2 All items shall be new and covered by "
                       "the warranty in section 5. 1.3 Prices, delivery (within 60 days of the Letter of Acceptance) and "
                       "payment terms are set out in the Form of Tender and are not part of this specification.", body))

    s.append(Paragraph("2. Minimum Technical Requirement", h2))
    s.append(Paragraph("All items in this section are mandatory. A bid that does not comply with any item may be "
                       "disqualified.", body))
    s.append(Spacer(1, 4))
    s.append(table([
        ["No.", "Item", "Requirement"],
        ["2.1", "Display size", "75 to 86 inch (diagonal), 86 inch preferred for the large rooms"],
        ["2.2", "Resolution", "UHD (3840 × 2160) or higher"],
        ["2.3", "Brightness", "Not less than 400 nits"],
        ["2.4", "Contrast ratio", "1200:1 minimum"],
        ["2.5", "Response time", "≤ 8 ms (GtG)"],
        ["2.6", "Display colours", "1.07 billion colours"],
        ["2.7", "Panel lifetime", "≥ 50,000 hrs"],
        ["2.8", "Power supply", "220–240 V AC ±10%, 50 Hz"],
        ["2.9", "Power consumption", "Typical ≤ 250 W; maximum ≤ 500 W"],
        ["2.10", "Speakers", "2 × 16 W front-firing speakers + 15 W subwoofer"],
        ["2.11", "Weight", "Net weight not exceeding 70 kg (excluding wall mount); packed weight ≤ 95,000 g"],
        ["2.12", "Touch technology", "Infrared (IR) touch, minimum 40 touch points, writing with finger or passive pen"],
        ["2.13", "Touch accuracy / response", "Accuracy ±1 mm; touch response time ≤ 6 ms"],
        ["2.14", "Glass", "4 mm toughened anti-glare glass, surface hardness Mohs 7"],
        ["2.15", "Built-in system", "Android 14 or later; 8-core CPU; RAM 8 GB; storage minimum 128 GB"],
        ["2.16", "Connectivity", "Dual-band Wi-Fi (2.4 GHz and 5 GHz); Bluetooth 5.2 or higher"],
        ["2.17", "Ports (front and side)", "HDMI 2.0 input × 3; HDMI output × 1; USB 3.0 × 4 (2 at the front); "
                                           "USB-C with 65 W power delivery × 1; Touch USB × 3; RS-232 × 1; LAN RJ45 × 2"],
        ["2.18", "Slot-in PC (OPS)", "Windows 11 Pro; Intel Core i5 (12th gen) or better; 16 GB DDR4; 256 GB SSD"],
        ["2.19", "Camera and microphones", "Built-in camera, 48 MP, with auto-framing; 8-element microphone array "
                                           "with pickup up to 8 m"],
        ["2.20", "Wireless presentation", "Screen sharing from up to 9 devices at the same time, without an app on "
                                          "the panel"],
        ["2.21", "Device management", "Centralised device management with remote power on/off and remote content push"],
        ["2.22", "Media", "Plays MP4, MKV and AVI video files from USB"],
        ["2.23", "Fan noise", "Aras bunyi kipas ≤ 35 dB(A) pada jarak 1 m"],
    ], [12, 42, 120]))

    s.append(Paragraph("3. Preferred Features", h2))
    s.append(Paragraph("The following are preferred and will earn additional technical points. They are not mandatory.",
                       body))
    s.append(Spacer(1, 4))
    s.append(table([
        ["No.", "Item", "Requirement"],
        ["3.1", "Memory", "16 GB RAM for the built-in Android system"],
        ["3.2", "Wi-Fi", "Wi-Fi 6E (6 GHz band)"],
        ["3.3", "AI assistant", "Built-in AI assistant with voice commands for volume, input source and whiteboard"],
        ["3.4", "Bahasa Melayu", "Sokongan Bahasa Melayu dalam antara muka pengguna adalah wajib"],
        ["3.5", "Brightness", "450 cd/m² or higher"],
    ], [12, 42, 120]))

    s.append(Paragraph("4. Reference Model", h2))
    s.append(Paragraph("The specification is based on the MAXHUB U7530 Pro or equivalent. Equivalent products shall meet "
                       "or exceed every item in section 2.", body))
    s.append(Paragraph("5. Warranty and Certification", h2))
    s.append(Paragraph("5.1 Three (3) years comprehensive warranty, on-site, parts and labour. 5.2 The panels shall carry "
                       "SIRIM / MCMC approval for use in Malaysia; a copy of the certificate shall be submitted with the "
                       "bid.", body))
    s.append(Paragraph("6. Accessories (quoted separately)", h2))
    s.append(Paragraph("6.1 Mobile trolley stand with lockable castors, for four (4) of the twelve units. 6.2 Wall mount "
                       "bracket VESA 800 × 600 for the remaining units.", body))
    s.append(Spacer(1, 10))
    s.append(Paragraph("Disediakan oleh: Unit Perolehan ICT, Majlis Daerah Tanjung Khayalan. Fictional document for "
                       "testing – no real organisation or person.", small))
    SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=18 * mm, title="Tender Specification MDTK/ICT/T/2026/0457",
                      author="Unit Perolehan ICT, Majlis Daerah Tanjung Khayalan").build(s, onFirstPage=footer,
                                                                                         onLaterPages=footer)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
