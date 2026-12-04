# Setting Up Items So Sales/Purchase Invoices Auto-Resolve Tax

This guide is for the person configuring items and tax rates in Pakistan Tax —
not for developers. It explains what to fill in, on which doctype, so that
when someone adds an item to a Sales Invoice or Purchase Invoice, the correct
**Item Tax Template** (and therefore the correct sales tax rate) is picked
automatically, with no manual selection on the invoice row.

## The short version

For automatic resolution to work at all, two things must be true:

1. The invoice must be marked as a tax invoice — the **"Sales Tax Invoice
   (report to FBR)"** checkbox in the FBR section of the Sales/Purchase
   Invoice header. It's checked by default on every new invoice, so normally
   you don't touch it. (Import-type Purchase Invoices are the one exception —
   the app force-unchecks this itself, because import sales tax is handled
   later at the customs/Landed Cost stage, not on the commercial invoice.)
2. The item needs a tax template it can resolve to. You get there one of two
   ways, described below — pick the one that matches how specific your rate
   needs to be.

If both are true, you can add the item to an invoice, leave its **Item Tax
Template** field blank, and the correct template + rate will appear the
moment you save.

## Where the rate actually comes from

Every rate in this app is ultimately expressed as an **Item Tax Template**
(a native ERPNext doctype — nothing custom here). The app's job is just to
figure out, automatically, *which* Item Tax Template applies to a given item
on a given invoice, on a given date, for a given buyer/supplier category.

There are two places you can tell it which template to use:

| Where | Doctype / field | Granularity |
|---|---|---|
| Option A | **Item → FBR Transaction Type** field | One rate for this item, company-wide, until FBR's rate for that transaction type changes |
| Option B | **Item → Taxes table** (the standard "Item Tax" grid) | Per item, optionally per buyer/supplier tax category, optionally dated |

You don't have to choose only one — Option B always wins over Option A if a
matching row exists. This mirrors how native ERPNext item tax resolution
already works; Pakistan Tax just adds company-scoping and dated selection on
top of it.

## Option A — Item's FBR Transaction Type (the simple, company-wide default)

This is the right choice for most items: "this item is sold/bought under FBR
transaction type X, always tax it at whatever X's rate currently is."

**Steps:**

1. Open the **Item**, go to the **FBR** section, and set **FBR Transaction
   Type** to the correct value (e.g. the transaction type covering standard
   17% goods, or a reduced-rate/exempt transaction type, whichever describes
   this item).
2. That transaction type must itself have a **default template** configured.
   This normally happens automatically: when you run the one-time **"Setup
   Company Tax Config"** bootstrap for your company (or whenever FBR
   reference data syncs and an association is marked `is_default`), the app
   generates an Item Tax Template for that transaction type + rate and adds
   a dated row to the **FBR Transaction Type → Default Templates** table.
3. If you're configuring a transaction type manually rather than through the
   sync, open the **FBR Transaction Type** record and check its **Default
   Templates** child table — it needs at least one row with an **Item Tax
   Template** and a **Valid From** date on or before your invoice's posting
   date.

Once both are set, any item carrying that FBR Transaction Type will resolve
to that template automatically — no per-item Item Tax rows needed.

**When the rate changes:** FBR rate changes are handled by adding a *new*
dated row to the transaction type's Default Templates (never editing an old
one — templates are immutable once generated). The app always picks the row
with the latest `Valid From` that is still on or before the invoice's
posting date, so old invoices keep resolving to the rate that was actually
in force on their date, and new invoices pick up the new rate automatically
once its date arrives.

## Option B — Item's own Taxes table (item-specific, dated, buyer-aware)

Use this when an item needs something more specific than its transaction
type's default — a special rate for this one item, a rate that only applies
to Unregistered buyers, or a rate that starts/stops on a specific date (e.g.
a temporary SRO concession).

**Steps:**

1. Open the **Item**, go to the **Taxes** table (standard ERPNext grid — same
   place you'd set item tax on any Frappe/ERPNext site).
2. Add a row:
   - **Item Tax Template** — the template to apply.
   - **Tax Category** — leave blank to apply to *any* buyer/supplier, or set
     it to `Registered` / `Unregistered` to apply only when the invoice's (or
     the Customer's/Supplier's) Tax Category matches. A row with a specific
     category beats a blank-category row when both would otherwise match.
   - **Valid From** — the date this row becomes effective. Leave rates
     historically intact by adding a new row with a new date rather than
     editing an old one.
3. The template named in this row must belong to the **same Company** as the
   invoice — a template belonging to a different company is silently
   ignored, which is the most common reason this "isn't working" for
   multi-company setups.

**Resolution rule when multiple rows could match:** the app prefers a row
whose Tax Category matches the invoice's effective category over a
blank-category row, and among rows that tie on that, it picks the one with
the latest Valid From that is still ≤ the invoice's posting date.

This table is also what **SRO Applicability** writes to automatically —
if you're managing zero-rating, exemptions, or other SRO-based concessions
for a group of items (by Item Group, HS code prefix, or explicit item list),
you don't need to touch each Item by hand. Configure one **SRO Applicability**
record with its scope, transaction type, FBR rate, and validity window, then
run **Apply** — it generates/reuses the right template and writes the dated
Item Tax row (and its expiry/reversion row, when retired) onto every matching
item for you.

## What decides the buyer/supplier's Tax Category

Both options above can be sensitive to **Tax Category** (Registered /
Unregistered). This comes from, in order:

1. The **Tax Category** field on the invoice itself, if set.
2. Otherwise, the **Tax Category** field on the Customer (Sales Invoice) or
   Supplier (Purchase Invoice).

So if you want an item's rate to depend on whether the buyer is a registered
sales-tax person, make sure the Customer/Supplier master's Tax Category is
kept up to date (this is normally maintained by the STATL sync in this app)
rather than relying on it being set by hand on every invoice.

## Precedence — what wins if more than one source could apply

On save, for every invoice line with no template chosen yet, the app checks
in this order and stops at the first hit:

1. **Already set on the row** — if the item tax template is picked manually
   on the invoice (by you, or a script), it is left exactly as-is; nothing
   below is consulted.
2. **Item's Taxes table** (Option B) — matched by Tax Category and Valid
   From, as described above.
3. **Item's FBR Transaction Type default** (Option A) — the transaction type
   is read from the invoice row if already fetched, otherwise from the
   Item's own FBR Transaction Type field, then resolved via that transaction
   type's dated Default Templates.

If none of these produce a template, the row is left without one and no tax
is calculated for that line — the invoice won't error, it will just total
zero tax on that item, which is usually the sign an item is missing its FBR
Transaction Type or Item Tax rows.

Whichever template gets resolved, the app also stamps the matching **SRO
Schedule / SRO Item Serial** onto the row automatically, if the resolved
template came from an active SRO Applicability.

## Checklist before you rely on auto-resolution

- [ ] Company has run **Setup Company Tax Config** at least once (creates the
      tax accounts, generated templates, header templates, and Tax
      Category/Tax Rule setup this all depends on).
- [ ] The item has either an **FBR Transaction Type** set, or at least one row
      in its **Taxes** table.
- [ ] Whichever Item Tax Template is in play belongs to the **same Company**
      as the invoices you're testing on.
- [ ] The Item Tax Template (or FBR Transaction Type default row) has a
      **Valid From** on or before your invoice's posting date.
- [ ] The invoice's **Sales Tax Invoice (report to FBR)** checkbox is on
      (default) — if it's an Import Purchase Invoice, this is intentionally
      forced off and item tax will not resolve, by design.
- [ ] If the rate should differ by buyer type, the Customer/Supplier's
      **Tax Category** is correctly set to Registered/Unregistered.
