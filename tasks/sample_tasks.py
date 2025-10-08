#!/usr/bin/env python3
"""
Sample 10 tasks per archetype from tasks_with_ground_truth_v2.jsonl.
If an archetype has fewer than 10 tasks, use all available tasks.
"""

import json
import random
from collections import defaultdict
import argparse


def sample_tasks_by_archetype(input_file, output_file, max_per_archetype=10, seed=42):
    """
    Sample tasks from input_file, taking up to max_per_archetype tasks per archetype.
    
    Args:
        input_file (str): Path to input JSONL file
        output_file (str): Path to output JSONL file
        max_per_archetype (int): Maximum tasks per archetype (default: 10)
        seed (int): Random seed for reproducibility (default: 42)
    """
    # Set random seed for reproducibility
    random.seed(seed)
    
    # Read all tasks and group by archetype
    archetype_tasks = defaultdict(list)
    total_tasks = 0
    
    with open(input_file, 'r') as f:
        for line in f:
            task = json.loads(line.strip())
            archetype_tasks[task['archetype_id']].append(task)
            total_tasks += 1
    
    print(f"Loaded {total_tasks} tasks from {input_file}")
    print(f"Found {len(archetype_tasks)} unique archetypes:")
    
    # Sample tasks for each archetype
    sampled_tasks = []
    for archetype_id, tasks in sorted(archetype_tasks.items()):
        available_count = len(tasks)
        sample_count = min(max_per_archetype, available_count)
        
        # Randomly sample tasks for this archetype
        sampled = random.sample(tasks, sample_count)
        sampled_tasks.extend(sampled)
        
        print(f"  {archetype_id}: {sample_count}/{available_count} tasks sampled")
    
    # Write sampled tasks to output file
    with open(output_file, 'w') as f:
        for task in sampled_tasks:
            f.write(json.dumps(task) + '\n')
    
    print(f"\nSampled {len(sampled_tasks)} tasks written to {output_file}")
    
    # Print summary statistics
    sampled_archetype_counts = defaultdict(int)
    for task in sampled_tasks:
        sampled_archetype_counts[task['archetype_id']] += 1
    
    print(f"\nSampled archetype distribution:")
    for archetype_id, count in sorted(sampled_archetype_counts.items()):
        print(f"  {archetype_id}: {count} tasks")


def main():
    parser = argparse.ArgumentParser(description="Sample tasks by archetype from JSONL file")
    parser.add_argument(
        "input_file", 
        nargs="?", 
        default="tasks_with_ground_truth_v2.jsonl",
        help="Input JSONL file path (default: tasks_with_ground_truth_v2.jsonl)"
    )
    parser.add_argument(
        "-o", "--output", 
        default="sampled_tasks.jsonl",
        help="Output JSONL file path (default: sampled_tasks.jsonl)"
    )
    parser.add_argument(
        "-n", "--max-per-archetype", 
        type=int, 
        default=10,
        help="Maximum tasks per archetype (default: 10)"
    )
    parser.add_argument(
        "-s", "--seed", 
        type=int, 
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    
    args = parser.parse_args()
    
    sample_tasks_by_archetype(
        args.input_file, 
        args.output, 
        args.max_per_archetype, 
        args.seed
    )


if __name__ == "__main__":
    main()