"""PDF Tax Invoice Generator using ReportLab."""

from __future__ import annotations

import io
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from utils.helpers import format_inr


def _inr_pdf(amount) -> str:
    # ReportLab built-in Helvetica may not render the ₹ glyph cleanly on all systems; use Rs.
    formatted = format_inr(amount)
    return formatted.replace("₹", "Rs. ")


def generate_invoice_pdf(invoice: dict, order: dict, items: List[dict], payment: dict | None = None) -> bytes:
    """Generate a complete BuildConnect GST tax invoice PDF and return bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Invoice {invoice.get('invoice_number', '')}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F2942")
    orange = colors.HexColor("#F97316")
    slate = colors.HexColor("#475569")
    light_bg = colors.HexColor("#F8FAFC")

    title_style = ParagraphStyle("BCTitle", parent=styles["Heading1"], textColor=navy, fontSize=18, spaceAfter=2)
    sub_style = ParagraphStyle("BCSub", parent=styles["Normal"], textColor=slate, fontSize=9, spaceAfter=8)
    section_style = ParagraphStyle("BCSec", parent=styles["Heading3"], textColor=navy, fontSize=11, spaceBefore=8, spaceAfter=4)
    normal_small = ParagraphStyle("BCSmall", parent=styles["Normal"], fontSize=9, leading=12)

    elements = []

    # Header banner
    header_data = [
        [
            Paragraph("<b>BuildConnect</b><br/><font size='9' color='#475569'>Construction Material Marketplace</font>", title_style),
            Paragraph(
                f"<b>TAX INVOICE</b><br/>"
                f"Invoice No: <b>{invoice.get('invoice_number', '')}</b><br/>"
                f"Order No: {order.get('order_number', '')}<br/>"
                f"Issued: {str(invoice.get('issued_at', ''))[:19]} IST",
                normal_small,
            ),
        ]
    ]
    header_tbl = Table(header_data, colWidths=[105 * mm, 75 * mm])
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, orange),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(header_tbl)
    elements.append(Spacer(1, 6 * mm))

    # Supplier & Customer details
    supplier_block = (
        f"<b>Sold By (Supplier):</b><br/>"
        f"{order.get('supplier_name', 'Verified Supplier')}<br/>"
        f"GSTIN: {order.get('supplier_gstin') or 'N/A'}<br/>"
        f"{order.get('supplier_address', '')}, {order.get('supplier_city', '')} - {order.get('supplier_pincode', '')}"
    )
    customer_block = (
        f"<b>Billed & Delivered To (Customer):</b><br/>"
        f"{order.get('site_recipient_name', '')} ({order.get('site_contact_phone', '')})<br/>"
        f"{order.get('site_address', '')}<br/>"
        f"{order.get('site_area') or ''}, {order.get('site_city', '')}, {order.get('site_state', '')} - {order.get('site_pincode', '')}"
    )
    party_tbl = Table(
        [[Paragraph(supplier_block, normal_small), Paragraph(customer_block, normal_small)]],
        colWidths=[90 * mm, 90 * mm],
    )
    party_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), light_bg),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(party_tbl)
    elements.append(Spacer(1, 6 * mm))

    # Item table
    elements.append(Paragraph("Material Line Items", section_style))
    table_rows = [
        ["#", "Material / Brand / Grade", "Qty & Unit", "Rate", "Disc.", "GST", "Total"]
    ]
    for idx, item in enumerate(items, start=1):
        desc = f"{item.get('product_name', '')}"
        meta = " | ".join(filter(None, [item.get("brand"), item.get("grade")]))
        if meta:
            desc += f"\n({meta})"
        table_rows.append(
            [
                str(idx),
                Paragraph(desc.replace("\n", "<br/>"), normal_small),
                f"{item.get('quantity')} {item.get('unit', '')}",
                _inr_pdf(item.get("unit_price", 0)),
                _inr_pdf(item.get("line_discount", 0)),
                f"{item.get('gst_percent', 0)}%\n({_inr_pdf(item.get('line_gst', 0))})",
                _inr_pdf(item.get("line_total", 0)),
            ]
        )

    item_tbl = Table(
        table_rows,
        colWidths=[10 * mm, 64 * mm, 26 * mm, 22 * mm, 18 * mm, 20 * mm, 20 * mm],
        repeatRows=1,
    )
    item_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(item_tbl)
    elements.append(Spacer(1, 5 * mm))

    # Totals summary
    summary_rows = [
        ["Subtotal:", _inr_pdf(invoice.get("subtotal_amount", 0))],
        ["Bulk / Order Discount:", f"- {_inr_pdf(invoice.get('discount_amount', 0))}"],
        ["Applicable GST:", _inr_pdf(invoice.get("tax_amount", 0))],
        ["Delivery Charge:", _inr_pdf(invoice.get("delivery_charge", 0))],
        ["Grand Total (INR):", _inr_pdf(invoice.get("total_amount", 0))],
    ]
    summary_tbl = Table(summary_rows, colWidths=[135 * mm, 45 * mm])
    summary_tbl.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), navy),
                ("LINEABOVE", (0, -1), (-1, -1), 1, orange),
                ("BACKGROUND", (0, -1), (-1, -1), light_bg),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(summary_tbl)
    elements.append(Spacer(1, 6 * mm))

    pay_method = payment.get("payment_method", "N/A") if payment else "Pending"
    pay_ref = payment.get("transaction_reference", "-") if payment else "-"
    pay_status = payment.get("payment_status", order.get("payment_status", "pending")) if payment else order.get("payment_status", "pending")
    elements.append(
        Paragraph(
            f"<b>Payment Method:</b> {pay_method} | <b>Status:</b> {pay_status} | "
            f"<b>Reference:</b> {pay_ref}<br/>"
            f"<b>Scheduled Delivery:</b> {order.get('scheduled_delivery_date')} ({order.get('scheduled_time_slot')})<br/><br/>"
            f"<i>Note: BuildConnect demonstration/academic tax invoice. Online payments are simulated unless a verified gateway is enabled.</i>",
            sub_style,
        )
    )

    doc.build(elements)
    return buffer.getvalue()
