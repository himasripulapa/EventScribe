"""QR code generation service for public workshop feedback URLs."""

import io

import qrcode


def build_feedback_qr_png(feedback_url: str) -> bytes:
    """Render a PNG QR code image in memory for the given feedback URL."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(feedback_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#111827", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
