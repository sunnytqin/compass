#!/usr/bin/env python3
"""
Publication-quality plots for constraint analysis and maximal attribute satisfaction analysis.

Main functionality:
1. Constraint Type Analysis: Plots search complexity (easy/medium/hard) vs optimal rate for all tasks
2. Maximal Attribute Satisfaction Analysis: Analyzes what causes poor optimal rates specifically 
   for maximal_attribute_satisfaction tasks using a single grouped bar plot, showing:
   - Models on x-axis, each with 3 bars representing binned target attribute counts (5-6, 7-8, 9-10)

Usage:
    python constraint_type_analysis.py                    # Standard constraint analysis
    python constraint_type_analysis.py --maximal-attribute # MAS-specific analysis
"""

import json
import os
import argparse
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from collections import defaultdict
from benchmark_analysis import load_task_order, analyze_conversations, load_valid_configs, load_task_feasibility_sets

def categorize_task_by_constraints(task_data):
    """
    Categorize task difficulty based on both date and national_park constraints.
    
    Easy: date constraint is "fixed_range" AND national_park constraint is "equals"
    Medium: (date constraint is "fixed_range" AND national_park constraint is "in") OR 
            (date constraint is "avoid_weekends" OR "weekends_only")
    Hard: date constraint is "flexible_range"
    """
    initial_constraints = task_data.get('initial_constraints', [])
    
    date_constraint_type = None
    park_constraint_type = None
    
    # Extract both date and national_park constraint types
    for constraint in initial_constraints:
        constraint_type = constraint.get('type', 'unknown')
        attribute = constraint.get('attribute')
        
        if attribute == 'date':
            date_constraint_type = constraint_type
        elif attribute == 'national_park':
            park_constraint_type = constraint_type
    
    # Apply the new categorization logic
    if date_constraint_type == 'flexible_range':
        return 'hard'
    elif date_constraint_type == 'fixed_range' and park_constraint_type == 'equals':
        return 'easy'
    elif (date_constraint_type == 'fixed_range' and park_constraint_type == 'in') or \
         (date_constraint_type in ['avoid_weekends', 'weekends_only']):
        return 'medium'
    else:
        return 'unknown'

def extract_constraint_type_data(subfolder_name, is_complex=False):
    """Extract constraint type vs optimal rate data for a specific model."""
    print(f"\n🔍 Processing model: {subfolder_name}")
    # Load task ordering and metadata
    task_order, task_metadata = load_task_order(is_complex=is_complex)
    tasks_file = "complex_sampled_tasks.jsonl" if is_complex else "sampled_tasks.jsonl"
    print(f"📋 Loaded {len(task_order)} tasks from {tasks_file}")
    
    # Load valid configurations and feasibility sets
    valid_configs = load_valid_configs()
    task_feasibility = load_task_feasibility_sets()
    
    # Set up conversations directory
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        print(f"❌ Subfolder '{subfolder_name}' not found in conversations directory!")
        return None
    
    # Load task data to get constraint information
    tasks_data = {}
    task_file_path = f"tasks/{tasks_file}"
    try:
        with open(task_file_path, 'r') as f:
            for line in f:
                task_info = json.loads(line.strip())
                task_id = task_info.get('task_id')
                if task_id:
                    tasks_data[task_id] = task_info
    except Exception as e:
        print(f"❌ Error loading task data: {e}")
        return None
    
    # Initialize category stats
    category_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }
    
    # Process tasks in JSONL order
    for task_id in task_order:
        # Find conversation file for this task
        # Pattern: conversation_{task_id}.json (where task_id includes archetype and hash)
        conv_files = list(conversations_dir.glob(f"conversation_{task_id}.json"))

        if not conv_files:
            continue
            
        conv_file = conv_files[0]
        
        try:
            with open(conv_file, 'r') as f:
                conv_data = json.load(f)
            
            # Get task data for constraint categorization
            task_data = tasks_data.get(task_id)
            if not task_data:
                continue
                
            # Categorize this task
            category = categorize_task_by_constraints(task_data)
            if category == 'unknown':
                if task_id == 'brand_loyalty_maximizer_18_task_0ace0c7d':  # Debug specific task
                    print(f"  DEBUG: Task {task_id} categorized as unknown")
                    print(f"  Constraints: {task_data.get('initial_constraints', [])}")
                continue
                
            # Update category stats
            category_stats[category]['total'] += 1
            
            # Check if task was successful
            eval_result = conv_data.get('evaluation_result')
            if eval_result and eval_result.get('status') == 'success':
                category_stats[category]['successful'] += 1
                
                # Check if optimal (top 10%: optimal, top_5_percent, or top_10_percent)
                performance = eval_result.get('performance', 'unknown')
                is_optimal = performance in ['optimal', 'top_5_percent']
                if is_optimal:
                    category_stats[category]['optimal'] += 1
                    
        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            continue
    
    # Print summary statistics
    print(f"\n  📊 Results for {subfolder_name}:")
    print(f"  Easy: {category_stats['easy']['total']} total, {category_stats['easy']['successful']} successful, {category_stats['easy']['optimal']} optimal")
    print(f"  Medium: {category_stats['medium']['total']} total, {category_stats['medium']['successful']} successful, {category_stats['medium']['optimal']} optimal")
    print(f"  Hard: {category_stats['hard']['total']} total, {category_stats['hard']['successful']} successful, {category_stats['hard']['optimal']} optimal")

    # Calculate optimal rates normalized by successful tasks (feasible solutions)
    easy_rate = (category_stats['easy']['optimal'] / category_stats['easy']['successful'] * 100) if category_stats['easy']['successful'] > 0 else 0
    medium_rate = (category_stats['medium']['optimal'] / category_stats['medium']['successful'] * 100) if category_stats['medium']['successful'] > 0 else 0
    hard_rate = (category_stats['hard']['optimal'] / category_stats['hard']['successful'] * 100) if category_stats['hard']['successful'] > 0 else 0

    print(f"  Optimal rates - Easy: {easy_rate:.1f}%, Medium: {medium_rate:.1f}%, Hard: {hard_rate:.1f}%")

    return {'easy': easy_rate, 'medium': medium_rate, 'hard': hard_rate}

def extract_constraint_type_data_both_modes(model_base_name):
    """Extract and aggregate constraint type vs optimal rate data from both hotel and itinerary modes."""
    # Collect stats from both modes
    all_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }

    # Process hotel mode
    hotel_folder = f"{model_base_name}_tools_full"
    if os.path.exists(f"conversations/{hotel_folder}"):
        print(f"  Processing hotel mode: {hotel_folder}")
        data = extract_constraint_type_data(hotel_folder, is_complex=False)
        if data:
            # We need raw data, so let's extract it manually
            # Load task data and analyze each conversation to get category stats
            hotel_stats = get_constraint_category_stats(hotel_folder, is_complex=False)
            if hotel_stats:
                for category in ['easy', 'medium', 'hard']:
                    all_stats[category]['total'] += hotel_stats[category]['total']
                    all_stats[category]['successful'] += hotel_stats[category]['successful']
                    all_stats[category]['optimal'] += hotel_stats[category]['optimal']
    else:
        print(f"  Warning: Hotel mode folder {hotel_folder} not found")

    # Process itinerary mode
    itinerary_folder = f"{model_base_name}_mode_itinerary_tools_full"
    if os.path.exists(f"conversations/{itinerary_folder}"):
        print(f"  Processing itinerary mode: {itinerary_folder}")
        data = extract_constraint_type_data(itinerary_folder, is_complex=True)
        if data:
            # Get raw stats for itinerary mode
            itinerary_stats = get_constraint_category_stats(itinerary_folder, is_complex=True)
            if itinerary_stats:
                for category in ['easy', 'medium', 'hard']:
                    all_stats[category]['total'] += itinerary_stats[category]['total']
                    all_stats[category]['successful'] += itinerary_stats[category]['successful']
                    all_stats[category]['optimal'] += itinerary_stats[category]['optimal']
    else:
        print(f"  Warning: Itinerary mode folder {itinerary_folder} not found")

    # Calculate aggregated optimal rates
    easy_rate = (all_stats['easy']['optimal'] / all_stats['easy']['successful'] * 100) if all_stats['easy']['successful'] > 0 else 0
    medium_rate = (all_stats['medium']['optimal'] / all_stats['medium']['successful'] * 100) if all_stats['medium']['successful'] > 0 else 0
    hard_rate = (all_stats['hard']['optimal'] / all_stats['hard']['successful'] * 100) if all_stats['hard']['successful'] > 0 else 0

    print(f"  Combined results:")
    print(f"    Easy: {all_stats['easy']['optimal']}/{all_stats['easy']['successful']} = {easy_rate:.1f}%")
    print(f"    Medium: {all_stats['medium']['optimal']}/{all_stats['medium']['successful']} = {medium_rate:.1f}%")
    print(f"    Hard: {all_stats['hard']['optimal']}/{all_stats['hard']['successful']} = {hard_rate:.1f}%")

    return {'easy': easy_rate, 'medium': medium_rate, 'hard': hard_rate}

def get_constraint_category_stats(subfolder_name, is_complex=False):
    """Helper function to get raw constraint category statistics."""
    # Load task data
    tasks_file = "complex_sampled_tasks.jsonl" if is_complex else "sampled_tasks.jsonl"
    task_order, task_metadata = load_task_order(is_complex=is_complex)

    tasks_data = {}
    task_file_path = f"tasks/{tasks_file}"
    try:
        with open(task_file_path, 'r') as f:
            for line in f:
                task_info = json.loads(line.strip())
                task_id = task_info.get('task_id')
                if task_id:
                    tasks_data[task_id] = task_info
    except Exception as e:
        print(f"❌ Error loading task data: {e}")
        return None

    # Set up conversations directory
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        return None

    # Initialize category stats
    category_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }

    # Process tasks
    for task_id in task_order:
        conv_files = list(conversations_dir.glob(f"conversation_{task_id}.json"))
        if not conv_files:
            continue

        conv_file = conv_files[0]

        try:
            with open(conv_file, 'r') as f:
                conv_data = json.load(f)

            # Get task data for constraint categorization
            task_data = tasks_data.get(task_id)
            if not task_data:
                continue

            # Categorize this task
            category = categorize_task_by_constraints(task_data)
            if category == 'unknown':
                continue

            # Update category stats
            category_stats[category]['total'] += 1

            # Check if task was successful
            eval_result = conv_data.get('evaluation_result')
            if eval_result and eval_result.get('status') == 'success':
                category_stats[category]['successful'] += 1

                # Check if optimal
                performance = eval_result.get('performance', 'unknown')
                is_optimal = performance in ['optimal', 'top_5_percent', 'top_10_percent']
                if is_optimal:
                    category_stats[category]['optimal'] += 1

        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            continue

    return category_stats

def extract_maximal_attribute_data(subfolder_name, is_complex=False):
    """Extract maximal attribute satisfaction task data for a specific model."""
    # Load task ordering and metadata
    task_order, task_metadata = load_task_order(is_complex=is_complex)
    tasks_file = "complex_sampled_tasks.jsonl" if is_complex else "sampled_tasks.jsonl"
    print(f"📋 Loaded {len(task_order)} tasks from {tasks_file}")
    
    # Load valid configurations and feasibility sets
    valid_configs = load_valid_configs()
    task_feasibility = load_task_feasibility_sets()
    
    # Set up conversations directory
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        print(f"❌ Subfolder '{subfolder_name}' not found in conversations directory!")
        return None
    
    # Load task data to get maximal attribute satisfaction information
    tasks_data = {}
    task_file_path = f"tasks/{tasks_file}"
    try:
        with open(task_file_path, 'r') as f:
            for line in f:
                task_info = json.loads(line.strip())
                task_id = task_info.get('task_id')
                if task_id:
                    tasks_data[task_id] = task_info
    except Exception as e:
        print(f"❌ Error loading task data: {e}")
        return None
    
    # Initialize stats for maximal attribute satisfaction tasks by target attribute count
    attribute_count_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
    
    # Initialize stats for maximal attribute satisfaction tasks by constraint complexity
    mas_constraint_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }
    
    # Process tasks in JSONL order
    for task_id in task_order:
        # Find conversation file for this task
        # Pattern: conversation_{task_id}.json (where task_id includes archetype and hash)
        conv_files = list(conversations_dir.glob(f"conversation_{task_id}.json"))

        if not conv_files:
            continue
            
        conv_file = conv_files[0]
        
        try:
            with open(conv_file, 'r') as f:
                conv_data = json.load(f)
            
            # Get task data 
            task_data = tasks_data.get(task_id)
            if not task_data:
                continue
            
            # Only process maximal_attribute_satisfaction tasks
            if task_data.get('utility_type') != 'maximal_attribute_satisfaction':
                continue
                
            # Extract target attribute count
            utility_objective = task_data.get('utility_objective', {})
            target_attributes = utility_objective.get('target_attributes', [])
            target_attribute_count = len(target_attributes)
            
            # Categorize by constraint complexity
            constraint_category = categorize_task_by_constraints(task_data)
            if constraint_category == 'unknown':
                continue
                
            # Update stats by attribute count
            attribute_count_stats[target_attribute_count]['total'] += 1
            
            # Update stats by constraint complexity (for MAS tasks only)
            mas_constraint_stats[constraint_category]['total'] += 1
            
            # Check if task was successful
            eval_result = conv_data.get('evaluation_result')
            if eval_result and eval_result.get('status') == 'success':
                attribute_count_stats[target_attribute_count]['successful'] += 1
                mas_constraint_stats[constraint_category]['successful'] += 1
                
                # Check if optimal (top 10%: optimal, top_5_percent, or top_10_percent)
                performance = eval_result.get('performance', 'unknown')
                is_optimal = performance in ['optimal', 'top_5_percent', 'top_10_percent']
                if is_optimal:
                    attribute_count_stats[target_attribute_count]['optimal'] += 1
                    mas_constraint_stats[constraint_category]['optimal'] += 1
                    
        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            continue
    
    # Calculate rates for attribute counts (normalized by successful tasks)
    attribute_rates = {}
    for count, stats in attribute_count_stats.items():
        if stats['successful'] > 0:
            rate = (stats['optimal'] / stats['successful'] * 100)
            attribute_rates[count] = {
                'rate': rate,
                'successful': stats['successful'],
                'total': stats['total']
            }
    
    # Calculate rates for constraint complexity (normalized by successful tasks)
    constraint_rates = {}
    for category, stats in mas_constraint_stats.items():
        if stats['successful'] > 0:
            rate = (stats['optimal'] / stats['successful'] * 100)
            constraint_rates[category] = {
                'rate': rate,
                'successful': stats['successful'],
                'total': stats['total']
            }
    
    return {
        'attribute_counts': attribute_rates,
        'constraint_complexity': constraint_rates
    }

def extract_maximal_attribute_data_both_modes(model_base_name):
    """Extract and aggregate maximal attribute satisfaction data from both hotel and itinerary modes."""
    # Collect stats from both modes
    all_attribute_count_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
    all_constraint_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }

    # Process hotel mode
    hotel_folder = f"{model_base_name}_tools_full"
    if os.path.exists(f"conversations/{hotel_folder}"):
        print(f"  Processing hotel mode: {hotel_folder}")
        data = extract_maximal_attribute_data(hotel_folder, is_complex=False)
        if data:
            # Get raw data
            hotel_attr_stats, hotel_constraint_stats = get_maximal_attribute_stats(hotel_folder, is_complex=False)
            if hotel_attr_stats:
                for count, stats in hotel_attr_stats.items():
                    all_attribute_count_stats[count]['total'] += stats['total']
                    all_attribute_count_stats[count]['successful'] += stats['successful']
                    all_attribute_count_stats[count]['optimal'] += stats['optimal']
            if hotel_constraint_stats:
                for category in ['easy', 'medium', 'hard']:
                    all_constraint_stats[category]['total'] += hotel_constraint_stats[category]['total']
                    all_constraint_stats[category]['successful'] += hotel_constraint_stats[category]['successful']
                    all_constraint_stats[category]['optimal'] += hotel_constraint_stats[category]['optimal']
    else:
        print(f"  Warning: Hotel mode folder {hotel_folder} not found")

    # Process itinerary mode
    itinerary_folder = f"{model_base_name}_mode_itinerary_tools_full"
    if os.path.exists(f"conversations/{itinerary_folder}"):
        print(f"  Processing itinerary mode: {itinerary_folder}")
        data = extract_maximal_attribute_data(itinerary_folder, is_complex=True)
        if data:
            # Get raw data
            itinerary_attr_stats, itinerary_constraint_stats = get_maximal_attribute_stats(itinerary_folder, is_complex=True)
            if itinerary_attr_stats:
                for count, stats in itinerary_attr_stats.items():
                    all_attribute_count_stats[count]['total'] += stats['total']
                    all_attribute_count_stats[count]['successful'] += stats['successful']
                    all_attribute_count_stats[count]['optimal'] += stats['optimal']
            if itinerary_constraint_stats:
                for category in ['easy', 'medium', 'hard']:
                    all_constraint_stats[category]['total'] += itinerary_constraint_stats[category]['total']
                    all_constraint_stats[category]['successful'] += itinerary_constraint_stats[category]['successful']
                    all_constraint_stats[category]['optimal'] += itinerary_constraint_stats[category]['optimal']
    else:
        print(f"  Warning: Itinerary mode folder {itinerary_folder} not found")

    # Calculate aggregated rates for attribute counts
    attribute_rates = {}
    for count, stats in all_attribute_count_stats.items():
        if stats['successful'] > 0:
            rate = (stats['optimal'] / stats['successful'] * 100)
            attribute_rates[count] = {
                'rate': rate,
                'successful': stats['successful'],
                'total': stats['total']
            }

    # Calculate aggregated rates for constraint complexity
    constraint_rates = {}
    for category, stats in all_constraint_stats.items():
        if stats['successful'] > 0:
            rate = (stats['optimal'] / stats['successful'] * 100)
            constraint_rates[category] = {
                'rate': rate,
                'successful': stats['successful'],
                'total': stats['total']
            }

    return {
        'attribute_counts': attribute_rates,
        'constraint_complexity': constraint_rates
    }

def get_maximal_attribute_stats(subfolder_name, is_complex=False):
    """Helper function to get raw maximal attribute satisfaction statistics."""
    # Load task data
    tasks_file = "complex_sampled_tasks.jsonl" if is_complex else "sampled_tasks.jsonl"
    task_order, task_metadata = load_task_order(is_complex=is_complex)

    tasks_data = {}
    task_file_path = f"tasks/{tasks_file}"
    try:
        with open(task_file_path, 'r') as f:
            for line in f:
                task_info = json.loads(line.strip())
                task_id = task_info.get('task_id')
                if task_id:
                    tasks_data[task_id] = task_info
    except Exception as e:
        print(f"❌ Error loading task data: {e}")
        return None, None

    # Set up conversations directory
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        return None, None

    # Initialize stats
    attribute_count_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
    mas_constraint_stats = {
        'easy': {'total': 0, 'successful': 0, 'optimal': 0},
        'medium': {'total': 0, 'successful': 0, 'optimal': 0},
        'hard': {'total': 0, 'successful': 0, 'optimal': 0}
    }

    # Process tasks
    for task_id in task_order:
        conv_files = list(conversations_dir.glob(f"conversation_{task_id}.json"))
        if not conv_files:
            continue

        conv_file = conv_files[0]

        try:
            with open(conv_file, 'r') as f:
                conv_data = json.load(f)

            # Get task data
            task_data = tasks_data.get(task_id)
            if not task_data:
                continue

            # Only process maximal_attribute_satisfaction tasks
            if task_data.get('utility_type') != 'maximal_attribute_satisfaction':
                continue

            # Extract target attribute count
            utility_objective = task_data.get('utility_objective', {})
            target_attributes = utility_objective.get('target_attributes', [])
            target_attribute_count = len(target_attributes)

            # Categorize by constraint complexity
            constraint_category = categorize_task_by_constraints(task_data)
            if constraint_category == 'unknown':
                continue

            # Update stats by attribute count
            attribute_count_stats[target_attribute_count]['total'] += 1

            # Update stats by constraint complexity (for MAS tasks only)
            mas_constraint_stats[constraint_category]['total'] += 1

            # Check if task was successful
            eval_result = conv_data.get('evaluation_result')
            if eval_result and eval_result.get('status') == 'success':
                attribute_count_stats[target_attribute_count]['successful'] += 1
                mas_constraint_stats[constraint_category]['successful'] += 1

                # Check if optimal
                performance = eval_result.get('performance', 'unknown')
                is_optimal = performance in ['optimal', 'top_5_percent', 'top_10_percent']
                if is_optimal:
                    attribute_count_stats[target_attribute_count]['optimal'] += 1
                    mas_constraint_stats[constraint_category]['optimal'] += 1

        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            continue

    return dict(attribute_count_stats), mas_constraint_stats

def create_constraint_type_plot(model_base_names):
    """Create publication-ready constraint type vs optimal rate plot."""
    
    # Set up publication style (similar to constraint_count_analysis.py)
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
        "agent_gpt-5_user_gpt-5": "GPT-5",
        "agent_Qwen3-8B_user_gpt-5": "Qwen3-8B",
        "agent_Qwen3-14B_user_gpt-5": "Qwen3-14B",
        "agent_Qwen3-32B_user_gpt-5": "Qwen3-32B"
    }

    colors = {
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        "Qwen3-8B": "#4CAF50",
        "Qwen3-14B": "#2E7D32",
        "Qwen3-32B": "#1B5E20"
    }
    
    fig, ax = plt.subplots(1, 1, figsize=(9, 6))
    
    # Define model order
    model_order = ["GPT-4o", "GPT-4.1", "Gemini 2.5 Flash", "Claude Sonnet 4", "Claude Opus 4", "Claude Opus 4.1", "GPT-5", "Qwen3-8B", "Qwen3-14B", "Qwen3-32B"]
    
    # Collect data for all models
    model_data = {}
    valid_models = []

    for model_base in model_base_names:
        print(f"Processing {model_base}...")
        data = extract_constraint_type_data_both_modes(model_base)

        if data is None:
            print(f"  No data found for {model_base}")
            continue

        model_name = model_name_mapping.get(model_base, model_base)
        model_data[model_name] = data
        print(f"  Extracted data for {model_name}")
    
    # Sort valid models according to specified order
    valid_models = [model for model in model_order if model in model_data]
    
    if not model_data:
        print("No valid data found for any models")
        return None
    
    # Set up bar plot parameters
    n_models = len(valid_models)
    bar_width = 0.25  # Narrower bars to fit 3 categories
    x_positions = np.arange(n_models)  # One position for each model
    
    # Extract easy, medium, and hard rates for each model
    easy_rates = []
    medium_rates = []
    hard_rates = []
    
    for model_name in valid_models:
        easy_rates.append(model_data[model_name]['easy'])
        medium_rates.append(model_data[model_name]['medium'])
        hard_rates.append(model_data[model_name]['hard'])
    
    # Create bars for easy, medium, and hard constraints
    easy_bars = ax.bar(x_positions - bar_width, easy_rates, bar_width, 
                      alpha=0.8, label='Easy (Search Complexity =1)',
                      color=[colors.get(model, '#666666') for model in valid_models],
                      edgecolor='white', linewidth=0.5)
    
    medium_bars = ax.bar(x_positions, medium_rates, bar_width,
                        alpha=0.8, label='Medium (Search Complexity < 5)', 
                        color=[colors.get(model, '#666666') for model in valid_models],
                        edgecolor='white', linewidth=0.5, hatch='///')  # Diagonal lines
    
    hard_bars = ax.bar(x_positions + bar_width, hard_rates, bar_width,
                      alpha=0.8, label='Hard (Search Complexity >5)', 
                      color=[colors.get(model, '#666666') for model in valid_models],
                      edgecolor='white', linewidth=0.5, hatch='xxx')  # Cross-hatch
    
    # Customize plot
    ax.set_ylabel('Top-5% Optimal Rate (%)\n(Among Feasible Solutions)', fontsize=18, fontweight='bold')
    
    # Set x-axis ticks and labels
    ax.set_xticks(x_positions)
    ax.set_xticklabels(valid_models, fontsize=10, rotation=20, ha='right')
    
    ax.set_ylim(0, 100)  # Adjust based on expected range
    ax.tick_params(axis='both', which='major', labelsize=14)
    ax.grid(True, alpha=0.3, axis='y')
    ax.legend(fontsize=12, bbox_to_anchor=(1.15, 0.98), loc='upper right', framealpha=0.9)
    
    # plt.tight_layout(pad=3.0)
    return fig

def create_maximal_attribute_analysis_plot(model_base_names):
    """Create publication-ready maximal attribute satisfaction analysis plot."""
    
    # Set up publication style
    plt.style.use('default')
    plt.rcParams.update({
        'font.size': 14,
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
        "agent_gpt-5_user_gpt-5": "GPT-5",
        "agent_Qwen3-8B_user_gpt-5": "Qwen3-8B",
        "agent_Qwen3-14B_user_gpt-5": "Qwen3-14B",
        "agent_Qwen3-32B_user_gpt-5": "Qwen3-32B"
    }

    colors = {
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Claude Opus 4.1": "#6B35AA",
        "Gemini 2.5 Flash": "#4285F4",
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF",
        "Qwen3-8B": "#4CAF50",
        "Qwen3-14B": "#2E7D32",
        "Qwen3-32B": "#1B5E20"
    }
    
    # Create single plot for attribute count analysis only
    fig, ax1 = plt.subplots(1, 1, figsize=(12, 8))
    
    # Define model order
    model_order = ["GPT-4o", "GPT-4.1", "Gemini 2.5 Flash", "Claude Sonnet 4", "Claude Opus 4", "Claude Opus 4.1", "GPT-5", "Qwen3-8B", "Qwen3-14B", "Qwen3-32B"]
    
    # Collect data for all models
    model_data = {}
    valid_models = []

    for model_base in model_base_names:
        print(f"Processing {model_base} for MAS analysis...")
        data = extract_maximal_attribute_data_both_modes(model_base)

        if data is None:
            print(f"  No MAS data found for {model_base}")
            continue

        model_name = model_name_mapping.get(model_base, model_base)
        model_data[model_name] = data
        print(f"  Extracted MAS data for {model_name}")
    
    # Sort valid models according to specified order
    valid_models = [model for model in model_order if model in model_data]
    
    if not model_data:
        print("No valid MAS data found for any models")
        return None
    
    # Plot 1: Target Attribute Count vs Optimal Rate (Models on x-axis, binned attributes as grouped bars)
    # X-axis: Models, each model has 3 bars for attribute bins (5-6), (7-8), (9-10)
    attribute_counts = sorted(set().union(*[data['attribute_counts'].keys() for data in model_data.values()]))
    
    # Define attribute bins
    attribute_bins = [
        ('5-6', [5, 6]),
        ('7-8', [7, 8]), 
        ('9-10', [9, 10])
    ]
    
    if attribute_counts and valid_models:
        n_models = len(valid_models)
        n_bins = len(attribute_bins)
        bar_width = 0.25  # Width of each individual bar (wider since only 3 bins)
        group_width = bar_width * n_bins  # Total width of each model group
        x_positions = np.arange(n_models) * (group_width + 0.3)  # Space between model groups
        
        # Colors for different attribute bins
        bin_colors = ['#1f77b4', '#2ca02c', '#d62728']  # Blue, Green, Red
        
        for i, (bin_label, bin_counts) in enumerate(attribute_bins):
            model_x_positions = []
            rates = []
            sample_sizes = []
            
            for j, model_name in enumerate(valid_models):
                # Aggregate data for this bin
                total_successful = 0
                total_optimal = 0
                
                for count in bin_counts:
                    if count in model_data[model_name]['attribute_counts']:
                        stats = model_data[model_name]['attribute_counts'][count]
                        successful = stats['successful']
                        optimal_count = round(stats['rate'] * successful / 100)  # Convert rate back to count
                        total_successful += successful
                        total_optimal += optimal_count
                
                if total_successful >= 2:  # Only plot if sufficient sample size
                    binned_rate = (total_optimal / total_successful * 100) if total_successful > 0 else 0
                    rates.append(binned_rate)
                    sample_sizes.append(total_successful)
                    # Position: model group center + offset for this bin
                    model_x_positions.append(x_positions[j] + i * bar_width)
                else:
                    rates.append(0)
                    sample_sizes.append(0)
                    model_x_positions.append(x_positions[j] + i * bar_width)
            
            # Create bars for this attribute bin across all models
            bars = ax1.bar(model_x_positions, rates, bar_width,
                          alpha=0.8, label=f'{bin_label} attributes',
                          color=bin_colors[i],
                          edgecolor='white', linewidth=0.5)
            
            # Add sample size annotations
            for bar, rate, n in zip(bars, rates, sample_sizes):
                if rate > 0 and n >= 2:
                    ax1.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 1,
                            f'{n}', ha='center', va='bottom', fontsize=8)
        
        ax1.set_xlabel('Model', fontsize=18, fontweight='bold')
        ax1.set_ylabel('Top-10% Optimal Rate (%)\n(Among Feasible Solutions)', fontsize=18, fontweight='bold')
        # ax1.set_title('Maximal Attribute Satisfaction:\\nTarget Attributes vs Optimization by Model', fontsize=18, fontweight='bold')
        # Center the x-tick labels on each model group
        ax1.set_xticks(x_positions + group_width/2 - bar_width/2)
        ax1.set_xticklabels(valid_models, rotation=20, ha='right', fontsize=14)
        ax1.set_ylim(0, 100)
        ax1.grid(True, alpha=0.3, axis='y')
        ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=12)
    
    # Only single plot now - no second plot needed
    
    plt.tight_layout(pad=3.0)
    return fig

def main():
    """Main function to create constraint type analysis plot."""
    parser = argparse.ArgumentParser(
        description='Generate publication-quality constraint type vs optimal rate plot'
    )
    parser.add_argument('--output', type=str, default='constraint_type_analysis.pdf',
                       help='Output filename for the plot')
    parser.add_argument('--maximal-attribute', action='store_true',
                       help='Generate maximal attribute satisfaction analysis plot')
    parser.add_argument('--mas-output', type=str, default='maximal_attribute_analysis.png',
                       help='Output filename for the maximal attribute satisfaction plot')
    
    args = parser.parse_args()
    
    # Change to correct directory
    os.chdir("/Users/sunnyqin/Desktop/utility_bench")
    
    # Define model base names to analyze (will process both hotel and itinerary modes)
    model_base_names = [
        "agent_claude-sonnet-4-20250514_user_gpt-5",
        "agent_claude-opus-4_user_gpt-5",
        "agent_gemini-2.5-flash_user_gpt-5",
        "agent_claude-opus-4-1-20250805_user_gpt-5",
        "agent_gemini-2.5-pro_user_gpt-5",
        "agent_gpt-4.1_user_gpt-5",
        "agent_gpt-4o_user_gpt-5",  # Now using gpt-5 user
        "agent_gpt-5_user_gpt-5",
        "agent_Qwen3-8B_user_gpt-5",
        "agent_Qwen3-14B_user_gpt-5",
        "agent_Qwen3-32B_user_gpt-5"
    ]
    
    if args.maximal_attribute:
        print("Creating maximal attribute satisfaction analysis plot...")
        print("This analyzes what causes poor optimal rates specifically for MAS tasks:")
        print("• Single plot: Models on x-axis, each model shows 3 bars (5-6, 7-8, 9-10 attributes)")
        print("• Aggregating data from both hotel and itinerary modes for each model")
        print("=" * 60)
        
        # Create MAS analysis plot
        fig = create_maximal_attribute_analysis_plot(model_base_names)
        
        if fig is None:
            print("Failed to create MAS plot - no valid data found")
            return
        
        # Save plot
        output_path = args.mas_output
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"\nMaximal Attribute Satisfaction plot saved as: {output_path}")
    else:
        print("Creating constraint type vs optimal rate analysis plot...")
        print("Aggregating data from both hotel and itinerary modes for each model.")
        print("=" * 60)
        
        # Create constraint type plot
        fig = create_constraint_type_plot(model_base_names)
        
        if fig is None:
            print("Failed to create plot - no valid data found")
            return
        
        # Save plot
        output_path = args.output
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"\nConstraint Type plot saved as: {output_path}")
    

if __name__ == "__main__":
    main()