// Copyright (c) 2026, Your Name and contributors
// For license information, please see license.txt

frappe.ui.form.on("Cashier Collections", {
	refresh(frm) {
		// Add button to view linked journal entry
		if (frm.doc.journal_entry) {
			frm.add_custom_button(__("View Journal Entry"), function() {
				frappe.set_route("Form", "Journal Entry", frm.doc.journal_entry);
			});
		}

		// Auto-populate reference if not set (for new documents)
		if (frm.is_new() && !frm.doc.reference) {
			set_reference(frm);
		}
	},

	setup(frm) {
		// Set query for Into Cash/Bank Account - should be Cash or Bank account
		frm.set_query("into_cash_bank_account", function() {
			return {
				filters: {
					account_type: ["in", ["Cash", "Bank"]],
					is_group: 0
				}
			};
		});

		// Set query for Item/Liability Account - should not be Cash or Bank
		frm.set_query("item_liability_account", function() {
			return {
				filters: {
					account_type: ["not in", ["Cash", "Bank"]],
					is_group: 0
				}
			};
		});
	},

	date_of_deposit(frm) {
		// Auto-populate reference when date changes (only for new documents)
		if (frm.is_new() && !frm.doc.reference) {
			set_reference(frm);
		}
	},

	onload(frm) {
		// Auto-populate reference for new documents
		if (frm.is_new() && !frm.doc.reference) {
			set_reference(frm);
		}
	}
});

function set_reference(frm) {
	// Get the date to use (date_of_deposit or today)
	const date = frm.doc.date_of_deposit || frappe.datetime.get_today();

	frappe.call({
		method: "meru_custom.meru_custom.doctype.cashier_collections.cashier_collections.get_next_reference",
		args: {
			date: date
		},
		callback: function(r) {
			if (r.message) {
				frm.set_value("reference", r.message);
			}
		}
	});
}
