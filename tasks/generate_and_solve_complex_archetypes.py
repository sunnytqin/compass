#!/usr/bin/env python3
"""
Complex Multi-Component Task Generation and Solving Script

This script generates and solves complex tasks for multi-component archetypes 
(flight+hotel coordination) one at a time, stopping when target tasks are 
successfully solved or max attempts are reached per archetype.

Handles Tier 1 complex archetypes with airport choice optimization and 
cross-component utility functions.

Output: complex_sampled_tasks.jsonl with balanced representation across archetypes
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

# Import complex ground truth solver
from complex_solver import ComplexGroundTruthSolver

# Import shared functions from generate_tasks.py to avoid duplication
from generate_tasks import (
    generate_natural_user_query_complex,
    check_for_placeholders, 
    substitute_placeholders
)


def generate_single_complex_task_for_archetype(archetype: Dict, seed: Optional[int] = None) -> Optional[Dict]:
    """
    Generate a single concrete complex task from an archetype by filling in templates
    from the generation pools. Handles multi-component flight+hotel constraints.
    
    Args:
        archetype: Complex archetype dictionary
        seed: Random seed (optional)
    
    Returns:
        Generated task dictionary or None if generation failed
    """
    if seed is not None:
        random.seed(seed)
    
    try:
        # 1. Sample values from the generation pools
        substitutions = {}
        generation_pools = archetype.get("generation_pools", {})
        
        for key, value_pool in generation_pools.items():
            if value_pool:  # Ensure pool is not empty
                substitutions[key] = random.choice(value_pool)

        # 2. Handle special complex archetype pool structures
        context = {}
        
        # Handle park-trail pairs for trail-specific archetypes
        if 'PARK_TRAIL_PAIRS' in substitutions:
            pair = substitutions['PARK_TRAIL_PAIRS']
            context['NATIONAL_PARK'] = pair['park']
            context['TRAIL_NAME'] = pair['trail']
        
        # Handle park-wilderness pairs for backpacking archetypes
        if 'PARK_WILDERNESS_PAIRS' in substitutions:
            pair = substitutions['PARK_WILDERNESS_PAIRS']
            context['NATIONAL_PARK'] = pair['park']
            context['WILDERNESS_AREA'] = pair['wilderness']
        
        # Handle park-tour pairs for guided tour archetypes
        if 'PARK_TOUR_PAIRS' in substitutions:
            pair = substitutions['PARK_TOUR_PAIRS']
            context['NATIONAL_PARK'] = pair['park']
            context['TOUR_NAME'] = pair['tour']
        
        # Handle park-multi-trail pairs for multi-day hike coordination
        if 'PARK_MULTI_TRAIL_PAIRS' in substitutions:
            pair = substitutions['PARK_MULTI_TRAIL_PAIRS']
            context['NATIONAL_PARK'] = pair['park']
            context['TRAIL_1'] = pair['trail_1']
            context['TRAIL_2'] = pair['trail_2']
        
        # Handle multi-airport park options
        if 'MULTI_AIRPORT_PARK_TRAIL_PAIRS' in substitutions:
            pair = substitutions['MULTI_AIRPORT_PARK_TRAIL_PAIRS']
            context['NATIONAL_PARK'] = pair['park']
            context['TRAIL_NAME'] = pair['trail']
            # Note: airports will be handled by solver automatically
        
        # Standard mappings for generation pool keys
        if 'ORIGIN_CITIES' in substitutions:
            context['ORIGIN_CITY'] = substitutions['ORIGIN_CITIES']
        if 'NATIONAL_PARKS' in substitutions:
            context['NATIONAL_PARK'] = substitutions['NATIONAL_PARKS']
        if 'BUDGETS' in substitutions:
            context['BUDGET'] = substitutions['BUDGETS']
        if 'DURATIONS' in substitutions:
            context['DURATION'] = substitutions['DURATIONS']
            context['DURATION-1'] = substitutions['DURATIONS'] - 1
        if 'MAX_DRIVE_TIME' in substitutions:
            context['MAX_DRIVE_TIME'] = substitutions['MAX_DRIVE_TIME']
        if 'BACKPACK_DAYS' in substitutions:
            context['BACKPACK_DAYS'] = substitutions['BACKPACK_DAYS']
        
        # Add all substitutions directly to context for remaining placeholders
        context.update(substitutions)

        # 3. Handle date calculations for flexible_range constraints
        if "DURATIONS" in substitutions:
            duration_days = substitutions['DURATIONS']
            
            # For flexible_range, generate possible date ranges within August 2025
            # We'll pick a random start date that allows for the full duration
            month_start = datetime(2025, 8, 1)
            month_end = datetime(2025, 8, 31)
            
            # Calculate latest possible start date
            latest_start = month_end - timedelta(days=duration_days - 1)
            
            # Pick random start date within valid range
            days_range = (latest_start - month_start).days + 1
            if days_range <= 0:
                print(f"    Skipping task: duration {duration_days} days too long for August 2025")
                return None
                
            random_day_offset = random.randint(0, days_range - 1)
            start_date = month_start + timedelta(days=random_day_offset)
            
            # Calculate end date using hotel convention: N-day trip means N-1 nights
            end_date = start_date + timedelta(days=duration_days - 1)
            
            context["START_DATE"] = start_date.strftime("%Y-%m-%d")
            context["END_DATE"] = end_date.strftime("%Y-%m-%d")
        
        # Handle fixed date ranges for business travel archetypes
        if "START_DATES" in substitutions:
            start_date_str = substitutions['START_DATES']
            if "DURATIONS" in substitutions:
                duration_days = substitutions['DURATIONS']
                start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
                # Hotel convention: N-day trip means N-1 nights
                end_date = start_date + timedelta(days=duration_days - 1)
                
                # Check if end date exceeds August 31, 2025
                aug_31_2025 = datetime(2025, 8, 31)
                if end_date > aug_31_2025:
                    print(f"    Skipping task: trip from {start_date_str} for {duration_days} days would end on {end_date.strftime('%Y-%m-%d')}, which exceeds Aug 31, 2025")
                    return None
                    
                context["START_DATE"] = start_date_str
                context["END_DATE"] = end_date.strftime("%Y-%m-%d")

        # 4. Recursively substitute placeholders in templates
        filled_initial_constraints = substitute_placeholders(archetype["initial_constraints"], context)
        filled_progressive_constraints = substitute_placeholders(archetype["progressive_constraints"], context)
        filled_utility_objective = substitute_placeholders(archetype["utility_objective"], context)
        filled_description = substitute_placeholders(archetype["description"], context)

        # 5. Generate a natural user query using the LLM (complex version for multi-component travel)
        natural_user_query = generate_natural_user_query_complex(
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
        
        # 6. Validate that all placeholders have been replaced
        remaining_placeholders = check_for_placeholders(task)
        if remaining_placeholders:
            print(f"    ❌ Task contains unresolved placeholders:")
            for placeholder in remaining_placeholders:
                print(f"       {placeholder}")
            return None
        
        return task
        
    except Exception as e:
        print(f"    ❌ Error generating complex task: {e}")
        import traceback
        traceback.print_exc()
        return None


def generate_and_solve_complex_tasks_for_archetype(
    archetype: Dict, 
    solver: ComplexGroundTruthSolver,
    target_tasks: int = 3,
    max_attempts: int = 50,
    seed_base: int = 42
) -> Tuple[List[Dict], Dict]:
    """
    Generate and solve complex tasks for a single archetype until target is reached.
    
    Args:
        archetype: Complex archetype dictionary
        solver: Complex ground truth solver instance
        target_tasks: Target number of successfully solved tasks (default: 3)
        max_attempts: Maximum generation attempts (default: 50)
        seed_base: Base seed for reproducibility
    
    Returns:
        Tuple of (successful_tasks_list, stats_dict)
    """
    archetype_id = archetype['archetype_id']
    print(f"\n🎯 Processing complex archetype: {archetype_id}")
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
        
        # Generate complex task
        task = generate_single_complex_task_for_archetype(archetype, seed=task_seed)
        if task is None:
            generation_failures += 1
            print(f"   ❌ Generation failed")
            continue
        
        print(f"   ✅ Generated task: {task['task_id']}")
        
        # Solve task with complex solver
        try:
            ground_truth = solver.solve_task(task)
            
            # Check if task has feasible solutions and passes validation
            if ground_truth.get('feasible_count', 0) > 0 and 'error' not in ground_truth:
                # Save feasible solutions only for validated tasks
                solver.save_feasible_solutions_for_task(task, ground_truth)

                task['ground_truth'] = ground_truth
                successful_tasks.append(task)
                print(f"   ✅ Solved successfully! ({len(successful_tasks)}/{target_tasks} complete)")
                print(f"      Feasible combinations: {ground_truth['feasible_count']}, Utility: {ground_truth['utility']:.3f}")
                # Use standardized structure (both tiers now use the same format)
                optimal_details = ground_truth.get('optimal_choice_details', {})
                total_cost = optimal_details.get('trip_summary', {}).get('total_cost', 0)
                print(f"      Optimal cost: ${total_cost:.2f}")
                
                flight_id = ground_truth.get('flight_package_id', 'Unknown')
                hotel_name = optimal_details.get('hotel_info', {}).get('name', 'Unknown')
                permit_count = len(ground_truth.get('permit_ids', []))
                if permit_count > 0:
                    print(f"      Flight: {flight_id}, Hotel: {hotel_name}, Permits: {permit_count}")
                else:
                    print(f"      Flight: {flight_id}, Hotel: {hotel_name}")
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


def generate_and_solve_all_complex_archetypes(
    archetypes_path: str = 'tasks_complex_archetypes.json',
    output_path: str = 'complex_sampled_tasks.jsonl',
    target_tasks_per_archetype: int = 3,
    max_attempts_per_archetype: int = 50,
    seed: int = 42,
    specific_archetype_id: Optional[str] = None,
    first_n_archetypes: Optional[int] = None,
    append_mode: bool = False
) -> None:
    """
    Main function: Generate and solve complex tasks for all archetypes or specific ones.
    
    Args:
        archetypes_path: Path to complex task archetypes JSON file
        output_path: Path to output JSONL file  
        target_tasks_per_archetype: Target tasks per archetype (default: 3)
        max_attempts_per_archetype: Max generation attempts per archetype (default: 50)
        seed: Random seed for reproducibility (default: 42)
        specific_archetype_id: Generate tasks for only this archetype ID (default: None)
        first_n_archetypes: Process only first N archetypes (default: None)
        append_mode: Append to existing output file (default: False)
    """
    print(f"🚀 Complex Multi-Component Task Generation (Flight + Hotel)")
    print(f"   Target: {target_tasks_per_archetype} tasks per archetype")
    print(f"   Max attempts: {max_attempts_per_archetype} per archetype")
    print(f"   Seed: {seed}")
    if specific_archetype_id:
        print(f"   🎯 Specific archetype: {specific_archetype_id}")
    elif first_n_archetypes:
        print(f"   🎯 Processing first {first_n_archetypes} archetypes")
    if append_mode:
        print(f"   📎 Append mode: Will append to existing {output_path}")
    
    # Load complex archetypes
    try:
        with open(archetypes_path, 'r') as f:
            archetypes = json.load(f)
        print(f"📋 Loaded {len(archetypes)} complex archetypes from {archetypes_path}")
    except FileNotFoundError:
        print(f"❌ Error: Complex archetypes file not found at {archetypes_path}")
        return
    except json.JSONDecodeError:
        print(f"❌ Error: Could not decode JSON from {archetypes_path}")
        return
    
    # Filter archetypes based on parameters
    if specific_archetype_id:
        matching_archetypes = [a for a in archetypes if a.get('archetype_id') == specific_archetype_id]
        if not matching_archetypes:
            print(f"❌ Error: No archetype found with ID '{specific_archetype_id}'")
            print(f"   Available archetypes: {[a.get('archetype_id') for a in archetypes]}")
            return
        archetypes = matching_archetypes
        print(f"✅ Filtered to specific archetype: {specific_archetype_id}")
    elif first_n_archetypes and first_n_archetypes < len(archetypes):
        archetypes = archetypes[:first_n_archetypes]
        print(f"✅ Processing first {first_n_archetypes} archetypes: {[a.get('archetype_id') for a in archetypes]}")
    
    # Initialize complex solver
    try:
        solver = ComplexGroundTruthSolver()
        print("✅ Complex ground truth solver initialized (flight+hotel support)")
    except Exception as e:
        print(f"❌ Error initializing complex solver: {e}")
        return
    
    # Process each archetype
    all_successful_tasks = []
    all_stats = []
    total_start_time = datetime.now()
    
    for i, archetype in enumerate(archetypes):
        archetype_start_time = datetime.now()
        print(f"\n{'='*80}")
        print(f"Processing archetype {i+1}/{len(archetypes)}")
        print(f"Archetype: {archetype.get('archetype_id', 'unknown')}")
        print(f"Comment: {archetype.get('comment', 'N/A')}")
        
        successful_tasks, stats = generate_and_solve_complex_tasks_for_archetype(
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
    print(f"🎉 COMPLEX TASK GENERATION COMPLETE")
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
    
    print(f"\n🎯 MULTI-COMPONENT FEATURES:")
    print(f"   ✅ Flight + Hotel coordination")
    print(f"   ✅ Airport choice optimization")
    print(f"   ✅ Cross-component utilities")
    print(f"   ✅ Total cost optimization")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Complex multi-component archetype task generation and solving")
    parser.add_argument(
        "--archetypes", "-a",
        default="tasks_complex_archetypes.json",
        help="Path to complex task archetypes JSON file (default: tasks_complex_archetypes.json)"
    )
    parser.add_argument(
        "--output", "-o", 
        default="complex_sampled_tasks.jsonl",
        help="Output JSONL file path (default: complex_sampled_tasks.jsonl)"
    )
    parser.add_argument(
        "--target", "-t",
        type=int,
        default=10,
        help="Target tasks per archetype (default: 3)"
    )
    parser.add_argument(
        "--max-attempts", "-m",
        type=int, 
        default=50,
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
        help="Generate tasks for only this specific archetype ID (default: None)"
    )
    parser.add_argument(
        "--first-n", "-n",
        type=int,
        default=None,
        help="Process only first N archetypes (default: 5 for Tier 1)"
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to existing output file instead of overwriting (default: False)"
    )
    
    args = parser.parse_args()
    
    generate_and_solve_all_complex_archetypes(
        archetypes_path=args.archetypes,
        output_path=args.output,
        target_tasks_per_archetype=args.target,
        max_attempts_per_archetype=args.max_attempts,
        seed=args.seed,
        specific_archetype_id=args.archetype_id,
        first_n_archetypes=args.first_n,
        append_mode=args.append
    )