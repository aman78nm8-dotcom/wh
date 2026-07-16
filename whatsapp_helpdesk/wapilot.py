# Copyright (c) 2026, SolvFast and contributors
# For license information, please see license.txt
"""Thin client for the WAPilot WhatsApp API.

Mirrors the proven raw WAPilot calls (api.wapilot.net/api/v2/{instance}/...)
using the `token` header — independent of frappe_whatsapp's Evolution/Meta code.
"""

import json
import re

import frappe
from frappe.integrations.utils import make_get_request, make_post_request


def get_settings():
	"""Return the WhatsApp Helpdesk Settings single doc."""
	return frappe.get_cached_doc("WhatsApp Helpdesk Settings")


def _get_token(settings):
	"""Read the API token. It is now a plain Data field; fall back to the old
	Password storage for installs that predate that change."""
	token = settings.get("api_token")
	if not token:
		try:
			token = settings.get_password("api_token", raise_exception=False)
		except Exception:
			token = None
	return token


def _headers(settings, with_json=False):
	headers = {"token": _get_token(settings)}
	if with_json:
		headers["Content-Type"] = "application/json"
	return headers


def normalize_number(raw):
	"""Reduce a chat id / phone to digits only (country code kept, no +, no suffix)."""
	if not raw:
		return None
	raw = str(raw)
	# strip WhatsApp suffixes then keep digits only
	raw = raw.split("@")[0]
	digits = re.sub(r"\D", "", raw)
	return digits or None


def resolve_phone(chat_id):
	"""Resolve a chat id to a real phone number.

	@c.us ids already carry the number. @lid ids are opaque and must be resolved
	via WAPilot's /lids/{lid} endpoint (returns data.pn).
	"""
	if not chat_id:
		return None

	settings = get_settings()
	base = (settings.wapilot_base_url or "").rstrip("/")
	instance = settings.instance_id

	# @c.us already contains the number
	if "@lid" not in chat_id:
		return normalize_number(chat_id)

	lid = chat_id.replace("@lid", "").replace("@c.us", "")
	try:
		res = make_get_request(
			f"{base}/{instance}/lids/{lid}",
			headers=_headers(settings),
		)
		pn = (res or {}).get("data", {}).get("pn")
		if pn:
			return normalize_number(pn)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "WhatsApp Helpdesk: Resolve LID Error")

	# fall back to whatever digits the chat id carries
	return normalize_number(chat_id)


def send_text(chat_id, text):
	"""Send a plain-text WhatsApp message to a chat id via WAPilot."""
	settings = get_settings()
	if not settings.enabled:
		return None

	base = (settings.wapilot_base_url or "").rstrip("/")
	instance = settings.instance_id
	payload = {"chat_id": chat_id, "text": text}

	try:
		return make_post_request(
			f"{base}/{instance}/send-message",
			headers=_headers(settings, with_json=True),
			data=json.dumps(payload),
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "WhatsApp Helpdesk: Send Message Error")
		return None


def html_to_text(html):
	"""Convert Communication HTML content to plain text suitable for WhatsApp."""
	if not html:
		return ""
	try:
		from frappe.utils import html2text

		text = html2text(html)
	except Exception:
		from frappe.utils import strip_html

		text = strip_html(html)
	return (text or "").strip()
