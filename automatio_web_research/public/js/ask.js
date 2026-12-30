// The button "Ask Automatio" on the records that can be researched.
(() => {
	const DOCTYPES = ["Contact", "Customer", "Supplier", "Lead", "Opportunity", "Prospect"];

	// "In Create" document types stand in a list of their own.
	const may_ask = () => frappe.boot.user.in_create.includes("Automatio Task");

	async function open_dialog(frm) {
		const { message: about } = await frappe.call({
			method: "automatio_web_research.api.preview",
			args: { doctype: frm.doctype, name: frm.docname },
		});
		const dialog = new frappe.ui.Dialog({
			title: __("Ask Automatio"),
			fields: [
				{
					fieldname: "question",
					fieldtype: "Small Text",
					label: __("What do you want to find out?"),
					reqd: 1,
					description: __(
						"Example: Read their website and say in three sentences what they sell and to whom."
					),
				},
				{
					fieldname: "include_record",
					fieldtype: "Check",
					label: __("Send the text below with the question"),
					hidden: about ? 0 : 1,
				},
				{
					fieldname: "about",
					fieldtype: "Small Text",
					label: __("About this record"),
					read_only: 1,
					default: about,
					hidden: about ? 0 : 1,
				},
				{
					fieldname: "note",
					fieldtype: "HTML",
					options: `<p class="text-muted small">${__(
						"An AI agent looks it up on the web. The question goes to automatio.ai, and each one uses credits of your Automatio account. The answer is added here as a comment."
					)}</p>`,
				},
			],
			primary_action_label: __("Ask"),
			async primary_action({ question, include_record }) {
				dialog.disable_primary_action();
				try {
					await frappe.call({
						method: "automatio_web_research.api.ask",
						args: {
							doctype: frm.doctype,
							name: frm.docname,
							question,
							include_record: include_record ? 1 : 0,
						},
					});
				} catch {
					dialog.enable_primary_action();
					return; // Frappe has shown the reason.
				}
				dialog.hide();
				frappe.show_alert(
					{
						message: __(
							"Automatio is looking it up. The answer comes as a comment on this record, usually within some minutes."
						),
						indicator: "blue",
					},
					10
				);
			},
		});
		dialog.show();
	}

	for (const doctype of DOCTYPES) {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				if (frm.is_new() || !frm.perm[0]?.write || !may_ask()) return;
				frm.add_custom_button(__("Ask Automatio"), () => open_dialog(frm));
			},
		});
	}
})();
