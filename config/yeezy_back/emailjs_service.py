import json
import logging
import os
from urllib.request import Request

from .external_api_utils import request_bytes


logger = logging.getLogger(__name__)
EMAILJS_SEND_URL = "https://api.emailjs.com/api/v1.0/email/send"


def _send_template(template_id, template_params, email_type):
    service_id = os.environ.get("EMAILJS_SERVICE_ID", "").strip()
    public_key = os.environ.get("EMAILJS_PUBLIC_KEY", "").strip()
    private_key = os.environ.get("EMAILJS_PRIVATE_KEY", "").strip()
    if not service_id or not public_key or not template_id:
        logger.warning("%s email skipped; EmailJS is not fully configured.", email_type)
        return False

    body = {
        "service_id": service_id,
        "template_id": template_id,
        "user_id": public_key,
        "template_params": template_params,
    }
    if private_key:
        body["accessToken"] = private_key

    request = Request(
        EMAILJS_SEND_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    request_bytes(request)
    return True


def send_welcome_email(email, name):
    template_id = os.environ.get("EMAILJS_WELCOME_TEMPLATE_ID", "").strip()
    return _send_template(
        template_id,
        {
            "to_email": email,
            "to_name": name,
        },
        "Welcome",
    )


def send_order_confirmation(email, payment_id, total, items):
    template_id = os.environ.get("EMAILJS_ORDER_TEMPLATE_ID", "").strip()
    item_lines = "\n".join(
        f"{item['name']} x {int(item['quantity'])} — ${item['subtotal']}"
        for item in items
    )
    return _send_template(
        template_id,
        {
            "to_email": email,
            "order_id": str(payment_id),
            "total": str(total),
            "items": item_lines,
        },
        "Order confirmation",
    )
