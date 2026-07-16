# Copyright (c) 2026, SolvFast and contributors
# For license information, please see license.txt
"""Override HD Ticket so WhatsApp tickets never trigger the email workflow.

`skip_email_workflow` is otherwise a global HD Settings flag; here we force it on
for tickets that came in over WhatsApp, so an agent reply is delivered only over
WhatsApp (via our Communication hook) and no email is attempted.
"""

from helpdesk.helpdesk.doctype.hd_ticket.hd_ticket import HDTicket


class WhatsAppHDTicket(HDTicket):
	def skip_email_workflow(self):
		if self.get("custom_whatsapp_chat_id"):
			return True
		return super().skip_email_workflow()
