"""
High-quality visualization module for creating charts from JSON data.
Supports donut charts, line charts, bar charts, and tables with customizable styling.

Self-contained version for suspicious transactions reporting.
"""

import json
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path
from typing import Dict, List, Optional, Union
import numpy as np
from matplotlib import font_manager
from datetime import datetime


class ChartModule:
    """Main chart module for creating high-quality visualizations."""

    # Define color palette
    COLORS = {
        'primary': '#FF5300',      # Bright orange
        'secondary': '#293972',    # Dark blue
        'accent1': '#FCAA00',      # Yellow-gold
        'accent2': '#27FFBE',      # Teal
        'accent3': '#DFEBEE',      # Light cyan
        'light': '#F7F7F7',        # Light gray
        'dark': '#282828'          # Dark gray
    }

    # Default color sequence for charts (up to 6 categories)
    DEFAULT_COLORS = [
        COLORS['primary'],
        COLORS['secondary'],
        COLORS['accent1'],
        COLORS['accent2'],
        COLORS['accent3'],
        COLORS['light']
    ]

    # Extended color palette for when more than 6 colors are needed
    EXTENDED_COLORS = [
        '#8B008B',  # Dark Magenta
        '#2F4F4F',  # Dark Slate Gray
        '#FF1493',  # Deep Pink
        '#00CED1',  # Dark Turquoise
        '#9400D3',  # Violet
        '#FF8C00',  # Dark Orange
        '#4B0082',  # Indigo
        '#32CD32',  # Lime Green
        '#DC143C',  # Crimson
        '#4682B4',  # Steel Blue
        '#D2691E',  # Chocolate
        '#6B8E23',  # Olive Drab
        '#FF6347',  # Tomato
        '#4169E1',  # Royal Blue
        '#BC8F8F',  # Rosy Brown
        '#00FA9A',  # Medium Spring Green
        '#FFD700',  # Gold
        '#6A5ACD',  # Slate Blue
        '#FF69B4',  # Hot Pink
        '#5F9EA0'   # Cadet Blue
    ]

    def __init__(self):
        """Initialize the chart module with default settings."""
        # Look for font in the module's directory structure
        module_dir = Path(__file__).parent.parent  # Go up to transaction-reporting directory
        font_path = module_dir / 'fonts' / 'muli.ttf'

        if font_path.exists():
            try:
                font_manager.fontManager.addfont(str(font_path))
                prop = font_manager.FontProperties(fname=str(font_path))
                plt.rcParams['font.family'] = prop.get_name()
            except Exception as e:
                print(f"Warning: Could not load Muli font: {e}")
                # Fall back to default font
                plt.rcParams['font.family'] = 'sans-serif'
        else:
            plt.rcParams['font.family'] = 'sans-serif'

        # Set default matplotlib parameters for high-quality output
        plt.rcParams['figure.dpi'] = 300
        plt.rcParams['savefig.dpi'] = 300
        plt.rcParams['font.size'] = 12
        plt.rcParams['axes.linewidth'] = 1.5

    def donut(self,
              json_data: Union[str, Dict, Path],
              file_location: Union[str, Path],
              title: str,
              subtitle: Optional[str] = None,
              data_key: Optional[str] = None,
              colors: Optional[List[str]] = None,
              figsize: tuple = (10, 10)) -> None:
        """
        Create a high-quality donut chart from JSON data.

        Parameters:
        -----------
        json_data : Union[str, Dict, Path]
            JSON data as a string, dictionary, or file path
        file_location : Union[str, Path]
            Output file location for the PNG
        title : str
            Title for the chart
        subtitle : Optional[str]
            Subtitle for the chart (displayed below title in smaller font)
        data_key : Optional[str]
            Specific key to extract from JSON (e.g., 'illicit_percentage_overall')
        colors : Optional[List[str]]
            Custom color palette (defaults to module colors)
        figsize : tuple
            Figure size in inches (width, height)
        """
        # Parse JSON data
        data = self._parse_json_data(json_data)

        # Extract relevant data
        if data_key:
            chart_data = self._extract_data_by_key(data, data_key)
        else:
            chart_data = data

        # Prepare data for plotting
        if isinstance(chart_data, dict):
            labels = list(chart_data.keys())
            sizes = list(chart_data.values())
        elif isinstance(chart_data, (list, tuple)):
            labels = [f"Category {i+1}" for i in range(len(chart_data))]
            sizes = chart_data
        else:
            raise ValueError(f"Unsupported data format: {type(chart_data)}")

        # Use default colors if not provided
        if colors is None:
            if len(labels) > len(self.DEFAULT_COLORS):
                colors = []
                for i in range(len(labels)):
                    colors.append(self.DEFAULT_COLORS[i % len(self.DEFAULT_COLORS)])
            else:
                colors = self.DEFAULT_COLORS[:len(labels)]

        # Create figure and axis
        fig, ax = plt.subplots(figsize=figsize)

        # Check if we need to use a legend (more than 2 categories)
        use_legend = len(labels) > 2

        # Calculate percentages for label filtering
        total = sum(sizes)
        percentages = [(size / total) * 100 for size in sizes]

        # Create labels for pie chart
        pie_labels = []
        for i, (label, percentage) in enumerate(zip(labels, percentages)):
            if use_legend or percentage < 3:
                pie_labels.append('')
            else:
                pie_labels.append(label)

        def autopct_func(pct):
            return f'{pct:.0f}%' if pct >= 3 else ''

        # Create donut chart
        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=pie_labels,
            colors=colors,
            autopct=autopct_func,
            startangle=90,
            wedgeprops={
                'linewidth': 7,
                'edgecolor': 'white',
                'width': 0.6
            },
            pctdistance=0.8,
            textprops={'fontsize': 14, 'weight': 'bold'}
        )

        # Add black border around each wedge
        for wedge in wedges:
            wedge.set_linewidth(2)
            wedge.set_edgecolor('black')

        # Style the percentage text
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_weight('bold')
            autotext.set_fontsize(28)

        # Style the labels
        for text in texts:
            if text.get_text():
                text.set_fontsize(18)
                text.set_weight('bold')
                text.set_color('#293972')

        # Add title
        if subtitle:
            fig.suptitle(title, fontsize=28, weight='bold', y=0.95, color='#293972')
            fig.text(0.5, 0.895, subtitle, ha='center', fontsize=18, color='#293972')
        else:
            plt.title(title, fontsize=30, weight='bold', pad=40, color='#293972')

        ax.set_aspect('equal')

        # Add legend if using more than 2 categories
        if use_legend:
            legend_handles = []
            legend_labels = []
            for i, (label, percentage) in enumerate(zip(labels, percentages)):
                if percentage >= 0:
                    legend_handles.append(mpatches.Patch(color=colors[i], label=label))
                    legend_labels.append(label)

            legend = ax.legend(
                handles=legend_handles,
                labels=legend_labels,
                loc='upper center',
                bbox_to_anchor=(0.5, -0.1),
                ncol=len(legend_handles),
                frameon=False,
                fontsize=14,
                prop={'weight': 'bold', 'size': 14}
            )

            for text in legend.get_texts():
                text.set_color('#293972')
                text.set_weight('bold')

        # Add a center circle
        centre_circle = plt.Circle((0, 0), 0.40, fc='white', linewidth=2, edgecolor='black')
        fig.gca().add_artist(centre_circle)

        ax.axis('equal')
        ax.set_frame_on(False)

        plt.tight_layout()

        # Save the figure
        output_path = Path(file_location)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        plt.savefig(
            output_path,
            format='png',
            bbox_inches='tight',
            facecolor='white',
            edgecolor='none',
            transparent=False
        )

        plt.close(fig)
        print(f"Donut chart saved to: {output_path}")

    def _parse_json_data(self, json_data: Union[str, Dict, Path]) -> Dict:
        """Parse JSON data from various input formats."""
        if isinstance(json_data, dict):
            return json_data
        elif isinstance(json_data, (str, Path)):
            path = Path(json_data)
            if path.exists() and path.is_file():
                with open(path, 'r') as f:
                    return json.load(f)
            else:
                return json.loads(str(json_data))
        else:
            raise ValueError(f"Unsupported JSON data type: {type(json_data)}")

    def _extract_data_by_key(self, data: Dict, key: str) -> Union[Dict, List]:
        """Extract specific data by key from nested JSON structure."""
        if '.' in key:
            keys = key.split('.')
            result = data
            for k in keys:
                result = result.get(k, {})
            return result
        else:
            return data.get(key, {})

    def line(self,
             json_data: Union[str, Dict, Path],
             file_location: Union[str, Path],
             title: str,
             subtitle: Optional[str] = None,
             data_key: str = 'monthly_breakdown',
             value_fields: Optional[List[str]] = None,
             colors: Optional[List[str]] = None,
             figsize: tuple = (20, 8.5),
             y_max: Optional[float] = None,
             format_as_currency: bool = True) -> None:
        """
        Create a high-quality line chart from JSON data.

        Parameters:
        -----------
        json_data : Union[str, Dict, Path]
            JSON data as a string, dictionary, or file path
        file_location : Union[str, Path]
            Output file location for the PNG
        title : str
            Title for the chart
        subtitle : Optional[str]
            Subtitle for the chart
        data_key : str
            Key to extract from JSON
        value_fields : Optional[List[str]]
            List of fields to plot
        colors : Optional[List[str]]
            Custom color palette
        figsize : tuple
            Figure size in inches
        y_max : Optional[float]
            Maximum y-axis value
        format_as_currency : bool
            Whether to format y-axis as currency
        """
        # Style constants
        GREY91 = '#E8E8E8'
        GREY75 = '#BFBFBF'
        GREY40 = '#666666'
        GREY30 = '#4D4D4D'

        # Parse JSON data
        data = self._parse_json_data(json_data)
        chart_data = self._extract_data_by_key(data, data_key)

        if not isinstance(chart_data, list):
            raise ValueError(f"Expected list data for key '{data_key}', got {type(chart_data)}")

        if not chart_data:
            print(f"No data available for line chart")
            return

        # Extract dates
        dates = []
        for item in chart_data:
            if 'month' in item:
                date_str = item['month']
                date_obj = datetime.fromisoformat(date_str.replace('+00:00', ''))
                dates.append(date_obj)
            elif 'date' in item:
                date_str = item['date']
                date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                dates.append(date_obj)
            elif 'month_year' in item:
                date_str = f"{item['month_year']}-01"
                date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                dates.append(date_obj)

        # Auto-detect value fields if not provided
        if value_fields is None:
            value_fields = []
            if chart_data:
                for key in chart_data[0].keys():
                    if key.endswith('_usd'):
                        value_fields.append(key)

        # Prepare data for each field
        data_series = {}
        for field in value_fields:
            values = [item.get(field, 0) for item in chart_data]
            data_series[field] = values

        # Handle colors
        if colors is None:
            colors = self.DEFAULT_COLORS

        if len(value_fields) > len(colors):
            extended_colors = list(colors)
            for i in range(len(value_fields) - len(colors)):
                if i < len(self.EXTENDED_COLORS):
                    extended_colors.append(self.EXTENDED_COLORS[i])
            colors = extended_colors

        # Create figure
        fig, ax = plt.subplots(figsize=figsize)

        # Add title
        fig.text(0.00, 1, title, color=self.COLORS['secondary'],
                 fontsize=27, weight='bold')

        if subtitle:
            fig.text(0.00, 0.97, subtitle, color=self.COLORS['secondary'], fontsize=15)

        # Data source text
        fig.text(0.00, 0.00, "Data source: Chainalysis Data Solutions",
                 fontsize=8, color=GREY30)

        # Calculate y-axis range
        all_values = []
        for values in data_series.values():
            all_values.extend(values)

        if y_max is not None:
            max_value = y_max
            if max_value <= 1:
                y_step = 0.1
            elif max_value <= 10:
                y_step = 1
            elif max_value <= 100:
                y_step = 10
            elif max_value <= 1000:
                y_step = 100
            else:
                y_step = int(max_value / 10)
        elif all_values:
            max_value = max(all_values)
            padded_max = max_value * 1.3

            if padded_max <= 1000:
                y_max = int(np.ceil(padded_max / 100) * 100)
                y_step = 100
            elif padded_max <= 10000:
                y_max = int(np.ceil(padded_max / 1000) * 1000)
                y_step = 1000
            elif padded_max <= 100000:
                y_max = int(np.ceil(padded_max / 10000) * 10000)
                y_step = 10000
            elif padded_max <= 1000000:
                y_max = int(np.ceil(padded_max / 100000) * 100000)
                y_step = 100000
            else:
                y_max = int(np.ceil(padded_max / 1000000) * 1000000)
                y_step = 1000000 if y_max <= 10000000 else int(y_max / 10)
        else:
            y_max = 100
            y_step = 10

        # Set axes range
        ax.set_xlim(dates[0], dates[-1])
        ax.set_ylim(0, y_max)

        # Styling
        ax.spines['left'].set_color('none')
        ax.spines['right'].set_color('none')
        ax.spines['top'].set_color('none')
        ax.spines['bottom'].set_color(GREY40)

        ax.tick_params(axis='x', colors=GREY40, labelsize=15)

        # X-axis formatting
        import matplotlib.dates as mdates
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_minor_locator(mdates.MonthLocator(interval=6))

        # Y-axis gridlines
        y_ticks = np.arange(0, y_max + y_step, y_step)
        for y in y_ticks[:-1]:
            ax.axhline(y, color=GREY91, lw=1, zorder=0, linestyle='--')

        ax.yaxis.set_tick_params(width=0)
        ax.set_yticks(y_ticks[:-1])

        # Format y-axis labels
        is_percentage_data = all(field.endswith('_percent') for field in value_fields)

        if is_percentage_data:
            y_labels = [f'{y:.1f}%' if y > 0 else '0%' for y in y_ticks[:-1]]
        elif format_as_currency:
            if y_max >= 1000000:
                y_labels = [f'${y/1000000:.1f}M' if y > 0 else '$0' for y in y_ticks[:-1]]
            elif y_max >= 1000:
                y_labels = [f'${y/1000:.0f}K' if y > 0 else '$0' for y in y_ticks[:-1]]
            else:
                y_labels = [f'${y:.0f}' if y > 0 else '$0' for y in y_ticks[:-1]]
        else:
            if y_max >= 1000000:
                y_labels = [f'{y/1000000:.1f}M' if y > 0 else '0' for y in y_ticks[:-1]]
            elif y_max >= 1000:
                y_labels = [f'{y/1000:.0f}K' if y > 0 else '0' for y in y_ticks[:-1]]
            else:
                y_labels = [f'{y:.0f}' if y > 0 else '0' for y in y_ticks[:-1]]

        ax.set_yticklabels(y_labels, fontsize=15, weight=500, color=GREY40)

        # Plot lines
        lines = []
        labels = []
        for idx, (field_name, values) in enumerate(data_series.items()):
            color = colors[idx]

            # Format field name for display
            if '_' in field_name:
                parts = field_name.split('_')
                if len(parts) >= 2 and parts[-1] in ('usd', 'txns'):
                    chain = parts[0].title()
                    asset = parts[1].upper()
                    display_name = f"{asset} on {chain}"
                elif len(parts) == 2:
                    chain = parts[0].title()
                    asset = parts[1].upper()
                    display_name = f"{asset} on {chain}"
                else:
                    display_name = field_name.replace('_', ' ').title()
            else:
                display_name = field_name.replace('_', ' ').title()
            labels.append(display_name)

            line = ax.plot(
                dates, values,
                color=color,
                label=display_name,
                marker='o',
                markersize=4,
                lw=1.5,
                clip_on=False
            )[0]
            lines.append(line)

        # Add legend
        legend = ax.legend(
            handles=lines,
            labels=labels,
            loc='center left',
            bbox_to_anchor=(1.02, 0.5),
            frameon=False,
            fontsize=11,
            prop={'weight': 'bold'},
            markerscale=1.5,
            handlelength=2.5
        )

        for text in legend.get_texts():
            text.set_color(self.COLORS['secondary'])
            text.set_weight('bold')

        ax.set_xlabel('')

        plt.tight_layout()

        # Save
        output_path = Path(file_location)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        plt.savefig(
            output_path,
            format='png',
            bbox_inches='tight',
            facecolor='white',
            edgecolor='none',
            transparent=False,
            dpi=300
        )

        plt.close(fig)
        print(f"Line chart saved to: {output_path}")

    def bar(self,
            json_data: Union[str, Dict, Path],
            file_location: Union[str, Path],
            title: str,
            subtitle: Optional[str] = None,
            data_key: Optional[str] = None,
            orientation: str = 'horizontal',
            max_items: Optional[int] = 10,
            figsize: Optional[tuple] = None,
            group_by_category: bool = True) -> None:
        """
        Create a stylish bar chart from JSON data.

        Parameters:
        -----------
        json_data : Union[str, Dict, Path]
            JSON data as a string, dictionary, or file path
        file_location : Union[str, Path]
            Output file location for the PNG
        title : str
            Title for the chart
        subtitle : Optional[str]
            Subtitle for the chart
        data_key : Optional[str]
            Specific key to extract from JSON
        orientation : str
            'horizontal' (default) or 'vertical'
        max_items : Optional[int]
            Maximum number of items to display
        figsize : tuple
            Figure size in inches
        group_by_category : bool
            If True, group by category
        """
        # Parse JSON data
        data = self._parse_json_data(json_data)

        if data_key:
            chart_data = self._extract_data_by_key(data, data_key)
        else:
            chart_data = data

        # Process data
        if isinstance(chart_data, dict) and group_by_category:
            category_totals = {}
            for category, items in chart_data.items():
                if isinstance(items, list):
                    total = sum(item.get('amount_usd', 0) for item in items if isinstance(item, dict))
                    if total > 0:
                        category_totals[category] = total
            chart_data = [{'name': cat, 'amount_usd': amt} for cat, amt in category_totals.items()]
        elif isinstance(chart_data, dict):
            flattened_data = []
            for category, items in chart_data.items():
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and 'name' in item and 'amount_usd' in item:
                            flattened_data.append({
                                'name': item['name'],
                                'amount_usd': item['amount_usd'],
                                'category': category
                            })
            chart_data = flattened_data

        if not isinstance(chart_data, list):
            raise ValueError(f"Expected list or dict data for bar chart, got {type(chart_data)}")

        # Sort and limit
        chart_data = sorted(chart_data, key=lambda x: x.get('amount_usd', 0), reverse=True)
        if max_items and len(chart_data) > max_items:
            chart_data = chart_data[:max_items]

        names = [item.get('name', '') for item in chart_data]
        values = [item.get('amount_usd', 0) for item in chart_data]

        if orientation == 'horizontal':
            names = names[::-1]
            values = values[::-1]

        if figsize is None:
            if orientation == 'horizontal':
                figsize = (12, max(8, len(names) * 0.6))
            else:
                figsize = (max(10, len(names) * 0.8), 10)

        # Create figure
        fig, ax = plt.subplots(figsize=figsize)

        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)

        # Create bars
        if orientation == 'horizontal':
            y_positions = np.arange(len(names))
            bars = ax.barh(y_positions, values, color=self.COLORS['primary'], height=0.6)

            for i, (bar, value) in enumerate(zip(bars, values)):
                if value >= 1000000:
                    value_text = f'${value/1000000:.2f}M'
                elif value >= 1000:
                    value_text = f'${value/1000:.1f}K'
                else:
                    value_text = f'${value:.2f}'

                ax.text(bar.get_width() + max(values) * 0.02, bar.get_y() + bar.get_height()/2,
                        value_text, va='center', ha='left',
                        color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

                ax.text(-max(values) * 0.02, bar.get_y() + bar.get_height()/2,
                        names[i], va='center', ha='right',
                        color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

            ax.set_xlim(-max(values) * 0.3, max(values) * 1.15)
            ax.set_ylim(-0.5, len(names) - 0.5)
        else:
            x_positions = np.arange(len(names))
            bars = ax.bar(x_positions, values, color=self.COLORS['primary'], width=0.6)

            for i, (bar, value) in enumerate(zip(bars, values)):
                if value >= 1000000:
                    value_text = f'${value/1000000:.2f}M'
                elif value >= 1000:
                    value_text = f'${value/1000:.1f}K'
                else:
                    value_text = f'${value:.2f}'

                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(values) * 0.02,
                        value_text, va='bottom', ha='center',
                        color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

                ax.text(bar.get_x() + bar.get_width()/2, -max(values) * 0.02,
                        names[i], va='top', ha='center', rotation=90,
                        color=self.COLORS['secondary'], fontweight='bold', fontsize=11)

            ax.set_ylim(-max(values) * 0.4, max(values) * 1.15)
            ax.set_xlim(-0.5, len(names) - 0.5)

        # Title positioning
        if orientation == 'horizontal':
            title_y = 1
            subtitle_y = 1
        else:
            title_y = 1
            subtitle_y = 1

        if subtitle:
            plt.figtext(0.00, title_y, title, fontsize=24, weight='bold',
                       color=self.COLORS['secondary'], transform=fig.transFigure)
            plt.figtext(0.00, subtitle_y, subtitle, fontsize=16,
                       color=self.COLORS['secondary'], transform=fig.transFigure)
        else:
            plt.figtext(0.02, title_y, title, fontsize=26, weight='bold',
                       color=self.COLORS['secondary'], transform=fig.transFigure)

        plt.figtext(0.02, 0.02, "Data source: Address screening analysis",
                   fontsize=8, color=self.COLORS['secondary'], transform=fig.transFigure)

        plt.tight_layout()

        # Save
        output_path = Path(file_location)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        plt.savefig(
            output_path,
            format='png',
            bbox_inches='tight',
            facecolor='white',
            edgecolor='none',
            transparent=False,
            dpi=300
        )

        plt.close(fig)
        print(f"Bar chart saved to: {output_path}")


# Create a module-level instance for easy access
chart = ChartModule()
