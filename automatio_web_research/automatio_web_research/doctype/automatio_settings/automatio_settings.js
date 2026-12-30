frappe.ui.form.on("Automatio Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Check the Key"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save first."));
				return;
			}
			frm.call({ method: "check_key", doc: frm.doc, freeze: true });
		});
	},
});
