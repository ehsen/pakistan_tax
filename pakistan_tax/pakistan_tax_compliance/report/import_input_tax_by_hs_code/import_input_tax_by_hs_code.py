# Copyright (c) 2026, SpotLedger
"""Import Input Tax by HS Code — line-level detail behind the aggregate
"Input ST"/"WHT Receivable" rows Tax Ledger Entry posts per Landed Cost
Voucher (see pakistan_tax.tax_ledger.import_posting.on_lcv_submit).

Same pattern as Annex-C: HS-code granularity is answered by joining the
source document's item rows to Item.customs_tariff_number at report time,
not by carrying hs_code on Tax Ledger Entry itself.

Depends on custom fields owned by whatever import-management app is
installed (importmanager, as of this writing) on Landed Cost Voucher /
Landed Cost Item — not on pakistan_tax. If those columns don't exist (no
such app installed), this returns an explanatory empty result instead of a
raw SQL error.
"""

import frappe

REQUIRED_COLUMNS = [
	("Landed Cost Voucher", "custom_landed_cost_voucher_type"),
	("Landed Cost Voucher", "custom_import_document"),
	("Landed Cost Item", "custom_stamnt"),
	("Landed Cost Item", "custom_ast"),
	("Landed Cost Item", "custom_it"),
]


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": "Voucher Type", "fieldname": "voucher_type", "width": 130, "hidden": 1},
		{"label": "Voucher", "fieldname": "lcv", "fieldtype": "Dynamic Link",
			"options": "voucher_type", "width": 150},
		{"label": "GD No", "fieldname": "gd_no", "width": 120},
		{"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 95},
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link",
			"options": "Item", "width": 140},
		{"label": "HS Code", "fieldname": "hs_code", "width": 95},
		{"label": "Qty", "fieldname": "qty", "fieldtype": "Float", "width": 70},
		{"label": "Sales Tax", "fieldname": "st", "fieldtype": "Currency", "width": 100},
		{"label": "Additional ST", "fieldname": "ast", "fieldtype": "Currency", "width": 100},
		{"label": "Advance Income Tax", "fieldname": "it", "fieldtype": "Currency", "width": 130},
	]

	for dt, col in REQUIRED_COLUMNS:
		if not frappe.db.has_column(dt, col):
			frappe.msgprint(
				"This report needs an import-management app (e.g. importmanager) "
				"installed — {0}.{1} doesn't exist on this site.".format(dt, col)
			)
			return columns, []

	values = {}
	lcv_conditions = ["v.docstatus = 1", "v.custom_landed_cost_voucher_type = 'Import'"]
	gd_conditions = ["v.docstatus = 1"]
	for key, condition in (("company", "v.company = %(company)s"), ("from_date", "v.posting_date >= %(from_date)s"),
			("to_date", "v.posting_date <= %(to_date)s")):
		if filters.get(key):
			lcv_conditions.append(condition)
			gd_conditions.append(condition)
			values[key] = filters[key]

	if frappe.db.has_column("Goods Declaration", "migrated_from"):
		# a voucher brought over into a Goods Declaration is listed once, as the declaration
		lcv_conditions.append("not exists (select 1 from `tabGoods Declaration` g where g.migrated_from = v.name and g.docstatus = 1)")

	query = f"""
		select v.name as lcv, 'Landed Cost Voucher' as voucher_type, imp.gd_no as gd_no, v.posting_date,
			i.item_code, item.customs_tariff_number as hs_code, i.qty,
			i.custom_stamnt as st, i.custom_ast as ast, i.custom_it as it, i.idx
		from `tabLanded Cost Voucher` v
		join `tabLanded Cost Item` i on i.parent = v.name
		left join `tabItem` item on item.name = i.item_code
		left join `tabImportDoc` imp on imp.name = v.custom_import_document
		where {" and ".join(lcv_conditions)}
	"""
	if frappe.db.table_exists("Goods Declaration"):
		# the HS code as declared on the GD
		query += f"""
		union all
		select v.name, 'Goods Declaration', v.gd_no, v.posting_date,
			i.item_code, coalesce(nullif(l.hs_code, ''), item.customs_tariff_number), i.qty, i.sales_tax, i.ast, i.income_tax, i.idx
		from `tabGoods Declaration` v
		join `tabGD Item` i on i.parent = v.name
		left join `tabItem` item on item.name = i.item_code
		left join `tabGD HS Line` l on l.parent = v.name and l.idx = i.line_no
		where {" and ".join(gd_conditions)}
		"""
	data = frappe.db.sql(query + " order by posting_date, lcv, idx", values, as_dict=True)

	return columns, data
