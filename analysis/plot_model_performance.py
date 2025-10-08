#!/usr/bin/env python3
"""
Plot Model Performance from Extracted Results.
Reads from saved JSON files and generates the main performance comparison plot.
"""

import matplotlib.pyplot as plt
import numpy as np
import json
from pathlib import Path

# Set up publication style
plt.style.use('default')
plt.rcParams.update({
    'font.size': 30,
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'axes.linewidth': 1.5,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'xtick.major.size': 8,
    'ytick.major.size': 12,
    'xtick.major.width': 1.5,
    'ytick.major.width': 1.5,
    'figure.dpi': 300
})

def load_results(results_file='analysis/extracted_results/model_performance_summary.json'):
    """Load extracted results from JSON file."""
    results_path = Path(results_file)

    if not results_path.exists():
        print(f"⚠️ Results file not found: {results_path}")
        print("Please run multi_model_performance_analyzer.py first to extract results.")
        return None

    with open(results_path, 'r') as f:
        return json.load(f)

def plot_performance(results_data, save_path=None):
    """Create the main performance comparison plot."""

    # Define the order of models for display
    model_order = [
        'GPT-5', 'Claude-Opus-4', 'Claude-Opus-4.1', 'Gemini-2.5-Pro',
        'GPT-4o', 'GPT-4.1', 'Claude-Sonnet-4', 'Gemini-2.5-Flash',
        'Qwen3-32B', 'Qwen3-14B', 'Qwen3-8B'
    ]

    # Extract data for plotting
    models = []
    acceptable_rates = []
    top_10_rates = []
    top_5_rates = []
    categories = []

    # Model category to color mapping
    category_colors = {
        'closed_reasoning': '#2E86AB',  # Blue for closed-source reasoning models
        'closed': '#A23B72',            # Purple for closed-source models
        'open': '#F18F01'               # Orange for open-source models
    }

    for model_key in model_order:
        if model_key in results_data:
            model_data = results_data[model_key]

            # Get display name
            display_name = model_data.get('display_name', model_key)

            # Handle placeholders - show as 0 values
            if model_data.get('placeholder', False):
                models.append(display_name)
                acceptable_rates.append(0)
                top_10_rates.append(0)
                top_5_rates.append(0)
                categories.append(model_data.get('category', 'open'))
            else:
                models.append(display_name)
                acceptable_rates.append(model_data.get('acceptable_rate', 0))
                top_10_rates.append(model_data.get('top_10_rate', 0))
                top_5_rates.append(model_data.get('top_5_rate', 0))
                categories.append(model_data.get('category', 'closed'))

    # Create color list based on categories
    colors = [category_colors.get(cat, '#808080') for cat in categories]

    # Create the plot
    fig, ax = plt.subplots(figsize=(15.5, 8))

    x = np.arange(len(models))
    width = 0.25  # Back to 3 bars

    # Create bars with different patterns - more transparent with white hatching
    bars1 = ax.bar(x - width, acceptable_rates, width, label='Acceptable Rate',
                   color='#2ECC71', alpha=0.8, hatch=None, edgecolor='#2ECC71', linewidth=1.5)  # Green, no pattern
    bars2 = ax.bar(x, top_10_rates, width, label='Top-10% Optimal Rate',
                   color=colors, alpha=0.8, hatch='\\\\\\', edgecolor='white', linewidth=1.5)  # Model colors, white diagonal
    bars3 = ax.bar(x + width, top_5_rates, width, label='Top-5% Optimal Rate',
                   color=colors, alpha=0.8, hatch='xxx', edgecolor='white', linewidth=1.5)  # Model colors, white cross-hatch

    # Customize the plot - NO TITLE
    ax.set_ylabel('Performance (%)', fontsize=18, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=15, ha='right', fontsize=12)

    # Create legend with grey bars and different patterns
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='gray', alpha=0.8, hatch=None, label='Acceptable Rate'),
        Patch(facecolor='gray', alpha=0.8, hatch='\\\\\\', label='Top-10% Optimal Rate'),
        Patch(facecolor='gray', alpha=0.8, hatch='xxx', label='Top-5% Optimal Rate')
    ]
    ax.legend(handles=legend_elements, fontsize=14, bbox_to_anchor=(0.98, 0.7), loc='right', framealpha=0.9)

    # Add grid for better readability
    ax.grid(True, alpha=0.3, axis='y')
    ax.set_axisbelow(True)

    # Set y-axis limits
    ax.set_ylim(0, 100)
    ax.tick_params(axis='both', which='major', labelsize=14)

    # Add value labels on bars
    def add_value_labels(bars, rates):
        for bar, rate in zip(bars, rates):
            if rate > 0:  # Only show labels for non-zero values
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                        f'{int(round(rate))}%', ha='center', va='bottom',
                        fontsize=8, fontweight='bold')
            else:
                # Add "N/A" for placeholder models
                ax.text(bar.get_x() + bar.get_width()/2., 2,
                        'N/A', ha='center', va='bottom',
                        fontsize=8, style='italic', color='gray')

    add_value_labels(bars1, acceptable_rates)
    add_value_labels(bars2, top_10_rates)
    add_value_labels(bars3, top_5_rates)

    # Add category separators
    category_boundaries = []
    current_category = categories[0]
    for i, cat in enumerate(categories[1:], 1):
        if cat != current_category:
            category_boundaries.append(i - 0.5)
            current_category = cat

    for boundary in category_boundaries:
        ax.axvline(x=boundary, color='gray', linestyle='--', alpha=0.3)

    plt.tight_layout(pad=3.0)

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"📊 Plot saved to: {save_path}")

    # plt.show()

    return fig, ax

def print_summary(results_data):
    """Print a summary of the results."""
    print("\n" + "="*60)
    print("MODEL PERFORMANCE SUMMARY")
    print("="*60)

    # Separate models by category
    closed_reasoning = []
    closed = []
    open_source = []

    for model_key, data in results_data.items():
        if not data.get('placeholder', False):
            category = data.get('category', 'unknown')
            if category == 'closed_reasoning':
                closed_reasoning.append(data)
            elif category == 'closed':
                closed.append(data)
            elif category == 'open':
                open_source.append(data)

    # Sort each category by acceptable rate
    closed_reasoning.sort(key=lambda x: x.get('acceptable_rate', 0), reverse=True)
    closed.sort(key=lambda x: x.get('acceptable_rate', 0), reverse=True)
    open_source.sort(key=lambda x: x.get('acceptable_rate', 0), reverse=True)

    print("\n🔵 Closed-Source Reasoning Models:")
    print("-" * 40)
    for model in closed_reasoning:
        print(f"{model['display_name']:20} | Accept: {model['acceptable_rate']:5.1f}% | "
              f"Top-5%: {model['top_5_rate']:5.1f}% | Top-10%: {model['top_10_rate']:5.1f}%")

    print("\n🟣 Closed-Source Models:")
    print("-" * 40)
    for model in closed:
        print(f"{model['display_name']:20} | Accept: {model['acceptable_rate']:5.1f}% | "
              f"Top-5%: {model['top_5_rate']:5.1f}% | Top-10%: {model['top_10_rate']:5.1f}%")

    if open_source:
        print("\n🟠 Open-Source Models:")
        print("-" * 40)
        for model in open_source:
            print(f"{model['display_name']:20} | Accept: {model['acceptable_rate']:5.1f}% | "
                  f"Top-5%: {model['top_5_rate']:5.1f}% | Top-10%: {model['top_10_rate']:5.1f}%")

    # Key insights
    print("\n" + "="*60)
    print("KEY INSIGHTS")
    print("="*60)

    # Find best performers
    all_models = closed_reasoning + closed + open_source
    if all_models:
        best_acceptable = max(all_models, key=lambda x: x.get('acceptable_rate', 0))
        best_optimal = max(all_models, key=lambda x: x.get('top_5_rate', 0))

        print(f"1. Best Feasibility: {best_acceptable['display_name']} ({best_acceptable['acceptable_rate']:.1f}%)")
        print(f"2. Best Optimization: {best_optimal['display_name']} (Top-5%: {best_optimal['top_5_rate']:.1f}%)")

        # Calculate average gap
        gaps = []
        for model in all_models:
            gap = model.get('acceptable_rate', 0) - model.get('top_5_rate', 0)
            gaps.append(gap)

        if gaps:
            avg_gap = sum(gaps) / len(gaps)
            print(f"3. Average Feasibility-Optimization Gap: {avg_gap:.1f} percentage points")

    print("\nℹ️ Models marked with 'N/A' are placeholders pending evaluation")

def main():
    """Main function to generate the plot."""
    import argparse

    parser = argparse.ArgumentParser(description='Plot model performance from extracted results')
    parser.add_argument('--results-file', type=str,
                        default='analysis/extracted_results/model_performance_summary.json',
                        help='Path to the results JSON file')
    parser.add_argument('--output', type=str,
                        default='analysis/model_performance_comparison.png',
                        help='Path to save the plot')
    parser.add_argument('--no-plot', action='store_true',
                        help='Skip plotting and only print summary')
    args = parser.parse_args()

    # Load results
    results = load_results(args.results_file)
    if not results:
        return

    # Print summary
    print_summary(results)

    # Generate plot
    if not args.no_plot:
        plot_performance(results, args.output)
        print(f"\n✅ Plot generation complete!")

    return results

if __name__ == "__main__":
    main()