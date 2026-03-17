# Suspicious Transactions Report Generator

Generates DOCX reports for compliance/risk teams based on address screening and suspicious transaction data.

## Module Structure

This module is **self-contained** with all necessary assets included:

```
transaction-reporting/
├── suspicious_transactions_report.py   # Main module
├── requirements.txt                     # Dependencies
├── README.md                           # This file
├── test_report_generation.py           # Test script
├── templates/
│   └── template.docx                   # Report template
├── fonts/
│   └── muli.ttf                        # Custom font
├── charts/
│   ├── __init__.py
│   └── chart_module.py                 # Visualization module
├── sample_data/
│   ├── screening_summary.csv           # Sample screening data
│   └── suspicious_transactions.csv     # Sample transaction data
└── outputs/                            # Generated reports (created automatically)
```

## Installation

1. Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

### Command Line

```bash
python suspicious_transactions_report.py \
    --screening-data /path/to/screening_summary.csv \
    --transactions-data /path/to/suspicious_transactions.csv \
    --output-dir outputs \
    --client-name "Client Name" \
    --project-id "PROJECT-001" \
    --use-ai  # Optional: requires API key
```

### Python API

```python
from suspicious_transactions_report import generate_suspicious_transactions_report

output_path = generate_suspicious_transactions_report(
    screening_data_path="path/to/screening_summary.csv",
    transactions_data_path="path/to/suspicious_transactions.csv",
    output_dir="outputs",
    client_name="Client Name",
    project_id="PROJECT-001",
    use_ai=False,  # Set to True if you have an API key
    top_transactions_count=20,
    risk_score_threshold=33.0
)
```

### Using ReportConfig for More Control

```python
from suspicious_transactions_report import ReportConfig, SuspiciousTransactionsReportWorkflow

config = ReportConfig(
    screening_data_path="data/screening_summary.csv",
    transactions_data_path="data/suspicious_transactions.csv",
    report_title="Q4 2024 Suspicious Activity Report",
    client_name="Acme Corporation",
    project_id="ACME-2024-Q4",
    output_dir="reports",
    output_filename="acme_q4_suspicious_transactions.docx",
    use_ai=True,
    top_transactions_count=25,
    risk_score_threshold=40.0
)

workflow = SuspiciousTransactionsReportWorkflow(config)
report_path = workflow.run()
```

## Input Data Formats

Supports CSV, Parquet, and JSON formats.

### Screening Summary

Expected columns from `address_screening.py` output:

| Column | Description |
|--------|-------------|
| `address` | Blockchain address |
| `risk_score_100` | Risk score (0-100) |
| `total_volume_usd` | Total transaction volume |
| `total_direct_usd` | Direct exposure amount |
| `total_indirect_usd` | Indirect exposure amount |
| `illicit_direct_usd` | Direct illicit exposure |
| `illicit_indirect_usd` | Indirect illicit exposure |
| `illicit_total_usd` | Total illicit exposure |
| `severe_direct_usd` | Severe category direct exposure |
| `severe_indirect_usd` | Severe category indirect exposure |
| `severe_total_usd` | Total severe exposure |

### Suspicious Transactions

Expected columns from `find_transactions.py` output:

| Column | Description |
|--------|-------------|
| `target_address` | Screened address |
| `exposure_uuid` | Unique exposure identifier |
| `risk_score_100` | Risk score of the address |
| `direction` | INCOMING or OUTGOING |
| `hop_count` | Number of hops (1=direct, 2-4=indirect) |
| `transaction_hash` | Transaction identifier |
| `transaction_timestamp` | When the transaction occurred |
| `asset_symbol` | Cryptocurrency asset |
| `counterparty_name` | Name of risky counterparty |
| `counterparty_address` | Address of counterparty |
| `counterparty_category` | Risk category |
| `severity_level` | severe or high |
| `exposure_amount_usd` | USD amount of exposure |
| `rank` | Rank within address/hop grouping |

## Report Sections

The generated report includes:

### 1. Title Page
- Report title
- Date of generation
- Client/project identifiers
- Summary statistics

### 2. Executive Summary
- AI-generated or templated narrative
- Key findings and risk posture
- Recommendations for investigation

### 3. Summary Statistics
- **Risk Tier Distribution** - chart and table showing Critical/High/Medium/Low/Minimal
- **Exposure Summary** - total volumes and breakdown by category
- **Category Breakdown** - chart and table of top risk categories
- **Severity Breakdown** - pie chart and table of severe vs high findings

### 4. Top Suspicious Transactions
- Narrative describing patterns
- Detailed table of top transactions with:
  - Address (truncated)
  - Transaction hash
  - Date
  - Risk category
  - Severity level
  - Exposure amount (USD)

## AI Narrative Generation

The module supports AI-powered narrative generation for more detailed analysis.

### Configuration

Set one of these environment variables:

```bash
# Option 1: OpenAI API
export OPENAI_API_KEY=your_api_key

# Option 2: Custom endpoint (e.g., Azure OpenAI, custom proxy)
export HAIP_KEY2=your_api_key
export HAIP_BASE=https://your-endpoint.com
export HAIP_MODEL2=gpt-4
```

### Usage

```bash
python suspicious_transactions_report.py --use-ai ...
```

Or in Python:

```python
generate_suspicious_transactions_report(..., use_ai=True)
```

### Fallback

When AI is not available (no API key or errors), the module uses templated fallback narratives that still provide useful summaries.

## Testing

Run the test script with sample data:

```bash
python test_report_generation.py
```

This will:
1. Test module imports
2. Test config creation
3. Generate a sample report using the included sample data

## Output

- Reports saved to `outputs/suspicious_transactions_report.docx` by default
- Charts saved to `outputs/charts/`
- All paths are configurable via `ReportConfig`

## Dependencies

Core:
- `python-docx>=0.8.11` - DOCX generation
- `matplotlib>=3.5.0` - Chart generation
- `numpy>=1.21.0` - Numerical operations
- `pandas>=1.3.0` - Data handling

Optional:
- `openai>=1.0.0` - AI narrative generation
- `pyarrow>=10.0.0` - Parquet file support

## Risk Categories

The module recognizes these risk categories from address screening:

**Severe Severity:**
- Sanctioned Entity
- Sanctioned Jurisdiction
- Terrorist Financing
- Child Abuse Material
- Ransomware
- Stolen Funds
- Seized Funds
- Fraud Shop
- Special Measures

**High Severity:**
- Darknet Market
- Drug Vendor
- Illicit Actor-Org
- Malware
- Mixing
- Scam

## Risk Tiers

Addresses are categorized into tiers based on `risk_score_100`:

| Tier | Score Range | Description |
|------|-------------|-------------|
| Critical | 80-100 | Immediate investigation required |
| High | 60-80 | Priority review recommended |
| Medium | 40-60 | Standard review |
| Low | 20-40 | Low priority |
| Minimal | 0-20 | Routine monitoring |

## License

Internal use only. Contact compliance team for distribution permissions.
