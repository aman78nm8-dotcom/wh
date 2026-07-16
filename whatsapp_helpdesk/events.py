# Copyright (c) 2026, SolvFast and contributors
# For license information, please see license.txt
"""doc_events handlers: forward an agent's ticket reply to the customer over WhatsApp."""

import frappe

from whatsapp_helpdesk import wapilot


def on_communication_after_insert(doc, method=None):
	"""When an agent replies on a WhatsApp ticket, send the reply via WhatsApp.

	Email is already suppressed on WhatsApp tickets via skip_email_workflow=1.
	This handler only sends over HTTP and never creates another Communication,
	so there is no feedback loop.
	"""
	if doc.reference_doctype != "HD Ticket":
		return
	if doc.sent_or_received != "Sent":
		return
	if doc.communication_type == "Automated Message":
		return

	chat_id = frappe.db.get_value("HD Ticket", doc.reference_name, "custom_whatsapp_chat_id")
	if not chat_id:
		return

	text = wapilot.html_to_text(doc.content)
	if not text:
		return

	wapilot.send_text(chat_id, text)
