// Copyright (c) 2026, SpotLedger
// Import-type Purchase Invoices are never tax invoices (§3.9 — a foreign
// supplier doesn't charge Pakistani sales tax on the commercial invoice
// itself; that ST is captured separately at the customs stage via the
// Goods Declaration or the older Import Landed Cost Voucher, see tax_ledger/import_posting.py). This mirrors
// resolution.py::enforce_import_tax_invoice_flag /
// strip_when_not_tax_invoice on the client so the tax row never shows up
// in the first place instead of appearing and vanishing on save — the
// server-side hooks remain the source of truth for anything created off
// this form (API, imports).

function pk_clear_tax_rows(frm) {
	(frm.doc.items || []).forEach((row) => {
		if (row.item_tax_template || row.item_tax_rate) {
			frappe.model.set_value(row.doctype, row.name, "item_tax_template", "");
			frappe.model.set_value(row.doctype, row.name, "item_tax_rate", "{}");
		}
	});
	if ((frm.doc.taxes || []).length) {
		frm.clear_table("taxes");
		frm.refresh_field("taxes");
	}
	frm.trigger("calculate_taxes_and_totals");
}

frappe.ui.form.on("Purchase Invoice", {
	custom_purchase_invoice_type(frm) {
		if (frm.doc.custom_purchase_invoice_type === "Import" && frm.doc.pk_is_tax_invoice) {
			frm.set_value("pk_is_tax_invoice", 0);
		}
	},
	pk_is_tax_invoice(frm) {
		if (!frm.doc.pk_is_tax_invoice) {
			pk_clear_tax_rows(frm);
		}
	},
	refresh(frm) {
		// drafts only: a submitted invoice can't change, and setting the flag there only marks
		// it "Not Saved" and re-runs the totals (older import invoices still carry the flag)
		if (frm.doc.docstatus === 0 && frm.doc.custom_purchase_invoice_type === "Import" && frm.doc.pk_is_tax_invoice) {
			frm.set_value("pk_is_tax_invoice", 0);
		}
	},
});
