#!/usr/bin/env python3
"""
Standalone script to analyze task breakdown by levels
This can be run independently or integrated into the notebook later
"""

import json
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter
import os

# Set plotting style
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
    'figure.figsize': [8, 6]
})

# Create figures directory if it doesn't exist
os.makedirs('figures', exist_ok=True)

# Load the task data from both files
tasks = []
tasks_by_level = {'Level I': [], 'Level II': [], 'Level III': []}

# Load from sampled_tasks.jsonl (Level I)
with open('../tasks/sampled_tasks.jsonl', 'r') as f:
    for line in f:
        task = json.loads(line.strip())
        tasks.append(task)
        tasks_by_level['Level I'].append(task)
print(f"Tasks from sampled_tasks.jsonl (Level I): {len(tasks_by_level['Level I'])}")

# Load from complex_sampled_tasks.jsonl and categorize by tier
initial_count = len(tasks)
with open('../tasks/complex_sampled_tasks.jsonl', 'r') as f:
    for line in f:
        task = json.loads(line.strip())
        tasks.append(task)

        # Extract tier from task_id (looking for _t1_ or _t2_)
        if '_t1_' in task['task_id']:
            tasks_by_level['Level II'].append(task)
        elif '_t2_' in task['task_id']:
            tasks_by_level['Level III'].append(task)

print(f"Tasks from complex_sampled_tasks.jsonl tier_01 (Level II): {len(tasks_by_level['Level II'])}")
print(f"Tasks from complex_sampled_tasks.jsonl tier_02 (Level III): {len(tasks_by_level['Level III'])}")
print(f"\nTotal tasks loaded: {len(tasks)}")

# Analyze tasks by levels
print("\n" + "=" * 60)
print("TASK BREAKDOWN BY LEVELS")
print("=" * 60)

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

print("\n" + "=" * 60)

# Create the main visualization - Task Distribution by Levels
print("\nCreating visualization...")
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

# Add percentage labels inside the bars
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

print(f"\n📊 Task Distribution Summary:")
print(f"Total tasks across all levels: {total_tasks}")
for level, count in level_counts.items():
    percentage = (count / total_tasks) * 100
    print(f"  {level}: {count} tasks ({percentage:.1f}%)")

print("\n✅ Analysis complete! Figure saved to:")
print("  - figures/task_distribution_by_levels.png")
print("  - figures/task_distribution_by_levels.pdf")