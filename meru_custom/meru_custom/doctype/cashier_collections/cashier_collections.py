# Copyright (c) 2026, Your Name and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from erpnext.accounts.utils import get_account_currency


class CashierCollections(Document):
	def validate(self):
		# Validate required fields
		if not self.customer:
			frappe.throw(_("Customer is required"))
		if not self.into_cash_bank_account:
			frappe.throw(_("Into Cash/Bank Account is required"))
		if not self.item_liability_account:
			frappe.throw(_("Item/Liability Account is required"))
		if not self.amount or self.amount <= 0:
			frappe.throw(_("Amount must be greater than zero"))
		if not self.date_of_deposit:
			frappe.throw(_("Date of Deposit is required"))
		if not self.select_payment_mode:
			frappe.throw(_("Select Payment Mode is required"))

	def after_insert(self):
		"""Create Journal Entry when document is inserted"""
		if not self.journal_entry:
			self.create_journal_entry()

	def create_journal_entry(self):
		"""Create a Journal Entry with debit and credit accounts"""
		# Get company from the account
		company = frappe.get_cached_value("Account", self.into_cash_bank_account, "company")
		if not company:
			frappe.throw(_("Could not determine company from account {0}").format(self.into_cash_bank_account))

		# Get account currencies
		debit_account_currency = get_account_currency(self.into_cash_bank_account)
		credit_account_currency = get_account_currency(self.item_liability_account)
		company_currency = frappe.get_cached_value("Company", company, "default_currency")

		# Create Journal Entry
		je = frappe.new_doc("Journal Entry")
		je.posting_date = self.date_of_deposit
		je.company = company
		je.voucher_type = "Bank Entry" if self.select_payment_mode in ["CHEQUE", "Paybill"] else "Cash Entry"
		je.user_remark = self.memo_remarks or f"Cashier Collection: {self.name}"
		je.cheque_no = self.reference 
		je.cheque_date = self.date_of_deposit
		je.reference_no = self.name
		je.reference_date = self.date_of_deposit
		je.pay_to_recd_from = self.customer
		je.bill_no = self.chequempesa_no
		je.bill_date = self.date_of_deposit



		# Debit row: Into Cash/Bank Account with Customer as party
		debit_row = je.append("accounts", {
			"account": self.into_cash_bank_account,
			"debit_in_account_currency": self.amount,
			"account_currency": debit_account_currency,
			"user_remark": self.memo_remarks
		})

		# Credit row: Item/Liability Account
		credit_row = je.append("accounts", {
			"account": self.item_liability_account,
			"party_type": "Customer",
			"party": self.customer,
			"credit_in_account_currency": self.amount,
			"account_currency": credit_account_currency,
			"user_remark": self.memo_remarks
		})

		# Set reference in both account rows to ensure proper linking
		# if self.reference:
		# 	# Set reference in credit row
		# 	credit_row.reference_type = "Cashier Collections"
		# 	credit_row.reference_name = self.name
		# 	# Also set in debit row for better tracking
		# 	debit_row.reference_type = "Cashier Collections"
		# 	debit_row.reference_name = self.name

		# Let journal entry handle exchange rates and amounts
		je.set_exchange_rate()
		je.set_amounts_in_company_currency()

		# Save and submit the journal entry
		je.insert(ignore_permissions=True)
		je.submit()

		# Link the journal entry to this document
		frappe.db.set_value("Cashier Collections", self.name, "journal_entry", je.name)

		frappe.msgprint(_("Journal Entry {0} created successfully").format(
			frappe.get_desk_link("Journal Entry", je.name)
		))

		return je.name


@frappe.whitelist()
def align(docname):
	"""
	API endpoint to create journal entry for cashier collections
	Can be called via /api/method/meru_custom.meru_custom.doctype.cashier_collections.cashier_collections.align
	"""
	doc = frappe.get_doc("Cashier Collections", docname)
	if doc.docstatus != 1:
		frappe.throw(_("Document must be submitted before creating journal entry"))

	if doc.journal_entry:
		frappe.throw(_("Journal Entry already exists: {0}").format(
			frappe.get_desk_link("Journal Entry", doc.journal_entry)
		))

	je_name = doc.create_journal_entry()
	return {
		"journal_entry": je_name,
		"message": _("Journal Entry created successfully")
	}


@frappe.whitelist()
def get_next_reference(date=None):
	"""
	Get the next reference number in format: RCPT.#####./.MM.-.YYYY.
	"""
	from frappe.utils import getdate

	if not date:
		date = frappe.utils.today()

	date_obj = getdate(date)
	month = date_obj.strftime("%m")
	year = date_obj.strftime("%Y")

	# Pattern to match: RCPT#####/MM-YYYY
	# Match pattern like: RCPT#####/MM-YYYY
	pattern = f"RCPT%/{month}-{year}"

	# Get all references for this month/year
	references = frappe.db.sql("""
		SELECT reference
		FROM `tabCashier Collections`
		WHERE reference LIKE %s
		AND reference IS NOT NULL
		AND reference != ''
		ORDER BY reference DESC
		LIMIT 1
	""", (pattern), as_dict=True)

	# Extract the number from the last reference
	next_number = 1
	if references and references[0].reference:
		ref = references[0].reference
		# Extract number from format RCPT#####/MM-YYYY
		# Example: RCPT00001/01-2026
		import re
		match = re.search(r'RCPT(\d+)/', ref)
		if match:
			next_number = int(match.group(1)) + 1

	# Format: RCPT.#####./.MM.-.YYYY.
	reference = f"RCPT{next_number:05d}/{month}-{year}"

	return reference
