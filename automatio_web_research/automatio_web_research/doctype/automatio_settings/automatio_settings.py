import frappe
from frappe import _
from frappe.model.document import Document

from automatio_web_research import client, research


class AutomatioSettings(Document):
	@frappe.whitelist()
	def check_key(self):
		"""Costs nothing."""
		self.check_permission("write")
		try:
			client.check_key(research.get_api_key())
		except client.AutomatioError as error:
			frappe.throw(str(error))
		frappe.msgprint(_("The key works."), indicator="green", alert=True)
