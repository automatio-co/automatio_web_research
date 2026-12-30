frappe.ui.form.on("Automatio Task", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (["Queued", "Working"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Look Now"), async () => {
				await frm.call("look_now");
				setTimeout(() => frm.reload_doc(), 4000);
			});
		}
		frm.add_custom_button(__("Open the Record"), () =>
			frappe.set_route("Form", frm.doc.reference_doctype, frm.doc.reference_name)
		);
	},
});
