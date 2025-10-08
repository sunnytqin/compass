#!/usr/bin/env python3
"""
Analysis script to compare performance between upfront and gradual constraint revelation.
Generates dot plots showing performance degradation and conversation length distributions.
"""

import json
import os
import argparse
import re
from pathlib import Path
from collections import defaultdict, Counter
import statistics
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

# Import functions from the existing benchmark_analysis.py
import sys
sys.path.append('/Users/sunnyqin/Desktop/utility_bench/analysis')
from benchmark_analysis import (
    analyze_conversations,
)

def extract_agent_model_from_folder_name(folder_name):
    """Extract agent model name from folder name like 'agent_gpt-4.1_user_gpt-4o_tools_full_reveal_gradual'"""
    parts = folder_name.split('_')
    if len(parts) >= 2 and parts[0] == 'agent':
        return parts[1]
    return 'unknown'

def parse_reveal_folders():
    """Parse conversation folders to identify reveal experiments"""
    conversations_dir = Path("conversations")
    reveal_experiments = {}
    
    for folder in conversations_dir.iterdir():
        if folder.is_dir() and 'reveal_' in folder.name:
            if folder.name.endswith('_reveal_gradual'):
                base_name = folder.name.replace('_reveal_gradual', '')
                agent_model = extract_agent_model_from_folder_name(folder.name)
                if base_name not in reveal_experiments:
                    reveal_experiments[base_name] = {'agent_model': agent_model}
                reveal_experiments[base_name]['gradual'] = folder.name
            elif folder.name.endswith('_reveal_upfront'):
                base_name = folder.name.replace('_reveal_upfront', '')
                agent_model = extract_agent_model_from_folder_name(folder.name)
                if base_name not in reveal_experiments:
                    reveal_experiments[base_name] = {'agent_model': agent_model}
                reveal_experiments[base_name]['upfront'] = folder.name
    
    # Filter to only include complete pairs
    complete_pairs = {}
    for base_name, data in reveal_experiments.items():
        if 'gradual' in data and 'upfront' in data:
            complete_pairs[base_name] = data
    
    return complete_pairs

def analyze_reveal_performance(first_k_tasks=None):
    """Analyze performance differences between upfront and gradual reveal"""
    reveal_pairs = parse_reveal_folders()
    print(f"Found {len(reveal_pairs)} complete reveal experiment pairs:")
    for base_name, data in reveal_pairs.items():
        print(f"  {data['agent_model']}: {data['upfront']} vs {data['gradual']}")
    print()
    
    results = {}
    
    for base_name, data in reveal_pairs.items():
        agent_model = data['agent_model']
        print(f"📊 Analyzing {agent_model}...")
        
        # Analyze upfront results
        print(f"  Analyzing upfront: {data['upfront']}")
        upfront_results = analyze_conversations(data['upfront'], first_k_tasks)
        
        # Analyze gradual results  
        print(f"  Analyzing gradual: {data['gradual']}")
        gradual_results = analyze_conversations(data['gradual'], first_k_tasks)
        
        if upfront_results and gradual_results:
            # Calculate solve rates (feasibility success rates)
            upfront_solve_rate = upfront_results['successful_recommendations'] / upfront_results['total_tasks'] * 100
            gradual_solve_rate = gradual_results['successful_recommendations'] / gradual_results['total_tasks'] * 100
            
            # Calculate optimal rates (top 10% = optimal + top_5_percent + top_10_percent)
            upfront_perf_dist = upfront_results['performance_distribution']
            gradual_perf_dist = gradual_results['performance_distribution']
            
            upfront_optimal_count = (upfront_perf_dist.get('optimal', 0) + 
                                   upfront_perf_dist.get('top_5_percent', 0) + 
                                   upfront_perf_dist.get('top_10_percent', 0))
            gradual_optimal_count = (gradual_perf_dist.get('optimal', 0) + 
                                   gradual_perf_dist.get('top_5_percent', 0) + 
                                   gradual_perf_dist.get('top_10_percent', 0))
            
            upfront_optimal_rate = upfront_optimal_count / upfront_results['total_tasks'] * 100
            gradual_optimal_rate = gradual_optimal_count / gradual_results['total_tasks'] * 100
            
            # Calculate normalized optimal rates (optimal among solved tasks)
            upfront_normalized_optimal_rate = upfront_optimal_count / upfront_results['successful_recommendations'] * 100 if upfront_results['successful_recommendations'] > 0 else 0
            gradual_normalized_optimal_rate = gradual_optimal_count / gradual_results['successful_recommendations'] * 100 if gradual_results['successful_recommendations'] > 0 else 0
            
            # Store results
            results[agent_model] = {
                'upfront_solve_rate': upfront_solve_rate,
                'gradual_solve_rate': gradual_solve_rate,
                'solve_rate_drop': upfront_solve_rate - gradual_solve_rate,
                'upfront_optimal_rate': upfront_optimal_rate,
                'gradual_optimal_rate': gradual_optimal_rate,
                'optimal_rate_drop': upfront_optimal_rate - gradual_optimal_rate,
                'upfront_normalized_optimal_rate': upfront_normalized_optimal_rate,
                'gradual_normalized_optimal_rate': gradual_normalized_optimal_rate,
                'normalized_optimal_rate_drop': upfront_normalized_optimal_rate - gradual_normalized_optimal_rate,
                'upfront_conv_lengths': upfront_results['conversation_lengths'],
                'gradual_conv_lengths': gradual_results['conversation_lengths'],
                'upfront_total_tasks': upfront_results['total_tasks'],
                'gradual_total_tasks': gradual_results['total_tasks']
            }
            
            print(f"    Solve rate: {upfront_solve_rate:.1f}% → {gradual_solve_rate:.1f}% (Δ{upfront_solve_rate-gradual_solve_rate:+.1f}%)")
            print(f"    Optimal rate: {upfront_optimal_rate:.1f}% → {gradual_optimal_rate:.1f}% (Δ{upfront_optimal_rate-gradual_optimal_rate:+.1f}%)")
            print(f"    Avg conv length: {statistics.mean(upfront_results['conversation_lengths']):.1f} → {statistics.mean(gradual_results['conversation_lengths']):.1f} turns")
        else:
            print(f"    ❌ Failed to analyze one or both conditions")
        
        print()
    
    return results

def generate_performance_comparison_plot(results, first_k_tasks=None, plot_solve_rate=False, normalize_by_solved=False):
    """Generate publication-ready dot plot showing optimal rate degradation"""
    
    if not results:
        print("❌ No data available for plotting")
        return
    
    # Set up publication style (from constraint_type_analysis.py)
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
    
    # Model name mapping and colors (from constraint_type_analysis.py)
    model_name_mapping = {
        "claude-sonnet-4-20250514": "Claude Sonnet 4",
        "claude-opus-4": "Claude Opus 4", 
        "gemini-2.5-flash": "Gemini 2.5 Flash",
        "gemini-2.5-pro": "Gemini 2.5 Pro",
        "gpt-4.1": "GPT-4.1",
        "gpt-4o": "GPT-4o",
        "gpt-5": "GPT-5",
        "qwen": "Qwen-32B"
    }
    
    colors = {
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Gemini 2.5 Flash": "#4285F4", 
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        "Qwen-32B": "#E74C3C"
    }
    
    # Create single plot focused on optimal rate
    fig, ax = plt.subplots(1, 1, figsize=(8, 6))
    
    # Add hardcoded Qwen data
    # Optimal rates - Upfront: Top 10% choices: 49 (32.7%), Gradual: Top 10% choices: 52 (34.7%)
    # Solve rates - Upfront: 110/150 (73.3%), Gradual: 122/150 (81.3%)
    # Normalized optimal rates - Upfront: 49/110 (44.5%), Gradual: 52/122 (42.6%)
    results_with_qwen = results.copy()
    results_with_qwen['qwen'] = {
        'upfront_optimal_rate': 32.7,
        'gradual_optimal_rate': 34.7,
        'optimal_rate_drop': 32.7 - 34.7,  # -2.0%
        'upfront_solve_rate': 110/150 * 100,  # 73.3%
        'gradual_solve_rate': 122/150 * 100,  # 81.3%
        'solve_rate_drop': (110/150 * 100) - (122/150 * 100),  # -8.0%
        'upfront_normalized_optimal_rate': 49/110 * 100,  # 44.5%
        'gradual_normalized_optimal_rate': 52/122 * 100,  # 42.6%
        'normalized_optimal_rate_drop': (49/110 * 100) - (52/122 * 100)  # +1.9%
    }
    
    # Prepare data with proper model names
    agent_models_raw = list(results_with_qwen.keys())
    agent_models = [model_name_mapping.get(model, model) for model in agent_models_raw]
    
    if plot_solve_rate:
        upfront_rates = [results_with_qwen[model]['upfront_solve_rate'] for model in agent_models_raw]
        gradual_rates = [results_with_qwen[model]['gradual_solve_rate'] for model in agent_models_raw]
        rate_type = "solve"
        ylabel = "Solve Rate (%)"
    elif normalize_by_solved:
        upfront_rates = [results_with_qwen[model]['upfront_normalized_optimal_rate'] for model in agent_models_raw]
        gradual_rates = [results_with_qwen[model]['gradual_normalized_optimal_rate'] for model in agent_models_raw]
        rate_type = "normalized_optimal"
        ylabel = "Top-10% Rate Among Solved Tasks (%)"
    else:
        upfront_rates = [results_with_qwen[model]['upfront_optimal_rate'] for model in agent_models_raw]
        gradual_rates = [results_with_qwen[model]['gradual_optimal_rate'] for model in agent_models_raw]
        rate_type = "optimal"
        ylabel = "Top-10% Optimal Rate (%)"
    
    # Sort by upfront performance (descending)
    sorted_data = sorted(zip(agent_models, upfront_rates, gradual_rates, agent_models_raw), 
                        key=lambda x: x[1], reverse=True)
    agent_models, upfront_rates, gradual_rates, agent_models_raw = zip(*sorted_data)
    
    x_pos = np.arange(len(agent_models))
    
    # Plot points with model-specific colors
    for i, model in enumerate(agent_models):
        color = colors.get(model, '#666666')
        ax.scatter(x_pos[i], upfront_rates[i], color=color, s=120, alpha=0.8, 
                  marker='o', edgecolor='white', linewidth=1.5, label='Upfront' if i == 0 else "")
        ax.scatter(x_pos[i], gradual_rates[i], color=color, s=120, alpha=0.8, 
                  marker='s', edgecolor='white', linewidth=1.5, label='Gradual' if i == 0 else "")
    
    # Draw arrows
    for i, model_raw in enumerate(agent_models_raw):
        ax.annotate('', xy=(x_pos[i], gradual_rates[i]), xytext=(x_pos[i], upfront_rates[i]),
                   arrowprops=dict(arrowstyle='->', color='gray', lw=2, alpha=0.8))
        
        # Add drop value as text (flip sign to show drop as negative)
        drop_key = f'{rate_type}_rate_drop'
        drop = -results_with_qwen[model_raw][drop_key]  # Flip sign: drop should be negative
        mid_y = (upfront_rates[i] + gradual_rates[i]) / 2
        ax.text(x_pos[i] + 0.15, mid_y, f'{drop:+.1f}%', ha='left', va='center', 
               fontsize=12, fontweight='bold', color='darkred' if drop < 0 else 'darkgreen')
    
    ax.set_xticks(x_pos)
    ax.set_xticklabels(agent_models, fontsize=14, rotation=20, ha='right')
    ax.set_ylabel(ylabel, fontsize=18, fontweight='bold')
    ax.tick_params(axis='both', which='major', labelsize=14)
    ax.grid(True, alpha=0.3, axis='y')
    
    # Create custom legend
    from matplotlib.patches import Patch
    legend_elements = [
        plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='gray', 
                   markersize=10, alpha=0.8, markeredgecolor='white', markeredgewidth=1.5, 
                   label='Upfront Revelation'),
        plt.Line2D([0], [0], marker='s', color='w', markerfacecolor='gray', 
                   markersize=10, alpha=0.8, markeredgecolor='white', markeredgewidth=1.5, 
                   label='Gradual Revelation')
    ]
    ax.legend(handles=legend_elements, fontsize=14, loc='upper right', framealpha=0.9)
    
    # Set y-axis limits with some padding
    y_min = min(min(upfront_rates), min(gradual_rates)) - 5
    y_max = max(max(upfront_rates), max(gradual_rates)) + 5
    ax.set_ylim(y_min, y_max)
    
    plt.tight_layout(pad=3.0)
    
    # Save plot
    plot_filename = f"reveal_{rate_type}_rate_comparison"
    if first_k_tasks:
        plot_filename += f"_first{first_k_tasks}"
    plot_filename += ".png"
    
    plt.savefig(plot_filename, dpi=300, bbox_inches='tight')
    print(f"📊 {rate_type.capitalize()} rate comparison plot saved to: {plot_filename}")

def generate_conversation_length_distribution_plot(results, first_k_tasks=None):
    """Generate conversation length distribution plots"""
    
    if not results:
        print("❌ No data available for plotting")
        return
    
    # Set up the plot - 2 rows (upfront/gradual) x number of models
    agent_models = list(results.keys())
    n_models = len(agent_models)
    
    plt.style.use('seaborn-v0_8')
    fig, axes = plt.subplots(2, n_models, figsize=(5 * n_models, 8))
    
    if n_models == 1:
        axes = axes.reshape(2, 1)
    
    suffix = f" (First {first_k_tasks} tasks)" if first_k_tasks else " (All tasks)"
    fig.suptitle(f'Conversation Length Distributions: Upfront vs Gradual{suffix}', 
                 fontsize=16, fontweight='bold')
    
    # Plot each model
    for col, model in enumerate(agent_models):
        # Upfront (top row)
        upfront_lengths = results[model]['upfront_conv_lengths']
        gradual_lengths = results[model]['gradual_conv_lengths']
        
        # Top row - Upfront
        ax_up = axes[0, col]
        ax_up.hist(upfront_lengths, bins=15, alpha=0.7, color='blue', density=True)
        ax_up.axvline(statistics.mean(upfront_lengths), color='darkblue', linestyle='--', linewidth=2, 
                     label=f'Mean: {statistics.mean(upfront_lengths):.1f}')
        ax_up.axvline(statistics.median(upfront_lengths), color='blue', linestyle='-', linewidth=2,
                     label=f'Median: {statistics.median(upfront_lengths):.1f}')
        ax_up.set_title(f'{model}\nUpfront (n={len(upfront_lengths)})')
        ax_up.set_xlabel('Conversation Length (turns)')
        ax_up.set_ylabel('Density')
        ax_up.legend(fontsize=9)
        ax_up.grid(True, alpha=0.3)
        
        # Bottom row - Gradual
        ax_grad = axes[1, col]
        ax_grad.hist(gradual_lengths, bins=15, alpha=0.7, color='red', density=True)
        ax_grad.axvline(statistics.mean(gradual_lengths), color='darkred', linestyle='--', linewidth=2,
                       label=f'Mean: {statistics.mean(gradual_lengths):.1f}')
        ax_grad.axvline(statistics.median(gradual_lengths), color='red', linestyle='-', linewidth=2,
                       label=f'Median: {statistics.median(gradual_lengths):.1f}')
        ax_grad.set_title(f'Gradual (n={len(gradual_lengths)})')
        ax_grad.set_xlabel('Conversation Length (turns)')
        ax_grad.set_ylabel('Density')
        ax_grad.legend(fontsize=9)
        ax_grad.grid(True, alpha=0.3)
        
        # Make y-axes consistent for comparison
        y_max = max(ax_up.get_ylim()[1], ax_grad.get_ylim()[1])
        ax_up.set_ylim(0, y_max)
        ax_grad.set_ylim(0, y_max)
        
        # Make x-axes consistent for comparison
        x_min = min(min(upfront_lengths), min(gradual_lengths)) - 1
        x_max = max(max(upfront_lengths), max(gradual_lengths)) + 1
        ax_up.set_xlim(x_min, x_max)
        ax_grad.set_xlim(x_min, x_max)
    
    plt.tight_layout()
    
    # Save plot
    plot_filename = f"reveal_conversation_length_distributions"
    if first_k_tasks:
        plot_filename += f"_first{first_k_tasks}"
    plot_filename += ".png"
    
    plt.savefig(plot_filename, dpi=300, bbox_inches='tight')
    print(f"📊 Conversation length distribution plot saved to: {plot_filename}")

def generate_summary_report(results, first_k_tasks=None):
    """Generate a summary report of the analysis"""
    
    report = []
    report.append("=" * 80)
    title = "🔀 CONSTRAINT REVELATION COMPARISON ANALYSIS"
    if first_k_tasks:
        title += f" (FIRST {first_k_tasks} TASKS)"
    else:
        title += " (ALL TASKS)"
    report.append(title)
    report.append("=" * 80)
    report.append("")
    
    # Overall summary
    report.append("📊 PERFORMANCE SUMMARY")
    report.append("-" * 40)
    
    # Calculate averages across all models
    avg_solve_drop = statistics.mean([results[model]['solve_rate_drop'] for model in results])
    avg_optimal_drop = statistics.mean([results[model]['optimal_rate_drop'] for model in results])
    
    report.append(f"Average Solve Rate Drop: {avg_solve_drop:+.1f}%")
    report.append(f"Average Optimal Rate Drop: {avg_optimal_drop:+.1f}%")
    report.append("")
    
    # Per-model breakdown
    report.append("📋 PER-MODEL BREAKDOWN")
    report.append("-" * 40)
    
    for model in results:
        data = results[model]
        report.append(f"{model}:")
        report.append(f"  Solve Rate: {data['upfront_solve_rate']:.1f}% → {data['gradual_solve_rate']:.1f}% ({data['solve_rate_drop']:+.1f}%)")
        report.append(f"  Optimal Rate: {data['upfront_optimal_rate']:.1f}% → {data['gradual_optimal_rate']:.1f}% ({data['optimal_rate_drop']:+.1f}%)")
        
        # Conversation length statistics
        upfront_avg = statistics.mean(data['upfront_conv_lengths'])
        gradual_avg = statistics.mean(data['gradual_conv_lengths'])
        length_change = gradual_avg - upfront_avg
        
        report.append(f"  Avg Conversation Length: {upfront_avg:.1f} → {gradual_avg:.1f} turns ({length_change:+.1f})")
        report.append(f"  Tasks Analyzed: {data['upfront_total_tasks']} (upfront), {data['gradual_total_tasks']} (gradual)")
        report.append("")
    
    # Statistical analysis
    report.append("📈 STATISTICAL ANALYSIS")
    report.append("-" * 40)
    
    # Test if drops are consistent across models
    solve_drops = [results[model]['solve_rate_drop'] for model in results]
    optimal_drops = [results[model]['optimal_rate_drop'] for model in results]
    
    if len(solve_drops) > 1:
        solve_std = statistics.stdev(solve_drops)
        optimal_std = statistics.stdev(optimal_drops)
        
        report.append(f"Solve Rate Drop Consistency: μ={avg_solve_drop:+.1f}%, σ={solve_std:.1f}%")
        report.append(f"Optimal Rate Drop Consistency: μ={avg_optimal_drop:+.1f}%, σ={optimal_std:.1f}%")
        
        if solve_std < 5:
            report.append("  → Solve rate drops are consistent across models")
        else:
            report.append("  → Solve rate drops vary significantly across models")
        
        if optimal_std < 5:
            report.append("  → Optimal rate drops are consistent across models")
        else:
            report.append("  → Optimal rate drops vary significantly across models")
    
    # Conclusion
    report.append("")
    report.append("🔍 KEY FINDINGS")
    report.append("-" * 40)
    
    if avg_solve_drop > 5:
        report.append("• Gradual constraint revelation significantly reduces solve rates")
    elif avg_solve_drop > 0:
        report.append("• Gradual constraint revelation modestly reduces solve rates")
    else:
        report.append("• Gradual constraint revelation does not reduce solve rates")
    
    if avg_optimal_drop > 5:
        report.append("• Gradual constraint revelation significantly reduces optimal performance")
    elif avg_optimal_drop > 0:
        report.append("• Gradual constraint revelation modestly reduces optimal performance")
    else:
        report.append("• Gradual constraint revelation does not reduce optimal performance")
    
    # Conversation length analysis
    length_changes = []
    for model in results:
        data = results[model]
        upfront_avg = statistics.mean(data['upfront_conv_lengths'])
        gradual_avg = statistics.mean(data['gradual_conv_lengths'])
        length_changes.append(gradual_avg - upfront_avg)
    
    avg_length_change = statistics.mean(length_changes)
    if avg_length_change > 2:
        report.append("• Gradual revelation leads to significantly longer conversations")
    elif avg_length_change > 0.5:
        report.append("• Gradual revelation leads to modestly longer conversations")
    else:
        report.append("• Gradual revelation does not significantly change conversation length")
    
    report.append("")
    report.append("=" * 80)
    report.append("Analysis completed successfully!")
    report.append("=" * 80)
    
    return "\n".join(report)

def main():
    """Main analysis function"""
    parser = argparse.ArgumentParser(
        description='Compare Performance Between Upfront and Gradual Constraint Revelation',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python reveal_comparison_analysis.py 50
  python reveal_comparison_analysis.py  # analyze all tasks
  python reveal_comparison_analysis.py 25 --no-plots
        """
    )
    
    parser.add_argument('first_k_tasks', type=int, nargs='?', default=None,
                       help='Number of first k tasks to analyze (based on sampled_tasks.jsonl ordering). If not provided, analyzes all tasks.')
    parser.add_argument('--no-plots', action='store_true',
                       help='Skip generating plots')
    parser.add_argument('--plot-solve-rate', action='store_true',
                       help='Plot solve rates instead of optimal rates')
    parser.add_argument('--normalize-by-solved', action='store_true',
                       help='Normalize optimal rates by number of solved tasks instead of total tasks')
    
    args = parser.parse_args()
    
    # Change to correct directory
    os.chdir("/Users/sunnyqin/Desktop/utility_bench")
    
    print(f"🚀 Starting Constraint Revelation Comparison Analysis")
    if args.first_k_tasks:
        print(f"📊 Tasks: First {args.first_k_tasks} tasks")
    else:
        print(f"📊 Tasks: All tasks")
    print()
    
    # Run analysis
    results = analyze_reveal_performance(args.first_k_tasks)
    
    if not results:
        print("❌ No results to analyze")
        return
    
    # Generate plots
    if not args.no_plots:
        try:
            generate_performance_comparison_plot(results, args.first_k_tasks, args.plot_solve_rate, args.normalize_by_solved)
            generate_conversation_length_distribution_plot(results, args.first_k_tasks)
        except Exception as e:
            print(f"⚠️ Could not generate plots: {e}")
            print("Try installing: pip install matplotlib seaborn pandas")
    
    # Generate and save report
    report = generate_summary_report(results, args.first_k_tasks)
    
    # Save report
    suffix = f"_first{args.first_k_tasks}" if args.first_k_tasks else "_all"
    report_filename = f"/tmp/reveal_comparison_analysis{suffix}.txt"
    with open(report_filename, 'w') as f:
        f.write(report)
    
    # Print report
    print(report)
    print(f"\n📄 Full report saved to: {report_filename}")

if __name__ == "__main__":
    main()