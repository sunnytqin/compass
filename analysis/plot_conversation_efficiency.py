#!/usr/bin/env python3
"""
Plot Conversation Efficiency Analysis for TravelPlanner Utility Benchmark.
Visualizes conversation lengths, constraint revelation timing, and post-constraint efficiency.
"""

import json
import os
import sys
from pathlib import Path
from collections import defaultdict
import statistics
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from matplotlib.patches import Patch

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set up publication style (matching plot_model_performance.py)
plt.style.use('default')
plt.rcParams.update({
    'font.size': 40,
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'axes.linewidth': 2.0,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'xtick.major.size': 10,
    'ytick.major.size': 15,
    'xtick.major.width': 2.0,
    'ytick.major.width': 2.0,
    'figure.dpi': 300
})

def load_model_results(results_dir='analysis/extracted_results'):
    """Load all model performance results"""
    results_path = Path(results_dir)
    summary_file = results_path / 'model_performance_summary.json'

    if not summary_file.exists():
        print(f"❌ Results file not found: {summary_file}")
        print("Please run multi_model_performance_analyzer.py first")
        return None

    with open(summary_file, 'r') as f:
        return json.load(f)

def prepare_data_for_plotting(model_results):
    """Prepare data in format suitable for plotting"""
    plot_data = {
        'closed_reasoning': [],
        'closed': [],
        'open': []
    }

    for model_key, results in model_results.items():
        if results.get('placeholder', False):
            continue

        category = results['category']

        # Extract conversation efficiency metrics
        model_data = {
            'model': results['display_name'],
            'model_key': model_key,
            'solve_rate': results.get('acceptable_rate', 0),
            'optimal_rate': results.get('top_5_rate', 0),  # Use top_5_rate instead of optimal_rate
            'conversation_lengths': results.get('all_conversation_lengths', []),
            'constraint_revelation_turns': results.get('all_constraint_revelation_turns', []),
            'post_constraint_lengths': results.get('all_post_constraint_lengths', [])
        }

        # Calculate statistics if data available
        if model_data['conversation_lengths']:
            model_data['avg_conv_length'] = statistics.mean(model_data['conversation_lengths'])
            model_data['median_conv_length'] = statistics.median(model_data['conversation_lengths'])
        else:
            model_data['avg_conv_length'] = 0
            model_data['median_conv_length'] = 0

        if model_data['post_constraint_lengths']:
            model_data['avg_post_constraint'] = statistics.mean(model_data['post_constraint_lengths'])
            model_data['median_post_constraint'] = statistics.median(model_data['post_constraint_lengths'])
        else:
            model_data['avg_post_constraint'] = 0
            model_data['median_post_constraint'] = 0

        plot_data[category].append(model_data)

    # Sort by solve rate within each category
    for category in plot_data:
        plot_data[category].sort(key=lambda x: x['solve_rate'], reverse=True)

    return plot_data

def plot_conversation_length_distribution(plot_data, output_dir='analysis'):
    """Create box plots of conversation lengths by model"""
    fig, ax = plt.subplots(figsize=(14, 8))

    # Category colors matching constraint_revelation_timing
    category_colors = {
        'closed_reasoning': '#2E86AB',  # Blue
        'closed': '#A23B72',            # Purple
        'open': '#F18F01'               # Orange
    }

    # Combine and prepare data, sorted by category
    all_models = []

    # Define category order: thinking, closed, open
    category_order = ['closed_reasoning', 'closed', 'open']

    for category in category_order:
        if category in plot_data:
            models = plot_data[category]
            for model in models:
                if model['conversation_lengths']:
                    all_models.append({
                        'name': model['model'],
                        'category': category,
                        'conversation_lengths': model['conversation_lengths'],
                        'solve_rate': model['solve_rate']
                    })

    # Create box plot
    positions = range(len(all_models))
    bp = ax.boxplot([m['conversation_lengths'] for m in all_models],
                     positions=positions, patch_artist=True,
                     medianprops=dict(color='black', linewidth=2))

    # Color boxes by category
    for i, patch in enumerate(bp['boxes']):
        patch.set_facecolor(category_colors[all_models[i]['category']])
        patch.set_alpha(0.7)

    # Set labels with proper font sizes
    ax.set_xticks(positions)
    ax.set_xticklabels([m['name'] for m in all_models],
                       rotation=45, ha='right', fontsize=16)
    ax.set_ylabel('Conversation Length (turns)', fontsize=22, fontweight='bold')
    ax.set_title('Distribution of Conversation Lengths Across Models',
                fontsize=20, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='y')
    ax.tick_params(axis='y', labelsize=20)

    plt.tight_layout()

    # Save plot
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path / 'conversation_length_distribution.png', dpi=300, bbox_inches='tight')
    plt.savefig(output_path / 'conversation_length_distribution.pdf', bbox_inches='tight')
    print(f"💾 Saved conversation length distribution plot (PNG & PDF)")


def plot_post_constraint_vs_acceptable(plot_data, output_dir='analysis'):
    """Plot post-constraint length vs acceptable rate for main paper"""
    fig, ax = plt.subplots(figsize=(12, 8))

    # Category colors matching plot_model_performance.py
    category_colors = {
        'closed_reasoning': '#2E86AB',  # Blue
        'closed': '#A23B72',            # Purple
        'open': '#F18F01'               # Orange
    }

    # Category labels for legend
    category_labels = {
        'closed_reasoning': 'Think Models',
        'closed': 'Closed-Source',
        'open': 'Open-Source'
    }

    # Collect all points across categories for plotting and overlap detection
    all_x, all_y, all_labels, all_colors = [], [], [], []

    for category, models in plot_data.items():
        if not models:
            continue

        x = [m['avg_post_constraint'] for m in models if m['post_constraint_lengths']]
        y = [m['solve_rate'] for m in models if m['post_constraint_lengths']]  # This is acceptable rate
        labels = [m['model'] for m in models if m['post_constraint_lengths']]

        if x and y:
            ax.scatter(x, y,
                       label=category_labels.get(category, category),
                       color=category_colors.get(category, '#808080'),
                       s=300, alpha=0.8, edgecolor='white', linewidth=1.5)

            # Collect for overlap detection
            all_x.extend(x)
            all_y.extend(y)
            all_labels.extend(labels)
            all_colors.extend([category_colors.get(category, '#808080')] * len(x))

    # Custom label positioning for specific models only
    if all_x and all_y and all_labels:
        points = list(zip(all_x, all_y, all_labels))

        for xi, yi, label in points:
            if 'Claude Sonnet 4' in label:
                # Move Claude Sonnet 4 directly above (no horizontal shift)
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(0, -20), textcoords='offset points', alpha=0.7,
                          arrowprops=dict(arrowstyle='->', color='gray', lw=1, alpha=0.7))
            elif 'Claude Opus 4' in label and 'Claude Opus 4.1' not in label:
                # Move Claude Opus 4 slightly below
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(5, -15), textcoords='offset points', alpha=0.7,
                          arrowprops=dict(arrowstyle='->', color='gray', lw=1, alpha=0.7))
            else:
                # Default positioning for all other models
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(5, 5), textcoords='offset points', alpha=0.7)

    ax.set_xlabel('Average Turns After Full Information Revelation', fontsize=24, fontweight='bold')
    ax.set_ylabel('Acceptable Rate (%)', fontsize=28, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='both')
    ax.set_axisbelow(True)
    ax.legend(fontsize=20, loc='best', framealpha=0.9)
    ax.tick_params(axis='both', which='major', labelsize=20)

    plt.tight_layout()

    # Save plot
    output_path = Path(output_dir)
    plt.savefig(output_path / 'efficiency_vs_acceptable.png', dpi=300, bbox_inches='tight')
    plt.savefig(output_path / 'efficiency_vs_acceptable.pdf', bbox_inches='tight')
    print(f"💾 Saved efficiency vs acceptable rate plot (PNG & PDF)")

def plot_post_constraint_vs_optimal(plot_data, output_dir='analysis'):
    """Plot post-constraint length vs optimal rate for appendix"""
    fig, ax = plt.subplots(figsize=(12, 8))

    # Category colors matching plot_model_performance.py
    category_colors = {
        'closed_reasoning': '#2E86AB',  # Blue
        'closed': '#A23B72',            # Purple
        'open': '#F18F01'               # Orange
    }

    # Category labels for legend
    category_labels = {
        'closed_reasoning': 'Think Models',
        'closed': 'Closed-Source',
        'open': 'Open-Source'
    }

    # Collect all points across categories for plotting and overlap detection
    all_x, all_y, all_labels, all_colors = [], [], [], []

    for category, models in plot_data.items():
        if not models:
            continue

        x = [m['avg_post_constraint'] for m in models if m['post_constraint_lengths']]
        y = [m['optimal_rate'] for m in models if m['post_constraint_lengths']]
        labels = [m['model'] for m in models if m['post_constraint_lengths']]

        if x and y:
            ax.scatter(x, y,
                       label=category_labels.get(category, category),
                       color=category_colors.get(category, '#808080'),
                       s=300, alpha=0.8, edgecolor='white', linewidth=1.5)

            # Collect for overlap detection
            all_x.extend(x)
            all_y.extend(y)
            all_labels.extend(labels)
            all_colors.extend([category_colors.get(category, '#808080')] * len(x))

    # Custom label positioning for specific models only
    if all_x and all_y and all_labels:
        points = list(zip(all_x, all_y, all_labels))

        for xi, yi, label in points:
            if 'Claude Sonnet 4' in label:
                # Move Claude Sonnet 4 directly above (no horizontal shift)
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(0, -20), textcoords='offset points', alpha=0.7,
                          arrowprops=dict(arrowstyle='->', color='gray', lw=1, alpha=0.7))
            elif 'Claude Opus 4' in label and 'Claude Opus 4.1' not in label:
                # Move Claude Opus 4 slightly below
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(5, -15), textcoords='offset points', alpha=0.7,
                          arrowprops=dict(arrowstyle='->', color='gray', lw=1, alpha=0.7))
            else:
                # Default positioning for all other models
                ax.annotate(label, (xi, yi), fontsize=20,
                          xytext=(5, 5), textcoords='offset points', alpha=0.7)

    ax.set_xlabel('Average Turns After Full Information Revelation', fontsize=24, fontweight='bold')
    ax.set_ylabel('Top-5% Optimal Rate (%)', fontsize=28, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='both')
    ax.set_axisbelow(True)
    ax.legend(fontsize=20, loc='best', framealpha=0.9)
    ax.tick_params(axis='both', which='major', labelsize=20)

    plt.tight_layout()

    # Save plot
    output_path = Path(output_dir)
    plt.savefig(output_path / 'efficiency_vs_optimal.png', dpi=300, bbox_inches='tight')
    plt.savefig(output_path / 'efficiency_vs_optimal.pdf', bbox_inches='tight')
    print(f"💾 Saved efficiency vs top-5% rate plot (PNG & PDF)")

def plot_constraint_revelation_timing(plot_data, output_dir='analysis'):
    """Visualize when constraints are fully revealed in conversations"""
    fig, ax = plt.subplots(figsize=(14, 8))

    # Combine and prepare data, sorted by category
    all_models = []

    # Define category order: thinking, closed, open
    category_order = ['closed_reasoning', 'closed', 'open']

    for category in category_order:
        if category in plot_data:
            models = plot_data[category]
            for model in models:
                if model['constraint_revelation_turns']:
                    all_models.append({
                        'name': model['model'],
                        'category': category,
                        'revelation_turns': model['constraint_revelation_turns'],
                        'solve_rate': model['solve_rate']
                    })

    # Create violin plot
    positions = range(len(all_models))
    violins = ax.violinplot([m['revelation_turns'] for m in all_models],
                           positions=positions, widths=0.7,
                           showmeans=True, showmedians=True)

    # Color violins by category
    category_colors = {
        'closed_reasoning': '#2E86AB',
        'closed': '#A23B72',
        'open': '#F18F01'
    }

    for i, pc in enumerate(violins['bodies']):
        pc.set_facecolor(category_colors[all_models[i]['category']])
        pc.set_alpha(0.7)

    # Set labels with proper font sizes
    ax.set_xticks(positions)
    ax.set_xticklabels([m['name'] for m in all_models],
                       rotation=45, ha='right', fontsize=16)
    ax.set_ylabel('Constraint Full Revelation Turn', fontsize=22, fontweight='bold')
    ax.set_title('Distribution of Constraint Revelation Timing Across Models',
                fontsize=20, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='y')
    ax.tick_params(axis='y', labelsize=20)

    # Add legend with larger font
    legend_elements = [Patch(facecolor=color, label=label, alpha=0.7)
                      for label, color in {
                          'Think Models': '#2E86AB',
                          'Closed-Source': '#A23B72',
                          'Open-Source': '#F18F01'
                      }.items()]
    ax.legend(handles=legend_elements, loc='upper left', fontsize=18)

    plt.tight_layout()

    # Save plot
    output_path = Path(output_dir)
    plt.savefig(output_path / 'constraint_revelation_timing.png', dpi=300, bbox_inches='tight')
    plt.savefig(output_path / 'constraint_revelation_timing.pdf', bbox_inches='tight')
    print(f"💾 Saved constraint revelation timing plot (PNG & PDF)")

def generate_efficiency_report(plot_data):
    """Generate text report of conversation efficiency metrics"""
    report = []
    report.append("=" * 60)
    report.append("CONVERSATION EFFICIENCY ANALYSIS REPORT")
    report.append("=" * 60)

    # Overall statistics
    all_conv_lengths = []
    all_post_constraint = []

    for category, models in plot_data.items():
        for model in models:
            all_conv_lengths.extend(model.get('conversation_lengths', []))
            all_post_constraint.extend(model.get('post_constraint_lengths', []))

    if all_conv_lengths:
        report.append("\n📊 OVERALL STATISTICS")
        report.append(f"Total conversations analyzed: {len(all_conv_lengths)}")
        report.append(f"Average conversation length: {statistics.mean(all_conv_lengths):.1f} turns")
        report.append(f"Median conversation length: {statistics.median(all_conv_lengths):.0f} turns")
        report.append(f"Range: {min(all_conv_lengths)}-{max(all_conv_lengths)} turns")

    if all_post_constraint:
        report.append(f"\nPost-constraint conversation statistics:")
        report.append(f"Average post-constraint length: {statistics.mean(all_post_constraint):.1f} turns")
        report.append(f"Median post-constraint length: {statistics.median(all_post_constraint):.0f} turns")
        report.append(f"Minimum: {min(all_post_constraint)} turns")
        report.append(f"Maximum: {max(all_post_constraint)} turns")

    # Category-wise analysis
    category_names = {
        'closed_reasoning': 'Think Models',
        'closed': 'Closed-Source Models',
        'open': 'Open-Source Models'
    }

    for category, models in plot_data.items():
        if not models:
            continue

        report.append(f"\n{'='*40}")
        report.append(f"{category_names[category]}")
        report.append(f"{'='*40}")

        # Sort by efficiency (avg conversation length)
        models.sort(key=lambda x: x.get('avg_conv_length', float('inf')))

        for model in models:
            report.append(f"\n{model['model']}:")
            report.append(f"  Solve Rate: {model['solve_rate']:.1f}%")
            report.append(f"  Optimal Rate: {model['optimal_rate']:.1f}%")

            if model['conversation_lengths']:
                report.append(f"  Avg Conversation Length: {model['avg_conv_length']:.1f} turns")
                report.append(f"  Median: {model['median_conv_length']:.0f} turns")

            if model['post_constraint_lengths']:
                report.append(f"  Avg Post-Constraint: {model['avg_post_constraint']:.1f} turns")
                report.append(f"  Median Post-Constraint: {model['median_post_constraint']:.0f} turns")

                # Calculate efficiency ratio
                if model['avg_conv_length'] > 0:
                    efficiency_ratio = model['avg_post_constraint'] / model['avg_conv_length'] * 100
                    report.append(f"  Post-constraint ratio: {efficiency_ratio:.1f}% of conversation")

    # Find most efficient models
    report.append("\n" + "="*40)
    report.append("TOP PERFORMERS BY EFFICIENCY")
    report.append("="*40)

    # Combine all models
    all_models_list = []
    for category, models in plot_data.items():
        all_models_list.extend(models)

    # Most efficient overall (shortest conversations with high solve rate)
    efficient_models = [m for m in all_models_list if m['solve_rate'] >= 70 and m['conversation_lengths']]
    if efficient_models:
        efficient_models.sort(key=lambda x: x['avg_conv_length'])
        report.append("\n🏆 Most Efficient (>70% solve rate, shortest conversations):")
        for i, model in enumerate(efficient_models[:3], 1):
            report.append(f"{i}. {model['model']}: {model['avg_conv_length']:.1f} turns, "
                        f"{model['solve_rate']:.1f}% solve rate")

    # Fastest post-constraint completion
    post_constraint_models = [m for m in all_models_list if m['post_constraint_lengths']]
    if post_constraint_models:
        post_constraint_models.sort(key=lambda x: x['avg_post_constraint'])
        report.append("\n⚡ Fastest Post-Constraint Completion:")
        for i, model in enumerate(post_constraint_models[:3], 1):
            report.append(f"{i}. {model['model']}: {model['avg_post_constraint']:.1f} turns after revelation")

    return "\n".join(report)

def main():
    """Main function to generate all efficiency plots and analysis"""
    import argparse

    parser = argparse.ArgumentParser(description='Plot conversation efficiency analysis')
    parser.add_argument('--results-dir', default='analysis/extracted_results',
                       help='Directory containing extracted results')
    parser.add_argument('--output-dir', default='analysis',
                       help='Directory to save plots')
    parser.add_argument('--no-plots', action='store_true',
                       help='Skip plot generation, only generate report')
    args = parser.parse_args()

    # Load model results
    print("📊 Loading model performance results...")
    model_results = load_model_results(args.results_dir)

    if not model_results:
        print("❌ No results found. Please run multi_model_performance_analyzer.py first")
        return

    # Prepare data for plotting
    print("📈 Preparing data for analysis...")
    plot_data = prepare_data_for_plotting(model_results)

    # Generate plots
    if not args.no_plots:
        print("\n🎨 Generating efficiency plots...")
        plot_conversation_length_distribution(plot_data, args.output_dir)
        plot_post_constraint_vs_acceptable(plot_data, args.output_dir)
        plot_post_constraint_vs_optimal(plot_data, args.output_dir)
        plot_constraint_revelation_timing(plot_data, args.output_dir)

    # Generate text report
    print("\n📝 Generating efficiency report...")
    report = generate_efficiency_report(plot_data)

    # Save report
    report_path = Path(args.output_dir) / 'conversation_efficiency_report.txt'
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, 'w') as f:
        f.write(report)
    print(f"💾 Saved report to: {report_path}")

    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(report)

    print("\n✅ Conversation efficiency analysis complete!")
    print(f"📁 Results saved to: {args.output_dir}/")

if __name__ == "__main__":
    main()