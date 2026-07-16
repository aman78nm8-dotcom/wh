# Copyright (c) 2026, SolvFast and contributors
# For license information, please see license.txt
"""Inbound WAPilot webhook -> Frappe Helpdesk ticket.

WAPilot POSTs a payload of shape: {"payload": {"from": <chat_id>, "body": <text>, "id": <msg id>}}.
We coalesce messages onto the customer's currently-open ticket (email_append_to style),
and only create a new ticket when there is no open one.
"""

import json

import frappe

from whatsapp_helpdesk import wapilot

# Ticket statuses whose category counts as still-active (append instead of new ticket)
OPEN_CATEGORIES = ("Open", "Paused")


@frappe.whitelist(allow_guest=True)
def webhook():
	"""Entry point WAPilot calls. Always returns JSON, never raises.

	WAPilot posts unauthenticated, so this runs as Guest. The Helpdesk ticket
	lifecycle (Communication -> on_communication_update -> ticket.save()) re-checks
	*write* permission against the session user, which Guest fails — so we run the
	whole flow as Administrator regardless of ignore_permissions on our own inserts.
	"""
	original_user = frappe.session.user
	try:
		frappe.set_user("Administrator")
		_maybe_log_inbound()
		return _handle()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(frappe.get_traceback(), "WhatsApp Helpdesk: Webhook Error")
		return {"success": False, "message": "internal error"}
	finally:
		frappe.set_user(original_user)


def _maybe_log_inbound():
	"""When debug_logging is on, record the raw inbound request so we can see exactly
	what WAPilot delivers (headers + body) — or confirm that nothing arrives at all.
	Never raises: diagnostics must not break message handling."""
	try:
		if not wapilot.get_settings().get("debug_logging"):
			return
		req = getattr(frappe, "request", None)
		headers, body = {}, ""
		if req is not None:
			try:
				wanted = ("content-type", "content-length", "user-agent", "host", "x-forwarded-for")
				headers = {k: v for k, v in dict(req.headers).items() if k.lower() in wanted}
			except Exception:
				headers = {}
			try:
				body = (req.get_data(cache=True, as_text=True) or "")[:2000]
			except Exception:
				body = "<unreadable>"
		frappe.log_error(
			"WhatsApp Webhook: Raw Inbound",
			f"headers={json.dumps(headers, ensure_ascii=False)}\n\nbody={body}",
		)
	except Exception:
		pass


def _get_payload():
	data = None
	try:
		data = frappe.request.get_json(silent=True)
	except Exception:
		data = None
	if data is None:
		try:
			data = json.loads(frappe.request.data or "{}")
		except Exception:
			data = {}
	return data or {}


def _handle():
	settings = wapilot.get_settings()
	if not settings.enabled:
		return {"success": False, "message": "integration disabled"}

	data = _get_payload()
	# WAPilot v2 delivers {"event", "instance_id", "message": {"id", "chat_id", "text", ...}}.
	# Keep supporting the legacy {"payload": {"from", "body", "id"}} shape (used by tests
	# and older payloads) so both formats create tickets.
	msg = data.get("message") or {}
	payload = data.get("payload") or {}

	chat_id = msg.get("chat_id") or payload.get("from")
	body = msg.get("text") or payload.get("body")
	wa_msg_id = msg.get("id") or payload.get("id") or data.get("id")
	pushname = (
		msg.get("pushname")
		or msg.get("notifyName")
		or payload.get("pushname")
		or payload.get("notifyName")
	)

	if settings.get("debug_logging"):
		frappe.log_error(
			"WhatsApp Webhook: Parsed",
			json.dumps(
				{
					"top_keys": list(data.keys()),
					"has_message": bool(msg),
					"has_payload": bool(payload),
					"chat_id": chat_id,
					"body": body,
					"wa_msg_id": wa_msg_id,
				},
				ensure_ascii=False,
				default=str,
			),
		)

	# Ignore our own outbound messages, which the message.any event echoes back.
	if msg.get("from_me") or msg.get("fromMe") or payload.get("fromMe"):
		return {"success": True, "ignored": "outgoing", "chat_id": chat_id}

	if not chat_id:
		return {"success": False, "message": "No chat id"}

	# media / empty-body messages: keep the ticket flowing with a placeholder
	if not body:
		body = "[مرفق واتساب]"

	# idempotency: WAPilot may retry the same message
	if wa_msg_id and frappe.db.exists("Communication", {"message_id": wa_msg_id}):
		return {"success": True, "duplicate": True, "chat_id": chat_id}

	phone = wapilot.resolve_phone(chat_id)

	# The inbound chat id may be an opaque @lid that WAPilot cannot send to. Once we
	# have the real phone, address replies to the sendable "<number>@c.us" chat id.
	send_chat_id = f"{phone}@c.us" if phone else chat_id

	contact_name, sender_email, display_name = _find_or_create_contact(phone, pushname)

	ticket = _find_open_ticket(phone)
	created = False

	if ticket:
		_append_communication(ticket, body, sender_email, wa_msg_id)
	else:
		ticket = _create_ticket(
			settings, body, send_chat_id, phone, contact_name, sender_email, display_name
		)
		created = True
		if wa_msg_id:
			_stamp_first_communication(ticket, wa_msg_id)
		_send_acknowledgement(settings, send_chat_id, ticket, display_name)

	frappe.db.commit()

	return {
		"success": True,
		"ticket": ticket.name,
		"phone": phone,
		"chat_id": send_chat_id,
		"created": created,
	}


# ------------------------------------------------------------------ contacts


def _find_or_create_contact(phone, display_name):
	"""Return (contact_name, sender_email, display_name). Creates a Contact if none matches."""
	display_name = (display_name or "").strip()
	if not phone:
		return None, None, display_name

	contact_name = _match_contact_by_phone(phone)
	if contact_name:
		email = frappe.db.get_value("Contact", contact_name, "email_id")
		name = frappe.db.get_value("Contact", contact_name, "first_name") or display_name
		return contact_name, email or _placeholder_email(phone), (name or "")

	# create a fresh contact keyed by the phone number
	contact = frappe.get_doc({"doctype": "Contact", "first_name": display_name or phone})
	contact.add_phone(phone, is_primary_mobile_no=1, is_primary_phone=1)
	contact.insert(ignore_permissions=True)
	return contact.name, _placeholder_email(phone), (display_name or phone)


def _match_contact_by_phone(phone):
	# exact match on the stored primary fields first
	for field in ("mobile_no", "phone"):
		found = frappe.db.get_value("Contact", {field: phone})
		if found:
			return found
	# fall back to a loose match on the last 9 digits across all phone rows
	tail = phone[-9:]
	rows = frappe.db.sql(
		"""select parent from `tabContact Phone` where phone like %s limit 1""",
		(f"%{tail}%",),
	)
	return rows[0][0] if rows else None


def _placeholder_email(phone):
	return f"{phone}@whatsapp.local"


# ------------------------------------------------------------------ tickets


def _find_open_ticket(phone):
	if not phone:
		return None
	rows = frappe.get_all(
		"HD Ticket",
		filters={
			"custom_whatsapp_number": phone,
			"status_category": ["in", OPEN_CATEGORIES],
		},
		order_by="modified desc",
		limit=1,
		pluck="name",
	)
	if rows:
		return frappe.get_doc("HD Ticket", rows[0])
	return None


def _create_ticket(settings, body, chat_id, phone, contact_name, sender_email, display_name):
	subject = (body or "").strip().splitlines()[0][:100] if body else ""
	if not subject:
		subject = f"WhatsApp - {display_name or phone or 'Unknown'}"

	values = {
		"doctype": "HD Ticket",
		"subject": subject,
		"description": body,
		"contact": contact_name,
		"raised_by": sender_email,
		"custom_whatsapp_chat_id": chat_id,
		"custom_whatsapp_number": phone,
		"via_customer_portal": 0,
	}
	if settings.default_team:
		values["agent_group"] = settings.default_team
	if settings.default_ticket_type:
		values["ticket_type"] = settings.default_ticket_type

	frappe.db.savepoint("wa_ticket")
	try:
		ticket = frappe.get_doc(values)
		ticket.insert(ignore_permissions=True)
		return ticket
	except Exception:
		# A common cause is a team whose Assignment Rule rotation has no agents,
		# which makes Helpdesk's round-robin raise on insert. Don't lose the
		# customer's message: roll back just the ticket and retry with
		# auto-assignment bypassed, leaving the ticket unassigned for an agent to pick up.
		frappe.db.rollback(save_point="wa_ticket")
		frappe.log_error(
			frappe.get_traceback(),
			"WhatsApp Helpdesk: ticket auto-assignment failed, created unassigned",
		)
		ticket = frappe.get_doc(values)
		frappe.flags.in_patch = True
		try:
			ticket.insert(ignore_permissions=True)
		finally:
			frappe.flags.in_patch = False
		return ticket


def _append_communication(ticket, body, sender_email, wa_msg_id):
	comm = frappe.get_doc(
		{
			"doctype": "Communication",
			"communication_type": "Communication",
			# Match Helpdesk's own inbound communications (medium "Email") so the message
			# renders in the ticket conversation thread exactly like the first one.
			"communication_medium": "Email",
			"content": body,
			"text_content": body,
			"reference_doctype": "HD Ticket",
			"reference_name": ticket.name,
			"sender": sender_email,
			"sent_or_received": "Received",
			"status": "Linked",
			"subject": ticket.subject,
			"message_id": wa_msg_id,
		}
	)
	comm.insert(ignore_permissions=True)
	return comm


def _stamp_first_communication(ticket, wa_msg_id):
	"""Record the WAPilot message id on the ticket's first (auto-created) communication for dedup."""
	rows = frappe.get_all(
		"Communication",
		filters={"reference_doctype": "HD Ticket", "reference_name": ticket.name},
		order_by="creation asc",
		limit=1,
		pluck="name",
	)
	if rows:
		frappe.db.set_value("Communication", rows[0], "message_id", wa_msg_id, update_modified=False)


def _send_acknowledgement(settings, chat_id, ticket, display_name):
	if not settings.send_acknowledgement:
		return
	template = settings.acknowledgement_template or "رقم تذكرتك: {ticket}"
	text = template.replace("{ticket}", ticket.name).replace("{name}", display_name or "")
	wapilot.send_text(chat_id, text)
