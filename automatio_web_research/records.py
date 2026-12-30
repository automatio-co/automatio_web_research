"""What may be sent about a record: names, websites, job titles and places. Never an email
address, a phone number or a note. A field that a version of the DocType lacks is left out."""

import frappe
from frappe import _
from frappe.model.document import Document

FIELDS = {
	"Contact": ("full_name", "first_name", "last_name", "designation", "company_name"),
	"Customer": ("customer_name", "website", "industry", "territory"),
	"Supplier": ("supplier_name", "website", "country"),
	"Lead": ("lead_name", "job_title", "company_name", "website", "city", "state", "country"),
	"Opportunity": ("title", "customer_name", "job_title", "website", "city", "state", "country"),
	"Prospect": ("company_name", "website", "industry", "territory"),
}


def text_of(record: Document) -> str:
	lines = []
	seen = set()
	for fieldname in FIELDS[record.doctype]:
		value = record.get(fieldname)
		field = record.meta.get_field(fieldname)
		if not field or not value or value in seen:
			continue
		seen.add(value)
		lines.append(f"{_(field.label)}: {value}")
	return "\n".join(lines)


def get_for_research(doctype: str, name: str) -> Document:
	"""The record, for a person who may write on it: the answer is added there as a comment."""
	if doctype not in FIELDS:
		frappe.throw(_("This kind of record cannot be researched."))
	record = frappe.get_doc(doctype, name)
	record.check_permission("write")
	return record
