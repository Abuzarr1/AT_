# Procurement Assistant (Agentic RFQ Drafting & Sales Quotations)

LangGraph + Groq assistant that turns a messy client request or BOM into supplier-ready RFQ emails, compares received supplier quotes, and generates branded client-facing Sales Quotations with customized margins.

A human reviews and approves every single outgoing document. Nothing is ever sent automatically over the network without explicit human review.

---

## 🌐 Live Cloud Deployment

- **Permanent Public URL:** [https://abdullah-traders-rfq.streamlit.app](https://abdullah-traders-rfq.streamlit.app)
- **GitHub Repository:** [https://github.com/Abuzarr1/AT_](https://github.com/Abuzarr1/AT_)
- **Status:** Active & Hosted 24/7 on Streamlit Community Cloud

---

## Architecture & End-to-End Workflow

```mermaid
flowchart TD
    subgraph INTAKE ["1. Intake & Extraction"]
        A["Client RFQ / BOM\n(text, table, email, PDF)"] --> B["Groq LLM Extractor\n(OpenAI gpt-oss-120b)"]
        B --> C{"Validation Gate"}
        C -- "Hard Failure\n(Missing Brands/Qtys)" --> D["Guided Self-Correction Retry\n(Max 1 retry)"]
        D --> C
        C -- "Valid Items" --> E["Brand Router & Canonicalizer\n(Siemens, Eaton, GF+, etc.)"]
    end

    subgraph REDACT ["2. Redaction & Drafting"]
        E --> F["Client Redaction Guard\n(assert_clean against banned_terms.txt)"]
        F --> G["Template RFQ Drafter\n(Fixed professional tone, no hallucination)"]
        G --> H["Branded PDF Generator\n(Local Pakistan / International CPT)"]
    end

    subgraph HUMAN ["3. Human-in-the-Loop Approval"]
        G --> I["Streamlit Interactive UI\n(Edit items, prices, terms)"]
        H --> I
        I --> J{"Human Approval"}
        J -- "Approved" --> K["Export Unsent .eml\n(X-Unsent: 1 + PDF Attachment)"]
        J -- "Approved" --> L["outputs/rfq_log.csv"]
        J -- "Webmail Draft" --> WD["IMAP APPEND to Webmail Drafts\n(Roundcube / INBOX.Drafts)"]
    end

    subgraph QUOTE_MGMT ["4. Quotes, Scorecard & Comparison"]
        M["Supplier Quotes\n(.txt, .pdf, .eml)"] --> N["Quote Parser Page\n(Extracts pricing, lead times, MOQ)"]
        N --> O["outputs/quotes.csv"]
        O --> P["Quote Comparison Matrix\n(Lowest price marking per currency)"]
        O --> Q["Supplier Performance Scorecard\n(Win rate, turnaround, typical lead time)"]
        L & O --> R["Overdue Follow-up Reminders\n(1-click reminder .eml & Webmail draft link)"]
        E --> S["Multi-Market Sourcing Engine\n(Alibaba, Made-in-China, ThomasNet)"]
    end

    subgraph SALES ["5. Sales Quotation Generation"]
        P --> SQ["Sales Quotation Page\n(Pick RFQ, select supplier cost base)"]
        SQ --> M_SET["Add Profit Margins / Price Overrides\n(Default % or per-item pricing)"]
        M_SET --> SQ_PDF["Generate Branded Client PDF\n(Internal costs & supplier names hidden)"]
    end
```

### Core Design Rules
- **Template emails, not free LLM text:** End-client and project names are completely redacted by `assert_clean` against `banned_terms.txt`. If any restricted term remains (even typed manually), export is blocked.
- **Strictly Unsent Drafts:** Outgoing emails are exported as `.eml` drafts with `X-Unsent: 1` or appended to Roundcube `INBOX.Drafts` via IMAP. The system never connects to SMTP or sends email automatically.
- **Privacy & Margin Protection:** In client-facing Sales Quotations, supplier names, contact details, and buying prices are strictly excluded; only your final selling prices appear.
- **Rate-limit aware:** Groq wait times are monitored; waits over 90s (daily caps) stop cleanly with polite user alerts instead of crashing.

---

## Multi-Page Web Application

The application consists of four dedicated workflows accessible via the sidebar:

1. **📦 RFQ Drafting (`app.py`):**
   - Upload client BOMs (.txt, .md, .pdf) or paste unstructured RFQ emails.
   - Extract items using Groq LLM with self-correction retry.
   - Automatically split and route items into separate RFQs by brand.
   - Review, edit, approve, and download `.eml` drafts or push directly to webmail drafts with attached PDF RFQ forms.
   - Live IMAP notifications in the sidebar showing incoming supplier replies.

2. **📥 Quote Parser (`pages/2_Quote_Parser.py`):**
   - Parse received supplier quotations (.txt, .pdf, .eml).
   - Extract unit prices, currencies, lead times, MOQs, validity, payment terms, and delivery terms.
   - Verify line items against your sent RFQ reference.
   - Save verified quotes to `outputs/quotes.csv`.

3. **📊 Compare Quotes (`pages/3_Compare_Quotes.py`):**
   - **Quote Comparison:** Side-by-side matrix comparing supplier offers per item, highlighting the lowest price.
   - **Supplier Scorecard:** Historical supplier metrics (win rate, response speed, average lead time).
   - **Pending RFQs & Reminders:** Identifies suppliers who haven't replied within N days; generates 1-click follow-up reminder `.eml` files and webmail compose links.
   - **Find Suppliers:** 1-click search generation for Alibaba, Made-in-China, ThomasNet, and Google Industrial (with automated client redaction).

4. **💼 Sales Quotation (`pages/4_Sales_Quotation.py`):**
   - Import winning supplier prices from Compare Quotes or enter custom items manually.
   - Apply a global profit margin percentage (e.g. 15%) or override prices per item.
   - Configure client details, inquiry references, validity, and terms.
   - Generate and download an Abdullah Traders branded client Sales Quotation PDF (hiding supplier identities and buying costs).

---

## Quickstart & Local Setup

```bash
# 1. Clone repository & install dependencies
git clone https://github.com/Abuzarr1/AT_.git
cd AT_
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your GROQ_API_KEY and IMAP credentials

# 3. Daily workflows (via Makefile)
make run      # Starts Streamlit UI (app.py) on http://localhost:8501
make test     # Runs all 136 offline unit tests
make smoke    # Verifies all UI pages load cleanly
make eval     # Runs accuracy benchmark against test cases
```

---

## Configuration & Environment Variables

Place these in your local `.env` file or in Streamlit Cloud **App Settings → Secrets**:

```toml
GROQ_API_KEY = "gsk_your_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
SENDER_NAME = "Abuzar Rashid"
SENDER_COMPANY = "Abdullah Traders"
WEBMAIL_URL = "https://rc.ds.network/"

# IMAP inbox monitoring (for supplier reply alerts)
IMAP_HOST = "mail.abdullah-traders.com.pk"
IMAP_PORT = "993"
IMAP_USER = "sales@abdullah-traders.com.pk"
IMAP_PASSWORD = "your_email_password"
IMAP_USE_SSL = "true"
IMAP_MAILBOX = "INBOX"
```

---

## Documentation Suite (`docs/`)

| Document | Focus |
|---|---|
| [01_EXECUTIVE_BRIEFING.md](docs/01_EXECUTIVE_BRIEFING.md) | Business objectives, ROI, commercial scope, and 4 non-negotiable hard rules. |
| [02_ARCHITECTURE_AND_DATA_FLOW.md](docs/02_ARCHITECTURE_AND_DATA_FLOW.md) | LangGraph state graph, Pydantic schemas, brand routing, PDF engine, and IMAP architecture. |
| [03_SECURITY_PRIVACY_AND_COMPLIANCE.md](docs/03_SECURITY_PRIVACY_AND_COMPLIANCE.md) | Redaction engine, HITL safeguards, CSV formula injection defense, and file locking. |
| [04_OPERATIONS_AND_DEPLOYMENT.md](docs/04_OPERATIONS_AND_DEPLOYMENT.md) | Setup runbook, systemd/nginx config, Streamlit Cloud configuration, and disaster recovery. |
| [05_TESTING_AND_QUALITY_ASSURANCE.md](docs/05_TESTING_AND_QUALITY_ASSURANCE.md) | 136-test offline matrix, mock factories, boundary testing, and eval benchmarks. |
| [06_ROADMAP_AND_TECH_DEBT.md](docs/06_ROADMAP_AND_TECH_DEBT.md) | Sprint history, architectural evolution, and future milestones (OCR, DB migration, RBAC). |

---

## Repository Structure

| File / Folder | Purpose |
|---|---|
| `app.py` | Main Streamlit interface: Intake, Extraction, Brand Routing, RFQ Drafting & Approval |
| `pages/2_Quote_Parser.py` | Supplier quote parser (.txt, .pdf, .eml) into structured pricing |
| `pages/3_Compare_Quotes.py` | Comparison matrix, scorecard, overdue reminders & supplier sourcing |
| `pages/4_Sales_Quotation.py` | Client quote builder: cost-plus margin pricing & client PDF export |
| `agent.py` | LangGraph graph definition (extract, validate, retry, route) |
| `extractor.py` | Groq structured extraction with rate-limit backoff |
| `rfq_drafter.py` | Brand routing, email templating, client redaction rules |
| `rfq_pdf.py` | Branded RFQ PDF generation (Pakistan local & international styles) |
| `sales_quote_pdf.py` | Branded client Sales Quotation PDF generator (hides internal costs) |
| `quote_parser.py` | Supplier quote extraction and reference validation engine |
| `quote_store.py` | Thread-safe CSV persistence with `fcntl` file locking |
| `compare.py` | Multi-supplier quote comparison engine and scorecard calculator |
| `imap_checker.py` | IMAP SSL inbox checker & direct draft uploader |
| `suppliers.py` | Supplier catalog management & brand alias canonicalization |
| `ui_theme.py` | Abdullah Traders corporate UI styling & header banner |
| `tests/` | 136 offline unit tests (`pytest`) covering all pipelines |
