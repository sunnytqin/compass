#!/usr/bin/env python3
"""
Task Breakdown Analysis - EDA

This script provides exploratory data analysis (EDA) of the TravelPlanner Utility Maximization Benchmark tasks, focusing on:
1. Task breakdown by number of constraints (hard + progressive combined)
2. Task breakdown by utility type
3. Utility objectives for continuous metric tasks
4. For maximal-attribution satisfaction tasks: breakdown by number of attributes
"""

import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter, defaultdict
import warnings
import os

warnings.filterwarnings('ignore')

# Set plotting style for paper-ready figures with smaller figsize
plt.style.use('default')
sns.set_palette("husl")
plt.rcParams.update({
    'font.size': 14,
    'axes.titlesize': 16,
    'axes.labelsize': 14,
    'xtick.labelsize': 12,
    'ytick.labelsize': 12,
    'legend.fontsize': 12,
    'figure.titlesize': 18,
    'figure.figsize': [8, 5]  # Reduced from [10, 6] to make fonts appear larger
})

# Create figures directory if it doesn't exist
os.makedirs('figures', exist_ok=True)

def load_task_data():
    """Load and parse task data from both files"""
    tasks = []

    # Load from sampled_tasks.jsonl
    with open('../tasks/sampled_tasks.jsonl', 'r') as f:
        for line in f:
            tasks.append(json.loads(line.strip()))
    print(f"Tasks from sampled_tasks.jsonl: {len(tasks)}")

    # Load from complex_sampled_tasks.jsonl
    initial_count = len(tasks)
    with open('../tasks/complex_sampled_tasks.jsonl', 'r') as f:
        for line in f:
            tasks.append(json.loads(line.strip()))
    print(f"Tasks from complex_sampled_tasks.jsonl: {len(tasks) - initial_count}")

    print(f"\nTotal tasks loaded: {len(tasks)}")
    print(f"Sample task keys: {list(tasks[0].keys())}")

    return tasks

def analyze_task_structure(tasks):
    """Examine the first task structure in detail"""
    sample_task = tasks[0]
    print("\n" + "="*60)
    print("TASK STRUCTURE ANALYSIS")
    print("="*60)
    print(f"Task ID: {sample_task['task_id']}")
    print(f"Archetype: {sample_task['archetype_id']}")
    print(f"Utility Type: {sample_task['utility_type']}")
    print(f"Utility Objective: {sample_task['utility_objective']}")
    print(f"Initial Constraints: {len(sample_task['initial_constraints'])}")
    print(f"Progressive Constraints: {len(sample_task['progressive_constraints'])}")
    print("\nInitial Constraints:")
    for i, constraint in enumerate(sample_task['initial_constraints']):
        print(f"  {i+1}. {constraint}")
    print("\nProgressive Constraints:")
    for i, constraint in enumerate(sample_task['progressive_constraints']):
        print(f"  {i+1}. {constraint}")

def analyze_constraint_counts(tasks):
    """Analyze total constraint count distribution"""
    constraint_data = []

    for task in tasks:
        initial_count = len(task['initial_constraints'])
        progressive_count = len(task['progressive_constraints'])
        total_count = initial_count + progressive_count

        constraint_data.append({
            'task_id': task['task_id'],
            'archetype_id': task['archetype_id'],
            'utility_type': task['utility_type'],
            'initial_constraints': initial_count,
            'progressive_constraints': progressive_count,
            'total_constraints': total_count
        })

    constraint_df = pd.DataFrame(constraint_data)

    print("\n" + "="*60)
    print("CONSTRAINT COUNT STATISTICS")
    print("="*60)
    print(constraint_df[['initial_constraints', 'progressive_constraints', 'total_constraints']].describe())

    # Plot total constraint count distribution
    constraint_counts = constraint_df['total_constraints'].value_counts().sort_index()

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(constraint_counts.index, constraint_counts.values, alpha=0.7, color='skyblue', edgecolor='black', linewidth=0.5)
    ax.set_title('Distribution of Total Constraints per Task', fontweight='bold', pad=20)
    ax.set_xlabel('Number of Total Constraints', fontweight='bold')
    ax.set_ylabel('Number of Tasks', fontweight='bold')
    ax.grid(axis='y', alpha=0.3, linestyle='--')
    ax.set_xticks(constraint_counts.index)
    ax.set_xticklabels([str(int(x)) for x in constraint_counts.index])

    # Add value labels on top of bars
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                f'{int(height)}', ha='center', va='bottom', fontsize=10)

    plt.tight_layout()
    plt.savefig('figures/constraint_count_distribution.png', dpi=300, bbox_inches='tight')
    plt.savefig('figures/constraint_count_distribution.pdf', bbox_inches='tight')
    plt.show()

    print("\nTasks by Total Constraint Count:")
    for count, num_tasks in constraint_counts.items():
        percentage = (num_tasks / len(tasks)) * 100
        print(f"  {count} constraints: {num_tasks} tasks ({percentage:.1f}%)")

    return constraint_df

def analyze_utility_types(tasks, constraint_df):
    """Analyze utility type distribution"""
    utility_types = constraint_df['utility_type'].value_counts()

    print("\n" + "="*60)
    print("UTILITY TYPE DISTRIBUTION")
    print("="*60)
    for ut, count in utility_types.items():
        percentage = (count / len(tasks)) * 100
        print(f"  {ut}: {count} tasks ({percentage:.1f}%)")

    # Create pie chart with proper labels
    labels_map = {
        'continuous_metric': 'Continuous Metric Optimization',
        'maximal_attribute_satisfaction': 'Maximal Attribute Satisfaction'
    }

    # Map the utility types to proper labels
    display_labels = [labels_map.get(ut, ut) for ut in utility_types.index]
    colors = ['lightcoral', 'lightblue']

    fig, ax = plt.subplots(figsize=(8, 6))
    wedges, texts, autotexts = ax.pie(utility_types.values, labels=display_labels, autopct='%1.1f%%',
                                      colors=colors, startangle=90,
                                      textprops={'fontsize': 14, 'fontweight': 'bold'},
                                      wedgeprops={'edgecolor': 'black', 'linewidth': 1})

    # Enhance the percentage text
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')
        autotext.set_fontsize(16)

    ax.set_title('Task Distribution by Utility Type', fontweight='bold', fontsize=18, pad=20)
    plt.tight_layout()
    plt.savefig('figures/utility_type_distribution.png', dpi=300, bbox_inches='tight')
    plt.savefig('figures/utility_type_distribution.pdf', bbox_inches='tight')
    plt.show()

    return utility_types, labels_map

def analyze_continuous_metrics(tasks):
    """Analyze continuous metric utility objectives"""
    continuous_tasks = [task for task in tasks if task['utility_type'] == 'continuous_metric']
    continuous_objectives = []

    for task in continuous_tasks:
        obj = task['utility_objective']
        objective_str = f"{obj['goal']} {obj['attribute']}"
        continuous_objectives.append({
            'task_id': task['task_id'],
            'objective': objective_str
        })

    continuous_obj_df = pd.DataFrame(continuous_objectives)

    print("\n" + "="*60)
    print("CONTINUOUS METRIC UTILITY OBJECTIVES")
    print("="*60)
    continuous_obj_counts = continuous_obj_df['objective'].value_counts()
    for obj, count in continuous_obj_counts.items():
        percentage = (count / len(continuous_tasks)) * 100
        print(f"  {obj}: {count} tasks ({percentage:.1f}%)")

    # Plot continuous metric objectives
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(range(len(continuous_obj_counts)), continuous_obj_counts.values,
                   color='lightsteelblue', alpha=0.8, edgecolor='black', linewidth=0.5)
    ax.set_yticks(range(len(continuous_obj_counts)))
    ax.set_yticklabels(continuous_obj_counts.index, fontweight='bold')
    ax.set_title('Distribution of Continuous Metric Utility Objectives', fontweight='bold', pad=20)
    ax.set_xlabel('Number of Tasks', fontweight='bold')
    ax.grid(axis='x', alpha=0.3, linestyle='--')

    # Add value labels
    for i, bar in enumerate(bars):
        width = bar.get_width()
        ax.text(width + 1, bar.get_y() + bar.get_height()/2.,
                f'{int(width)}', ha='left', va='center', fontsize=12, fontweight='bold')

    plt.tight_layout()
    plt.savefig('figures/continuous_metric_objectives.png', dpi=300, bbox_inches='tight')
    plt.savefig('figures/continuous_metric_objectives.pdf', bbox_inches='tight')
    plt.show()

    return continuous_tasks, continuous_obj_counts

def analyze_maximal_attributes(tasks):
    """Analyze maximal attribute satisfaction tasks"""
    maximal_tasks = [task for task in tasks if task['utility_type'] == 'maximal_attribute_satisfaction']
    print("\n" + "="*60)
    print("MAXIMAL ATTRIBUTE SATISFACTION ANALYSIS")
    print("="*60)
    print(f"Number of maximal attribute satisfaction tasks: {len(maximal_tasks)}")

    if maximal_tasks:
        attribute_counts = []

        for task in maximal_tasks:
            obj = task['utility_objective']
            # Extract target_attributes from the utility objective
            if 'target_attributes' in obj:
                target_attrs = obj['target_attributes']
                num_attributes = len(target_attrs)
            else:
                num_attributes = 0
                target_attrs = []

            attribute_counts.append({
                'task_id': task['task_id'],
                'archetype_id': task['archetype_id'],
                'num_attributes': num_attributes,
                'target_attributes': target_attrs
            })

        attr_df = pd.DataFrame(attribute_counts)

        # Show distribution of attribute counts
        attr_count_dist = attr_df['num_attributes'].value_counts().sort_index()
        print("\nAttribute Count Distribution:")
        for count, num_tasks in attr_count_dist.items():
            percentage = (num_tasks / len(maximal_tasks)) * 100
            print(f"  {count} attributes: {num_tasks} tasks ({percentage:.1f}%)")

        # Plot attribute count distribution
        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.bar(attr_count_dist.index, attr_count_dist.values,
                      color='mediumseagreen', alpha=0.7, edgecolor='black', linewidth=0.5)
        ax.set_title('Distribution of Target Attribute Counts\nin Maximal Attribute Satisfaction Tasks',
                     fontweight='bold', pad=20)
        ax.set_xlabel('Number of Target Attributes to Maximize', fontweight='bold')
        ax.set_ylabel('Number of Tasks', fontweight='bold')
        ax.grid(axis='y', alpha=0.3, linestyle='--')
        ax.set_xticks(attr_count_dist.index)
        ax.set_xticklabels([str(int(x)) for x in attr_count_dist.index])

        # Add value labels on top of bars
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                    f'{int(height)}', ha='center', va='bottom', fontsize=12, fontweight='bold')

        plt.tight_layout()
        plt.savefig('figures/maximal_attribute_distribution.png', dpi=300, bbox_inches='tight')
        plt.savefig('figures/maximal_attribute_distribution.pdf', bbox_inches='tight')
        plt.show()

        # Show sample target attributes being maximized
        print("\nSample Target Attributes in Maximal Attribute Satisfaction Tasks:")
        all_attributes = []
        for target_attrs in attr_df['target_attributes']:
            if isinstance(target_attrs, list):
                for attr_obj in target_attrs:
                    if isinstance(attr_obj, dict) and 'attribute' in attr_obj:
                        all_attributes.append(attr_obj['attribute'])

        # Count unique attributes
        attr_counter = Counter(all_attributes)
        for attr, count in attr_counter.most_common(10):
            print(f"  {attr}: appears in {count} tasks")

        return maximal_tasks, attr_df
    else:
        print("No maximal attribute satisfaction tasks found in the dataset.")
        return [], None

def print_summary_statistics(tasks, constraint_df, utility_types, labels_map, continuous_tasks, continuous_obj_counts, maximal_tasks, attr_df):
    """Print summary statistics for appendix"""
    print("\n" + "="*50)
    print("BENCHMARK TASK BREAKDOWN SUMMARY")
    print("="*50)

    print(f"\nTOTAL TASKS: {len(tasks)}")

    print("\n1. CONSTRAINT COUNT DISTRIBUTION:")
    constraint_summary = constraint_df['total_constraints'].value_counts().sort_index()
    for count, num_tasks in constraint_summary.items():
        percentage = (num_tasks / len(tasks)) * 100
        print(f"   {count} constraints: {num_tasks} tasks ({percentage:.1f}%)")

    print("\n2. UTILITY TYPE DISTRIBUTION:")
    for ut, count in utility_types.items():
        percentage = (count / len(tasks)) * 100
        display_name = labels_map.get(ut, ut)
        print(f"   {display_name}: {count} tasks ({percentage:.1f}%)")

    print("\n3. CONTINUOUS METRIC UTILITY OBJECTIVES:")
    for obj, count in continuous_obj_counts.items():
        percentage = (count / len(continuous_tasks)) * 100
        print(f"   {obj}: {count} tasks ({percentage:.1f}%)")

    if maximal_tasks and attr_df is not None:
        print("\n4. MAXIMAL ATTRIBUTE SATISFACTION BREAKDOWN:")
        attr_summary = attr_df['num_attributes'].value_counts().sort_index()
        for count, num_tasks in attr_summary.items():
            percentage = (num_tasks / len(maximal_tasks)) * 100
            print(f"   {count} attributes to maximize: {num_tasks} tasks ({percentage:.1f}% of maximal tasks)")
    else:
        print("\n4. MAXIMAL ATTRIBUTE SATISFACTION BREAKDOWN:")
        print("   No maximal attribute satisfaction tasks found")

    print("\n" + "="*50)

def analyze_tasks_by_levels(tasks):
    """Analyze tasks grouped by levels"""
    # Group tasks by level based on their source
    tasks_by_level = {'Level I': [], 'Level II': [], 'Level III': []}

    # Load from sampled_tasks.jsonl (Level I)
    with open('../tasks/sampled_tasks.jsonl', 'r') as f:
        for line in f:
            task = json.loads(line.strip())
            tasks_by_level['Level I'].append(task)

    # Load from complex_sampled_tasks.jsonl and categorize by tier
    with open('../tasks/complex_sampled_tasks.jsonl', 'r') as f:
        for line in f:
            task = json.loads(line.strip())
            # Extract tier from task_id (looking for _t1_ or _t2_)
            if '_t1_' in task['task_id']:
                tasks_by_level['Level II'].append(task)
            elif '_t2_' in task['task_id']:
                tasks_by_level['Level III'].append(task)

    print("\n" + "="*60)
    print("TASK BREAKDOWN BY LEVELS")
    print("="*60)

    for level_name, level_tasks in tasks_by_level.items():
        if len(level_tasks) == 0:
            continue

        print(f"\n{level_name}: {len(level_tasks)} tasks")
        print("-" * 40)

        # Create DataFrame for this level
        level_data = []
        for task in level_tasks:
            initial_count = len(task['initial_constraints'])
            progressive_count = len(task['progressive_constraints'])
            total_count = initial_count + progressive_count

            level_data.append({
                'task_id': task['task_id'],
                'archetype_id': task['archetype_id'],
                'utility_type': task['utility_type'],
                'initial_constraints': initial_count,
                'progressive_constraints': progressive_count,
                'total_constraints': total_count
            })

        level_df = pd.DataFrame(level_data)

        # Constraint statistics
        print(f"  Constraint Count Statistics:")
        constraint_dist = level_df['total_constraints'].value_counts().sort_index()
        for count, num_tasks in constraint_dist.items():
            percentage = (num_tasks / len(level_tasks)) * 100
            print(f"    {count} constraints: {num_tasks} tasks ({percentage:.1f}%)")

        # Utility type distribution
        print(f"\n  Utility Type Distribution:")
        utility_dist = level_df['utility_type'].value_counts()
        for ut, count in utility_dist.items():
            percentage = (count / len(level_tasks)) * 100
            display_name = 'Continuous Metric' if ut == 'continuous_metric' else 'Maximal Attribute Satisfaction'
            print(f"    {display_name}: {count} tasks ({percentage:.1f}%)")

        # For continuous metric tasks, show objectives
        continuous_level_tasks = [t for t in level_tasks if t['utility_type'] == 'continuous_metric']
        if continuous_level_tasks:
            print(f"\n  Continuous Metric Objectives (top 5):")
            objectives = {}
            for task in continuous_level_tasks:
                obj = task['utility_objective']
                obj_str = f"{obj['goal']} {obj['attribute']}"
                objectives[obj_str] = objectives.get(obj_str, 0) + 1

            for obj_str, count in sorted(objectives.items(), key=lambda x: -x[1])[:5]:
                percentage = (count / len(continuous_level_tasks)) * 100
                print(f"    {obj_str}: {count} tasks ({percentage:.1f}%)")

        # For maximal attribute tasks, show attribute count distribution
        maximal_level_tasks = [t for t in level_tasks if t['utility_type'] == 'maximal_attribute_satisfaction']
        if maximal_level_tasks:
            print(f"\n  Maximal Attribute Count Distribution:")
            attr_counts = {}
            for task in maximal_level_tasks:
                if 'target_attributes' in task['utility_objective']:
                    num_attrs = len(task['utility_objective']['target_attributes'])
                    attr_counts[num_attrs] = attr_counts.get(num_attrs, 0) + 1

            for num_attrs, count in sorted(attr_counts.items()):
                percentage = (count / len(maximal_level_tasks)) * 100
                print(f"    {num_attrs} attributes: {count} tasks ({percentage:.1f}%)")

    print("\n" + "="*60)

    # Create visualization of task distribution by levels
    level_counts = {level: len(tasks) for level, tasks in tasks_by_level.items() if len(tasks) > 0}

    fig, ax = plt.subplots(figsize=(8, 6))
    bars = ax.bar(level_counts.keys(), level_counts.values(),
                  color=['#3498db', '#e74c3c', '#2ecc71'],
                  alpha=0.8, edgecolor='black', linewidth=1.5)

    ax.set_title('Task Distribution by Levels', fontweight='bold', fontsize=18, pad=20)
    ax.set_xlabel('Task Level', fontweight='bold', fontsize=14)
    ax.set_ylabel('Number of Tasks', fontweight='bold', fontsize=14)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    # Add value labels on top of bars
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                f'{int(height)}', ha='center', va='bottom', fontsize=14, fontweight='bold')

    # Add percentage labels below the counts
    total_tasks = sum(level_counts.values())
    for i, (bar, (level, count)) in enumerate(zip(bars, level_counts.items())):
        percentage = (count / total_tasks) * 100
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height()/2,
                f'({percentage:.1f}%)', ha='center', va='center',
                fontsize=12, fontweight='bold', color='white')

    # Add description text below x-axis
    level_descriptions = {
        'Level I': 'sampled_tasks.jsonl',
        'Level II': 'complex (tier_01)',
        'Level III': 'complex (tier_02)'
    }

    for i, level in enumerate(level_counts.keys()):
        ax.text(i, -max(level_counts.values())*0.08, level_descriptions[level],
                ha='center', va='top', fontsize=10, style='italic', color='gray')

    ax.set_ylim(0, max(level_counts.values()) * 1.1)

    plt.tight_layout()
    plt.savefig('figures/task_distribution_by_levels.png', dpi=300, bbox_inches='tight')
    plt.savefig('figures/task_distribution_by_levels.pdf', bbox_inches='tight')
    plt.show()

    print(f"\nTask Distribution Summary:")
    print(f"Total tasks across all levels: {total_tasks}")
    for level, count in level_counts.items():
        percentage = (count / total_tasks) * 100
        print(f"  {level}: {count} tasks ({percentage:.1f}%)")

    return tasks_by_level

def main():
    """Main analysis pipeline"""
    print("Starting Task Breakdown Analysis...\n")

    # Load data
    tasks = load_task_data()

    # Analyze task structure
    analyze_task_structure(tasks)

    # Analyze constraint counts
    constraint_df = analyze_constraint_counts(tasks)

    # Analyze utility types
    utility_types, labels_map = analyze_utility_types(tasks, constraint_df)

    # Analyze continuous metrics
    continuous_tasks, continuous_obj_counts = analyze_continuous_metrics(tasks)

    # Analyze maximal attributes
    maximal_tasks, attr_df = analyze_maximal_attributes(tasks)

    # Analyze tasks by levels
    tasks_by_level = analyze_tasks_by_levels(tasks)

    # Print summary statistics
    print_summary_statistics(tasks, constraint_df, utility_types, labels_map,
                           continuous_tasks, continuous_obj_counts, maximal_tasks, attr_df)

    print("\n📊 All figures saved to notebooks/figures/ directory:")
    print("  - constraint_count_distribution.png")
    print("  - utility_type_distribution.png")
    print("  - continuous_metric_objectives.png")
    print("  - maximal_attribute_distribution.png")
    print("  - task_distribution_by_levels.png")

    print("\nAnalysis complete!")

if __name__ == "__main__":
    main()