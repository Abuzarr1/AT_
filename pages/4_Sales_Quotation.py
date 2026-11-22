"""Streamlit page: build a client-facing Sales Quotation from supplier quote data.

Workflow:
  1. Pick a saved RFQ group (from Compare Quotes)  — or enter items manually
  2. Set per-item markup % (or override sell price directly)
  3. Enter client details
  4. Preview & download the Sales Quotation PDF

Supplier names and buying prices NEVER appear on the output PDF.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

import config
from compare import build_comparison, rfq_groups
from quote_store import load_quotes
from sales_quote_pdf import SalesQuote, SalesQuoteLine, build_sales_quote_pdf
from ui_theme import apply_theme, render_header

st.set_page_config(page_title="Sales Quotation", page_icon="💼", layout="wide")
apply_theme()
render_header(
    "Sales Quotation",
    "Take supplier prices → add your margin → generate a branded client quote PDF",
    page_tag="Sales",
)

company = config.load_company()

# ─────────────────────────────────────────────── sidebar: client details ─────
with st.sidebar:
    st.markdown("### 👤 Client Details")
    client_name  = st.text_input("Client name / company", placeholder="e.g. PARCO, Engro Fertilizers")
    client_ref   = st.text_input("Client inquiry / PO ref", placeholder="e.g. ENQ-2024-0045")
    our_ref      = st.text_input("Our quotation ref", placeholder="e.g. AT-SQ-00001")
    quote_date   = st.date_input("Quote date", value=date.today())
    valid_days   = st.number_input("Valid for (days)", min_value=1, max_value=90, value=7)
    currency     = st.selectbox("Currency", ["USD", "EUR", "PKR", "AED", "GBP"], index=0)
    delivery     = st.text_input("Delivery terms", value="CPT Lahore Airport / FCA")
    payment      = st.text_input("Payment terms", value="100% advance")
    extra_notes  = st.text_area("Additional notes", height=80, placeholder="Warranty, exclusions, etc.")

    st.markdown("---")
    st.markdown("### 💹 Default Margin")
    default_margin = st.number_input(
        "Apply to all items (%)", min_value=0.0, max_value=500.0,
        value=15.0, step=0.5,
        help="Per-item overrides are available in the table below.",
    )

# ═══════════════════════════════════════════════════════════ source selector ═
st.markdown('<div class="step-pill">Step 1</div><div class="step-title">Choose Item Source</div>', unsafe_allow_html=True)

source_tab, manual_tab = st.tabs(["📊 From Saved Quotes", "✏️ Enter Manually"])

lines: list[SalesQuoteLine] = []

# ─────────────────────────────────── Tab A: pull from saved supplier quotes ──
with source_tab:
    quotes = load_quotes()
    groups = rfq_groups(quotes)

    if not groups:
        st.info("No saved quotes yet. Go to **Quote Parser** → parse a supplier quote → Save it. Then come back here.")
    else:
        col_grp, col_sup = st.columns([2, 2])
        with col_grp:
            group = st.selectbox("Client RFQ", groups, key="sq_group")
        cmp = build_comparison(quotes, group)
        supplier_names = [s["supplier"] for s in cmp["suppliers"]]

        with col_sup:
            chosen_supplier = st.selectbox(
                "Use prices from which supplier?",
                supplier_names,
                key="sq_supplier",
                help="Select the supplier whose quote you want to use as your cost base.",
            )

        if chosen_supplier:
            st.markdown(f"**Items from supplier quote — set your sell price / margin per item:**")
            st.caption("Supplier name and buy price are hidden from the final PDF.")

            item_rows = []
            for it in cmp["items"]:
                offer = it["offers"].get(chosen_supplier, {})
                buy = offer.get("unit_price") if offer else None
                try:
                    buy_f = float(buy) if buy not in (None, "", "-") else None
                except (ValueError, TypeError):
                    buy_f = None
                item_rows.append({
                    "include":     True,
                    "description": it["label"],
                    "part_number": "",
                    "qty":         it.get("quantity") or 1,
                    "unit":        "PCS",
                    "buy_price":   buy_f if buy_f else 0.0,
                    "margin_%":    default_margin,
                    "sell_price":  round(buy_f * (1 + default_margin / 100), 2) if buy_f else 0.0,
                })

            edited = st.data_editor(
                pd.DataFrame(item_rows),
                use_container_width=True,
                num_rows="dynamic",
                column_config={
                    "include":     st.column_config.CheckboxColumn("Include?", default=True),
                    "description": st.column_config.TextColumn("Description", width="large"),
                    "part_number": st.column_config.TextColumn("Part No.", width="small"),
                    "qty":         st.column_config.NumberColumn("Qty", min_value=0, step=1),
                    "unit":        st.column_config.TextColumn("Unit", width="small"),
                    "buy_price":   st.column_config.NumberColumn("Buy Price 🔒", disabled=True, format="%.2f",
                                                                  help="From supplier quote — never shown on PDF"),
                    "margin_%":    st.column_config.NumberColumn("Margin %", min_value=0.0, max_value=1000.0,
                                                                  step=0.5, format="%.1f%%"),
                    "sell_price":  st.column_config.NumberColumn("Sell Price (override)", format="%.2f",
                                                                  help="Leave as 0 to auto-compute from buy + margin"),
                },
                key="sq_editor",
                hide_index=True,
            )

            for _, row in edited.iterrows():
                if not row.get("include", True):
                    continue
                buy_f   = float(row["buy_price"]) if row["buy_price"] else None
                sell_ov = float(row["sell_price"]) if row["sell_price"] else None
                lines.append(SalesQuoteLine(
                    description = str(row["description"]),
                    part_number = str(row.get("part_number") or ""),
                    quantity    = float(row["qty"]) if row["qty"] else None,
                    unit        = str(row.get("unit") or "PCS").upper(),
                    buy_price   = buy_f,
                    margin_pct  = float(row["margin_%"]),
                    sell_price  = sell_ov if sell_ov and sell_ov > 0 else None,
                    currency    = currency,
                    lead_time   = "",
                ))

# ─────────────────────────────────────────────── Tab B: manual entry ─────────
with manual_tab:
    st.caption("Enter items directly — useful when you don't have saved quotes.")
    manual_df = pd.DataFrame([
        {"description": "", "part_number": "", "qty": 1.0,
         "unit": "PCS", "sell_price": 0.0, "margin_%": default_margin}
    ])
    manual_edited = st.data_editor(
        manual_df,
        use_container_width=True,
        num_rows="dynamic",
        column_config={
            "description": st.column_config.TextColumn("Description", width="large"),
            "part_number": st.column_config.TextColumn("Part No.", width="small"),
            "qty":         st.column_config.NumberColumn("Qty", min_value=0, step=1),
            "unit":        st.column_config.TextColumn("Unit"),
            "sell_price":  st.column_config.NumberColumn("Sell Price", format="%.2f"),
            "margin_%":    st.column_config.NumberColumn("Margin %", step=0.5, format="%.1f%%"),
        },
        key="manual_editor",
        hide_index=True,
    )
    manual_lines = []
    for _, row in manual_edited.iterrows():
        if str(row.get("description", "")).strip():
            manual_lines.append(SalesQuoteLine(
                description = str(row["description"]),
                part_number = str(row.get("part_number") or ""),
                quantity    = float(row["qty"]) if row["qty"] else None,
                unit        = str(row.get("unit") or "PCS").upper(),
                sell_price  = float(row["sell_price"]) if row["sell_price"] else None,
                margin_pct  = float(row.get("margin_%") or 0),
                currency    = currency,
            ))

    if manual_lines and not lines:
        lines = manual_lines

# ═══════════════════════════════════════════════ preview + generate ═══════════
st.markdown("---")
st.markdown('<div class="step-pill">Step 2</div><div class="step-title">Preview & Generate PDF</div>', unsafe_allow_html=True)

if not lines:
    st.info("👆 Add items above to generate a quotation.")
else:
    # Live preview table
    preview_rows = []
    for i, ln in enumerate(lines, 1):
        sp = ln.computed_sell_price
        total = ln.line_total
        preview_rows.append({
            "#":           i,
            "Description": f"{ln.part_number}  {ln.description}".strip(),
            "Qty":         ln.quantity,
            "Unit":        ln.unit,
            f"Sell Price ({currency})": f"{sp:,.2f}" if sp else "TBC",
            f"Total ({currency})":      f"{total:,.2f}" if total else "—",
        })
    df_prev = pd.DataFrame(preview_rows)
    st.dataframe(df_prev, use_container_width=True, hide_index=True)

    grand = sum(ln.line_total for ln in lines if ln.line_total)
    if grand:
        st.metric(f"Grand Total ({currency})", f"{currency} {grand:,.2f}")

    st.markdown("---")
    if st.button("📄 Generate Sales Quotation PDF", type="primary"):
        sq = SalesQuote(
            client_name    = client_name,
            client_ref     = client_ref,
            our_ref        = our_ref or f"AT-SQ-{date.today().strftime('%Y%m%d')}",
            quote_date     = quote_date,
            valid_days     = valid_days,
            delivery_terms = delivery,
            payment_terms  = payment,
            currency       = currency,
            lines          = lines,
            notes          = extra_notes,
        )
        pdf_bytes = build_sales_quote_pdf(sq, company)
        fname = f"SalesQuote_{sq.our_ref}_{client_name or 'Client'}.pdf".replace(" ", "_")

        st.success(f"✅ Sales Quotation generated — {len(pdf_bytes) // 1024} KB")
        st.download_button(
            label    = "⬇️ Download Sales Quotation PDF",
            data     = pdf_bytes,
            file_name= fname,
            mime     = "application/pdf",
            type     = "primary",
        )
        st.caption(
            "📌 This PDF contains **only your selling prices**. "
            "Supplier names and buying prices are never included."
        )
