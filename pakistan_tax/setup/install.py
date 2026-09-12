# Copyright (c) 2026, SpotLedger
"""Install-time setup: custom fields owned by pakistan_tax.

All custom fields this app needs live here (created via after_install /
after_migrate) so nothing exists only in a site database.
"""

import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

MIN_ERPNEXT_VERSION = (16, 0, 0)
MODULE = "Pakistan Tax Compliance"

TAX_CATEGORY_OPTIONS = ("\nSales Tax\nSales Tax Fixed\nFurther Sales Tax\nAdvance Tax 236G\nWHT"
	"\nSales Tax Rounding Adjustment\nAdvance Tax 236G Rounding Adjustment")

CUSTOM_FIELDS = {
	"UOM": [
		{
			"fieldname": "custom_is_fbr_uom",
			"fieldtype": "Check",
			"label": "Is FBR UOM",
			"insert_after": "enabled",
			"read_only": 1,
			"module": MODULE,
		},
		{
			"fieldname": "custom_fbr_uom_id",
			"fieldtype": "Int",
			"label": "FBR UOM ID",
			"insert_after": "custom_is_fbr_uom",
			"read_only": 1,
			"module": MODULE,
		},
	],
	"Item Tax Template": [
		{
			"fieldname": "pk_fbr_section",
			"fieldtype": "Section Break",
			"label": "FBR",
			"insert_after": "disabled",
			"module": MODULE,
		},
		{
			"fieldname": "pk_fbr_transaction_type",
			"fieldtype": "Link",
			"options": "FBR Transaction Type",
			"label": "FBR Transaction Type",
			"insert_after": "pk_fbr_section",
			"module": MODULE,
		},
		{
			"fieldname": "pk_fbr_rate",
			"fieldtype": "Link",
			"options": "FBR Rate",
			"label": "FBR Rate",
			"insert_after": "pk_fbr_transaction_type",
			"module": MODULE,
		},
		{
			"fieldname": "pk_fbr_rate_description",
			"fieldtype": "Data",
			"label": "FBR Rate Description",
			"fetch_from": "pk_fbr_rate.rate_desc",
			"read_only": 1,
			"insert_after": "pk_fbr_rate",
			"module": MODULE,
		},
		{
			"fieldname": "pk_is_fbr_generated",
			"fieldtype": "Check",
			"label": "FBR Generated (immutable)",
			"read_only": 1,
			"insert_after": "pk_fbr_rate_description",
			"module": MODULE,
		},
		{
			"fieldname": "pk_fixed_per_unit_rate",
			"fieldtype": "Currency",
			"label": "Fixed Per-Unit Rate",
			"description": "Rs./unit component of this rate (3rd Schedule "
				"per-unit value, or the fixed part of a Fixed/Compound SRO "
				"rate) — staged onto the Input/Output Sales Tax account at "
				"invoice time (transactions/fixed_component.py), never a "
				"second template row on that account",
			"insert_after": "pk_is_fbr_generated",
			"module": MODULE,
		},
		{
			"fieldname": "pk_tax_authority",
			"fieldtype": "Link",
			"options": "Tax Authority",
			"label": "Tax Authority",
			"default": "FBR",
			"description": "Which authority this template's rules belong to. "
				"One template = one regime = one authority.",
			"insert_after": "pk_fixed_per_unit_rate",
			"module": MODULE,
		},
	],
	"Item Tax Template Detail": [
		{
			"fieldname": "pk_tax_category",
			"fieldtype": "Select",
			"options": TAX_CATEGORY_OPTIONS,
			"label": "Pakistan Tax Category",
			"insert_after": "tax_rate",
			"in_list_view": 1,
			"module": MODULE,
		},
	],
	"Sales Taxes and Charges": [
		{
			"fieldname": "pk_tax_category",
			"fieldtype": "Select",
			"options": TAX_CATEGORY_OPTIONS,
			"label": "Pakistan Tax Category",
			"insert_after": "account_head",
			"module": MODULE,
		},
		{
			"fieldname": "pk_track_party_wise",
			"fieldtype": "Check",
			"label": "Track Party-wise",
			"description": "Stamp the document's party onto this row's GL entries "
				"(account-level flag on the Account also enables this)",
			"insert_after": "pk_tax_category",
			"module": MODULE,
		},
	],
	"Purchase Taxes and Charges": [
		{
			"fieldname": "pk_tax_category",
			"fieldtype": "Select",
			"options": TAX_CATEGORY_OPTIONS,
			"label": "Pakistan Tax Category",
			"insert_after": "account_head",
			"module": MODULE,
		},
		{
			"fieldname": "pk_track_party_wise",
			"fieldtype": "Check",
			"label": "Track Party-wise",
			"description": "Stamp the document's party onto this row's GL entries "
				"(account-level flag on the Account also enables this)",
			"insert_after": "pk_tax_category",
			"module": MODULE,
		},
	],
	"Account": [
		{
			"fieldname": "pk_track_party_wise",
			"fieldtype": "Check",
			"label": "Track Party-wise (Pakistan Tax)",
			"description": "Tax rows posting to this account get the document's "
				"party stamped on their GL entries",
			"insert_after": "account_type",
			"module": MODULE,
		},
	],
}


def _line_tax_fields():
	"""Per-row tax output fields (§3.1) — populated by the engine via
	pakistan_tax.transactions.line_taxes, never entered by hand."""
	fields = [
		{"fieldname": "pk_tax_section", "fieldtype": "Section Break",
			"label": "Pakistan Tax", "insert_after": "amount", "collapsible": 0},
		{"fieldname": "pk_st_rate", "fieldtype": "Float", "label": "ST Rate (%)",
			"insert_after": "pk_tax_section", "in_list_view": 1, "columns": 1},
		{"fieldname": "pk_st_amount", "fieldtype": "Currency", "label": "ST Amount",
			"options": "currency", "insert_after": "pk_st_rate", "in_list_view": 1,
			"columns": 1},
		{"fieldname": "pk_further_tax_rate", "fieldtype": "Float",
			"label": "Further Tax Rate (%)", "insert_after": "pk_st_amount"},
		{"fieldname": "pk_tax_col_break", "fieldtype": "Column Break",
			"insert_after": "pk_further_tax_rate"},
		{"fieldname": "pk_further_tax_amount", "fieldtype": "Currency",
			"label": "Further Tax Amount", "options": "currency",
			"insert_after": "pk_tax_col_break"},
		{"fieldname": "pk_advance_tax_rate", "fieldtype": "Float",
			"label": "Advance Tax Rate (%)", "insert_after": "pk_further_tax_amount"},
		{"fieldname": "pk_advance_tax_amount", "fieldtype": "Currency",
			"label": "Advance Tax Amount", "options": "currency",
			"insert_after": "pk_advance_tax_rate"},
		{"fieldname": "pk_total_incl_tax", "fieldtype": "Currency",
			"label": "Total Incl. Tax", "options": "currency",
			"insert_after": "pk_advance_tax_amount", "in_list_view": 1, "columns": 1},
	]
	for f in fields:
		f["module"] = MODULE
		if f["fieldtype"] not in ("Section Break", "Column Break"):
			f["read_only"] = 1
			f["no_copy"] = 1
	return fields


def _hs_code_field():
	"""HS Code shown on the invoice line for FBR reporting — always fetched
	from Item.customs_tariff_number, never entered by hand at row level."""
	return [
		{"fieldname": "pk_hs_code", "fieldtype": "Data", "label": "HS Code",
			"insert_after": "item_name", "fetch_from": "item_code.customs_tariff_number",
			"fetch_if_empty": 1, "read_only": 1, "in_list_view": 1, "columns": 2,
			"module": MODULE},
	]


def _supplier_tax_fields():
	"""Supplier Sales Tax Invoice reconciliation inputs (Purchase Invoice Item
	only) — what the supplier's own tax invoice states per line, entered by
	hand or by the extraction flow. Compared against the engine's pk_st_amount
	/ pk_advance_tax_amount in pakistan_tax.transactions.supplier_tax_reconciliation.
	Rate must match exactly (no tolerance); amount diffs at a matching rate are
	pure rounding and get corrected into the invoice total."""
	fields = [
		{"fieldname": "pk_supplier_tax_section", "fieldtype": "Section Break",
			"label": "Supplier Sales Tax Invoice", "insert_after": "pk_total_incl_tax",
			"collapsible": 1},
		{"fieldname": "pk_supplier_st_rate", "fieldtype": "Float",
			"label": "Supplier ST Rate (%)", "insert_after": "pk_supplier_tax_section"},
		{"fieldname": "pk_supplier_st_amount", "fieldtype": "Currency",
			"label": "Supplier ST Amount", "options": "currency",
			"insert_after": "pk_supplier_st_rate"},
		{"fieldname": "pk_supplier_tax_col_break", "fieldtype": "Column Break",
			"insert_after": "pk_supplier_st_amount"},
		{"fieldname": "pk_supplier_advance_tax_rate", "fieldtype": "Float",
			"label": "Supplier Advance Tax Rate (%)",
			"insert_after": "pk_supplier_tax_col_break"},
		{"fieldname": "pk_supplier_advance_tax_amount", "fieldtype": "Currency",
			"label": "Supplier Advance Tax Amount", "options": "currency",
			"insert_after": "pk_supplier_advance_tax_rate"},
	]
	for f in fields:
		f["module"] = MODULE
	return fields


def _row_fbr_fields():
	"""Row-level FBR inputs + frozen snapshots (§3.5/§3.6/§3.9)."""
	return [
		{"fieldname": "pk_tax_authority", "fieldtype": "Link", "options": "Tax Authority",
			"label": "Tax Authority", "insert_after": "item_tax_template",
			"fetch_from": "item_tax_template.pk_tax_authority", "fetch_if_empty": 1,
			"read_only": 1,
			"description": "Resolved from this row's Item Tax Template. Used to "
				"enforce one-authority-per-invoice at validate and for "
				"authority-wise reporting — never edited directly."},
		{"fieldname": "pk_fbr_transaction_type", "fieldtype": "Link",
			"options": "FBR Transaction Type", "label": "FBR Transaction Type",
			"insert_after": "pk_total_incl_tax", "fetch_from": "item_code.pk_fbr_transaction_type",
			"fetch_if_empty": 1, "in_list_view": 1, "columns": 2},
		{"fieldname": "pk_sro_schedule", "fieldtype": "Link", "options": "FBR SRO",
			"label": "SRO Schedule", "insert_after": "pk_fbr_transaction_type"},
		{"fieldname": "pk_sro_item_serial", "fieldtype": "Data",
			"label": "SRO Item Serial", "insert_after": "pk_sro_schedule"},
		# frozen at submit — payload/reports read these, never re-resolve
		{"fieldname": "pk_fbr_rate", "fieldtype": "Link", "options": "FBR Rate",
			"label": "FBR Rate (snapshot)", "read_only": 1, "no_copy": 1,
			"insert_after": "pk_sro_item_serial"},
		{"fieldname": "pk_fbr_rate_desc", "fieldtype": "Data",
			"label": "FBR Rate Description (snapshot)", "read_only": 1, "no_copy": 1,
			"insert_after": "pk_fbr_rate"},
	]


def _party_status_fields(insert_after):
	return [
		{"fieldname": "pk_fbr_status_section", "fieldtype": "Section Break",
			"label": "FBR Status", "insert_after": insert_after, "collapsible": 1},
		{"fieldname": "pk_sales_tax_registration_type", "fieldtype": "Select",
			"options": "\nRegistered\nUnregistered", "label": "Sales Tax Registration Type",
			"insert_after": "pk_fbr_status_section"},
		{"fieldname": "pk_sales_tax_atl_status", "fieldtype": "Select",
			"options": "\nActive\nIn-Active", "label": "Sales Tax ATL Status",
			"insert_after": "pk_sales_tax_registration_type"},
		{"fieldname": "pk_fbr_col_break", "fieldtype": "Column Break",
			"insert_after": "pk_sales_tax_atl_status"},
		{"fieldname": "pk_income_tax_filer_status", "fieldtype": "Select",
			"options": "\nFiler\nNon-Filer", "label": "Income Tax Filer Status",
			"description": "From income-tax ATL — used for WHT rates only",
			"insert_after": "pk_fbr_col_break"},
		{"fieldname": "pk_statl_last_verified", "fieldtype": "Datetime",
			"label": "STATL Last Verified", "read_only": 1,
			"insert_after": "pk_income_tax_filer_status"},
		{"fieldname": "pk_fbr_province", "fieldtype": "Link", "options": "FBR Province",
			"label": "FBR Province", "insert_after": "pk_statl_last_verified"},
		{"fieldname": "pk_fbr_address", "fieldtype": "Data", "label": "FBR Address",
			"insert_after": "pk_fbr_province"},
		{"fieldname": "pk_associated_tax_parties", "fieldtype": "Table",
			"options": "Associated Tax Party", "label": "Associated Tax Parties",
			"insert_after": "pk_fbr_address"},
	]


def _invoice_header_fields(is_sales):
	fields = [
		{"fieldname": "pk_fbr_section", "fieldtype": "Section Break", "label": "FBR",
			"insert_after": "due_date" if is_sales else "bill_date", "collapsible": 1},
		{"fieldname": "pk_is_tax_invoice", "fieldtype": "Check",
			"label": "Sales Tax Invoice (report to FBR)", "default": "1",
			"insert_after": "pk_fbr_section", "allow_on_submit": 0},
		{"fieldname": "pk_tax_party", "fieldtype": "Link", "options": "Tax Party",
			"label": "Tax Party (third-party tax identity)",
			"description": "Leave empty when the tax document names the commercial party itself",
			"insert_after": "pk_is_tax_invoice"},
		{"fieldname": "pk_tax_authority", "fieldtype": "Link", "options": "Tax Authority",
			"label": "Tax Authority", "read_only": 1, "insert_after": "pk_fbr_col1",
			"description": "Auto-resolved from this invoice's items at validate. "
				"An invoice mixing items under different authorities is "
				"rejected — each authority's Digital Invoicing/POS integration "
				"expects one complete, self-contained invoice."},
	]
	if is_sales:
		fields += [
			{"fieldname": "pk_fbr_col1", "fieldtype": "Column Break",
				"insert_after": "pk_tax_party"},
			{"fieldname": "pk_fbr_invoice_number", "fieldtype": "Data",
				"label": "FBR Invoice Number", "read_only": 1, "no_copy": 1,
				"insert_after": "pk_fbr_col1"},
			{"fieldname": "pk_fbr_posting_status", "fieldtype": "Select",
				"options": "\nPending\nPosted\nFailed", "label": "FBR Posting Status",
				"read_only": 1, "no_copy": 1, "insert_after": "pk_fbr_invoice_number"},
			{"fieldname": "pk_fbr_posting_date", "fieldtype": "Datetime",
				"label": "FBR Posting Date", "read_only": 1, "no_copy": 1,
				"insert_after": "pk_fbr_posting_status"},
			{"fieldname": "pk_buyer_reg_type_snapshot", "fieldtype": "Data",
				"label": "Buyer Registration Type (snapshot)", "read_only": 1,
				"no_copy": 1, "insert_after": "pk_fbr_posting_date"},
			{"fieldname": "pk_buyer_atl_snapshot", "fieldtype": "Data",
				"label": "Buyer ATL Status (snapshot)", "read_only": 1, "no_copy": 1,
				"insert_after": "pk_buyer_reg_type_snapshot"},
			{"fieldname": "pk_pra_invoice_number", "fieldtype": "Data",
				"label": "PRA Invoice Number", "read_only": 1, "no_copy": 1,
				"insert_after": "pk_buyer_atl_snapshot"},
			{"fieldname": "pk_pra_posting_status", "fieldtype": "Select",
				"options": "\nPending\nPosted", "label": "PRA Posting Status",
				"read_only": 1, "no_copy": 1, "insert_after": "pk_pra_invoice_number"},
		]
	else:
		fields += [
			{"fieldname": "pk_fbr_col1", "fieldtype": "Column Break",
				"insert_after": "pk_tax_party"},
			{"fieldname": "pk_supplier_fbr_invoice_no", "fieldtype": "Data",
				"label": "Supplier FBR Invoice No",
				"description": "The supplier's FBR invoice number — used for Annex-A matching",
				"insert_after": "pk_fbr_col1"},
		]
	return fields


CUSTOM_FIELDS["Sales Invoice Item"] = (
	_hs_code_field() + _line_tax_fields() + _row_fbr_fields())
CUSTOM_FIELDS["Purchase Invoice Item"] = (
	_hs_code_field() + _line_tax_fields() + _row_fbr_fields() + _supplier_tax_fields())
CUSTOM_FIELDS["Sales Invoice"] = _invoice_header_fields(True)
CUSTOM_FIELDS["Purchase Invoice"] = _invoice_header_fields(False)
CUSTOM_FIELDS["Customer"] = _party_status_fields("tax_id")
CUSTOM_FIELDS["Supplier"] = _party_status_fields("tax_id")
CUSTOM_FIELDS["Item"] = [
	# Lives in the native "Tax" tab (item_tax_section_break), not a tab of its
	# own — customs_tariff_number is repositioned here too, as the first field,
	# via a Property Setter (see _relocate_customs_tariff_number_to_tax_tab).
	{"fieldname": "pk_fbr_section", "fieldtype": "Section Break", "label": "FBR",
		"insert_after": "customs_tariff_number"},
	{"fieldname": "pk_fbr_transaction_type", "fieldtype": "Link",
		"options": "FBR Transaction Type", "label": "FBR Transaction Type",
		"insert_after": "pk_fbr_section",
		"description": "Selecting this requires Customs Tariff Number to be set."},
	{"fieldname": "pk_fbr_col1", "fieldtype": "Column Break",
		"insert_after": "pk_fbr_transaction_type"},
	{"fieldname": "pk_retail_price", "fieldtype": "Currency",
		"label": "Retail Price (3rd Schedule)", "insert_after": "pk_fbr_col1"},
	{"fieldname": "pk_fixed_notified_value", "fieldtype": "Currency",
		"label": "Fixed Notified Value", "insert_after": "pk_retail_price"},
	{"fieldname": "pk_fbr_col2", "fieldtype": "Column Break",
		"insert_after": "pk_fixed_notified_value"},
	{"fieldname": "pk_sro_schedule", "fieldtype": "Link", "options": "FBR SRO",
		"label": "Default SRO Schedule", "insert_after": "pk_fbr_col2"},
	{"fieldname": "pk_sro_item_serial", "fieldtype": "Data",
		"label": "Default SRO Item Serial", "insert_after": "pk_sro_schedule"},
]
CUSTOM_FIELDS["Payment Entry"] = [
	{"fieldname": "pk_payer", "fieldtype": "Link", "options": "Tax Party",
		"label": "Actual Payer/Remitter (if third party)",
		"insert_after": "party_name"},
	{"fieldname": "pk_apply_wht", "fieldtype": "Check", "label": "Apply WHT",
		"insert_after": "pk_payer"},
	{"fieldname": "pk_advance_wht_rate", "fieldtype": "Link", "options": "WHT Rate",
		"label": "Advance WHT Rate", "insert_after": "pk_apply_wht",
		"description": "WHT is due at the time of payment even when there is no "
			"invoice yet (e.g. an advance to a supplier). Set this to withhold "
			"on the unallocated portion of this payment. Computed ONCE at "
			"submission — later linking this advance to an invoice (via "
			"Payment Reconciliation) does not recompute or move it, since no "
			"new cash movement occurs at that point."},
	{"fieldname": "pk_advance_wht_computed_rate", "fieldtype": "Float",
		"label": "Advance WHT Rate Applied (%)", "read_only": 1,
		"insert_after": "pk_advance_wht_rate"},
	{"fieldname": "pk_advance_wht_amount", "fieldtype": "Currency",
		"label": "Advance WHT Amount", "read_only": 1,
		"insert_after": "pk_advance_wht_computed_rate"},
]
CUSTOM_FIELDS["Payment Entry Reference"] = [
	{"fieldname": "pk_wht_rate", "fieldtype": "Link", "options": "WHT Rate",
		"label": "WHT Rate", "insert_after": "allocated_amount",
		"description": "Pick the exact rate scenario for THIS invoice — the same "
			"section can carry different rates for different cases (goods vs. "
			"services, company vs. non-company, etc.)"},
	{"fieldname": "pk_wht_section", "fieldtype": "Link", "options": "WHT Section",
		"label": "WHT Section", "insert_after": "pk_wht_rate", "read_only": 1,
		"fetch_from": "pk_wht_rate.section"},
	{"fieldname": "pk_wht_computed_rate", "fieldtype": "Float",
		"label": "WHT Rate Applied (%)", "read_only": 1,
		"insert_after": "pk_wht_section",
		"description": "The filer or non-filer rate actually used, resolved from "
			"the party's status at calculation time"},
	{"fieldname": "pk_wht_amount", "fieldtype": "Currency", "label": "WHT Amount",
		"read_only": 1, "insert_after": "pk_wht_computed_rate"},
]

for _df_list in CUSTOM_FIELDS.values():
	for _df in _df_list:
		_df.setdefault("module", MODULE)


def _erpnext_version_tuple():
	version_str = frappe.get_attr("erpnext.__version__")
	parts = []
	for chunk in version_str.split("."):
		digits = "".join(c for c in chunk if c.isdigit())
		parts.append(int(digits) if digits else 0)
	while len(parts) < 3:
		parts.append(0)
	return tuple(parts[:3])


def before_install():
	"""required_apps only guarantees erpnext is installed, not which version.
	Pakistan Tax Compliance depends on ERPNext v16 behavior (native dated
	Item Tax selection, Item Wise Tax Detail child table, regional GL hooks) —
	fail fast with a clear message on older versions instead of installing
	into a site where the tax engine silently behaves differently."""
	try:
		installed = _erpnext_version_tuple()
	except Exception:
		frappe.throw(
			"Pakistan Tax Compliance requires the erpnext app to be installed "
			"first, and could not determine its version."
		)
		return

	if installed < MIN_ERPNEXT_VERSION:
		frappe.throw(
			"Pakistan Tax Compliance requires ERPNext v{0}.0.0 or later "
			"(found v{1}.{2}.{3}). This app relies on ERPNext v16 tax-engine "
			"behavior (dated Item Tax template selection, the Item Wise Tax "
			"Detail child table, and regional GL hooks) that does not exist "
			"in earlier versions.".format(
				MIN_ERPNEXT_VERSION[0], *installed
			)
		)


def _ensure_customs_tariff_number_description_length():
	"""Customs Tariff Number.description ships as a core Data field (140-char
	DB limit), but real FBR HS code descriptions routinely run past 900
	characters — bulk sync fails with CharacterLengthExceededError. Widen it
	via a Property Setter rather than patching core."""
	if frappe.db.exists("Property Setter",
		{"doc_type": "Customs Tariff Number", "field_name": "description", "property": "fieldtype"}):
		return
	frappe.make_property_setter({
		"doctype": "Customs Tariff Number",
		"fieldname": "description",
		"property": "fieldtype",
		"value": "Small Text",
		"property_type": "Select",
	}, ignore_validate=True, module=MODULE)
	# bench migrate's schema sync only re-syncs doctypes whose own .json
	# changed; an unrelated Property Setter on a core doctype doesn't trigger
	# it, so the column would stay varchar(140) until some later unrelated
	# migrate happened to touch it. Alter it now instead of hoping.
	frappe.clear_cache(doctype="Customs Tariff Number")
	frappe.db.updatedb("Customs Tariff Number")


def _relocate_customs_tariff_number_to_tax_tab():
	"""customs_tariff_number ships as a core field under Foreign Trade Details
	(Variants tab), but it's the first thing to fill in when configuring FBR
	tax on an item — the rest of the FBR fields (pk_fbr_section onward) key
	off it, via their own insert_after chain starting at this field.

	A Property Setter on a *standard* field's own "insert_after" property is
	silently ignored by Meta.sort_fields() — that shortcut only applies to
	custom fields; standard fields keep the position baked into the doctype's
	own field list no matter what "insert_after" says. The only thing
	sort_fields() honors for reordering standard fields is a DocType-level
	"field_order" Property Setter (what Customize Form itself writes when you
	drag a field in the UI) — so that's what actually has to be set here.

	Also make it mandatory the moment an FBR Transaction Type is chosen on
	the item, since FBR reporting/HS-code payloads need it whenever tax is
	being resolved."""
	frappe.clear_cache(doctype="Item")
	meta = frappe.get_meta("Item", cached=False)
	order = [df.fieldname for df in meta.fields]

	move_block = [
		"customs_tariff_number", "pk_fbr_section", "pk_fbr_transaction_type",
		"pk_fbr_col1", "pk_retail_price", "pk_fixed_notified_value",
		"pk_fbr_col2", "pk_sro_schedule", "pk_sro_item_serial",
	]
	move_block = [f for f in move_block if f in order]
	order = [f for f in order if f not in move_block]
	anchor = order.index("item_tax_section_break") + 1
	new_order = order[:anchor] + move_block + order[anchor:]

	existing = frappe.db.get_value("Property Setter",
		{"doc_type": "Item", "property": "field_order"}, "value")
	if existing != json.dumps(new_order):
		frappe.db.delete("Property Setter",
			{"doc_type": "Item", "property": "field_order"})
		frappe.make_property_setter({
			"doctype": "Item",
			"doctype_or_field": "DocType",
			"property": "field_order",
			"value": json.dumps(new_order),
			"property_type": "Small Text",
		}, ignore_validate=True, module=MODULE)
	frappe.clear_cache(doctype="Item")

	if not frappe.db.exists("Property Setter",
			"Item-customs_tariff_number-mandatory_depends_on"):
		frappe.make_property_setter({
			"doctype": "Item",
			"fieldname": "customs_tariff_number",
			"property": "mandatory_depends_on",
			"value": "eval:doc.pk_fbr_transaction_type",
			"property_type": "Code",
		}, ignore_validate=True, module=MODULE)

	# cruft from an earlier attempt that set insert_after directly on the
	# standard field — inert (sort_fields ignores it) but stale, remove it
	frappe.db.delete("Property Setter",
		{"doc_type": "Item", "field_name": "customs_tariff_number",
			"property": "insert_after"})


def _remove_pk_fbr_tab():
	"""Cleanup for sites migrated before the FBR fields moved from their own
	Item tab into the native Tax tab — create_custom_fields only adds/updates
	fields still listed in CUSTOM_FIELDS, it never deletes ones dropped from
	the list, so the now-unused tab break has to be removed explicitly."""
	if frappe.db.exists("Custom Field", {"dt": "Item", "fieldname": "pk_fbr_tab"}):
		frappe.delete_doc("Custom Field", "Item-pk_fbr_tab",
			ignore_permissions=True, force=True)


def _ensure_item_name_in_list_view():
	"""item_name ships as a core field but is not shown in the item grid by
	default. FBR line-item review needs it visible alongside HS Code, rate,
	tax and FBR fields — toggle via a Property Setter rather than touching
	the core doctype."""
	for doctype in ("Sales Invoice Item", "Purchase Invoice Item"):
		if frappe.db.exists("Property Setter",
			{"doc_type": doctype, "field_name": "item_name", "property": "in_list_view"}):
			continue
		frappe.make_property_setter({
			"doctype": doctype,
			"fieldname": "item_name",
			"property": "in_list_view",
			"value": "1",
			"property_type": "Check",
		}, ignore_validate=True, module=MODULE)


def after_install():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	_ensure_customs_tariff_number_description_length()
	_relocate_customs_tariff_number_to_tax_tab()
	_remove_pk_fbr_tab()
	_ensure_item_name_in_list_view()

	from pakistan_tax.fbr.sync import sync_hs_codes
	sync_hs_codes()

	from pakistan_tax.wht.seed import _seed
	_seed()

	from pakistan_tax.tax_config.authority_seed import _seed as _seed_authorities
	_seed_authorities()


def after_migrate():
	# Idempotent — keeps fields present, and seeds any new reference rows
	# shipped in a later version of the app, on every migrate
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	_ensure_customs_tariff_number_description_length()
	_relocate_customs_tariff_number_to_tax_tab()
	_remove_pk_fbr_tab()
	_ensure_item_name_in_list_view()

	from pakistan_tax.fbr.sync import sync_hs_codes
	sync_hs_codes()

	from pakistan_tax.wht.seed import _seed
	_seed()

	from pakistan_tax.tax_config.authority_seed import _seed as _seed_authorities
	_seed_authorities()
