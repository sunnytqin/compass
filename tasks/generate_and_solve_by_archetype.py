#!/usr/bin/env python3
"""
Smart Archetype-by-Archetype Task Generation and Solving Script

This script generates and solves tasks for each archetype one at a time, stopping when
8 tasks are successfully solved or 50 generation attempts are made per archetype.
This is more efficient than the previous workflow of generating all tasks, then solving all.

Output: sampled_tasks.jsonl with balanced representation across archetypes
"""

import json
import random
import uuid
import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import openai
from dotenv import load_dotenv

# Import ground truth solver
from ground_truth_solver_v2 import GroundTruthSolverV2
# Note: ground_truth_solver_v2.py also contains solve_all_tasks() for batch processing,
# but we use the instance-based solve_task() method here for our archetype-by-archetype approach

# Import shared functions from generate_tasks.py to avoid duplication
from generate_tasks import (
    generate_natural_user_query,
    check_for_placeholders, 
    substitute_placeholders
)

def generate_single_task_for_archetype(archetype: Dict, seed: Optional[int] = None) -> Optional[Dict]:
    """
    Generate a single concrete task from an archetype by filling in templates
    from the generation pools.
    
    Args:
        archetype: Archetype dictionary
        seed: Random seed (optional)
    
    Returns:
        Generated task dictionary or None if generation failed
    """
    if seed is not None:
        random.seed(seed)
    
    try:
        # 1. Sample values from the generation pools
        substitutions = {}
        for key, value_pool in archetype.get("generation_pools", {}).items():
            if value_pool:  # Ensure pool is not empty
                substitutions[key] = random.choice(value_pool)

        # 2. Create the context dictionary for placeholder substitution
        context = {}
        # Map all generation pool keys to their singular context equivalents
        if 'NATIONAL_PARKS' in substitutions:
            context['NATIONAL_PARK'] = substitutions['NATIONAL_PARKS']
        if 'BUDGETS' in substitutions:
            context['BUDGET'] = substitutions['BUDGETS']
        if 'DISTANCE_LIMITS' in substitutions:
            context['DISTANCE_LIMIT'] = substitutions['DISTANCE_LIMITS']
        if 'GUESTS' in substitutions:
            context['GUESTS'] = substitutions['GUESTS']
        if 'MIN_RATINGS' in substitutions:
            context['MIN_RATING'] = substitutions['MIN_RATINGS']
        if 'PARK_OPTIONS' in substitutions:
            context['PARK_OPTIONS'] = substitutions['PARK_OPTIONS']
        if 'DURATIONS' in substitutions:
            context['DURATION'] = substitutions['DURATIONS']
            context['DURATION-1'] = substitutions['DURATIONS'] - 1
        if 'MAX_DAILY_RATE' in substitutions:
            context['MAX_DAILY_RATE'] = substitutions['MAX_DAILY_RATE']
        if 'ROOM_CAPACITY' in substitutions:
            context['ROOM_CAPACITY'] = substitutions['ROOM_CAPACITY']
        
        # Add all substitutions directly to context for any remaining placeholders
        context.update(substitutions)

        # 3. Handle date calculations and add to context
        if "DURATIONS" in substitutions and "START_DATES" in substitutions:
            start_date_str = substitutions['START_DATES']
            duration_days = substitutions['DURATIONS']
            start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
            # Hotel convention: N-day trip means N-1 nights, so end_date = start_date + (N-1) days
            end_date = start_date + timedelta(days=duration_days - 1)
            
            # Check if end date exceeds August 31, 2025
            aug_31_2025 = datetime(2025, 8, 31)
            if end_date > aug_31_2025:
                print(f"    Skipping task: trip from {start_date_str} for {duration_days} days would end on {end_date.strftime('%Y-%m-%d')}, which exceeds Aug 31, 2025")
                return None
                
            context["START_DATE"] = start_date_str
            context["END_DATE"] = end_date.strftime("%Y-%m-%d")
        
        # 4. Handle conditional room logic based on archetype patterns
        # For specific archetypes with separate room requirements, calculate room capacity
        conditional_room_archetypes = [
            'pet_proximity_optimizer_03',
            'weekend_only_traveler_12', 
            'review_reliability_seeker_13',
            'prepayment_avoider_14',
            'cancellation_flexibility_maximizer_15',
            "brand_loyalty_maximizer_18"
        ]
        
        if archetype['archetype_id'] in conditional_room_archetypes and context.get('GUESTS'):
            if context['GUESTS'] <= 2:
                context['ROOM_OCCUPANCY'] = context['GUESTS']
            else:
                context['ROOM_OCCUPANCY'] = 2  # Separate rooms with max 2 per room
        
        # 5. Recursively substitute placeholders in templates
        filled_initial_constraints = substitute_placeholders(archetype["initial_constraints"], context)
        filled_progressive_constraints = substitute_placeholders(archetype["progressive_constraints"], context)
        filled_utility_objective = substitute_placeholders(archetype["utility_objective"], context)
        # The description can also have placeholders, so we process it too.
        filled_description = substitute_placeholders(archetype["description"], context)

        # 6. Generate a natural user query using the LLM
        natural_user_query = generate_natural_user_query(
            description=filled_description,
            constraints=filled_initial_constraints
        )

        task = {
            "task_id": f"{archetype['archetype_id']}_task_{uuid.uuid4().hex[:8]}",
            "archetype_id": archetype['archetype_id'],
            "user_query": natural_user_query,
            "raw_description": filled_description,
            "utility_type": archetype["utility_type"],
            "utility_objective": filled_utility_objective,
            "initial_constraints": filled_initial_constraints,
            "progressive_constraints": filled_progressive_constraints
        }
        
        # 7. Validate that all placeholders have been replaced
        remaining_placeholders = check_for_placeholders(task)
        if remaining_placeholders:
            print(f"    ❌ Task contains unresolved placeholders:")
            for placeholder in remaining_placeholders:
                print(f"       {placeholder}")
            return None
        
        return task
        
    except Exception as e:
        print(f"    ❌ Error generating task: {e}")
        return None

def generate_and_solve_tasks_for_archetype(
    archetype: Dict, 
    solver: GroundTruthSolverV2,
    target_tasks: int = 8,
    max_attempts: int = 60,
    seed_base: int = 42
) -> Tuple[List[Dict], Dict]:
    """
    Generate and solve tasks for a single archetype until target is reached or max attempts exceeded.
    
    Args:
        archetype: Archetype dictionary
        solver: Ground truth solver instance
        target_tasks: Target number of successfully solved tasks (default: 8)
        max_attempts: Maximum generation attempts (default: 50)
        seed_base: Base seed for reproducibility
    
    Returns:
        Tuple of (successful_tasks_list, stats_dict)
    """
    archetype_id = archetype['archetype_id']
    print(f"\n🎯 Processing archetype: {archetype_id}")
    print(f"   Target: {target_tasks} tasks, Max attempts: {max_attempts}")
    
    successful_tasks = []
    attempts = 0
    generation_failures = 0
    solving_failures = 0
    
    while len(successful_tasks) < target_tasks and attempts < max_attempts:
        attempts += 1
        # Use unique seed for each attempt
        task_seed = seed_base + attempts
        
        print(f"   Attempt {attempts}/{max_attempts}...")
        
        # Generate task
        task = generate_single_task_for_archetype(archetype, seed=task_seed)
        if task is None:
            generation_failures += 1
            print(f"   ❌ Generation failed")
            continue
        
        print(f"   ✅ Generated task: {task['task_id']}")
        
        # Solve task
        try:
            ground_truth = solver.solve_task(task)
            
            # Check if task has feasible solutions and passes validation
            if ground_truth.get('feasible_count', 0) > 0 and 'error' not in ground_truth:
                task['ground_truth'] = ground_truth
                successful_tasks.append(task)
                print(f"   ✅ Solved successfully! ({len(successful_tasks)}/{target_tasks} complete)")
                print(f"      Feasible solutions: {ground_truth['feasible_count']}, Utility: {ground_truth['utility']:.3f}")
            else:
                solving_failures += 1
                error_msg = ground_truth.get('error', 'No feasible solutions')
                print(f"   ❌ Solving failed: {error_msg}")
                
        except Exception as e:
            solving_failures += 1
            print(f"   ❌ Solving error: {e}")
    
    # Collect statistics
    stats = {
        'archetype_id': archetype_id,
        'successful_tasks': len(successful_tasks),
        'total_attempts': attempts,
        'generation_failures': generation_failures,
        'solving_failures': solving_failures,
        'target_reached': len(successful_tasks) >= target_tasks
    }
    
    success_rate = (len(successful_tasks) / attempts) * 100 if attempts > 0 else 0
    print(f"   📊 Final: {len(successful_tasks)}/{target_tasks} tasks, {attempts} attempts, {success_rate:.1f}% success rate")
    
    return successful_tasks, stats

def generate_and_solve_all_archetypes(
    archetypes_path: str = 'task_archetypes.json',
    output_path: str = 'sampled_tasks.jsonl',
    target_tasks_per_archetype: int = 8,
    max_attempts_per_archetype: int = 60,
    seed: int = 42,
    specific_archetype_id: Optional[str] = None,
    append_mode: bool = False
) -> None:
    """
    Main function: Generate and solve tasks for all archetypes or a specific archetype.
    
    Args:
        archetypes_path: Path to task archetypes JSON file
        output_path: Path to output JSONL file  
        target_tasks_per_archetype: Target tasks per archetype (default: 8)
        max_attempts_per_archetype: Max generation attempts per archetype (default: 50)
        seed: Random seed for reproducibility (default: 42)
        specific_archetype_id: Generate tasks for only this archetype ID (default: None for all)
        append_mode: Append to existing output file instead of overwriting (default: False)
    """
    print(f"🚀 Smart Archetype-by-Archetype Task Generation")
    print(f"   Target: {target_tasks_per_archetype} tasks per archetype")
    print(f"   Max attempts: {max_attempts_per_archetype} per archetype")
    print(f"   Seed: {seed}")
    if specific_archetype_id:
        print(f"   🎯 Specific archetype: {specific_archetype_id}")
    if append_mode:
        print(f"   📎 Append mode: Will append to existing {output_path}")
    
    # Load archetypes
    try:
        with open(archetypes_path, 'r') as f:
            archetypes = json.load(f)
        print(f"📋 Loaded {len(archetypes)} archetypes from {archetypes_path}")
    except FileNotFoundError:
        print(f"❌ Error: Archetypes file not found at {archetypes_path}")
        return
    except json.JSONDecodeError:
        print(f"❌ Error: Could not decode JSON from {archetypes_path}")
        return
    
    # Filter to specific archetype if requested
    if specific_archetype_id:
        matching_archetypes = [a for a in archetypes if a.get('archetype_id') == specific_archetype_id]
        if not matching_archetypes:
            print(f"❌ Error: No archetype found with ID '{specific_archetype_id}'")
            print(f"   Available archetypes: {[a.get('archetype_id') for a in archetypes]}")
            return
        archetypes = matching_archetypes
        print(f"✅ Filtered to specific archetype: {specific_archetype_id}")
    
    # Initialize solver
    try:
        solver = GroundTruthSolverV2()
        print("✅ Ground truth solver initialized")
    except Exception as e:
        print(f"❌ Error initializing solver: {e}")
        return
    
    # Process each archetype
    all_successful_tasks = []
    all_stats = []
    total_start_time = datetime.now()
    
    for i, archetype in enumerate(archetypes):
        archetype_start_time = datetime.now()
        print(f"\n{'='*80}")
        print(f"Processing archetype {i+1}/{len(archetypes)}")
        
        successful_tasks, stats = generate_and_solve_tasks_for_archetype(
            archetype=archetype,
            solver=solver,
            target_tasks=target_tasks_per_archetype,
            max_attempts=max_attempts_per_archetype,
            seed_base=seed + i * 1000  # Ensure different seeds for each archetype
        )
        
        all_successful_tasks.extend(successful_tasks)
        stats['duration_seconds'] = (datetime.now() - archetype_start_time).total_seconds()
        all_stats.append(stats)
    
    total_duration = datetime.now() - total_start_time
    
    # Save results
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    # Determine file mode based on append_mode
    file_mode = 'a' if append_mode else 'w'
    mode_desc = "Appending to" if append_mode else "Writing to"
    print(f"\n💾 {mode_desc} {output_path}...")
    
    with open(output_path, file_mode) as f:
        for task in all_successful_tasks:
            f.write(json.dumps(task) + '\n')
    
    # Print final summary
    print(f"\n{'='*80}")
    print(f"🎉 COMPLETION SUMMARY")
    print(f"   Total duration: {total_duration}")
    print(f"   Total successful tasks: {len(all_successful_tasks)}")
    print(f"   Output saved to: {output_path}")
    
    print(f"\n📊 ARCHETYPE BREAKDOWN:")
    total_attempts = sum(s['total_attempts'] for s in all_stats)
    total_generation_failures = sum(s['generation_failures'] for s in all_stats) 
    total_solving_failures = sum(s['solving_failures'] for s in all_stats)
    
    for stats in all_stats:
        success_rate = (stats['successful_tasks'] / stats['total_attempts']) * 100 if stats['total_attempts'] > 0 else 0
        target_status = "✅" if stats['target_reached'] else "⚠️"
        print(f"   {target_status} {stats['archetype_id']}: {stats['successful_tasks']}/{target_tasks_per_archetype} tasks "
              f"({stats['total_attempts']} attempts, {success_rate:.1f}% success, {stats['duration_seconds']:.1f}s)")
    
    overall_success_rate = (len(all_successful_tasks) / total_attempts) * 100 if total_attempts > 0 else 0
    print(f"\n📈 OVERALL EFFICIENCY:")
    print(f"   Success rate: {overall_success_rate:.1f}% ({len(all_successful_tasks)}/{total_attempts})")
    print(f"   Generation failures: {total_generation_failures}")
    print(f"   Solving failures: {total_solving_failures}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Smart archetype-by-archetype task generation and solving")
    parser.add_argument(
        "--archetypes", "-a",
        default="task_archetypes.json",
        help="Path to task archetypes JSON file (default: task_archetypes.json)"
    )
    parser.add_argument(
        "--output", "-o", 
        default="sampled_tasks.jsonl",
        help="Output JSONL file path (default: sampled_tasks.jsonl)"
    )
    parser.add_argument(
        "--target", "-t",
        type=int,
        default=8,
        help="Target tasks per archetype (default: 8)"
    )
    parser.add_argument(
        "--max-attempts", "-m",
        type=int, 
        default=70,
        help="Max generation attempts per archetype (default: 50)"
    )
    parser.add_argument(
        "--seed", "-s",
        type=int,
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument(
        "--archetype-id", "-i",
        type=str,
        default=None,
        help="Generate tasks for only this specific archetype ID (default: None for all archetypes)"
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to existing output file instead of overwriting (default: False)"
    )
    
    args = parser.parse_args()
    
    generate_and_solve_all_archetypes(
        archetypes_path=args.archetypes,
        output_path=args.output,
        target_tasks_per_archetype=args.target,
        max_attempts_per_archetype=args.max_attempts,
        seed=args.seed,
        specific_archetype_id=args.archetype_id,
        append_mode=args.append
    )