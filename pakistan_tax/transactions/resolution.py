# Copyright (c) 2026, SpotLedger
"""Template resolution (plan §3.5/§3.6) — runs in before_validate, i.e. BEFORE
the engine calculates, so resolved templates take effect in the same save.

Precedence (most specific wins — mirrors native selection):
1. row.item_tax_template already set (user/UI choice) — untouched
2. Item master dated tax rows (tax_category match beats blank, latest valid_from)
3. FBR Transaction Type dated default template

Documents with pk_is_tax_invoice = 0 are skipped entirely (§3.9)."""

import frappe
from frappe.utils import flt, getdate


def enforce_import_tax_invoice_flag(doc, method=None):
	"""before_validate on Purchase Invoice, every save — not a one-time
	default. A foreign supplier doesn't charge Pakistani sales tax on the
	commercial invoice itself; that ST is captured separately at the customs
	stage via the Landed Cost Voucher (tax_ledger/import_posting.py). So an
	Import-type Purchase Invoice is never a tax invoice, unconditionally —
	this re-asserts pk_is_tax_invoice = 0 on every save for as long as the
	type is Import, even if a user (or another integration) re-checks the
	box in between."""
	if doc.get("custom_purchase_invoice_type") == "Import":
		doc.pk_is_tax_invoice = 0


def strip_when_not_tax_invoice(doc, method=None):
	"""before_validate, i.e. BEFORE the controller's own
	calculate_taxes_and_totals runs — this works WITH the native ERPNext tax
	mechanism rather than overriding its output: by clearing
	item_tax_template/item_tax_rate and any existing taxes rows up front,
	there is simply nothing left for the engine to compute a tax line from,
	so it naturally totals to zero on its own. No post-hoc override of
	grand_total/taxes needed. Documents with pk_is_tax_invoice = 0 are
	skipped entirely (§3.9) — this is what makes that actually true.

	Cleared to "" / "{}", never None: accounts_controller.set_missing_item_details
	only re-fetches a field from the Item master when the row's current
	value is exactly None (`item.get(fieldname) is None`) — an empty string
	reads as "deliberately blank" and survives, where None reads as
	"missing" and gets silently refilled from the item's own Item Tax
	Template before calculate_taxes_and_totals ever runs."""
	if doc.get("pk_is_tax_invoice"):
		return

	for row in doc.get("items", []):
		row.item_tax_template = ""
		row.item_tax_rate = "{}"

	if doc.get("taxes"):
		doc.taxes = []


def cleanup_stray_zero_tax_rows(doc, method=None):
	"""validate, after the controller's own calculate_taxes_and_totals — mops
	up the one native path strip_when_not_tax_invoice can't preempt from
	before_validate: AccountsController.append_taxes_from_item_tax_template()
	(gated by Accounts Settings > "Add Taxes and Charges from Item Tax
	Template") transiently repopulates item_tax_rate from the Item's own
	template between two of ERPNext's own internal steps, appending a
	zero-rate tax row before update_item_tax_map() resets the map back to
	empty — reachable for API/Python-created Import invoices that skip the
	client-side guard (tax_row_direction.js), not through the desk form.
	Never touches a row with a real amount: only removes rows ERPNext
	itself flagged set_by_item_tax_template AND computed to exactly zero."""
	if doc.get("pk_is_tax_invoice"):
		return

	stray = {row.name for row in doc.get("taxes", [])
		if row.get("set_by_item_tax_template") and not flt(row.get("tax_amount"))}
	if not stray:
		return

	doc.taxes = [row for row in doc.taxes if row.name not in stray]
	doc.calculate_taxes_and_totals()


def _direction_accounts(company):
	"""Which account belongs on which side, per FBR Settings — the ST output
	account (Sales Tax Payable) is Sales-side, the input account (Input
	Sales Tax) is Purchase-side, one of each regardless of how the rate on a
	given item is computed. One Item Tax Template legitimately carries both
	for the same rate, so anything that adds a tax row straight from an
	item's tax map (client-side "Add Taxes from Item Tax Template", the v16
	item-details round trip) is blind to which one belongs on the current
	document — see _reconcile_ad_hoc_tax_rows, which drops whichever one
	doesn't."""
	settings = frappe.db.get_value("FBR Settings", {"company": company},
		["account_sales_tax", "account_input_sales_tax"], as_dict=True)
	if not settings:
		return {"output": [], "input": []}
	return {
		"output": [a for a in (settings.account_sales_tax,) if a],
		"input": [a for a in (settings.account_input_sales_tax,) if a],
	}


@frappe.whitelist()
def get_direction_accounts(company):
	"""Client-side counterpart (public/js/tax_row_direction.js) for sites
	still running the legacy client reactivity path."""
	return _direction_accounts(company)


def _from_item_master(item_code, company, tax_category, posting_date):
	rows = frappe.get_all("Item Tax",
		filters={"parent": item_code, "parenttype": "Item"},
		fields=["item_tax_template", "tax_category", "valid_from"])
	best, best_key = None, None
	for row in rows:
		if row.tax_category and row.tax_category != (tax_category or ""):
			continue
		valid_from = getdate(row.valid_from) if row.valid_from else getdate("2000-01-01")
		if valid_from > getdate(posting_date):
			continue
		if frappe.db.get_value("Item Tax Template", row.item_tax_template,
				"company") != company:
			continue
		key = (1 if row.tax_category else 0, valid_from)
		if best_key is None or key > best_key:
			best, best_key = row.item_tax_template, key
	return best


def _from_transaction_type(tt_name, company, posting_date):
	if not tt_name:
		return None
	rows = frappe.get_all("FBR Transaction Type Template",
		filters={"parent": tt_name, "parenttype": "FBR Transaction Type"},
		fields=["item_tax_template", "valid_from"])
	best, best_from = None, None
	for row in rows:
		valid_from = getdate(row.valid_from)
		if valid_from > getdate(posting_date):
			continue
		if frappe.db.get_value("Item Tax Template", row.item_tax_template,
				"company") != company:
			continue
		if best_from is None or valid_from > best_from:
			best, best_from = row.item_tax_template, valid_from
	return best


def _apply_header_template(doc):
	"""Server-side fallback when the taxes table is empty (API-created docs)."""
	if doc.get("taxes"):
		return
	if doc.doctype == "Sales Invoice":
		category = doc.get("tax_category") or frappe.db.get_value(
			"Customer", doc.customer, "tax_category") or "Registered"
		title = f"Pakistan Sales - {category}" if category in (
			"Registered", "Unregistered") else "Pakistan Sales - Registered"
		template_dt = "Sales Taxes and Charges Template"
	else:
		title = "Pakistan Purchase"
		template_dt = "Purchase Taxes and Charges Template"

	name = frappe.db.get_value(template_dt, {"company": doc.company, "title": title})
	if not name:
		return
	template = frappe.get_doc(template_dt, name)
	doc.taxes_and_charges = name
	for row in template.taxes:
		doc.append("taxes", {
			"charge_type": row.charge_type,
			"account_head": row.account_head,
			"rate": row.rate,
			"description": row.description,
			"row_id": row.get("row_id"),
			"category": row.get("category"),
			"add_deduct_tax": row.get("add_deduct_tax"),
			"pk_tax_category": row.get("pk_tax_category"),
		})


def _effective_tax_category(doc):
	"""Document category, else the party's — server-side inserts often skip
	the UI path that copies it onto the document."""
	if doc.get("tax_category"):
		return doc.tax_category
	if doc.doctype == "Sales Invoice" and doc.get("customer"):
		return frappe.db.get_value("Customer", doc.customer, "tax_category")
	if doc.doctype == "Purchase Invoice" and doc.get("supplier"):
		return frappe.db.get_value("Supplier", doc.supplier, "tax_category")
	return None


def _reconcile_ad_hoc_tax_rows(doc):
	"""Server-side backstop: whatever added a tax row (client-side "Add Taxes
	from Item Tax Template", the v16 item-details round trip, an API script)
	can (a) add the wrong-direction account — one Item Tax Template
	legitimately carries both the output (Sales) and input (Purchase)
	account for the same rate, and adding straight from the item's tax map
	is blind to which document it's on — and (b) leave charge_type /
	category ("Consider Tax or Charge for") / add_deduct_tax ("Add or
	Deduct") / description blank — all mandatory — which blocks save with
	"Missing Fields". set_by_item_tax_template is not a reliable signal for
	either (confirmed empirically: rows added via the current item-details
	flow arrive with that flag already 0), so: drop rows whose account is
	wrong for this doctype outright, then backfill sane defaults plus our
	own pk_tax_category on whatever's left, detected by the fields actually
	being empty."""
	if not doc.get("taxes"):
		return

	if doc.doctype in ("Purchase Invoice", "Sales Invoice"):
		direction_accounts = _direction_accounts(doc.company)
		wrong_side = (direction_accounts["output"] if doc.doctype == "Purchase Invoice"
			else direction_accounts["input"])
		if wrong_side:
			doc.taxes = [row for row in doc.taxes if row.account_head not in wrong_side]

	if not doc.get("taxes"):
		return

	is_purchase = doc.doctype == "Purchase Invoice"  # category/add_deduct_tax
	# only exist on Purchase Taxes and Charges, not Sales
	incomplete = [row for row in doc.taxes
		if not row.get("charge_type") or not row.get("description")
		or not row.get("pk_tax_category")
		or (is_purchase and (not row.get("category") or not row.get("add_deduct_tax")))]
	if not incomplete:
		return

	category_by_account = {}
	seen_templates = set()
	for item in doc.get("items", []):
		tmpl = item.get("item_tax_template")
		if not tmpl or tmpl in seen_templates:
			continue
		seen_templates.add(tmpl)
		for t_row in frappe.get_cached_doc("Item Tax Template", tmpl).taxes:
			if t_row.get("pk_tax_category"):
				category_by_account.setdefault(t_row.tax_type, t_row.pk_tax_category)

	for row in incomplete:
		row.charge_type = row.get("charge_type") or "On Net Total"
		if is_purchase:
			row.category = row.get("category") or "Total"
			row.add_deduct_tax = row.get("add_deduct_tax") or "Add"
		if not row.get("pk_tax_category"):
			row.pk_tax_category = category_by_account.get(row.account_head)
		if not row.get("description"):
			row.description = row.get("pk_tax_category") or row.account_head


def resolve_templates(doc, method=None):
	if not doc.get("pk_is_tax_invoice"):
		return

	_apply_header_template(doc)
	posting_date = doc.get("posting_date") or frappe.utils.nowdate()
	tax_category = _effective_tax_category(doc)

	for row in doc.get("items", []):
		if not row.get("item_code"):
			continue
		if not row.get("item_tax_template"):
			template = _from_item_master(row.item_code, doc.company,
				tax_category, posting_date)
			if not template:
				tt = row.get("pk_fbr_transaction_type") or frappe.db.get_value(
					"Item", row.item_code, "pk_fbr_transaction_type")
				row.pk_fbr_transaction_type = tt
				template = _from_transaction_type(tt, doc.company, posting_date)
			if template:
				row.item_tax_template = template

		# stamp SRO/serial from the applicability that produced this template
		if row.get("item_tax_template") and not row.get("pk_sro_schedule"):
			from pakistan_tax.pakistan_tax_compliance.doctype.sro_applicability\
				.sro_applicability import find_sro_for_row
			app = find_sro_for_row(row.item_code, doc.company, tax_category,
				posting_date, row.item_tax_template)
			if app:
				row.pk_sro_schedule = app.sro
				row.pk_sro_item_serial = app.sro_item_serial

	_reconcile_ad_hoc_tax_rows(doc)


def reconcile_ad_hoc_tax_rows(doc, method=None):
	"""validate, after the controller's own calculate_taxes_and_totals has
	already run once — the before_validate call inside resolve_templates()
	filters doc.taxes too early to catch rows core adds later from the same
	save. That gap is real whenever an item's only route to its tax template
	is pakistan_tax's own FBR Transaction Type fallback (_from_transaction_type):
	the browser's plain client-side item-tax fetch can't see that fallback,
	so doc.taxes reaches the server empty, and if the company also has no
	Purchase/Sales header template (_apply_header_template no-ops too),
	AccountsController.set_taxes_and_charges() still sees an empty doc.taxes
	and calls append_taxes_from_item_tax_template() — which appends one row
	per account key in the item's tax map with zero directional awareness.
	A template that legitimately carries both the Output and Input account
	for the same rate gets both appended. Re-running the same directional
	filter here, after that point, catches what the before_validate call
	could not."""
	if not doc.get("pk_is_tax_invoice"):
		return
	before = len(doc.get("taxes") or [])
	_reconcile_ad_hoc_tax_rows(doc)
	if len(doc.get("taxes") or []) != before:
		doc.calculate_taxes_and_totals()
