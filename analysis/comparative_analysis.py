#!/usr/bin/env python3
"""
Comparative Analysis Script for TravelPlanner Utility Benchmark
Compares different experimental settings with multi-panel visualizations.
"""

import json
import os
import sqlite3
from pathlib import Path
from collections import defaultdict, Counter
import statistics
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
import re

# Import utility functions from benchmark_analysis.py
from analysis.benchmark_analysis import (
    load_valid_configs, 
    load_task_feasibility_sets, 
    load_task_order,
    validate_package_id,
    analyze_failure_category
)

def load_conversations_from_folder(subfolder_name, first_k_tasks=None):
    """Load conversation data from a specific subfolder"""
    task_order, task_metadata = load_task_order()
    
    if first_k_tasks:
        task_order = task_order[:first_k_tasks]
    
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        print(f"❌ Subfolder '{subfolder_name}' not found!")
        return [], {}
    
    conversations = []
    valid_configs = load_valid_configs()
    task_feasibility = load_task_feasibility_sets()
    
    for task_id in task_order:
        conv_files = list(conversations_dir.glob(f"conversation_task_{task_id}_*.json"))
        
        if not conv_files:
            continue
            
        conv_file = conv_files[0]  # Use first if multiple
        
        try:
            with open(conv_file, 'r') as f:
                data = json.load(f)
            
            # Calculate conversation length (user + assistant messages)
            conv_length = len([msg for msg in data.get('conversation_history', []) 
                             if msg.get('role') in ['user', 'assistant']])
            
            # Determine if successful and optimal
            eval_result = data.get('evaluation_result')
            is_successful = eval_result and eval_result.get('status') == 'success'
            
            # Check if optimal (top 10%: optimal, top_5_percent, or top_10_percent)
            performance = eval_result.get('performance', 'unknown') if eval_result else 'failed'
            is_optimal = performance in ['optimal', 'top_5_percent', 'top_10_percent']
            
            # Check if feasible (has valid recommendation in feasible set)
            is_feasible = False
            if is_successful:
                is_feasible = True
            else:
                # Check if has feasible recommendation even if failed overall
                last_recommendation = data.get('last_recommendation')
                if last_recommendation:
                    package_ids = last_recommendation.get('arguments', {}).get('package_ids', [])
                    task_feasible_packages = task_feasibility.get(task_id, set())
                    
                    for pkg_id in package_ids:
                        is_valid, _ = validate_package_id(pkg_id)
                        if is_valid and pkg_id in task_feasible_packages:
                            is_feasible = True
                            break
            
            conversations.append({
                'task_id': task_id,
                'conversation_length': conv_length,
                'is_successful': is_successful,
                'is_feasible': is_feasible,
                'is_optimal': is_optimal,
                'performance': performance,
                'setting': subfolder_name
            })
            
        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            continue
    
    return conversations, task_metadata

def analyze_turn_distributions(conversations_by_setting):
    """Analyze conversation turn distributions for each setting"""
    turn_data = {}
    
    for setting, conversations in conversations_by_setting.items():
        lengths = [conv['conversation_length'] for conv in conversations]
        
        if lengths:
            turn_data[setting] = {
                'lengths': lengths,
                'mean': statistics.mean(lengths),
                'median': statistics.median(lengths),
                'std': statistics.stdev(lengths) if len(lengths) > 1 else 0,
                'min': min(lengths),
                'max': max(lengths)
            }
        else:
            turn_data[setting] = {
                'lengths': [],
                'mean': 0, 'median': 0, 'std': 0, 'min': 0, 'max': 0
            }
    
    return turn_data

def analyze_success_rates(conversations_by_setting):
    """Analyze feasibility and optimal rates for each setting"""
    success_data = {}
    
    for setting, conversations in conversations_by_setting.items():
        total_tasks = len(conversations)
        
        if total_tasks > 0:
            feasible_count = sum(1 for conv in conversations if conv['is_feasible'])
            optimal_count = sum(1 for conv in conversations if conv['is_optimal'])
            
            feasibility_rate = feasible_count / total_tasks * 100
            optimal_rate = optimal_count / total_tasks * 100
            
            success_data[setting] = {
                'total_tasks': total_tasks,
                'feasible_count': feasible_count,
                'optimal_count': optimal_count,
                'feasibility_rate': feasibility_rate,
                'optimal_rate': optimal_rate
            }
        else:
            success_data[setting] = {
                'total_tasks': 0,
                'feasible_count': 0,
                'optimal_count': 0,
                'feasibility_rate': 0,
                'optimal_rate': 0
            }
    
    return success_data

def create_comparative_plots(conversations_by_setting, save_filename="comparative_analysis_tools.png"):
    """Create multi-panel comparative plots"""
    
    # Set up plotting style
    plt.style.use('seaborn-v0_8')
    fig = plt.figure(figsize=(16, 10))
    
    # Create a 3x2 grid: left column for 3 stacked histograms, right column for success rates
    gs = fig.add_gridspec(3, 2, width_ratios=[1, 1], height_ratios=[1, 1, 1])
    
    # Get data for both panels
    turn_data = analyze_turn_distributions(conversations_by_setting)
    success_data = analyze_success_rates(conversations_by_setting)
    
    # Define consistent colors for settings
    colors = {
        'agent_gpt-4o_user_gpt-4o': '#1f77b4',
        'agent_gpt-4o_user_gpt-4o_tools_calls_only': '#ff7f0e', 
        'agent_gpt-4o_user_gpt-4o_tools_full': '#2ca02c'
    }
    
    # Clean labels for display
    clean_labels = {
        'agent_gpt-4o_user_gpt-4o': 'Baseline',
        'agent_gpt-4o_user_gpt-4o_tools_calls_only': 'Tools Calls Only',
        'agent_gpt-4o_user_gpt-4o_tools_full': 'Tools Full'
    }
    
    # Left Panel: Three Vertically Stacked Histograms
    settings = list(conversations_by_setting.keys())
    
    # Calculate common bins for all histograms
    all_lengths = []
    for setting in settings:
        lengths = turn_data[setting]['lengths']
        all_lengths.extend(lengths)
    
    if all_lengths:
        bins = np.arange(min(all_lengths), max(all_lengths) + 2) - 0.5
        
        # Create three stacked histogram subplots
        hist_axes = []
        for i, setting in enumerate(settings):
            ax = fig.add_subplot(gs[i, 0])
            hist_axes.append(ax)
            
            lengths = turn_data[setting]['lengths']
            clean_name = clean_labels.get(setting, setting)
            color = colors.get(setting, '#333333')
            
            if lengths:
                ax.hist(lengths, bins=bins, alpha=0.7, color=color, density=True, edgecolor='black', linewidth=0.5)
                
                # Add statistics text
                data = turn_data[setting]
                stats_text = f"μ={data['mean']:.1f}, σ={data['std']:.1f}, n={len(lengths)}"
                ax.text(0.98, 0.95, stats_text, transform=ax.transAxes, 
                       fontsize=9, verticalalignment='top', horizontalalignment='right',
                       bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
            
            ax.set_ylabel('Density')
            ax.set_title(f'{clean_name}', fontweight='bold')
            ax.grid(True, alpha=0.3)
            
            # Only show x-label on bottom subplot
            if i == len(settings) - 1:
                ax.set_xlabel('Number of Conversation Turns')
            else:
                ax.set_xticklabels([])
        
        # Align y-axis limits across all histograms for comparison
        if hist_axes:
            max_ylim = max(ax.get_ylim()[1] for ax in hist_axes)
            for ax in hist_axes:
                ax.set_ylim(0, max_ylim)
    
    # Right Panel: Success Rates (spans all three rows)
    ax2 = fig.add_subplot(gs[:, 1])
    
    settings = list(conversations_by_setting.keys())
    n_settings = len(settings)
    
    if n_settings > 0:
        x = np.arange(n_settings)
        width = 0.35
        
        feasibility_rates = [success_data[setting]['feasibility_rate'] for setting in settings]
        optimal_rates = [success_data[setting]['optimal_rate'] for setting in settings]
        
        bars1 = ax2.bar(x - width/2, feasibility_rates, width, 
                       label='Feasibility Rate', alpha=0.8, color='lightgreen')
        bars2 = ax2.bar(x + width/2, optimal_rates, width,
                       label='Optimal Rate (Top 10%)', alpha=0.8, color='gold')
        
        # Add horizontal reference lines for baseline levels
        baseline_setting = 'agent_gpt-4o_user_gpt-4o'
        if baseline_setting in success_data:
            baseline_feasibility = success_data[baseline_setting]['feasibility_rate']
            baseline_optimal = success_data[baseline_setting]['optimal_rate']
            
            # Add horizontal lines
            ax2.axhline(y=baseline_feasibility, color='lightgreen', linestyle='--', linewidth=2, alpha=0.8,
                       label=f'Baseline Feasibility ({baseline_feasibility:.1f}%)')
            ax2.axhline(y=baseline_optimal, color='gold', linestyle='--', linewidth=2, alpha=0.8,
                       label=f'Baseline Optimal ({baseline_optimal:.1f}%)')
        
        # Add value labels on bars
        for i, (bar1, bar2, feas_rate, opt_rate) in enumerate(zip(bars1, bars2, feasibility_rates, optimal_rates)):
            # Feasibility rate label
            ax2.text(bar1.get_x() + bar1.get_width()/2., bar1.get_height() + 1,
                    f'{feas_rate:.1f}%', ha='center', va='bottom', fontsize=10, fontweight='bold')
            # Optimal rate label  
            ax2.text(bar2.get_x() + bar2.get_width()/2., bar2.get_height() + 1,
                    f'{opt_rate:.1f}%', ha='center', va='bottom', fontsize=10, fontweight='bold')
            
            # Add task count below setting name
            total_tasks = success_data[settings[i]]['total_tasks']
            ax2.text(i, -8, f'(n={total_tasks})', ha='center', va='top', fontsize=9, 
                    style='italic', color='gray')
        
        # Format x-axis
        clean_setting_labels = [clean_labels.get(setting, setting) for setting in settings]
        ax2.set_xticks(x)
        ax2.set_xticklabels(clean_setting_labels, fontsize=10)
        ax2.set_ylabel('Success Rate (%)')
        ax2.set_title('Feasibility and Optimal Rates by Setting')
        ax2.legend(loc='upper right', fontsize=9)
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.set_ylim(0, max(max(feasibility_rates), max(optimal_rates)) + 15)
    
    plt.tight_layout()
    
    # Save plot
    plt.savefig(save_filename, dpi=300, bbox_inches='tight')
    print(f"📊 Comparative analysis plots saved to: {save_filename}")
    plt.show()
    
    return turn_data, success_data

def print_comparative_summary(conversations_by_setting, turn_data, success_data):
    """Print a summary of the comparative analysis"""
    
    print("\n" + "="*80)
    print("🔍 COMPARATIVE ANALYSIS SUMMARY")
    print("="*80)
    
    clean_labels = {
        'agent_gpt-4o_user_gpt-4o': 'Baseline',
        'agent_gpt-4o_user_gpt-4o_tools_calls_only': 'Tools Calls Only',
        'agent_gpt-4o_user_gpt-4o_tools_full': 'Tools Full'
    }
    
    for setting in conversations_by_setting.keys():
        clean_name = clean_labels.get(setting, setting)
        print(f"\n📊 {clean_name} ({setting}):")
        print("-" * 50)
        
        # Turn statistics
        turn_stats = turn_data[setting]
        print(f"Conversation Turns: μ={turn_stats['mean']:.1f}, σ={turn_stats['std']:.1f}, "
              f"range=[{turn_stats['min']}-{turn_stats['max']}]")
        
        # Success statistics
        success_stats = success_data[setting]
        print(f"Tasks Analyzed: {success_stats['total_tasks']}")
        print(f"Feasibility Rate: {success_stats['feasible_count']}/{success_stats['total_tasks']} "
              f"({success_stats['feasibility_rate']:.1f}%)")
        print(f"Optimal Rate: {success_stats['optimal_count']}/{success_stats['total_tasks']} "
              f"({success_stats['optimal_rate']:.1f}%)")
    
    print("\n" + "="*80)

def main():
    """Main function for comparative analysis"""
    
    # Settings to compare - Tool ablation experiments
    settings = [
        'agent_gpt-4o_user_gpt-4o_tools_full',
        'agent_gpt-4o_user_gpt-4o_tools_full_reveal_all_upfront',
        'agent_gpt-4o_user_gpt-4o_tools_full',
    ]
    
    print("🚀 Starting Comparative Analysis")
    print(f"📂 Analyzing {len(settings)} settings...")
    
    # Load conversations from each setting
    conversations_by_setting = {}
    
    for setting in settings:
        print(f"📋 Loading conversations from: {setting}")
        conversations, _ = load_conversations_from_folder(setting)
        conversations_by_setting[setting] = conversations
        print(f"   Loaded {len(conversations)} conversations")
    
    if not any(conversations_by_setting.values()):
        print("❌ No conversation data found for any setting!")
        return
    
    # Analyze and create plots
    print("\n📊 Creating comparative plots...")
    turn_data, success_data = create_comparative_plots(conversations_by_setting)
    
    # Print summary
    print_comparative_summary(conversations_by_setting, turn_data, success_data)

if __name__ == "__main__":
    main()