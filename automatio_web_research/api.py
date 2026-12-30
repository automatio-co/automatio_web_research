import frappe

from automatio_web_research.records import get_for_research, text_of


@frappe.whitelist()
def preview(doctype: str, name: str) -> str:
	"""The words that would be sent about this record."""
	return text_of(get_for_research(doctype, name))


@frappe.whitelist(methods=["POST"])
def ask(doctype: str, name: str, question: str, include_record: int | str = 0) -> str:
	"""Saves the question with the rights of the person who asks. A background job sends it."""
	task = frappe.new_doc("Automatio Task")
	task.update(
		{
			"reference_doctype": doctype,
			"reference_name": name,
			"question": question,
			"include_record": frappe.utils.cint(include_record),
		}
	)
	task.insert()
	return task.name
