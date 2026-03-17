"""
Suspicious Transactions Report Generator

Generates DOCX reports for compliance/risk teams based on address screening
and suspicious transaction data from the address_screening module.

This module is self-contained and includes all necessary assets:
- templates/ - DOCX report template
- fonts/ - Custom fonts (Muli)
- charts/ - Chart generation module

Requires:
- Address screening summary data (from address_screening.py)
- Suspicious transaction data (from find_transactions.py)
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Union, Tuple
from dataclasses import dataclass, field

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.shared import OxmlElement
from docx.oxml.ns import qn

# Module directory for local assets
MODULE_DIR = Path(__file__).parent


# ==============================================================================
# CONFIGURATION
# ==============================================================================

@dataclass
class ReportConfig:
    """Configuration for suspicious transactions report generation."""

    # Input data paths
    screening_data_path: Union[str, Path]
    transactions_data_path: Union[str, Path]

    # Report metadata
    report_title: str = "Suspicious Transactions Report"
    client_name: str = ""
    project_id: str = ""

    # Output settings
    output_dir: Union[str, Path] = field(default_factory=lambda: Path("outputs"))
    output_filename: str = "suspicious_transactions_report.docx"

    # Template and assets
    template_path: Optional[Union[str, Path]] = None
    fonts_dir: Optional[Union[str, Path]] = None

    # AI settings
    use_ai: bool = False

    # Report thresholds
    top_transactions_count: int = 20
    risk_score_threshold: float = 33.0

    def __post_init__(self):
        """Initialize paths and directories."""
        self.screening_data_path = Path(self.screening_data_path)
        self.transactions_data_path = Path(self.transactions_data_path)
        self.output_dir = Path(self.output_dir)

        # Set default template and fonts paths (local to this module)
        if self.template_path is None:
            self.template_path = MODULE_DIR / "templates" / "template.docx"
        else:
            self.template_path = Path(self.template_path)

        if self.fonts_dir is None:
            self.fonts_dir = MODULE_DIR / "fonts"
        else:
            self.fonts_dir = Path(self.fonts_dir)

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @property
    def output_path(self) -> Path:
        """Full output path for the report."""
        return self.output_dir / self.output_filename


# ==============================================================================
# DATA LOADING
# ==============================================================================

class DataLoader:
    """Handles loading and validation of screening and transaction data."""

    def __init__(self, config: ReportConfig):
        self.config = config
        self._screening_df: Optional[pd.DataFrame] = None
        self._transactions_df: Optional[pd.DataFrame] = None

    def load_screening_data(self) -> pd.DataFrame:
        """
        Load address screening summary data.

        Expected columns:
        - address: The blockchain address
        - risk_score_100: Risk score (0-100)
        - total_volume_usd: Total transaction volume
        - illicit_direct_usd: Direct illicit exposure
        - illicit_indirect_usd: Indirect illicit exposure
        - severe_direct_usd: Severe category exposure (direct)
        - severe_indirect_usd: Severe category exposure (indirect)
        """
        path = self.config.screening_data_path

        if path.suffix == '.csv':
            self._screening_df = pd.read_csv(path)
        elif path.suffix == '.parquet':
            self._screening_df = pd.read_parquet(path)
        elif path.suffix == '.json':
            self._screening_df = pd.read_json(path)
        else:
            raise ValueError(f"Unsupported file format: {path.suffix}")

        print(f"Loaded {len(self._screening_df)} screening records from {path}")
        return self._screening_df

    def load_transactions_data(self) -> pd.DataFrame:
        """
        Load suspicious transactions data.

        Expected columns from find_transactions.py output:
        - target_address: The screened address
        - exposure_uuid: Unique exposure identifier
        - risk_score_100: Risk score of the address
        - direction: INCOMING or OUTGOING
        - hop_count: Number of hops (1=direct, 2-4=indirect)
        - transaction_hash: Transaction identifier
        - transaction_timestamp: When the transaction occurred
        - asset_symbol: Cryptocurrency asset
        - counterparty_name: Name of the risky counterparty
        - counterparty_address: Address of counterparty
        - counterparty_category: Risk category (e.g., sanctioned entity)
        - severity_level: severe or high
        - exposure_amount_usd: USD amount of exposure
        - rank: Rank within address/hop grouping
        """
        path = self.config.transactions_data_path

        if path.suffix == '.csv':
            self._transactions_df = pd.read_csv(path)
        elif path.suffix == '.parquet':
            self._transactions_df = pd.read_parquet(path)
        elif path.suffix == '.json':
            self._transactions_df = pd.read_json(path)
        else:
            raise ValueError(f"Unsupported file format: {path.suffix}")

        # Parse timestamp if present
        if 'transaction_timestamp' in self._transactions_df.columns:
            self._transactions_df['transaction_timestamp'] = pd.to_datetime(
                self._transactions_df['transaction_timestamp'], errors='coerce'
            )

        print(f"Loaded {len(self._transactions_df)} transaction records from {path}")
        return self._transactions_df

    def load_all(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Load all data sources."""
        screening_df = self.load_screening_data()
        transactions_df = self.load_transactions_data()
        return screening_df, transactions_df

    @property
    def screening_df(self) -> pd.DataFrame:
        if self._screening_df is None:
            self.load_screening_data()
        return self._screening_df

    @property
    def transactions_df(self) -> pd.DataFrame:
        if self._transactions_df is None:
            self.load_transactions_data()
        return self._transactions_df


# ==============================================================================
# STATISTICS CALCULATION
# ==============================================================================

class StatisticsCalculator:
    """Calculates summary statistics from screening and transaction data."""

    # Risk tier definitions
    RISK_TIERS = {
        'Critical': (80, 100),
        'High': (60, 80),
        'Medium': (40, 60),
        'Low': (20, 40),
        'Minimal': (0, 20)
    }

    def __init__(self, screening_df: pd.DataFrame, transactions_df: pd.DataFrame, config: ReportConfig):
        self.screening_df = screening_df
        self.transactions_df = transactions_df
        self.config = config

    def calculate_risk_tier_distribution(self) -> Dict[str, Dict]:
        """Calculate distribution of addresses across risk tiers."""
        distribution = {}
        total_addresses = len(self.screening_df)

        for tier_name, (low, high) in self.RISK_TIERS.items():
            if tier_name == 'Critical':
                mask = (self.screening_df['risk_score_100'] >= low)
            else:
                mask = (self.screening_df['risk_score_100'] >= low) & (self.screening_df['risk_score_100'] < high)

            count = mask.sum()
            distribution[tier_name] = {
                'count': int(count),
                'percentage': round((count / total_addresses) * 100, 2) if total_addresses > 0 else 0,
                'range': f"{low}-{high}"
            }

        return distribution

    def calculate_exposure_summary(self) -> Dict[str, float]:
        """Calculate aggregate exposure amounts."""
        summary = {
            'total_volume_usd': self.screening_df['total_volume_usd'].sum() if 'total_volume_usd' in self.screening_df.columns else 0,
            'total_direct_usd': self.screening_df['total_direct_usd'].sum() if 'total_direct_usd' in self.screening_df.columns else 0,
            'total_indirect_usd': self.screening_df['total_indirect_usd'].sum() if 'total_indirect_usd' in self.screening_df.columns else 0,
        }

        # Add illicit exposure if available
        if 'illicit_direct_usd' in self.screening_df.columns:
            summary['illicit_direct_usd'] = self.screening_df['illicit_direct_usd'].sum()
        if 'illicit_indirect_usd' in self.screening_df.columns:
            summary['illicit_indirect_usd'] = self.screening_df['illicit_indirect_usd'].sum()
        if 'illicit_total_usd' in self.screening_df.columns:
            summary['illicit_total_usd'] = self.screening_df['illicit_total_usd'].sum()

        # Add severe exposure if available
        if 'severe_direct_usd' in self.screening_df.columns:
            summary['severe_direct_usd'] = self.screening_df['severe_direct_usd'].sum()
        if 'severe_indirect_usd' in self.screening_df.columns:
            summary['severe_indirect_usd'] = self.screening_df['severe_indirect_usd'].sum()
        if 'severe_total_usd' in self.screening_df.columns:
            summary['severe_total_usd'] = self.screening_df['severe_total_usd'].sum()

        return summary

    def calculate_category_breakdown(self) -> pd.DataFrame:
        """Calculate breakdown of transactions by counterparty category."""
        if self.transactions_df is None or len(self.transactions_df) == 0:
            return pd.DataFrame()

        category_stats = self.transactions_df.groupby('counterparty_category').agg({
            'exposure_amount_usd': ['sum', 'count'],
            'target_address': 'nunique'
        }).round(2)

        category_stats.columns = ['total_exposure_usd', 'transaction_count', 'unique_addresses']
        category_stats = category_stats.sort_values('total_exposure_usd', ascending=False)
        category_stats = category_stats.reset_index()

        return category_stats

    def calculate_severity_breakdown(self) -> Dict[str, Dict]:
        """Calculate breakdown by severity level."""
        if self.transactions_df is None or len(self.transactions_df) == 0:
            return {}

        breakdown = {}
        for severity in ['severe', 'high']:
            mask = self.transactions_df['severity_level'] == severity
            subset = self.transactions_df[mask]

            breakdown[severity] = {
                'count': int(len(subset)),
                'total_exposure_usd': round(subset['exposure_amount_usd'].sum(), 2),
                'unique_addresses': int(subset['target_address'].nunique()),
                'unique_counterparties': int(subset['counterparty_name'].nunique()) if 'counterparty_name' in subset.columns else 0
            }

        return breakdown

    def calculate_direction_breakdown(self) -> Dict[str, Dict]:
        """Calculate breakdown by transaction direction."""
        if self.transactions_df is None or len(self.transactions_df) == 0:
            return {}

        breakdown = {}
        for direction in ['INCOMING', 'OUTGOING']:
            mask = self.transactions_df['direction'] == direction
            subset = self.transactions_df[mask]

            breakdown[direction] = {
                'count': int(len(subset)),
                'total_exposure_usd': round(subset['exposure_amount_usd'].sum(), 2),
                'unique_addresses': int(subset['target_address'].nunique())
            }

        return breakdown

    def get_top_suspicious_transactions(self, n: Optional[int] = None) -> pd.DataFrame:
        """Get top N suspicious transactions sorted by exposure amount."""
        if n is None:
            n = self.config.top_transactions_count

        if self.transactions_df is None or len(self.transactions_df) == 0:
            return pd.DataFrame()

        top_transactions = self.transactions_df.nlargest(n, 'exposure_amount_usd')
        return top_transactions

    def get_top_risky_addresses(self, n: int = 10) -> pd.DataFrame:
        """Get top N addresses by risk score."""
        return self.screening_df.nlargest(n, 'risk_score_100')

    def calculate_all_statistics(self) -> Dict:
        """Calculate all summary statistics."""
        return {
            'report_date': datetime.now().strftime('%Y-%m-%d'),
            'total_addresses_screened': len(self.screening_df),
            'total_suspicious_transactions': len(self.transactions_df) if self.transactions_df is not None else 0,
            'risk_tier_distribution': self.calculate_risk_tier_distribution(),
            'exposure_summary': self.calculate_exposure_summary(),
            'category_breakdown': self.calculate_category_breakdown().to_dict('records') if len(self.calculate_category_breakdown()) > 0 else [],
            'severity_breakdown': self.calculate_severity_breakdown(),
            'direction_breakdown': self.calculate_direction_breakdown(),
            'addresses_above_threshold': int((self.screening_df['risk_score_100'] > self.config.risk_score_threshold).sum()),
            'threshold_used': self.config.risk_score_threshold
        }


# ==============================================================================
# AI NARRATIVE GENERATION
# ==============================================================================

class SuspiciousTransactionsAIWriter:
    """AI-powered narrative generation for suspicious transactions reports."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize AI writer."""
        self.api_key = api_key or os.getenv('HAIP_KEY2') or os.getenv('OPENAI_API_KEY')
        self.client = None
        self.enabled = False
        self.model = os.getenv('HAIP_MODEL2', 'gpt-4')
        self.base_url = os.getenv('HAIP_BASE', None)

        try:
            import openai
            if self.api_key:
                if self.base_url:
                    self.client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
                else:
                    self.client = openai.OpenAI(api_key=self.api_key)
                self.enabled = True
                print("AI narrative generation enabled")
            else:
                print("AI narrative generation disabled - no API key provided")
        except ImportError:
            print("AI narrative generation disabled - OpenAI package not installed")

    def generate_executive_summary(self, statistics: Dict, top_transactions: pd.DataFrame) -> str:
        """Generate AI-powered executive summary narrative."""
        if not self.enabled or not self.client:
            return self._fallback_executive_summary(statistics, top_transactions)

        # Prepare context for AI
        risk_dist = statistics.get('risk_tier_distribution', {})
        exposure = statistics.get('exposure_summary', {})
        severity = statistics.get('severity_breakdown', {})

        context = f"""
        Generate a professional executive summary for a Suspicious Transactions Report with the following data:

        Overview:
        - Total addresses screened: {statistics.get('total_addresses_screened', 0):,}
        - Addresses above risk threshold ({statistics.get('threshold_used', 33)}): {statistics.get('addresses_above_threshold', 0):,}
        - Total suspicious transactions identified: {statistics.get('total_suspicious_transactions', 0):,}

        Risk Tier Distribution:
        - Critical (80-100): {risk_dist.get('Critical', {}).get('count', 0):,} addresses ({risk_dist.get('Critical', {}).get('percentage', 0)}%)
        - High (60-80): {risk_dist.get('High', {}).get('count', 0):,} addresses ({risk_dist.get('High', {}).get('percentage', 0)}%)
        - Medium (40-60): {risk_dist.get('Medium', {}).get('count', 0):,} addresses ({risk_dist.get('Medium', {}).get('percentage', 0)}%)

        Exposure Summary:
        - Total illicit exposure: ${exposure.get('illicit_total_usd', 0):,.2f}
        - Direct illicit exposure: ${exposure.get('illicit_direct_usd', 0):,.2f}
        - Indirect illicit exposure: ${exposure.get('illicit_indirect_usd', 0):,.2f}
        - Severe category exposure: ${exposure.get('severe_total_usd', 0):,.2f}

        Severity Breakdown:
        - Severe findings: {severity.get('severe', {}).get('count', 0):,} transactions (${severity.get('severe', {}).get('total_exposure_usd', 0):,.2f})
        - High findings: {severity.get('high', {}).get('count', 0):,} transactions (${severity.get('high', {}).get('total_exposure_usd', 0):,.2f})

        Write a 3-4 paragraph executive summary that:
        1. Opens with key findings and overall risk posture
        2. Highlights the most critical exposure categories and amounts
        3. Provides context on the distribution of risk across the screened addresses
        4. Concludes with recommendations for follow-up investigation

        The tone should be:
        - Objective and factual
        - Suitable for compliance, investigations, and risk committees
        - Avoiding speculative language; rely on the data and flags
        """

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a compliance analyst specializing in cryptocurrency transaction monitoring and AML investigations. Generate concise, professional narratives for compliance reports."},
                    {"role": "user", "content": context}
                ],
                temperature=0.5,
                max_tokens=800
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error generating AI executive summary: {e}")
            return self._fallback_executive_summary(statistics, top_transactions)

    def generate_statistics_narrative(self, statistics: Dict) -> str:
        """Generate AI-powered narrative for summary statistics section."""
        if not self.enabled or not self.client:
            return self._fallback_statistics_narrative(statistics)

        exposure = statistics.get('exposure_summary', {})
        category_breakdown = statistics.get('category_breakdown', [])

        # Format top categories
        top_categories = category_breakdown[:5] if len(category_breakdown) > 0 else []
        categories_text = "\n".join([
            f"  - {cat.get('counterparty_category', 'Unknown')}: ${cat.get('total_exposure_usd', 0):,.2f} ({cat.get('transaction_count', 0)} transactions)"
            for cat in top_categories
        ])

        context = f"""
        Generate a professional narrative explaining the following aggregate statistics from an address screening analysis:

        Total Addresses Screened: {statistics.get('total_addresses_screened', 0):,}
        Addresses Above Threshold: {statistics.get('addresses_above_threshold', 0):,}
        Risk Score Threshold Used: {statistics.get('threshold_used', 33)}

        Total Volume Analyzed: ${exposure.get('total_volume_usd', 0):,.2f}
        Total Direct Exposure: ${exposure.get('total_direct_usd', 0):,.2f}
        Total Indirect Exposure: ${exposure.get('total_indirect_usd', 0):,.2f}

        Top Risk Categories:
        {categories_text}

        Write a 2-3 paragraph narrative that:
        1. Explains what the aggregate numbers represent
        2. Highlights significant patterns in the risk categories
        3. Contextualizes direct vs. indirect exposure

        Be factual and avoid speculation. This is for compliance review.
        """

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a compliance analyst providing objective analysis of cryptocurrency risk exposure data."},
                    {"role": "user", "content": context}
                ],
                temperature=0.5,
                max_tokens=600
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error generating AI statistics narrative: {e}")
            return self._fallback_statistics_narrative(statistics)

    def generate_transactions_narrative(self, top_transactions: pd.DataFrame) -> str:
        """Generate AI-powered narrative for suspicious transactions section."""
        if not self.enabled or not self.client or len(top_transactions) == 0:
            return self._fallback_transactions_narrative(top_transactions)

        # Summarize top transactions
        severe_count = (top_transactions['severity_level'] == 'severe').sum()
        high_count = (top_transactions['severity_level'] == 'high').sum()
        total_exposure = top_transactions['exposure_amount_usd'].sum()

        # Get top categories
        category_counts = top_transactions['counterparty_category'].value_counts().head(5)
        categories_text = "\n".join([f"  - {cat}: {count} transactions" for cat, count in category_counts.items()])

        # Sample notable transactions
        top_5 = top_transactions.head(5)
        samples_text = "\n".join([
            f"  - {row.get('counterparty_category', 'Unknown')} ({row.get('severity_level', 'unknown')}): ${row.get('exposure_amount_usd', 0):,.2f} on {row.get('transaction_timestamp', 'N/A')}"
            for _, row in top_5.iterrows()
        ])

        context = f"""
        Generate a professional narrative describing the most significant suspicious transactions from an address screening investigation:

        Summary:
        - Total transactions in top findings: {len(top_transactions)}
        - Severe severity: {severe_count} transactions
        - High severity: {high_count} transactions
        - Total exposure amount: ${total_exposure:,.2f}

        Top Risk Categories:
        {categories_text}

        Top 5 Highest Exposure Transactions:
        {samples_text}

        Write a 2-3 paragraph narrative that:
        1. Describes the patterns observed in the top suspicious transactions
        2. Highlights the most concerning categories and why they matter
        3. Notes any temporal or volume patterns that warrant attention

        Be factual, objective, and suitable for compliance committees. Do not speculate beyond the data.
        """

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a compliance analyst describing suspicious cryptocurrency transactions for investigation purposes."},
                    {"role": "user", "content": context}
                ],
                temperature=0.5,
                max_tokens=600
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error generating AI transactions narrative: {e}")
            return self._fallback_transactions_narrative(top_transactions)

    def _fallback_executive_summary(self, statistics: Dict, top_transactions: pd.DataFrame) -> str:
        """Fallback executive summary when AI is not available."""
        risk_dist = statistics.get('risk_tier_distribution', {})
        exposure = statistics.get('exposure_summary', {})

        return f"""This report presents the findings from address screening and suspicious transaction analysis.
A total of {statistics.get('total_addresses_screened', 0):,} addresses were screened, with {statistics.get('addresses_above_threshold', 0):,} addresses identified above the risk threshold of {statistics.get('threshold_used', 33)}.

The analysis identified {statistics.get('total_suspicious_transactions', 0):,} suspicious transactions with a combined exposure of ${exposure.get('illicit_total_usd', 0):,.2f}.
Critical risk addresses (score 80+) represent {risk_dist.get('Critical', {}).get('percentage', 0)}% of the screened population, while high risk addresses (60-80) represent {risk_dist.get('High', {}).get('percentage', 0)}%.

Further investigation is recommended for addresses in the critical and high risk tiers, particularly those with direct exposure to sanctioned entities or terrorist financing categories."""

    def _fallback_statistics_narrative(self, statistics: Dict) -> str:
        """Fallback statistics narrative when AI is not available."""
        exposure = statistics.get('exposure_summary', {})

        return f"""The address screening analysis processed {statistics.get('total_addresses_screened', 0):,} unique addresses with a total transaction volume of ${exposure.get('total_volume_usd', 0):,.2f}.

Direct exposure to illicit categories totaled ${exposure.get('illicit_direct_usd', 0):,.2f}, while indirect exposure (through intermediary transactions) added ${exposure.get('illicit_indirect_usd', 0):,.2f}.
The distinction between direct and indirect exposure is important for risk assessment, as direct exposure indicates immediate transactional relationships with flagged entities."""

    def _fallback_transactions_narrative(self, top_transactions: pd.DataFrame) -> str:
        """Fallback transactions narrative when AI is not available."""
        if len(top_transactions) == 0:
            return "No suspicious transactions were identified in the analysis period."

        severe_count = (top_transactions['severity_level'] == 'severe').sum() if 'severity_level' in top_transactions.columns else 0
        total_exposure = top_transactions['exposure_amount_usd'].sum() if 'exposure_amount_usd' in top_transactions.columns else 0

        return f"""The top {len(top_transactions)} suspicious transactions represent a total exposure of ${total_exposure:,.2f}.
Of these, {severe_count} transactions are classified as severe severity, indicating direct connections to the highest-risk categories such as sanctioned entities, terrorist financing, or ransomware.

Each transaction listed below should be reviewed for potential Suspicious Activity Report (SAR) filing requirements. The transaction details include the risk category, counterparty information, and exposure amount to facilitate investigation."""


# ==============================================================================
# VISUALIZATION GENERATION
# ==============================================================================

class ReportVisualizations:
    """Creates charts and tables for the suspicious transactions report."""

    # Style constants matching existing reports
    COLORS = {
        'primary': '#FF5300',      # Orange
        'secondary': '#293972',    # Dark blue
        'severe': '#DC143C',       # Crimson for severe
        'high': '#FF8C00',         # Dark orange for high
        'medium': '#FFD700',       # Gold for medium
        'low': '#32CD32',          # Lime green for low
        'minimal': '#87CEEB'       # Sky blue for minimal
    }

    GREY91 = '#E8E8E8'
    GREY40 = '#666666'

    def __init__(self, config: ReportConfig):
        self.config = config
        self.output_dir = config.output_dir / "charts"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._load_font()

    def _load_font(self):
        """Load custom font if available."""
        font_path = self.config.fonts_dir / "muli.ttf"
        if font_path.exists():
            try:
                fm.fontManager.addfont(str(font_path))
                plt.rcParams['font.family'] = 'sans-serif'
                plt.rcParams['font.sans-serif'] = ['Muli'] + plt.rcParams['font.sans-serif']
            except Exception as e:
                print(f"Warning: Could not load font: {e}")

    def create_risk_tier_chart(self, risk_distribution: Dict) -> Path:
        """Create a horizontal bar chart showing risk tier distribution."""
        fig, ax = plt.subplots(figsize=(12, 6))

        tiers = list(risk_distribution.keys())
        counts = [risk_distribution[tier]['count'] for tier in tiers]
        percentages = [risk_distribution[tier]['percentage'] for tier in tiers]

        # Colors for tiers (Critical to Minimal)
        colors = [
            self.COLORS['severe'],   # Critical
            self.COLORS['high'],     # High
            self.COLORS['medium'],   # Medium
            self.COLORS['low'],      # Low
            self.COLORS['minimal']   # Minimal
        ]

        y_positions = np.arange(len(tiers))
        bars = ax.barh(y_positions, counts, color=colors, height=0.6)

        # Add labels
        for bar, count, pct in zip(bars, counts, percentages):
            ax.text(bar.get_width() + max(counts) * 0.02, bar.get_y() + bar.get_height()/2,
                    f'{count:,} ({pct:.1f}%)', va='center', ha='left',
                    color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

        ax.set_yticks(y_positions)
        ax.set_yticklabels(tiers, fontsize=12, fontweight='bold', color=self.COLORS['secondary'])

        # Style
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.tick_params(left=False)
        ax.set_xlabel('Number of Addresses', fontsize=12, color=self.GREY40)

        # Title
        fig.text(0.02, 0.95, "Risk Score Distribution by Tier",
                 fontsize=18, fontweight='bold', color=self.COLORS['secondary'])

        plt.tight_layout()

        chart_path = self.output_dir / "risk_tier_distribution.png"
        plt.savefig(chart_path, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()

        return chart_path

    def create_category_breakdown_chart(self, category_df: pd.DataFrame) -> Path:
        """Create a horizontal bar chart for category breakdown."""
        if len(category_df) == 0:
            return None

        # Take top 10 categories
        top_categories = category_df.head(10)

        fig, ax = plt.subplots(figsize=(14, 8))

        categories = top_categories['counterparty_category'].tolist()[::-1]  # Reverse for proper display
        amounts = top_categories['total_exposure_usd'].tolist()[::-1]

        y_positions = np.arange(len(categories))
        bars = ax.barh(y_positions, amounts, color=self.COLORS['primary'], height=0.6)

        # Add labels
        for bar, amount in zip(bars, amounts):
            if amount >= 1000000:
                label = f'${amount/1000000:.2f}M'
            elif amount >= 1000:
                label = f'${amount/1000:.1f}K'
            else:
                label = f'${amount:.2f}'

            ax.text(bar.get_width() + max(amounts) * 0.02, bar.get_y() + bar.get_height()/2,
                    label, va='center', ha='left',
                    color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

        ax.set_yticks(y_positions)
        ax.set_yticklabels([cat.title().replace('_', ' ') for cat in categories],
                          fontsize=11, color=self.COLORS['secondary'])

        # Style
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.tick_params(left=False, bottom=False)
        ax.set_xlim(0, max(amounts) * 1.2)

        # Title
        fig.text(0.00, 1, "Exposure by Risk Category",
                 fontsize=18, fontweight='bold', color=self.COLORS['secondary'])
        fig.text(0.00, 0.96, "Top 10 categories by total exposure amount",
                 fontsize=12, color=self.GREY40)

        plt.tight_layout()

        chart_path = self.output_dir / "category_breakdown.png"
        plt.savefig(chart_path, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()

        return chart_path

    def create_severity_pie_chart(self, severity_breakdown: Dict) -> Path:
        """Create a donut chart showing severity breakdown."""
        if not severity_breakdown:
            return None

        fig, ax = plt.subplots(figsize=(10, 10))

        labels = []
        sizes = []
        colors = []

        for severity, data in severity_breakdown.items():
            if data['count'] > 0:
                labels.append(f"{severity.title()} ({data['count']:,})")
                sizes.append(data['total_exposure_usd'])
                colors.append(self.COLORS['severe'] if severity == 'severe' else self.COLORS['high'])

        if not sizes:
            plt.close()
            return None

        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=labels,
            colors=colors,
            autopct=lambda pct: f'{pct:.1f}%' if pct >= 3 else '',
            startangle=90,
            wedgeprops={'linewidth': 2, 'edgecolor': 'white', 'width': 0.6}
        )

        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_weight('bold')
            autotext.set_fontsize(14)

        for text in texts:
            text.set_fontsize(12)
            text.set_weight('bold')
            text.set_color(self.COLORS['secondary'])

        # Add center circle
        centre_circle = plt.Circle((0, 0), 0.40, fc='white', linewidth=2, edgecolor='white')
        ax.add_artist(centre_circle)

        ax.set_title("Exposure by Severity Level", fontsize=18, fontweight='bold',
                     color=self.COLORS['secondary'], pad=20)

        plt.tight_layout()

        chart_path = self.output_dir / "severity_breakdown.png"
        plt.savefig(chart_path, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()

        return chart_path


# ==============================================================================
# DOCX REPORT GENERATION
# ==============================================================================

class ReportGenerator:
    """Generates the DOCX report with all sections."""

    def __init__(self, config: ReportConfig, statistics: Dict,
                 top_transactions: pd.DataFrame, ai_writer: SuspiciousTransactionsAIWriter,
                 visualizations: ReportVisualizations):
        self.config = config
        self.statistics = statistics
        self.top_transactions = top_transactions
        self.ai_writer = ai_writer
        self.visualizations = visualizations
        self.doc = None

    def generate_report(self) -> Path:
        """Generate the complete DOCX report."""
        # Load template or create new document
        if self.config.template_path.exists():
            self.doc = Document(str(self.config.template_path))
        else:
            self.doc = Document()
            print(f"Warning: Template not found at {self.config.template_path}, using blank document")

        # Add sections
        self._add_title_page()
        self._add_executive_summary()
        self._add_summary_statistics()
        self._add_suspicious_transactions()

        # Save document
        output_path = self.config.output_path
        self.doc.save(str(output_path))
        print(f"Report saved to: {output_path}")

        return output_path

    def _add_title_page(self):
        """Add title page to the report by replacing template placeholders."""
        # Replace template placeholders with actual content
        for para in self.doc.paragraphs:
            if para.text.strip() == "Title":
                # Clear and replace with report title
                para.clear()
                title_run = para.add_run(self.config.report_title)
                title_run.bold = True
                title_run.font.size = Pt(28)
                title_run.font.color.rgb = RGBColor(0x29, 0x39, 0x72)
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif para.text.strip() == "Date":
                # Clear and replace with date
                para.clear()
                date_run = para.add_run(f"Report Date: {datetime.now().strftime('%B %d, %Y')}")
                date_run.font.size = Pt(14)
                date_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif para.text.strip() == "Version":
                # Clear and replace with client/project info or summary
                para.clear()
                if self.config.client_name:
                    version_run = para.add_run(f"Client: {self.config.client_name}")
                    if self.config.project_id:
                        version_run = para.add_run(f"  |  Project ID: {self.config.project_id}")
                elif self.config.project_id:
                    version_run = para.add_run(f"Project ID: {self.config.project_id}")
                else:
                    # Add summary stats if no client/project info
                    version_run = para.add_run(f"Addresses Screened: {self.statistics.get('total_addresses_screened', 0):,}")
                version_run.font.size = Pt(12)
                version_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def _add_executive_summary(self):
        """Add executive summary section."""
        self.doc.add_page_break()

        # Section heading
        heading = self.doc.add_heading('Executive Summary', 1)

        # Generate narrative
        if self.config.use_ai:
            narrative = self.ai_writer.generate_executive_summary(self.statistics, self.top_transactions)
        else:
            narrative = self.ai_writer._fallback_executive_summary(self.statistics, self.top_transactions)

        # Add narrative
        for paragraph in narrative.split('\n\n'):
            if paragraph.strip():
                self.doc.add_paragraph(paragraph.strip())

    def _add_summary_statistics(self):
        """Add summary statistics section with bullet points and charts."""
        self.doc.add_page_break()

        # Section heading
        self.doc.add_heading('Summary Statistics', 1)

        # Add narrative
        if self.config.use_ai:
            narrative = self.ai_writer.generate_statistics_narrative(self.statistics)
        else:
            narrative = self.ai_writer._fallback_statistics_narrative(self.statistics)

        self.doc.add_paragraph(narrative)

        # Risk Tier Distribution
        self.doc.add_paragraph()
        self.doc.add_heading('Risk Score Distribution', 2)

        # Create and add risk tier chart
        risk_dist = self.statistics.get('risk_tier_distribution', {})
        if risk_dist:
            chart_path = self.visualizations.create_risk_tier_chart(risk_dist)
            if chart_path:
                self.doc.add_picture(str(chart_path), width=Inches(6))
                self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Risk tier bullets
        self._add_risk_tier_bullets(risk_dist)

        # Exposure Summary
        self.doc.add_paragraph()
        self.doc.add_heading('Exposure Summary', 2)
        self._add_exposure_bullets()

        # Category Breakdown
        category_breakdown = self.statistics.get('category_breakdown', [])
        if category_breakdown:
            self.doc.add_paragraph()
            self.doc.add_heading('Exposure by Category', 2)

            # Create and add category chart
            category_df = pd.DataFrame(category_breakdown)
            chart_path = self.visualizations.create_category_breakdown_chart(category_df)
            if chart_path:
                self.doc.add_picture(str(chart_path), width=Inches(6))
                self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

            self._add_category_bullets(category_breakdown)

        # Severity Breakdown
        severity_breakdown = self.statistics.get('severity_breakdown', {})
        if severity_breakdown:
            self.doc.add_paragraph()
            self.doc.add_heading('Severity Breakdown', 2)

            chart_path = self.visualizations.create_severity_pie_chart(severity_breakdown)
            if chart_path:
                self.doc.add_picture(str(chart_path), width=Inches(5))
                self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

            self._add_severity_bullets(severity_breakdown)

    def _apply_table_grid_style(self, table):
        """Apply 'Table Grid' style borders manually.

        This is needed because python-docx doesn't include the 'Table Grid' style
        by default when creating a new document from scratch.
        """
        tbl = table._tbl
        tblPr = tbl.tblPr if tbl.tblPr is not None else OxmlElement('w:tblPr')

        tblBorders = OxmlElement('w:tblBorders')
        for border_name in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
            border = OxmlElement(f'w:{border_name}')
            border.set(qn('w:val'), 'single')
            border.set(qn('w:sz'), '4')
            border.set(qn('w:space'), '0')
            border.set(qn('w:color'), '000000')
            tblBorders.append(border)

        tblPr.append(tblBorders)
        if tbl.tblPr is None:
            tbl.insert(0, tblPr)

    def _add_risk_tier_bullets(self, risk_dist: Dict):
        """Add risk tier distribution as bullet points."""
        for tier, data in risk_dist.items():
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.25)
            run = para.add_run(f"\u2022 {tier} (Score {data['range']}): ")
            run.bold = True
            para.add_run(f"{data['count']:,} addresses ({data['percentage']:.1f}%)")

    def _add_exposure_bullets(self):
        """Add exposure summary as bullet points."""
        exposure = self.statistics.get('exposure_summary', {})

        exposure_items = [
            ('Total Volume Analyzed', exposure.get('total_volume_usd', 0)),
            ('Total Direct Exposure', exposure.get('total_direct_usd', 0)),
            ('Total Indirect Exposure', exposure.get('total_indirect_usd', 0)),
            ('Illicit Direct Exposure', exposure.get('illicit_direct_usd', 0)),
            ('Illicit Indirect Exposure', exposure.get('illicit_indirect_usd', 0)),
            ('Illicit Total Exposure', exposure.get('illicit_total_usd', 0)),
            ('Severe Category Exposure', exposure.get('severe_total_usd', 0)),
        ]

        # Filter out zero values
        exposure_items = [(name, val) for name, val in exposure_items if val > 0]

        if not exposure_items:
            self.doc.add_paragraph("No exposure data available.")
            return

        for name, value in exposure_items:
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.25)
            run = para.add_run(f"\u2022 {name}: ")
            run.bold = True
            para.add_run(f"${value:,.2f}")

    def _add_category_bullets(self, category_breakdown: List[Dict]):
        """Add category breakdown as bullet points."""
        if not category_breakdown:
            return

        # Take top 10
        top_categories = category_breakdown[:10]

        for cat in top_categories:
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.25)
            category_name = cat.get('counterparty_category', 'Unknown').title().replace('_', ' ')
            run = para.add_run(f"\u2022 {category_name}: ")
            run.bold = True
            para.add_run(
                f"${cat.get('total_exposure_usd', 0):,.2f} exposure, "
                f"{cat.get('transaction_count', 0):,} transactions, "
                f"{cat.get('unique_addresses', 0):,} addresses"
            )

    def _add_severity_bullets(self, severity_breakdown: Dict):
        """Add severity breakdown as bullet points."""
        for severity, data in severity_breakdown.items():
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.25)
            run = para.add_run(f"\u2022 {severity.title()}: ")
            run.bold = True
            para.add_run(
                f"{data.get('count', 0):,} transactions, "
                f"${data.get('total_exposure_usd', 0):,.2f} exposure, "
                f"{data.get('unique_addresses', 0):,} addresses"
            )

    def _add_suspicious_transactions(self):
        """Add suspicious transactions section with table and narrative."""
        self.doc.add_page_break()

        # Section heading
        self.doc.add_heading('Top Suspicious Transactions', 1)

        # Add narrative
        if self.config.use_ai:
            narrative = self.ai_writer.generate_transactions_narrative(self.top_transactions)
        else:
            narrative = self.ai_writer._fallback_transactions_narrative(self.top_transactions)

        self.doc.add_paragraph(narrative)

        if len(self.top_transactions) == 0:
            self.doc.add_paragraph("No suspicious transactions identified.")
            return

        # Add transactions table
        self.doc.add_paragraph()
        self.doc.add_heading('Transaction Details', 2)

        # Determine columns to display
        display_columns = [
            ('target_address', 'Address'),
            ('transaction_hash', 'Transaction Hash'),
            ('transaction_timestamp', 'Date'),
            ('counterparty_category', 'Category'),
            ('severity_level', 'Severity'),
            ('exposure_amount_usd', 'Exposure (USD)'),
        ]

        # Filter to columns that exist
        available_columns = [(col, name) for col, name in display_columns if col in self.top_transactions.columns]

        if not available_columns:
            self.doc.add_paragraph("Transaction details unavailable.")
            return

        # Create table - limit to top 20 for readability
        display_df = self.top_transactions.head(20)

        table = self.doc.add_table(rows=len(display_df) + 1, cols=len(available_columns))
        self._apply_table_grid_style(table)

        # Headers
        header_row = table.rows[0]
        for i, (col, name) in enumerate(available_columns):
            cell = header_row.cells[i]
            cell.text = name
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
                    run.font.size = Pt(9)

        # Data rows
        for row_idx, (_, row_data) in enumerate(display_df.iterrows(), 1):
            table_row = table.rows[row_idx]
            for col_idx, (col, name) in enumerate(available_columns):
                value = row_data.get(col, '')

                # Format specific columns
                if col == 'exposure_amount_usd' and pd.notna(value):
                    cell_text = f"${value:,.2f}"
                elif col == 'transaction_timestamp' and pd.notna(value):
                    if hasattr(value, 'strftime'):
                        cell_text = value.strftime('%Y-%m-%d')
                    else:
                        cell_text = str(value)[:10]
                elif col == 'target_address' or col == 'transaction_hash':
                    # Truncate long addresses/hashes
                    cell_text = str(value)[:12] + '...' if len(str(value)) > 15 else str(value)
                elif col == 'counterparty_category':
                    cell_text = str(value).title().replace('_', ' ') if pd.notna(value) else ''
                elif col == 'severity_level':
                    cell_text = str(value).title() if pd.notna(value) else ''
                else:
                    cell_text = str(value) if pd.notna(value) else ''

                table_row.cells[col_idx].text = cell_text
                for paragraph in table_row.cells[col_idx].paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)


# ==============================================================================
# MAIN WORKFLOW
# ==============================================================================

class SuspiciousTransactionsReportWorkflow:
    """Main workflow for generating suspicious transactions reports."""

    def __init__(self, config: ReportConfig):
        self.config = config

    def run(self) -> Path:
        """Execute the full report generation workflow."""
        print("=" * 60)
        print("SUSPICIOUS TRANSACTIONS REPORT GENERATOR")
        print("=" * 60)

        # Step 1: Load data
        print("\n1. Loading data...")
        data_loader = DataLoader(self.config)
        screening_df, transactions_df = data_loader.load_all()

        # Step 2: Calculate statistics
        print("\n2. Calculating statistics...")
        stats_calculator = StatisticsCalculator(screening_df, transactions_df, self.config)
        statistics = stats_calculator.calculate_all_statistics()
        top_transactions = stats_calculator.get_top_suspicious_transactions()

        print(f"   - Total addresses: {statistics['total_addresses_screened']:,}")
        print(f"   - Above threshold: {statistics['addresses_above_threshold']:,}")
        print(f"   - Suspicious transactions: {statistics['total_suspicious_transactions']:,}")

        # Step 3: Initialize AI writer
        print("\n3. Initializing AI writer...")
        ai_writer = SuspiciousTransactionsAIWriter()

        # Step 4: Create visualizations
        print("\n4. Generating visualizations...")
        visualizations = ReportVisualizations(self.config)

        # Step 5: Generate report
        print("\n5. Generating DOCX report...")
        report_generator = ReportGenerator(
            self.config, statistics, top_transactions, ai_writer, visualizations
        )
        output_path = report_generator.generate_report()

        print("\n" + "=" * 60)
        print("REPORT GENERATION COMPLETE")
        print("=" * 60)
        print(f"Output: {output_path}")
        print("=" * 60)

        return output_path


# ==============================================================================
# CONVENIENCE FUNCTIONS
# ==============================================================================

def generate_suspicious_transactions_report(
    screening_data_path: Union[str, Path],
    transactions_data_path: Union[str, Path],
    output_dir: Union[str, Path] = "outputs",
    client_name: str = "",
    project_id: str = "",
    use_ai: bool = False,
    top_transactions_count: int = 20,
    risk_score_threshold: float = 33.0
) -> Path:
    """
    Convenience function to generate a suspicious transactions report.

    Args:
        screening_data_path: Path to screening summary data (CSV, Parquet, or JSON)
        transactions_data_path: Path to suspicious transactions data
        output_dir: Directory to save report and charts
        client_name: Optional client name for title page
        project_id: Optional project identifier
        use_ai: Whether to use AI for narrative generation
        top_transactions_count: Number of top transactions to include
        risk_score_threshold: Risk score threshold used in screening

    Returns:
        Path to the generated report
    """
    config = ReportConfig(
        screening_data_path=screening_data_path,
        transactions_data_path=transactions_data_path,
        output_dir=output_dir,
        client_name=client_name,
        project_id=project_id,
        use_ai=use_ai,
        top_transactions_count=top_transactions_count,
        risk_score_threshold=risk_score_threshold
    )

    workflow = SuspiciousTransactionsReportWorkflow(config)
    return workflow.run()


# ==============================================================================
# CLI ENTRY POINT
# ==============================================================================

def main():
    """Command-line interface entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description='Generate Suspicious Transactions Report from address screening data'
    )
    parser.add_argument(
        '--screening-data', '-s',
        required=True,
        help='Path to screening summary data file (CSV, Parquet, or JSON)'
    )
    parser.add_argument(
        '--transactions-data', '-t',
        required=True,
        help='Path to suspicious transactions data file'
    )
    parser.add_argument(
        '--output-dir', '-o',
        default='outputs',
        help='Output directory for report and charts (default: outputs)'
    )
    parser.add_argument(
        '--client-name', '-c',
        default='',
        help='Client name for report title page'
    )
    parser.add_argument(
        '--project-id', '-p',
        default='',
        help='Project identifier for report'
    )
    parser.add_argument(
        '--use-ai',
        action='store_true',
        help='Use AI for narrative generation (requires API key)'
    )
    parser.add_argument(
        '--top-transactions',
        type=int,
        default=20,
        help='Number of top transactions to include (default: 20)'
    )
    parser.add_argument(
        '--threshold',
        type=float,
        default=33.0,
        help='Risk score threshold (default: 33.0)'
    )

    args = parser.parse_args()

    output_path = generate_suspicious_transactions_report(
        screening_data_path=args.screening_data,
        transactions_data_path=args.transactions_data,
        output_dir=args.output_dir,
        client_name=args.client_name,
        project_id=args.project_id,
        use_ai=args.use_ai,
        top_transactions_count=args.top_transactions,
        risk_score_threshold=args.threshold
    )

    print(f"\nReport generated: {output_path}")


if __name__ == "__main__":
    main()
