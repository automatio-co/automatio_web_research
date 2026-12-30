"""Run by hand or in CI with `bench execute`. It really calls automatio.ai."""

import frappe

from automatio_web_research import api, research


def refusal():
	"""A made-up key: the refusal of the real API arrives on the task."""
	settings = frappe.get_single("Automatio Settings")
	settings.api_key = "aut_FAKE"
	settings.save()
	contact = frappe.get_doc({"doctype": "Contact", "first_name": "Example"}).insert()
	name = api.ask("Contact", contact.name, "What is this?")
	research.follow(name)
	task = frappe.get_doc("Automatio Task", name)
	print("RESULT", task.status, task.problem)
