# Copyright (c) 2026, SolvFast and contributors
# For license information, please see license.txt
"""Make round-robin / load-balancing assignment tolerant of an empty rotation.

Frappe's AssignmentRule.get_user_round_robin does `self.users[0]`, which raises
IndexError when a rule's user pool is empty. That crashes ticket creation and
agent replies whenever a ticket routes to a team with no agents in its rotation.
We short-circuit to "no user" (leaving the ticket unassigned) instead of crashing.
Subclasses Helpdesk's own override so its availability logic is preserved.
"""

from helpdesk.overrides.assignment_rule import HelpdeskAssignmentRule


class SafeAssignmentRule(HelpdeskAssignmentRule):
	def get_user(self, doc):
		if self.rule in ("Round Robin", "Load Balancing") and not (self.get("users") or []):
			return None
		if self.rule == "Weighted Distribution" and not (self.get("weighted_users") or []):
			return None
		return super().get_user(doc)
