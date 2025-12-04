import io

import pandas as pd
import streamlit as st
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from forexalt.interface.assets.export_utlis import get_export_data
from forexalt.interface.toast import run_with_toast


def build_pdf_from_session(
    figures_store: dict[str, dict],
    text_lines: list[str],
) -> io.BytesIO:
    """
    Build a PDF report from:
    - figures_store: dict {fig_id: {"title": str, "fig": plotly.Figure}}
    - text_lines: list of summary lines (str)
    """
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    width, height = A4

    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, height - 60, "ForeXalt Report – Results & Charts")

    c.setFont("Helvetica", 11)
    y = height - 100

    if not text_lines:
        text_lines = ["No summary text recorded yet (visit the Rates/Prediction pages first)."]

    for line in text_lines:
        c.drawString(40, y, line)
        y -= 14
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 11)
            y = height - 60

    for _fig_id, item in figures_store.items():
        title = item["title"]
        fig = item["fig"]

        img_bytes = fig.to_image(format="png", scale=2)
        img_io = io.BytesIO(img_bytes)
        img = ImageReader(img_io)

        c.showPage()
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, height - 60, title)

        max_w = width - 80
        max_h = height - 140

        iw, ih = img.getSize()
        ratio = min(max_w / iw, max_h / ih)

        new_w = iw * ratio
        new_h = ih * ratio
        x = (width - new_w) / 2
        y = (height - new_h) / 2 - 20

        c.drawImage(img, x, y, width=new_w, height=new_h)

    c.save()
    pdf_buffer.seek(0)
    return pdf_buffer


def render_export_pdf(df: pd.DataFrame | None = None) -> None:
    """
    Streamlit page: reads stored figures/text from session state (via get_export_data)
    and exposes a button to generate / download the PDF report.
    """
    st.markdown("## Export PDF report")

    figures_store, text_lines = get_export_data()

    if not figures_store and not text_lines:
        st.info(
            "No content to export.\n\n"
            "Visit the **Data Vizualisation** and **Prediction** pages first "
            "to generate charts and metrics."
        )
        return

    st.write(
        f"- Stored charts: **{len(figures_store)}**" f"\n- Summary lines: **{len(text_lines)}**"
    )

    if st.button("📄 Generate PDF"):

        def _run():
            return build_pdf_from_session(figures_store, text_lines)

        pdf_buffer = run_with_toast(_run, message="Génération du rapport PDF en cours…")

        st.success("PDF ready !")

        st.download_button(
            label="⬇ Télécharger le rapport PDF",
            data=pdf_buffer,
            file_name="forexalt_report.pdf",
            mime="application/pdf",
        )
