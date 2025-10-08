#!/usr/bin/env python3
"""
Publication-quality plot of constraint count vs success rate for multiple models.
"""

import json
import os
import argparse
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from collections import defaultdict
from benchmark_analysis import load_task_order, analyze_conversations

def extract_constraint_success_data(subfolder_name):
    """Extract constraint count vs success data for a specific model."""
    results = analyze_conversations(subfolder_name, None)

    if not results or not results.get('constraints_vs_success'):
        return None

    # Group by constraint count
    constraint_data = results['constraints_vs_success']
    constraint_stats = defaultdict(lambda: {'total': 0, 'successful': 0})

    for constraint_count, is_successful, is_optimal, task_id in constraint_data:
        constraint_stats[constraint_count]['total'] += 1
        if is_successful:
            constraint_stats[constraint_count]['successful'] += 1

    # Convert to sorted lists
    constraint_counts = sorted(constraint_stats.keys())
    success_rates = []

    for count in constraint_counts:
        stats = constraint_stats[count]
        success_rate = (stats['successful'] / stats['total'] * 100) if stats['total'] > 0 else 0
        success_rates.append(success_rate)

    return constraint_counts, success_rates

def extract_constraint_success_data_both_modes(model_base_name):
    """Extract and aggregate constraint count vs success data from both hotel and itinerary modes."""
    # Collect stats from both modes
    all_stats = defaultdict(lambda: {'total': 0, 'successful': 0})

    # Process hotel mode
    hotel_folder = f"{model_base_name}_tools_full"
    if os.path.exists(f"conversations/{hotel_folder}"):
        print(f"  Processing hotel mode: {hotel_folder}")
        # Get raw data directly from analyze_conversations
        results = analyze_conversations(hotel_folder, None)
        if results and results.get('constraints_vs_success'):
            for c_count, is_successful, _, _ in results['constraints_vs_success']:
                all_stats[c_count]['total'] += 1
                if is_successful:
                    all_stats[c_count]['successful'] += 1
    else:
        print(f"  Warning: Hotel mode folder {hotel_folder} not found")

    # Process itinerary mode
    itinerary_folder = f"{model_base_name}_mode_itinerary_tools_full"
    if os.path.exists(f"conversations/{itinerary_folder}"):
        print(f"  Processing itinerary mode: {itinerary_folder}")
        # Get raw data directly from analyze_conversations
        results = analyze_conversations(itinerary_folder, None)
        if results and results.get('constraints_vs_success'):
            for c_count, is_successful, _, _ in results['constraints_vs_success']:
                all_stats[c_count]['total'] += 1
                if is_successful:
                    all_stats[c_count]['successful'] += 1
    else:
        print(f"  Warning: Itinerary mode folder {itinerary_folder} not found")

    # Convert aggregated stats to sorted lists
    if not all_stats:
        return None

    constraint_counts = sorted(all_stats.keys())
    success_rates = []

    for count in constraint_counts:
        stats = all_stats[count]
        success_rate = (stats['successful'] / stats['total'] * 100) if stats['total'] > 0 else 0
        success_rates.append(success_rate)
        print(f"    Constraint count {count}: {stats['successful']}/{stats['total']} = {success_rate:.1f}%")

    return constraint_counts, success_rates

def create_constraint_analysis_plot(model_base_names):
    """Create publication-ready constraint count vs success rate plot."""

    # Set up publication style (similar to test_time_compute_analysis.py)
    plt.style.use('default')
    plt.rcParams.update({
        'font.size': 16,
        'font.family': 'sans-serif',
        'font.sans-serif': ['Arial', 'DejaVu Sans'],
        'axes.linewidth': 1.5,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'xtick.major.size': 8,
        'ytick.major.size': 8,
        'xtick.major.width': 1.5,
        'ytick.major.width': 1.5,
        'figure.dpi': 300
    })

    # Model name mapping and colors (using base names)
    model_name_mapping = {
        "agent_claude-sonnet-4-20250514_user_gpt-5": "Claude Sonnet 4",
        "agent_claude-opus-4_user_gpt-5": "Claude Opus 4",
        "agent_gemini-2.5-flash_user_gpt-5": "Gemini 2.5 Flash",
        "agent_claude-opus-4-1-20250805_user_gpt-5": "Claude Opus 4.1",
        "agent_gemini-2.5-pro_user_gpt-5": "Gemini 2.5 Pro",
        "agent_gpt-4.1_user_gpt-5": "GPT-4.1",
        "agent_gpt-4o_user_gpt-5": "GPT-4o",
        "agent_gpt-5_user_gpt-5": "GPT-5"
    }
    
    colors = {
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF"
    }
    
    # Line styles for better differentiation
    line_styles = {
        "Claude Sonnet 4": '-',
        "Claude Opus 4": '-.',
        "Claude Opus 4.1": (0, (3, 1, 1, 1)),  # Custom dash pattern
        "Gemini 2.5 Flash": '--',
        "Gemini 2.5 Pro": (0, (5, 2)),  # Custom dash pattern
        "GPT-4.1": ':',
        "GPT-4o": (0, (1, 1)),  # Dotted
        "GPT-5": (0, (3, 2))  # Dash-dot pattern
    }
    
    fig, ax = plt.subplots(1, 1, figsize=(9, 6))

    # Process each model (now using base names and aggregating both modes)
    for model_base in model_base_names:
        print(f"Processing {model_base}...")
        data = extract_constraint_success_data_both_modes(model_base)

        if data is None:
            print(f"  No data found for {model_base}")
            continue

        constraint_counts, success_rates = data
        model_name = model_name_mapping.get(model_base, model_base)
        
        if not constraint_counts:
            print(f"  No constraint data for {model_name}")
            continue
        
        # Plot line with markers
        ax.plot(constraint_counts, success_rates, 
                marker='o', markersize=12, linewidth=2.5,
                color=colors.get(model_name, '#666666'),
                linestyle=line_styles.get(model_name, '-'),
                label=model_name, alpha=0.8)
        
        print(f"  Plotted {len(constraint_counts)} data points for {model_name}")
    
    # Customize plot
    ax.set_xlabel('Total Hard Constraint Count', fontsize=18, fontweight='bold')
    ax.set_ylabel('Acceptable Rate (%)', fontsize=18, fontweight='bold')
    # ax.set_title('Constraint Complexity vs Recommendation Rate', fontsize=20, fontweight='bold', pad=20)
    
    # Set integer x-axis ticks
    all_constraint_counts = set()
    for model_base in model_base_names:
        data = extract_constraint_success_data_both_modes(model_base)
        if data:
            counts, _ = data
            all_constraint_counts.update(counts)
    
    if all_constraint_counts:
        ax.set_xticks(sorted(all_constraint_counts))
    
    ax.set_ylim(0, 105)  # Give some margin above 100%
    ax.tick_params(axis='both', which='major', labelsize=14)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=12, loc='best', framealpha=0.9)
    
    plt.tight_layout(pad=3.0)
    return fig

def main():
    """Main function to create constraint analysis plot."""
    parser = argparse.ArgumentParser(
        description='Generate publication-quality constraint count vs success rate plot'
    )
    parser.add_argument('--output', type=str, default='constraint_count_analysis.pdf',
                       help='Output filename for the plot')
    
    args = parser.parse_args()
    
    # Change to correct directory
    os.chdir("/Users/sunnyqin/Desktop/utility_bench")
    
    # Define model base names to analyze (will process both hotel and itinerary modes)
    model_base_names = [
        "agent_claude-sonnet-4-20250514_user_gpt-5",
        "agent_claude-opus-4_user_gpt-5",
        "agent_gemini-2.5-flash_user_gpt-5",
        "agent_claude-opus-4-1-20250805_user_gpt-5",
        # "agent_gemini-2.5-pro_user_gpt-5",
        "agent_gpt-4.1_user_gpt-5",
        "agent_gpt-4o_user_gpt-5",  # Now also using gpt-5 user
        "agent_gpt-5_user_gpt-5"
    ]
    
    print("Creating constraint count vs success rate analysis plot...")
    print("Aggregating data from both hotel and itinerary modes for each model.")
    print("=" * 60)

    # Create plot
    fig = create_constraint_analysis_plot(model_base_names)
    
    # Save plot
    output_path = args.output
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"\nPlot saved as: {output_path}")
    

if __name__ == "__main__":
    main()