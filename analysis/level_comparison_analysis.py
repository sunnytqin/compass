#!/usr/bin/env python3
"""
Level Comparison Analysis Script
Compares performance across three levels of task complexity for multiple models:
- Level I: Hotel-only tasks
- Level II: Flight+Hotel tasks (t1)
- Level III: Complex tasks with permits (t2)
"""

import json
import os
import sys
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
import numpy as np
import argparse

def load_conversations(directory, task_filter=None):
    """Load conversation data from a directory with optional task ID filtering"""
    conversations = []

    if not os.path.exists(directory):
        print(f"⚠️ Directory not found: {directory}")
        return conversations

    for filename in os.listdir(directory):
        if not filename.endswith('.json'):
            continue

        # Apply task filter if provided
        if task_filter and task_filter not in filename:
            continue

        filepath = os.path.join(directory, filename)
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                conversations.append(data)
        except Exception as e:
            print(f"❌ Error loading {filename}: {e}")

    return conversations

def calculate_metrics(conversations):
    """Calculate acceptable rate and optimal rate for conversations"""
    total_tasks = len(conversations)
    successful_tasks = 0
    optimal_tasks = 0

    for conv in conversations:
        eval_result = conv.get('evaluation_result', {})

        # Check if task was successfully solved
        if eval_result.get('status') == 'success':
            successful_tasks += 1

            # Check if performance is in top 5% (optimal)
            performance = eval_result.get('performance', '')
            if performance in ['optimal', 'top_5_percent']:
                optimal_tasks += 1

    acceptable_rate = (successful_tasks / total_tasks * 100) if total_tasks > 0 else 0
    optimal_rate = (optimal_tasks / total_tasks * 100) if total_tasks > 0 else 0

    return {
        'total': total_tasks,
        'successful': successful_tasks,
        'optimal': optimal_tasks,
        'acceptable_rate': acceptable_rate,
        'optimal_rate': optimal_rate
    }

def load_all_models_data():
    """Load performance data for all models across three complexity levels"""
    # Closed-source model configurations
    closed_source_models = [
        "agent_claude-sonnet-4-20250514_user_gpt-5",
        "agent_claude-opus-4_user_gpt-5",
        "agent_gemini-2.5-flash_user_gpt-5",
        "agent_claude-opus-4-1-20250805_user_gpt-5",
        "agent_gpt-4.1_user_gpt-5",
        "agent_gpt-4o_user_gpt-5",
        "agent_gpt-5_user_gpt-5"
    ]

    # Open-source model configurations
    open_source_models = [
        "agent_Qwen3-8B_user_gpt-5",
        "agent_Qwen3-14B_user_gpt-5",
        "agent_Qwen3-32B_user_gpt-5"
    ]

    # Combine all models
    model_base_names = closed_source_models + open_source_models

    # Model name mapping
    model_name_mapping = {
        "agent_claude-sonnet-4-20250514_user_gpt-5": "Claude Sonnet 4",
        "agent_claude-opus-4_user_gpt-5": "Claude Opus 4",
        "agent_gemini-2.5-flash_user_gpt-5": "Gemini 2.5 Flash",
        "agent_claude-opus-4-1-20250805_user_gpt-5": "Claude Opus 4.1",
        "agent_gemini-2.5-pro_user_gpt-5": "Gemini 2.5 Pro",
        "agent_gpt-4.1_user_gpt-5": "GPT-4.1",
        "agent_gpt-4o_user_gpt-5": "GPT-4o",
        "agent_gpt-5_user_gpt-5": "GPT-5",
        "agent_Qwen3-8B_user_gpt-5": "Qwen3-8B",
        "agent_Qwen3-14B_user_gpt-5": "Qwen3-14B",
        "agent_Qwen3-32B_user_gpt-5": "Qwen3-32B"
    }

    # Model categories
    model_categories = {}
    for model in closed_source_models:
        model_categories[model_name_mapping.get(model, model)] = "closed"
    for model in open_source_models:
        model_categories[model_name_mapping.get(model, model)] = "open"

    base_dir = "conversations"
    all_model_data = {}
    closed_source_data = {}
    open_source_data = {}

    for model_base in model_base_names:
        model_name = model_name_mapping.get(model_base, model_base)
        print(f"Processing {model_name}...")

        # Level I: Hotel-only tasks
        level1_dir = os.path.join(base_dir, f"{model_base}_tools_full")
        level1_conversations = load_conversations(level1_dir)

        # Level II: Flight+Hotel tasks (t1)
        level2_dir = os.path.join(base_dir, f"{model_base}_mode_itinerary_tools_full")
        level2_conversations = load_conversations(level2_dir, task_filter='t1')

        # Level III: Complex tasks with permits (t2)
        level3_dir = os.path.join(base_dir, f"{model_base}_mode_itinerary_tools_full")
        level3_conversations = load_conversations(level3_dir, task_filter='t2')

        # Calculate metrics for each level
        level1_metrics = calculate_metrics(level1_conversations)
        level2_metrics = calculate_metrics(level2_conversations)
        level3_metrics = calculate_metrics(level3_conversations)

        # Store results
        model_data = {
            'level1': level1_metrics,
            'level2': level2_metrics,
            'level3': level3_metrics
        }

        all_model_data[model_name] = model_data

        # Categorize by model type
        if model_categories.get(model_name) == "closed":
            closed_source_data[model_name] = model_data
        else:
            open_source_data[model_name] = model_data

        print(f"  Level I: {level1_metrics['total']} tasks, {level1_metrics['acceptable_rate']:.1f}% acceptable")
        print(f"  Level II: {level2_metrics['total']} tasks, {level2_metrics['acceptable_rate']:.1f}% acceptable")
        print(f"  Level III: {level3_metrics['total']} tasks, {level3_metrics['acceptable_rate']:.1f}% acceptable")

    return all_model_data, closed_source_data, open_source_data

def main():
    """Main analysis function"""
    parser = argparse.ArgumentParser(
        description='Generate level comparison analysis for all models'
    )
    parser.add_argument('--output-acceptable', type=str, default='level_comparison_acceptable_rates.pdf',
                       help='Output filename for the acceptable rate plot')
    parser.add_argument('--output-optimal', type=str, default='level_comparison_optimal_rates.pdf',
                       help='Output filename for the optimal rate plot')
    parser.add_argument('--output-main-paper', type=str, default='main_paper_acceptable_rates.pdf',
                       help='Output filename for the main paper plot')

    args = parser.parse_args()

    # Change to correct directory
    os.chdir("/Users/sunnyqin/Desktop/utility_bench")

    print("=" * 70)
    print("LEVEL COMPARISON ANALYSIS - CLOSED vs OPEN SOURCE MODELS")
    print("=" * 70)

    # Load data for all models
    all_model_data, closed_source_data, open_source_data = load_all_models_data()

    if not all_model_data:
        print("❌ No model data found!")
        return

    # Create visualizations
    acceptable_output = f'analysis/{args.output_acceptable}'
    optimal_output = f'analysis/{args.output_optimal}'
    main_paper_output = f'analysis/{args.output_main_paper}'

    create_acceptable_rate_comparison(closed_source_data, open_source_data, acceptable_output)
    create_optimal_rate_comparison(closed_source_data, open_source_data, optimal_output)
    create_main_paper_optimal_plot(closed_source_data, open_source_data, main_paper_output)

    print(f"\n✅ Analysis complete!")
    print(f"   Acceptable rates plot: '{acceptable_output}'")
    print(f"   Optimal rates plot: '{optimal_output}'")
    print(f"   Main paper plot: '{main_paper_output}'")

def create_acceptable_rate_comparison(closed_source_data, open_source_data, output_path):
    """Create two-panel comparison showing acceptable rates for closed vs open source models"""

    # Set up publication style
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

    # Color scheme - keep existing for closed source, gradient for open source
    colors = {
        # Closed source - existing colors
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        # Open source - gradient colors
        "Qwen3-8B": "#4CAF50",
        "Qwen3-14B": "#2E7D32",
        "Qwen3-32B": "#1B5E20"
    }

    # Create figure with two horizontal subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5))

    # Prepare data
    closed_models = list(closed_source_data.keys())
    open_models = list(open_source_data.keys())
    levels = ['Level I', 'Level II', 'Level III']

    # Extract data for closed source models
    closed_acceptable_data = []
    for model in closed_models:
        data = closed_source_data[model]
        acceptable_rates = [
            data['level1']['acceptable_rate'],
            data['level2']['acceptable_rate'],
            data['level3']['acceptable_rate']
        ]
        closed_acceptable_data.append(acceptable_rates)

    # Extract data for open source models
    open_acceptable_data = []
    for model in open_models:
        data = open_source_data[model]
        acceptable_rates = [
            data['level1']['acceptable_rate'],
            data['level2']['acceptable_rate'],
            data['level3']['acceptable_rate']
        ]
        open_acceptable_data.append(acceptable_rates)

    # Line styles for better differentiation
    line_styles = {
        # Closed source
        "Claude Sonnet 4": '-',
        "Claude Opus 4": '-.',
        "Claude Opus 4.1": (0, (3, 1, 1, 1)),
        "Gemini 2.5 Flash": '--',
        "Gemini 2.5 Pro": (0, (5, 2)),
        "GPT-4.1": ':',
        "GPT-4o": (0, (1, 1)),
        "GPT-5": (0, (3, 2)),
        # Open source - all solid lines
        "Qwen3-8B": '-',
        "Qwen3-14B": '-',
        "Qwen3-32B": '-'
    }

    # X-axis positions
    x = np.arange(len(levels))

    # Plot closed source models (left panel)
    for model, rates in zip(closed_models, closed_acceptable_data):
        color = colors.get(model, '#666666')
        line_style = line_styles.get(model, '-')
        ax1.plot(x, rates, marker='s', markersize=12, linewidth=2.5,
                color=color, linestyle=line_style, label=model, alpha=0.8)

    # Plot background reference models (faint closed source models)
    reference_models = ['Claude Opus 4.1', 'GPT-4o', 'Gemini 2.5 Flash']
    reference_handles = []  # For legend
    for model in reference_models:
        if model in closed_source_data:
            data = closed_source_data[model]
            rates = [
                data['level1']['acceptable_rate'],
                data['level2']['acceptable_rate'],
                data['level3']['acceptable_rate']
            ]
            # Use original color but faint for background reference
            original_color = colors.get(model, '#666666')
            line = ax2.plot(x, rates, marker='s', markersize=10, linewidth=1.5,
                    color=original_color, linestyle='--', alpha=0.4, zorder=1,
                    label=f'{model} (ref)')
            reference_handles.append(line[0])

    # Plot open source models (right panel) with higher zorder to appear on top
    for model, rates in zip(open_models, open_acceptable_data):
        color = colors.get(model, '#666666')
        line_style = line_styles.get(model, '-')
        ax2.plot(x, rates, marker='s', markersize=12, linewidth=2.5,
                color=color, linestyle=line_style, label=model, alpha=0.8, zorder=2)

    # Customize left panel (Closed Source)
    ax1.set_ylabel('Acceptable Rate (%)', fontsize=18, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(levels, fontsize=18)
    ax1.set_ylim(0, 100)
    ax1.grid(True, alpha=0.3, axis='y', linestyle='--')
    ax1.tick_params(axis='y', labelsize=14)
    ax1.legend(loc='lower left', fontsize=12, framealpha=0.9, title='Closed Source Models', title_fontsize=13)

    # Customize right panel (Open Source)
    ax2.set_ylabel('Acceptable Rate (%)', fontsize=18, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(levels, fontsize=18)
    ax2.set_ylim(0, 100)
    ax2.grid(True, alpha=0.3, axis='y', linestyle='--')
    ax2.tick_params(axis='y', labelsize=14)
    # Create two legends - one for open source models, one for references
    first_legend = ax2.legend(handles=[ax2.lines[i] for i in range(len(reference_models), len(ax2.lines))],
                             labels=open_models,
                             loc='lower left', fontsize=12, framealpha=0.9,
                             title='Open Source Models', title_fontsize=13)
    ax2.add_artist(first_legend)

    # Add second legend for reference models
    ax2.legend(handles=reference_handles,
              loc='upper right', fontsize=10, framealpha=0.9,
              title='Reference (Closed Source)', title_fontsize=11)

    plt.tight_layout()

    # Save figure
    plt.savefig(output_path, dpi=300, bbox_inches='tight', format='pdf')
    plt.close()

def create_optimal_rate_comparison(closed_source_data, open_source_data, output_path):
    """Create two-panel comparison showing optimal rates for closed vs open source models"""

    # Set up publication style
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

    # Color scheme - keep existing for closed source, gradient for open source
    colors = {
        # Closed source - existing colors
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        # Open source - gradient colors
        "Qwen3-8B": "#4CAF50",
        "Qwen3-14B": "#2E7D32",
        "Qwen3-32B": "#1B5E20"
    }

    # Create figure with two horizontal subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5))

    # Prepare data
    closed_models = list(closed_source_data.keys())
    open_models = list(open_source_data.keys())
    levels = ['Level I', 'Level II', 'Level III']

    # Extract data for closed source models
    closed_optimal_data = []
    for model in closed_models:
        data = closed_source_data[model]
        optimal_rates = [
            data['level1']['optimal_rate'],
            data['level2']['optimal_rate'],
            data['level3']['optimal_rate']
        ]
        closed_optimal_data.append(optimal_rates)

    # Extract data for open source models
    open_optimal_data = []
    for model in open_models:
        data = open_source_data[model]
        optimal_rates = [
            data['level1']['optimal_rate'],
            data['level2']['optimal_rate'],
            data['level3']['optimal_rate']
        ]
        open_optimal_data.append(optimal_rates)

    # Line styles for better differentiation
    line_styles = {
        # Closed source
        "Claude Sonnet 4": '-',
        "Claude Opus 4": '-.',
        "Claude Opus 4.1": (0, (3, 1, 1, 1)),
        "Gemini 2.5 Flash": '--',
        "Gemini 2.5 Pro": (0, (5, 2)),
        "GPT-4.1": ':',
        "GPT-4o": (0, (1, 1)),
        "GPT-5": (0, (3, 2)),
        # Open source - all solid lines
        "Qwen3-8B": '-',
        "Qwen3-14B": '-',
        "Qwen3-32B": '-'
    }

    # X-axis positions
    x = np.arange(len(levels))

    # Plot closed source models (left panel)
    for model, rates in zip(closed_models, closed_optimal_data):
        color = colors.get(model, '#666666')
        line_style = line_styles.get(model, '-')
        ax1.plot(x, rates, marker='s', markersize=12, linewidth=2.5,
                color=color, linestyle=line_style, label=model, alpha=0.8)

    # Plot background reference models (faint closed source models)
    reference_models = ['Claude Opus 4.1', 'GPT-4o', 'Gemini 2.5 Flash']
    reference_handles = []  # For legend
    for model in reference_models:
        if model in closed_source_data:
            data = closed_source_data[model]
            rates = [
                data['level1']['optimal_rate'],
                data['level2']['optimal_rate'],
                data['level3']['optimal_rate']
            ]
            # Use original color but faint for background reference
            original_color = colors.get(model, '#666666')
            line = ax2.plot(x, rates, marker='o', markersize=10, linewidth=1.5,
                    color=original_color, linestyle='--', alpha=0.3, zorder=1,
                    label=f'{model} (ref)')
            reference_handles.append(line[0])

    # Plot open source models (right panel) with higher zorder to appear on top
    for model, rates in zip(open_models, open_optimal_data):
        color = colors.get(model, '#666666')
        line_style = line_styles.get(model, '-')
        ax2.plot(x, rates, marker='s', markersize=12, linewidth=2.5,
                color=color, linestyle=line_style, label=model, alpha=0.8, zorder=2)

    # Customize left panel (Closed Source)
    ax1.set_ylabel('Top-5% Optimal Rate (%)', fontsize=18, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(levels, fontsize=18)
    ax1.set_ylim(0, 100)
    ax1.grid(True, alpha=0.3, axis='y', linestyle='--')
    ax1.tick_params(axis='y', labelsize=14)
    ax1.legend(loc='upper right', fontsize=12, framealpha=0.9, title='Closed Source Models', title_fontsize=13)

    # Customize right panel (Open Source)
    ax2.set_ylabel('Top-5% Optimal Rate (%)', fontsize=18, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(levels, fontsize=18)
    ax2.set_ylim(0, 100)
    ax2.grid(True, alpha=0.3, axis='y', linestyle='--')
    ax2.tick_params(axis='y', labelsize=14)
    # Create two legends - one for open source models, one for references
    first_legend = ax2.legend(handles=[ax2.lines[i] for i in range(len(reference_models), len(ax2.lines))],
                             labels=open_models,
                             loc='upper right', fontsize=12, framealpha=0.9,
                             title='Open Source Models', title_fontsize=13)
    ax2.add_artist(first_legend)

    # Add second legend for reference models in top left
    ax2.legend(handles=reference_handles,
              loc='upper left', fontsize=10, framealpha=0.9,
              title='Reference (Closed Source)', title_fontsize=11)

    plt.tight_layout()

    # Save figure
    plt.savefig(output_path, dpi=300, bbox_inches='tight', format='pdf')
    plt.close()

def create_main_paper_optimal_plot(closed_source_data, open_source_data, output_path):
    """Create main paper plot showing open source models with closed source references (acceptable rates)"""

    # Set up publication style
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

    # Color scheme
    colors = {
        # Closed source - reference colors
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        # Open source - main colors
        "Qwen3-8B": "#4CAF50",
        "Qwen3-14B": "#2E7D32",
        "Qwen3-32B": "#1B5E20"
    }

    # Create single plot with space for legend on the right
    fig, ax = plt.subplots(1, 1, figsize=(8, 5))

    # Prepare data
    open_models = list(open_source_data.keys())
    levels = ['Level I', 'Level II', 'Level III']

    # Extract data for open source models (acceptable rates instead of optimal)
    open_acceptable_data = []
    for model in open_models:
        data = open_source_data[model]
        acceptable_rates = [
            data['level1']['acceptable_rate'],
            data['level2']['acceptable_rate'],
            data['level3']['acceptable_rate']
        ]
        open_acceptable_data.append(acceptable_rates)

    # Line styles
    line_styles = {
        # Closed source reference models - varied styles
        "Claude Opus 4.1": (0, (3, 1, 1, 1)),
        "Gemini 2.5 Flash": '--',
        "GPT-4o": (0, (1, 1)),
        "GPT-5": (0, (3, 2)),
        # Open source - all solid lines
        "Qwen3-8B": '-',
        "Qwen3-14B": '-',
        "Qwen3-32B": '-'
    }

    # X-axis positions
    x = np.arange(len(levels))

    # Plot closed source reference models (background, no transparency, bigger markers)
    reference_models = ['Claude Opus 4.1', 'GPT-4o', 'Gemini 2.5 Flash', 'GPT-5']
    reference_handles = []
    for model in reference_models:
        if model in closed_source_data:
            data = closed_source_data[model]
            rates = [
                data['level1']['acceptable_rate'],
                data['level2']['acceptable_rate'],
                data['level3']['acceptable_rate']
            ]
            color = colors.get(model, '#666666')
            line_style = line_styles.get(model, '--')
            line = ax.plot(x, rates, marker='o', markersize=10, linewidth=2.5,
                    color=color, linestyle=line_style, alpha=1.0, zorder=1,
                    label=model)
            reference_handles.append(line[0])

    # Plot open source models (foreground)
    for model, rates in zip(open_models, open_acceptable_data):
        color = colors.get(model, '#666666')
        line_style = line_styles.get(model, '-')
        ax.plot(x, rates, marker='s', markersize=12, linewidth=2.5,
                color=color, linestyle=line_style, label=model, alpha=0.8, zorder=2)

    # Customize plot
    ax.set_ylabel('Acceptable Rate (%)', fontsize=18, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(levels, fontsize=18)
    ax.set_ylim(0, 100)
    ax.grid(True, alpha=0.3, axis='y', linestyle='--')
    ax.tick_params(axis='y', labelsize=14)

    # Create vertical legends on the right side
    # Closed source legend at the top right
    closed_legend = ax.legend(handles=reference_handles,
                             labels=reference_models,
                             bbox_to_anchor=(1.02, 1),
                             loc='upper left',
                             ncol=1,
                             fontsize=11, framealpha=0.9,
                             title='Closed Source', title_fontsize=12)
    ax.add_artist(closed_legend)

    # Open source legend at the bottom right
    open_handles = [ax.lines[i] for i in range(len(reference_models), len(ax.lines))]
    ax.legend(handles=open_handles,
              labels=open_models,
              bbox_to_anchor=(1.02, 0.4),
              loc='upper left',
              ncol=1,
              fontsize=11, framealpha=0.9,
              title='Open Source', title_fontsize=12)

    # plt.tight_layout()

    # Save figure with extra space for legend
    plt.savefig(output_path, dpi=300, bbox_inches='tight', format='pdf', pad_inches=0.2)
    plt.close()

if __name__ == "__main__":
    main()