"""Domain-separated signed QR credentials for the existing bay access workflow."""
import base64
import hashlib
import hmac

from reportlab.graphics.barcode.qr import QrCodeWidget

# A versioned, non-URL payload containing only booking ID, direction and HMAC.
QR_PATTERN = r"^PS1:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:[EX]:[A-Za-z0-9_-]{43}$"


def qr_token(booking, secret, purpose):
    direction = {"entry": "E", "exit": "X"}[purpose]
    public = f"PS1:{booking.id}:{direction}"
    # credential_version rotates on every accepted access transition. The
    # HMAC covers it without exposing the version or secret in the payload.
    message = f"parkshare:gate-qr:v1:{public}:{booking.credential_version}".encode()
    mac = hmac.new(secret.encode(), message, hashlib.sha256).digest()
    signature = base64.urlsafe_b64encode(mac).decode().rstrip("=")
    return f"{public}:{signature}"


def qr_image(booking, secret, purpose):
    widget = QrCodeWidget(qr_token(booking, secret, purpose), barLevel="M", barBorder=4)
    widget.qr.make()
    size = widget.qr.getModuleCount() + 8
    # Compact SVG runs keep the QR response small while preserving the
    # mandatory quiet zone and crisp modules at any display size.
    runs = []
    for y, row in enumerate(widget.qr.modules, start=4):
        x = 0
        while x < len(row):
            if not row[x]:
                x += 1
                continue
            start = x
            while x < len(row) and row[x]:
                x += 1
            runs.append(f"M{start+4} {y}h{x-start}v1h-{x-start}z")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
           f'width="{size*6}" height="{size*6}" shape-rendering="crispEdges">'
           f'<rect width="{size}" height="{size}" fill="white"/>'
           f'<path fill="black" d="{"".join(runs)}"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
