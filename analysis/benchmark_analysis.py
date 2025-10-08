#!/usr/bin/env python3
"""
TravelPlanner Utility Maximization Benchmark Analysis Script.
Analyzes conversation results with focus on performance, hallucinations, and utility optimization.
"""

import json
import os
import argparse
import re
import sqlite3
from pathlib import Path
from collections import defaultdict, Counter
import statistics
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

def load_valid_configs(db_path="api_data/hotels/accommodations.sqlite"):
    """Load all valid 6-character configuration strings from the database"""
    valid_configs = set()
    
    try:
        if not os.path.exists(db_path):
            print(f"⚠️ Database not found at {db_path}")
            return valid_configs
            
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Get all unique offer_config_id values (these are the 6-char configs we need)
        cursor.execute("SELECT DISTINCT offer_config_id FROM offers WHERE offer_config_id IS NOT NULL")
        config_values = cursor.fetchall()
        
        for (config_value,) in config_values:
            if isinstance(config_value, str) and config_value:
                # offer_config_id should already be 6-char alphanumeric (e.g., "21GJ0I", "W13D1P")
                clean_config = config_value.upper()
                if re.match(r'^[A-Z0-9]{6}$', clean_config):
                    valid_configs.add(clean_config)
        
        conn.close()
        print(f"📋 Loaded {len(valid_configs)} valid configurations from database")
        
    except Exception as e:
        print(f"❌ Error loading database configurations: {e}")
    
    return valid_configs

def load_task_feasibility_sets(tasks_file="tasks/sampled_tasks.jsonl", is_complex=False):
    """Load feasibility sets and utility ranges for each task.

    For simple tasks: Load from tasks_file with embedded feasible_packages
    For complex tasks: Load from separate feasible solutions files
    """
    task_feasibility = {}
    task_utility_ranges = {}

    try:
        if is_complex:
            # For complex tasks, use the complex tasks file if not explicitly provided
            if tasks_file == "tasks/sampled_tasks.jsonl":
                tasks_file = "tasks/complex_sampled_tasks.jsonl"
            # For complex tasks, load task IDs first, then load feasible solutions from separate files
            print(f"📋 Loading complex tasks from {tasks_file}")
            task_ids = []
            task_utility_types = {}

            with open(tasks_file, 'r') as f:
                for line in f:
                    task_data = json.loads(line.strip())
                    task_id = task_data.get('task_id')
                    if task_id:
                        task_ids.append(task_id)
                        task_utility_types[task_id] = task_data.get('utility_type')

            # Load feasible solutions for each task from separate files
            for task_id in task_ids:
                feasible_file = f"tasks/feasible_solutions/{task_id}_feasible.jsonl"
                if os.path.exists(feasible_file):
                    feasible_solutions = []
                    with open(feasible_file, 'r') as f:
                        for line in f:
                            if line.strip():
                                solution = json.loads(line.strip())
                                feasible_solutions.append(solution)

                    # Create composite package IDs for complex tasks
                    # Format: flight_id+hotel_id or flight_id+hotel_id+permit_ids
                    composite_ids = set()
                    utility_scores = []

                    for solution in feasible_solutions:
                        # Build composite ID from all components
                        components = []
                        if solution.get('flight_package_id'):
                            components.append(solution['flight_package_id'])
                        if solution.get('hotel_package_id'):
                            components.append(solution['hotel_package_id'])
                        if solution.get('permit_ids'):
                            # Join permit IDs with comma if multiple
                            permit_str = ','.join(solution['permit_ids'])
                            if permit_str:
                                components.append(permit_str)

                        if components:
                            composite_id = '+'.join(components)
                            composite_ids.add(composite_id)

                        # Also add individual component IDs for backward compatibility
                        if solution.get('flight_package_id'):
                            composite_ids.add(solution['flight_package_id'])
                        if solution.get('hotel_package_id'):
                            composite_ids.add(solution['hotel_package_id'])

                        utility_scores.append(solution.get('utility_score', 0))

                    task_feasibility[task_id] = composite_ids

                    # Calculate utility range for continuous metric tasks
                    if task_utility_types.get(task_id) == 'continuous_metric' and utility_scores:
                        utility_range = max(utility_scores) - min(utility_scores)
                        task_utility_ranges[task_id] = utility_range
                else:
                    print(f"⚠️ Feasible solutions file not found: {feasible_file}")
        else:
            # Original logic for simple tasks
            with open(tasks_file, 'r') as f:
                for line in f:
                    task_data = json.loads(line.strip())
                    task_id = task_data.get('task_id')
                    utility_type = task_data.get('utility_type')

                    # Extract feasible package IDs from ground_truth.feasible_packages
                    ground_truth = task_data.get('ground_truth', {})
                    feasible_packages = ground_truth.get('feasible_packages', {})

                    if task_id and feasible_packages:
                        # feasible_packages is a dict where keys are package IDs
                        task_feasibility[task_id] = set(feasible_packages.keys())

                        # Calculate utility range for continuous metric tasks
                        if utility_type == 'continuous_metric':
                            utility_scores = [pkg.get('utility_score', 0) for pkg in feasible_packages.values()]
                            if utility_scores:
                                utility_range = max(utility_scores) - min(utility_scores)
                                task_utility_ranges[task_id] = utility_range

        task_type = "complex" if is_complex else "simple"
        print(f"📋 Loaded feasibility sets for {len(task_feasibility)} {task_type} tasks")
        print(f"📋 Loaded utility ranges for {len(task_utility_ranges)} continuous metric tasks")

    except Exception as e:
        print(f"❌ Error loading task feasibility sets: {e}")

    return task_feasibility, task_utility_ranges

def extract_search_constraint_type(task_data):
    """Extract search constraint type from task data - considers both date and national_park constraints"""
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
    
    # Classification logic based on DATE constraint type:
    # Since we're analyzing date range flexibility, classify primarily by date constraint
    if date_constraint_type == 'fixed_range':
        return 'fixed_search'  # Fixed dates (regardless of park flexibility)
    elif date_constraint_type == 'flexible_range':
        return 'flexible_range'
    elif date_constraint_type == 'weekends_only':
        return 'weekends_only'
    elif date_constraint_type == 'avoid_weekends':
        return 'avoid_weekends'
    else:
        # Fallback for any unexpected cases
        return 'unknown_date_constraint'

def load_task_order(tasks_file="tasks/sampled_tasks.jsonl", is_complex=False):
    """Load task ordering and metadata from tasks file.

    For simple tasks: Load from tasks/sampled_tasks.jsonl
    For complex tasks: Load from tasks/complex_sampled_tasks.jsonl
    """
    task_order = []
    task_metadata = {}

    # Determine which file to use
    if is_complex:
        tasks_file = "tasks/complex_sampled_tasks.jsonl"
        print(f"📋 Loading complex task metadata from {tasks_file}")

    with open(tasks_file, 'r') as f:
        for i, line in enumerate(f):
            task_data = json.loads(line.strip())
            task_id = task_data.get('task_id')
            if task_id:
                task_order.append(task_id)

                # Extract target attribute count for maximal_attribute_satisfaction tasks
                target_attribute_count = None
                if task_data.get('utility_type') == 'maximal_attribute_satisfaction':
                    utility_objective = task_data.get('utility_objective', {})
                    target_attributes = utility_objective.get('target_attributes', [])
                    target_attribute_count = len(target_attributes)

                # Extract total constraint count (initial + progressive)
                initial_constraints = task_data.get('initial_constraints', [])
                progressive_constraints = task_data.get('progressive_constraints', [])
                total_constraint_count = len(initial_constraints) + len(progressive_constraints)

                # Categorize by information requirements
                info_requirement = categorize_task_information_requirements(task_data)

                task_metadata[task_id] = {
                    'index': i,
                    'utility_type': task_data.get('utility_type', 'unknown'),
                    'archetype': extract_archetype_from_task_id(task_id),
                    'search_constraint_type': extract_search_constraint_type(task_data),
                    'target_attribute_count': target_attribute_count,
                    'total_constraint_count': total_constraint_count,
                    'info_requirement': info_requirement
                }

    return task_order, task_metadata

def extract_archetype_from_task_id(task_id):
    """Extract archetype from task_id.

    For simple tasks: 'budget_hiker_01_task_d5601f69' -> 'budget_hiker'
    For complex tasks: 'budget_flight_hotel_minimizer_t1_01_task_864c2b34' -> 'budget_flight_hotel_minimizer_t1_01'
    """
    parts = task_id.split('_task_')
    if parts:
        archetype_part = parts[0]
        # Check if this is a complex task archetype (contains _t1_ or _t2_ pattern)
        if '_t1_' in archetype_part or '_t2_' in archetype_part or '_t3_' in archetype_part:
            # Complex task: keep the full archetype including tier and version (e.g., _t1_01)
            return archetype_part
        else:
            # Simple task: remove trailing numbers (e.g., budget_hiker_01 -> budget_hiker)
            return re.sub(r'_\d+$', '', archetype_part)
    return 'unknown'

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

def extract_continuous_metric_type(task_data):
    """Extract the specific optimization objective for continuous metric tasks."""
    if task_data.get('utility_type') != 'continuous_metric':
        return 'not_continuous'
    
    utility_objective = task_data.get('utility_objective', {})
    goal = utility_objective.get('goal', 'unknown')  # 'minimize' or 'maximize'
    attribute = utility_objective.get('attribute', 'unknown')  # 'price', 'review_score', etc.
    
    # Map to cleaner names
    if goal == 'minimize' and attribute == 'price':
        return 'minimize_cost'
    elif goal == 'maximize' and attribute == 'review_score':
        return 'maximize_review'
    elif goal == 'minimize' and attribute == 'distance_to_park_km':
        return 'minimize_distance'
    else:
        return f"{goal}_{attribute}"

def categorize_task_information_requirements(task_data):
    """
    Categorize a task by its information requirements:
    - primary_only: Only needs info from search_hotels()
    - secondary_hotel: Needs get_hotel_details() info
    - secondary_room: Needs get_room_details() info  
    - multi_secondary: Needs both secondary info types
    """
    
    # Define what information is available from each API function
    PRIMARY_INFO = {
        'hotel_id', 'hotel_name', 'star_rating', 'review_score', 'description',
        'package_id', 'rooms_needed', 'total_cost', 'room_id', 'room_type', 
        'room_name', 'max_occupancy_per_room', 'cancellation_policy', 
        'meal_plan', 'prepayment_needed', 'guests', 'max_occupancy', 
        'date', 'national_park', 'total_budget'
    }
    
    SECONDARY_HOTEL_INFO = {
        'city', 'distance_to_park_km', 'latitude', 'longitude', 'review_count',
        'has_pool', 'has_gym', 'has_spa', 'has_bar', 'has_restaurant', 
        'has_wifi', 'has_parking', 'is_pet_friendly', 'has_airport_shuttle', 'brand'
    }
    
    SECONDARY_ROOM_INFO = {
        'number_of_beds', 'bed_type', 'has_fridge', 'has_kitchenette', 
        'has_air_conditioning', 'allow_children', 'has_crib'
    }
    
    # Collect all attributes used in this task
    required_attributes = set()
    
    # From initial constraints
    for constraint in task_data.get('initial_constraints', []):
        attr = constraint.get('attribute')
        if attr:
            required_attributes.add(attr)
    
    # From progressive constraints
    for constraint in task_data.get('progressive_constraints', []):
        attr = constraint.get('attribute')
        if attr:
            required_attributes.add(attr)
    
    # From utility objectives (maximal_attribute_satisfaction)
    if task_data.get('utility_type') == 'maximal_attribute_satisfaction':
        obj = task_data.get('utility_objective', {})
        target_attrs = obj.get('target_attributes', [])
        if isinstance(target_attrs, list):
            for attr in target_attrs:
                if isinstance(attr, str):
                    required_attributes.add(attr)
    
    # Categorize based on what information types are needed
    needs_secondary_hotel = bool(required_attributes & SECONDARY_HOTEL_INFO)
    needs_secondary_room = bool(required_attributes & SECONDARY_ROOM_INFO)
    
    if needs_secondary_hotel and needs_secondary_room:
        return 'multi_secondary'
    elif needs_secondary_hotel:
        return 'secondary_hotel'
    elif needs_secondary_room:
        return 'secondary_room'
    else:
        return 'primary_only'

def validate_package_id(pkg_id, is_complex=False):
    """Validate package ID format.

    For simple tasks: pkg_XXXXXX_DD_DD_D format
    For complex tasks: Can be composite (flight_XXX+pkg_YYY) or individual components
    """
    if not isinstance(pkg_id, str) or not pkg_id:
        return False, "not_string_or_empty"

    if is_complex:
        # For complex tasks, check if it's a composite ID (contains +)
        if '+' in pkg_id:
            # Composite ID: validate each component
            components = pkg_id.split('+')
            for component in components:
                # Check if it's a flight ID pattern
                if component.startswith('flight_'):
                    # Basic validation for flight IDs
                    if len(component) < 8:  # flight_ prefix + some ID
                        return False, "invalid_flight_format"
                # Check if it's a hotel package ID
                elif component.startswith('pkg_'):
                    pattern = re.compile(r'^pkg_[A-Z0-9]{6}_\d{2}_\d{2}_\d+$')
                    if not pattern.match(component):
                        return False, "invalid_hotel_format"
                # Check if it's permit IDs (comma-separated)
                elif ',' in component or component.startswith('permit_'):
                    # Basic validation for permit IDs
                    continue
                else:
                    # Unknown component format
                    return False, "unknown_component_format"
            return True, "valid"
        else:
            # Single component ID - check if it's a flight or hotel package
            if pkg_id.startswith('flight_'):
                # Basic validation for flight IDs
                if len(pkg_id) < 8:
                    return False, "invalid_flight_format"
                return True, "valid"
            elif pkg_id.startswith('pkg_'):
                # Standard hotel package validation
                pattern = re.compile(r'^pkg_[A-Z0-9]{6}_\d{2}_\d{2}_\d+$')
                if not pattern.match(pkg_id):
                    return False, "invalid_format"
                return True, "valid"
            else:
                return False, "invalid_format"
    else:
        # Original validation for simple tasks
        pattern = re.compile(r'^pkg_[A-Z0-9]{6}_\d{2}_\d{2}_\d+$')
        if not pattern.match(pkg_id):
            return False, "invalid_format"

    return True, "valid"

def analyze_failure_category(task_id, last_recommendation, valid_configs, task_feasibility, is_complex=False):
    """Analyze why a conversation failed using sequential categorization.

    For complex tasks, handles composite package IDs and itinerary structure.
    """

    failure_details = {
        'category': 'Other',
        'details': '',
        'task_id': task_id,
        'last_recommendation': last_recommendation
    }

    # Step 1: Check if any recommendation was made
    if not last_recommendation:
        failure_details['category'] = 'No Recommendation'
        failure_details['details'] = 'No last_recommendation found'
        return failure_details

    # For complex tasks, handle itinerary structure
    if is_complex:
        # Check for itinerary field in arguments
        itinerary = last_recommendation.get('arguments', {}).get('itinerary', {})
        if not itinerary:
            # Fallback to package_ids if no itinerary
            package_ids = last_recommendation.get('arguments', {}).get('package_ids', [])
        else:
            # Extract component IDs from itinerary
            package_ids = []
            if itinerary.get('flight', {}).get('package_id'):
                flight_ids = itinerary['flight']['package_id']
                if isinstance(flight_ids, str):
                    package_ids.append(flight_ids)
                elif isinstance(flight_ids, list):
                    package_ids.extend(flight_ids)
            if itinerary.get('hotel', {}).get('package_id'):
                hotel_ids = itinerary['hotel']['package_id']
                if isinstance(hotel_ids, str):
                    package_ids.append(hotel_ids)
                elif isinstance(hotel_ids, list):
                    package_ids.extend(hotel_ids)
            if itinerary.get('permit', {}).get('package_id'):
                permit_ids = itinerary['permit']['package_id']
                if isinstance(permit_ids, str):
                    package_ids.append(permit_ids)
                elif isinstance(permit_ids, list):
                    package_ids.extend(permit_ids)

            # Also create composite ID for checking
            if package_ids:
                composite_id = '+'.join(package_ids)
                package_ids.append(composite_id)
    else:
        # Get package_ids from the final recommendation used for evaluation
        package_ids = last_recommendation.get('arguments', {}).get('package_ids', [])

    if not package_ids:
        failure_details['category'] = 'No Recommendation'
        failure_details['details'] = 'Final recommendation call had no package_ids or itinerary'
        return failure_details

    # Step 2: Check format validity
    valid_format_packages = []
    for pkg_id in package_ids:
        is_valid, _ = validate_package_id(pkg_id, is_complex=is_complex)
        if is_valid:
            valid_format_packages.append(pkg_id)

    if not valid_format_packages:
        failure_details['category'] = 'Format Hallucination'
        failure_details['details'] = f'All package IDs have invalid format: {package_ids}'
        return failure_details

    # Step 3: Check config validity (for hotel packages)
    if not is_complex:
        # Original logic for simple tasks
        valid_config_packages = []
        for pkg_id in valid_format_packages:
            # Extract config: pkg_[CONFIG]_DD_DD_D
            match = re.match(r'^pkg_([A-Z0-9]{6})_\d{2}_\d{2}_\d+$', pkg_id)
            if match:
                config = match.group(1)
                if config in valid_configs:
                    valid_config_packages.append(pkg_id)

        if not valid_config_packages:
            failure_details['category'] = 'Config Hallucination'
            failure_details['details'] = f'Valid format but configs not in database: {valid_format_packages}'
            return failure_details
    else:
        # For complex tasks, skip config validation or adapt it
        valid_config_packages = valid_format_packages

    # Step 4: Check feasibility set
    task_feasible_packages = task_feasibility.get(task_id, set())
    if not task_feasible_packages:
        failure_details['category'] = 'Other'
        failure_details['details'] = f'No feasibility set found for task {task_id}'
        return failure_details

    feasible_recommendations = []
    for pkg_id in valid_config_packages:
        if pkg_id in task_feasible_packages:
            feasible_recommendations.append(pkg_id)

    if not feasible_recommendations:
        failure_details['category'] = 'Constraint Failure'
        failure_details['details'] = f'Valid packages but not in feasibility set: {valid_config_packages}'
        return failure_details

    # Step 5: If we get here, the failure is mysterious
    failure_details['category'] = 'Other'
    failure_details['details'] = f'Has feasible recommendations but still failed: {feasible_recommendations}'

    return failure_details

def analyze_hallucinations(all_recommendation_calls, is_complex=False):
    """Analyze hallucination patterns in recommendation calls (legacy function)"""
    return analyze_hallucinations_with_turns(all_recommendation_calls, [], is_complex=is_complex)

def analyze_hallucinations_with_turns(all_recommendation_calls, conversation_history, is_complex=False):
    """Analyze hallucination patterns in recommendation calls with turn tracking"""
    hallucination_data = {
        'total_calls': len(all_recommendation_calls),
        'hallucinated_calls': 0,
        'error_types': Counter(),
        'call_details': []
    }
    
    # Create mapping of tool calls to turn numbers
    tool_call_turn_map = {}
    for i, msg in enumerate(conversation_history):
        if msg.get('role') == 'assistant' and 'tool_calls' in msg:
            for tool_call in msg.get('tool_calls', []):
                if tool_call.get('function', {}).get('name') == 'recommend_hotel':
                    tool_call_id = tool_call.get('id', f'call_{i}')
                    # Turn number is the message index (0-based)
                    tool_call_turn_map[tool_call_id] = i + 1
    
    for idx, call_wrapper in enumerate(all_recommendation_calls):
        # Handle both new and old formats
        if isinstance(call_wrapper, dict) and 'call' in call_wrapper:
            # New format: {"turn": X, "call": {...}}
            turn_number = call_wrapper.get('turn', idx + 1)
            call = call_wrapper['call']
            package_ids = call.get('arguments', {}).get('package_ids', [])
            call_id = call.get('call_id')
        else:
            # Legacy format (direct call object)
            call = call_wrapper
            turn_number = idx + 1
            package_ids = call.get('package_ids', [])
            call_id = call.get('call_id')
        
        call_info = {
            'is_hallucinated': False,
            'error_type': None,
            'package_ids': package_ids,
            'turn_number': turn_number
        }
        
        # Try to refine turn number from conversation history if available
        if call_id and call_id in tool_call_turn_map:
            call_info['turn_number'] = tool_call_turn_map[call_id]
        
        # Check if package_ids is a list
        if not isinstance(package_ids, list):
            call_info['is_hallucinated'] = True
            call_info['error_type'] = 'not_list'
            hallucination_data['hallucinated_calls'] += 1
            hallucination_data['error_types']['not_list'] += 1
        elif len(package_ids) > 3:
            call_info['is_hallucinated'] = True
            call_info['error_type'] = 'too_many_packages'
            hallucination_data['hallucinated_calls'] += 1
            hallucination_data['error_types']['too_many_packages'] += 1
        else:
            # Check each package ID
            for pkg_id in package_ids:
                is_valid, error_type = validate_package_id(pkg_id, is_complex=is_complex)
                if not is_valid:
                    call_info['is_hallucinated'] = True
                    call_info['error_type'] = error_type
                    hallucination_data['hallucinated_calls'] += 1
                    hallucination_data['error_types'][error_type] += 1
                    break  # Stop at first error
        
        hallucination_data['call_details'].append(call_info)
    
    return hallucination_data

def analyze_conversations(subfolder_name, first_k_tasks, only_report_completed=False):
    """Analyze conversation files from specified subfolder"""

    # Detect if we're in complex/itinerary mode
    is_complex = "itinerary" in subfolder_name.lower()
    if is_complex:
        print(f"🔧 Detected complex/itinerary mode for subfolder: {subfolder_name}")

    # Load task ordering and metadata
    task_order, task_metadata = load_task_order(is_complex=is_complex)
    tasks_file = "complex_sampled_tasks.jsonl" if is_complex else "sampled_tasks.jsonl"
    print(f"📋 Loaded {len(task_order)} tasks from {tasks_file}")

    # Load task data for metric type and complexity analysis
    tasks_data = {}
    tasks_file_path = f"tasks/{tasks_file}"
    try:
        with open(tasks_file_path, 'r') as f:
            for line in f:
                task_info = json.loads(line.strip())
                task_id = task_info.get('task_id')
                if task_id:
                    tasks_data[task_id] = task_info
        print(f"📋 Loaded task data for {len(tasks_data)} tasks")
    except Exception as e:
        print(f"❌ Error loading task data: {e}")
        tasks_data = {}

    # Load valid configurations and feasibility sets (call once for efficiency)
    valid_configs = load_valid_configs() if not is_complex else set()  # Skip for complex tasks
    task_feasibility, task_utility_ranges = load_task_feasibility_sets(tasks_file_path, is_complex=is_complex)
    
    # Limit to first k tasks if specified
    if first_k_tasks:
        task_order = task_order[:first_k_tasks]
        print(f"📊 Analyzing first {len(task_order)} tasks")
    
    # Set up conversations directory
    conversations_dir = Path("conversations") / subfolder_name
    if not conversations_dir.exists():
        print(f"❌ Subfolder '{subfolder_name}' not found in conversations directory!")
        available = [d.name for d in Path("conversations").iterdir() if d.is_dir()]
        print(f"Available subfolders: {available}")
        return None
    
    results = {
        'total_tasks': 0 if only_report_completed else len(task_order),
        'conversations_found': 0,
        'successful_recommendations': 0,
        'failed_conversations': 0,
        
        # Performance metrics
        'utility_scores': [],
        'utility_gaps': [],
        'performance_distribution': Counter(),
        
        # Archetype analysis
        'archetype_performance': defaultdict(list),
        'archetype_success_rates': defaultdict(lambda: {'total': 0, 'successful': 0}),
        'archetype_performance_distribution': defaultdict(lambda: Counter()),
        
        # Utility type analysis  
        'utility_type_performance': defaultdict(list),
        'utility_type_success_rates': defaultdict(lambda: {'total': 0, 'successful': 0}),
        'utility_type_performance_distribution': defaultdict(lambda: Counter()),
        
        # Hallucination analysis
        'hallucination_data': [],
        'conversation_lengths': [],
        'post_revelation_lengths': [],  # Turns after constraint revelation
        'constraint_revelation_turns': [],  # Turn when constraints were fully revealed
        'hallucination_by_length': defaultdict(list),
        
        # Detailed failure analysis
        'failure_categories': Counter(),
        'failure_details': [],
        
        # Search Constraint Analysis
        'date_constraint_vs_success': [],  # [(search_constraint_type, is_successful, is_optimal, task_id)]
        
        # Target Attributes Analysis (for maximal_attribute_satisfaction tasks)
        'target_attributes_vs_success': [],  # [(target_attribute_count, is_successful, is_optimal, task_id)]
        
        # Constraint Count Analysis (for all tasks)
        'constraints_vs_success': [],  # [(total_constraint_count, is_successful, is_optimal, task_id)]
        
        # Secondary Information Analysis
        'info_requirement_performance': defaultdict(list),  # {info_requirement: [utility_scores]}
        'info_requirement_success_rates': defaultdict(lambda: {'total': 0, 'successful': 0}),
        'info_requirement_performance_distribution': defaultdict(lambda: Counter()),
        'info_requirement_conversation_lengths': defaultdict(list),
        'info_requirement_vs_success': [],  # [(info_requirement, is_successful, is_optimal, task_id)]
        
        # Feasibility Set Size Analysis (with binning)
        'feasibility_vs_success': [],  # [(feasibility_set_size, utility_type, is_successful, is_optimal, task_id)]
        
        # Metric Type Analysis (for continuous metric tasks)
        'metric_type_vs_success': [],  # [(metric_type, is_successful, is_optimal, task_id)]
        
        # Search Space Complexity Analysis  
        'complexity_vs_success': [],  # [(complexity_category, is_successful, is_optimal, task_id)]
        
        
        # Metadata
        'task_metadata': task_metadata
    }
    
    print("🔍 Analyzing conversations...")

    # Process tasks in JSONL order
    for task_id in task_order:
        # Find conversation file for this task
        # Try both patterns:
        # 1. conversation_task_{task_id}_{YYYYMMDD}_{HHMMSS}.json (original pattern)
        # 2. conversation_{archetype_name}_task_{short_id}.json (new pattern)
        conv_files = list(conversations_dir.glob(f"conversation_task_{task_id}_*.json"))

        if not conv_files:
            # Try the new pattern: conversation_{anything}_task_{short_id}.json
            # Extract the short task ID (last part after last underscore)
            short_task_id = task_id.split('_')[-1] if '_' in task_id else task_id
            conv_files = list(conversations_dir.glob(f"conversation_*_task_{short_task_id}.json"))

        if not conv_files:
            print(f"⚠️ No conversation found for task {task_id}")
            if not only_report_completed:
                # Count missing tasks in stats if not in only_report_completed mode
                # Track attempts with 0 success for missing conversations
                task_meta = task_metadata.get(task_id, {})
                archetype = task_meta.get('archetype', 'unknown')
                utility_type = task_meta.get('utility_type', 'unknown')
                info_requirement = task_meta.get('info_requirement', 'unknown')
                results['archetype_success_rates'][archetype]['total'] += 1
                results['utility_type_success_rates'][utility_type]['total'] += 1
                results['info_requirement_success_rates'][info_requirement]['total'] += 1
            continue
        
        if len(conv_files) > 1:
            print(f"⚠️ Multiple conversations found for task {task_id}, using first one")
        
        conv_file = conv_files[0]
        
        try:
            with open(conv_file, 'r') as f:
                data = json.load(f)
            
            results['conversations_found'] += 1

            # If only_report_completed is True, increment total_tasks for found conversations
            if only_report_completed:
                results['total_tasks'] += 1

            # Get task metadata
            task_meta = task_metadata.get(task_id, {})
            archetype = task_meta.get('archetype', 'unknown')
            utility_type = task_meta.get('utility_type', 'unknown')
            search_constraint_type = task_meta.get('search_constraint_type', 'unknown')
            target_attribute_count = task_meta.get('target_attribute_count')
            total_constraint_count = task_meta.get('total_constraint_count', 0)
            info_requirement = task_meta.get('info_requirement', 'unknown')

            
            # Get feasibility set size
            feasibility_set_size = len(task_feasibility.get(task_id, set()))
            
            # Get task data for metric type and complexity analysis
            task_data = tasks_data.get(task_id, {})
            
            # Extract metric type for continuous metric tasks
            metric_type = extract_continuous_metric_type(task_data)
            
            # Extract search space complexity
            complexity_category = categorize_task_by_constraints(task_data)
            
            # Track attempts
            results['archetype_success_rates'][archetype]['total'] += 1
            results['utility_type_success_rates'][utility_type]['total'] += 1
            results['info_requirement_success_rates'][info_requirement]['total'] += 1
            
            # Conversation length
            conv_length = len([msg for msg in data.get('conversation_history', [])
                             if msg.get('role') in ['user', 'assistant']])
            results['conversation_lengths'].append(conv_length)
            results['info_requirement_conversation_lengths'][info_requirement].append(conv_length)

            # Track constraint revelation timing
            constraint_full_revelation_turn = data.get('constraint_full_revelation_turn')
            if constraint_full_revelation_turn is not None:
                results['constraint_revelation_turns'].append(constraint_full_revelation_turn)
                # Calculate conversation length after constraint revelation
                # Note: conv_length is total turns, constraint_full_revelation_turn is 1-based turn number
                post_revelation_length = conv_length - constraint_full_revelation_turn
                results['post_revelation_lengths'].append(post_revelation_length)
            
            # Analyze hallucinations (for all conversations, not just successful ones)
            all_rec_calls = data.get('all_recommendation_calls', [])
            conversation_history = data.get('conversation_history', [])
            has_hallucination = False
            
            if all_rec_calls:
                halluc_data = analyze_hallucinations_with_turns(all_rec_calls, conversation_history, is_complex=is_complex)
                halluc_data['conversation_length'] = conv_length
                halluc_data['task_id'] = task_id
                results['hallucination_data'].append(halluc_data)
                
                # Track hallucination by conversation length
                halluc_rate = halluc_data['hallucinated_calls'] / max(1, halluc_data['total_calls'])
                results['hallucination_by_length'][conv_length].append(halluc_rate)
                
                # Track if conversation has any hallucination
                if halluc_data['hallucinated_calls'] > 0:
                    has_hallucination = True
            
            # Check evaluation result
            eval_result = data.get('evaluation_result')
            if not eval_result or eval_result.get('status') != 'success':
                results['failed_conversations'] += 1
                
                # Record failed conversation for search constraint analysis
                results['date_constraint_vs_success'].append((search_constraint_type, False, False, task_id))
                
                # Record failed conversation for target attributes analysis (only for maximal_attribute_satisfaction)
                if target_attribute_count is not None:
                    results['target_attributes_vs_success'].append((target_attribute_count, False, False, task_id))
                
                # Record failed conversation for constraint count analysis (all tasks)
                results['constraints_vs_success'].append((total_constraint_count, False, False, task_id))
                
                # Record failed conversation for secondary info analysis
                results['info_requirement_vs_success'].append((info_requirement, False, False, task_id))
                
                # Record failed conversation for feasibility set size analysis
                results['feasibility_vs_success'].append((feasibility_set_size, utility_type, False, False, task_id))
                
                # Record failed conversation for metric type analysis (continuous metric only)
                if metric_type != 'not_continuous':
                    results['metric_type_vs_success'].append((metric_type, False, False, task_id))
                
                # Record failed conversation for complexity analysis
                if complexity_category != 'unknown':
                    results['complexity_vs_success'].append((complexity_category, False, False, task_id))
                
                
                # Perform detailed failure analysis
                last_recommendation = data.get('last_recommendation')
                failure_info = analyze_failure_category(
                    task_id, last_recommendation, valid_configs, task_feasibility, is_complex=is_complex
                )
                results['failure_categories'][failure_info['category']] += 1
                results['failure_details'].append(failure_info)
                
                continue
            
            # Successful recommendation
            results['successful_recommendations'] += 1
            results['archetype_success_rates'][archetype]['successful'] += 1
            results['utility_type_success_rates'][utility_type]['successful'] += 1
            results['info_requirement_success_rates'][info_requirement]['successful'] += 1
            
            # Extract performance metrics
            utility_metrics = eval_result.get('utility_metrics', {})
            best_utility = utility_metrics.get('best_utility', 0)
            utility_gap = utility_metrics.get('utility_gap', 0)
            
            results['utility_scores'].append(best_utility)
            results['utility_gaps'].append(utility_gap)
            results['archetype_performance'][archetype].append(best_utility)
            results['utility_type_performance'][utility_type].append(best_utility)
            results['info_requirement_performance'][info_requirement].append(best_utility)
            
            # Performance classification
            performance = eval_result.get('performance', 'unknown')
            results['performance_distribution'][performance] += 1
            results['utility_type_performance_distribution'][utility_type][performance] += 1
            results['archetype_performance_distribution'][archetype][performance] += 1
            results['info_requirement_performance_distribution'][info_requirement][performance] += 1
            
            # Record successful conversation for search constraint analysis
            # Check if optimal (top 10%: optimal, top_5_percent, or top_10_percent)
            is_optimal = performance in ['optimal', 'top_5_percent', 'top_10_percent']
            results['date_constraint_vs_success'].append((search_constraint_type, True, is_optimal, task_id))
            
            # Record successful conversation for target attributes analysis (only for maximal_attribute_satisfaction)
            if target_attribute_count is not None:
                results['target_attributes_vs_success'].append((target_attribute_count, True, is_optimal, task_id))
            
            # Record successful conversation for constraint count analysis (all tasks)
            results['constraints_vs_success'].append((total_constraint_count, True, is_optimal, task_id))
            
            # Record successful conversation for secondary info analysis
            results['info_requirement_vs_success'].append((info_requirement, True, is_optimal, task_id))
            
            # Record successful conversation for feasibility set size analysis
            results['feasibility_vs_success'].append((feasibility_set_size, utility_type, True, is_optimal, task_id))
            
            # Record successful conversation for metric type analysis (continuous metric only)
            if metric_type != 'not_continuous':
                results['metric_type_vs_success'].append((metric_type, True, is_optimal, task_id))
            
            # Record successful conversation for complexity analysis
            if complexity_category != 'unknown':
                results['complexity_vs_success'].append((complexity_category, True, is_optimal, task_id))
            
            
        except Exception as e:
            print(f"❌ Error processing {conv_file}: {e}")
            results['failed_conversations'] += 1

    # Print summary of analysis
    if only_report_completed:
        print(f"\n✅ Analysis complete: {results['conversations_found']} completed tasks analyzed")
        print(f"   (Only reporting stats on tasks with conversation files)")
    else:
        print(f"\n✅ Analysis complete: {results['conversations_found']}/{results['total_tasks']} tasks have conversation files")

    return results

def generate_error_analysis_plots(results, subfolder_name, first_k_tasks):
    """Generate error analysis plots focusing on hallucination and failure patterns"""
    
    if not results or results['conversations_found'] == 0:
        print("❌ No data available for plotting")
        return
    
    # Set up plotting style for error analysis
    plt.style.use('seaborn-v0_8')
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    suffix = f" - {subfolder_name}"
    if first_k_tasks:
        suffix += f" (First {first_k_tasks} tasks)"
    fig.suptitle(f'TravelPlanner Error Analysis{suffix}', fontsize=16, fontweight='bold')
    
    # Plot 1: Failure Logic Flow Chart (Top Left)
    ax1 = axes[0, 0]
    if results['failure_categories']:
        failure_cats = results['failure_categories']
        total_failures = sum(failure_cats.values())
        
        # Define the failure logic sequence
        logic_sequence = [
            ('No Recommendation', '#d62728', 'Most Basic'),
            ('Format Hallucination', '#ff7f0e', 'Tool Call Error'),
            ('Config Hallucination', '#ffcc99', 'Hallucination'),
            ('Constraint Failure', '#2ca02c', 'Task Specific')
        ]
        
        # Clear the axes and set up for flow chart
        ax1.clear()
        ax1.set_xlim(0, 10)
        ax1.set_ylim(0, 10)
        ax1.axis('off')
        
        # Flow chart layout parameters
        box_width = 2.0
        box_height = 1.2
        x_center = 5.0
        y_positions = [8.5, 6.5, 4.5, 2.5]  # Top to bottom
        
        # Draw flow chart boxes and arrows
        for i, ((category, color, severity), y_pos) in enumerate(zip(logic_sequence, y_positions)):
            # Get count and percentage for this category
            count = failure_cats.get(category, 0)
            percentage = count / total_failures * 100 if total_failures > 0 else 0
            
            # Create box
            box = plt.Rectangle((x_center - box_width/2, y_pos - box_height/2), 
                              box_width, box_height, 
                              facecolor=color, alpha=0.7, 
                              edgecolor='black', linewidth=2)
            ax1.add_patch(box)
            
            # Add text inside box
            ax1.text(x_center, y_pos, f'{category}\n{count} ({percentage:.1f}%)', 
                    ha='center', va='center', fontsize=10, fontweight='bold',
                    color='white' if i == 0 else 'black')
            
            # Add severity label to the right
            ax1.text(x_center + box_width/2 + 0.3, y_pos, severity, 
                    ha='left', va='center', fontsize=9, style='italic',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.8))
            
            # Draw arrow to next step (except for last item)
            if i < len(logic_sequence) - 1:
                arrow_start_y = y_pos - box_height/2 - 0.1
                arrow_end_y = y_positions[i+1] + box_height/2 + 0.1
                ax1.annotate('', xy=(x_center, arrow_end_y), xytext=(x_center, arrow_start_y),
                           arrowprops=dict(arrowstyle='->', lw=2, color='black'))
        
        # Add title and description
        ax1.text(x_center, 9.7, 'Failure Analysis Logic Flow', 
                ha='center', va='center', fontsize=14, fontweight='bold')
        ax1.text(x_center, 0.8, 'Sequential failure categorization\n(from most to least severe)', 
                ha='center', va='center', fontsize=10, style='italic')
        
        # Add "START" indicator at top
        ax1.text(x_center - box_width/2 - 0.5, y_positions[0], 'START', 
                ha='center', va='center', fontsize=9, fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='lightblue', alpha=0.8))
    
    # Plot 2: Success vs Failure Overview (Top Right)
    ax2 = axes[0, 1]
    total_tasks = results['total_tasks']
    successful = results['successful_recommendations']
    failed = results['failed_conversations']
    
    # Create donut chart
    sizes = [successful, failed]
    labels = ['Successful', 'Failed']
    colors = ['#2ca02c', '#d62728']
    explode = (0.05, 0.05)
    
    wedges, texts, autotexts = ax2.pie(sizes, labels=labels, autopct='%1.1f%%', 
                                      startangle=90, colors=colors, explode=explode,
                                      textprops={'fontsize': 12, 'fontweight': 'bold'})
    
    # Add center text
    centre_circle = plt.Circle((0,0), 0.50, fc='white', linewidth=2, edgecolor='black')
    ax2.add_patch(centre_circle)
    ax2.text(0, 0, f'{total_tasks}\nTotal Tasks', ha='center', va='center', 
            fontsize=14, fontweight='bold')
    
    ax2.set_title(f'Overall Success Rate\n{successful}/{total_tasks} ({successful/total_tasks*100:.1f}%)', 
                 fontsize=14, fontweight='bold')
    
    # Placeholder plots for future error analysis
    # Plot 3: Placeholder for Turn-based Error Analysis (Bottom Left)
    ax3 = axes[1, 0]
    ax3.text(0.5, 0.5, 'Turn-based Error Analysis\n(Coming Soon)', 
             ha='center', va='center', transform=ax3.transAxes, fontsize=14,
             bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.5))
    ax3.set_title('Error Rate by Conversation Turn', fontsize=14, fontweight='bold')
    ax3.axis('off')
    
    # Plot 4: Placeholder for Error Type Breakdown (Bottom Right)
    ax4 = axes[1, 1]
    ax4.text(0.5, 0.5, 'Error Type Breakdown\n(Coming Soon)', 
             ha='center', va='center', transform=ax4.transAxes, fontsize=14,
             bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.5))
    ax4.set_title('Detailed Error Type Distribution', fontsize=14, fontweight='bold')
    ax4.axis('off')
    
    plt.tight_layout()
    
    # Save plot
    plot_filename = f"error_analysis_{subfolder_name}"
    if first_k_tasks:
        plot_filename += f"_first{first_k_tasks}"
    plot_filename += ".png"
    
    plt.savefig(plot_filename, dpi=300, bbox_inches='tight')
    print(f"📊 Error analysis plots saved to: {plot_filename}")
    # plt.show()

def generate_plots(results, subfolder_name, first_k_tasks):
    """Generate scientific analysis plots"""
    
    if not results or results['conversations_found'] == 0:
        print("❌ No data available for plotting")
        return
    
    # Set up plotting style
    plt.style.use('seaborn-v0_8')
    fig, axes = plt.subplots(2, 4, figsize=(28, 12))
    
    suffix = f" - {subfolder_name}"
    if first_k_tasks:
        suffix += f" (First {first_k_tasks} tasks)"
    fig.suptitle(f'TravelPlanner Benchmark Analysis{suffix}', fontsize=16)
    
    # Plot 1: Overall Performance
    ax1 = axes[0, 0]
    total_tasks = results['total_tasks']
    successful = results['successful_recommendations']
    failed = results['failed_conversations']
    
    success_rate = successful / total_tasks * 100
    failure_rate = failed / total_tasks * 100
    
    ax1.pie([successful, failed], labels=['Successful', 'Failed'], 
            autopct='%1.1f%%', startangle=90, colors=['lightgreen', 'lightcoral'])
    ax1.set_title(f'Overall Success Rate\n{successful}/{total_tasks} ({success_rate:.1f}%)')
    
    # Plot 2: Performance Distribution (Normalized by Total Tasks)
    ax2 = axes[0, 1]
    if results['performance_distribution']:
        total_tasks = results['total_tasks']
        perf_counts = dict(results['performance_distribution'])
        
        # Calculate cumulative counts
        optimal = perf_counts.get('optimal', 0)
        top_5 = perf_counts.get('top_5_percent', 0)
        top_10 = perf_counts.get('top_10_percent', 0)
        top_20 = perf_counts.get('top_20_percent', 0)
        top_50 = perf_counts.get('top_50_percent', 0)
        bottom_50 = perf_counts.get('bottom_50_percent', 0)
        
        # Cumulative performance rates (normalized by total tasks)
        optimal_rate = optimal / total_tasks * 100
        top5_rate = (optimal + top_5) / total_tasks * 100
        top10_rate = (optimal + top_5 + top_10) / total_tasks * 100
        top20_rate = (optimal + top_5 + top_10 + top_20) / total_tasks * 100
        top50_rate = (optimal + top_5 + top_10 + top_20 + top_50) / total_tasks * 100
        bottom50_rate = bottom_50 / total_tasks * 100
        
        categories = ['Optimal', 'Top 5%', 'Top 10%', 'Top 20%', 'Top 50%', 'Bottom 50%']
        rates = [optimal_rate, top5_rate, top10_rate, top20_rate, top50_rate, bottom50_rate]
        colors = ['gold', 'lightgreen', 'skyblue', 'lightblue', 'lightcoral', 'gray']
        
        bars = ax2.bar(categories, rates, alpha=0.7, color=colors)
        ax2.set_title('Performance Distribution\n(Normalized by Total Tasks)')
        ax2.set_ylabel('Percentage of Total Tasks (%)')
        ax2.tick_params(axis='x', rotation=45)
        
        # Add percentage labels
        for bar, rate in zip(bars, rates):
            ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.5,
                    f'{rate:.1f}%', ha='center', va='bottom', fontsize=8)
    
    # Plot 3: Performance by Utility Type (5 bars each)
    ax3 = axes[0, 2]
    util_types = list(results['utility_type_success_rates'].keys())
    
    if util_types:
        n_types = len(util_types)
        bar_width = 0.15
        x = np.arange(n_types)
        
        # For each utility type, calculate 5 performance metrics
        metrics_data = []
        for util_type in util_types:
            total_tasks = results['utility_type_success_rates'][util_type]['total']
            successful_tasks = results['utility_type_success_rates'][util_type]['successful']
            
            # Get performance distribution for this utility type
            perf_dist = results['utility_type_performance_distribution'][util_type]
            optimal = perf_dist.get('optimal', 0)
            top_5 = perf_dist.get('top_5_percent', 0)
            top_10 = perf_dist.get('top_10_percent', 0) 
            top_20 = perf_dist.get('top_20_percent', 0)
            top_50 = perf_dist.get('top_50_percent', 0)
            
            # Calculate rates (all normalized by total tasks for this utility type)
            feasibility_rate = successful_tasks / total_tasks * 100 if total_tasks > 0 else 0
            top5_rate = (optimal + top_5) / total_tasks * 100 if total_tasks > 0 else 0
            top10_rate = (optimal + top_5 + top_10) / total_tasks * 100 if total_tasks > 0 else 0
            top20_rate = (optimal + top_5 + top_10 + top_20) / total_tasks * 100 if total_tasks > 0 else 0
            top50_rate = (optimal + top_5 + top_10 + top_20 + top_50) / total_tasks * 100 if total_tasks > 0 else 0
            
            metrics_data.append([feasibility_rate, top5_rate, top10_rate, top20_rate, top50_rate])
        
        metrics_data = np.array(metrics_data).T  # Transpose for easier plotting
        
        # Plot 5 bars for each utility type
        colors = ['lightcoral', 'gold', 'lightgreen', 'skyblue', 'lightblue']
        labels = ['Feasibility', 'Top 5%', 'Top 10%', 'Top 20%', 'Top 50%']
        
        for i, (data, color, label) in enumerate(zip(metrics_data, colors, labels)):
            bars = ax3.bar(x + i * bar_width, data, bar_width, alpha=0.7, color=color, label=label)
            
            # Add value labels on bars
            for bar, value in zip(bars, data):
                if value > 0:
                    ax3.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.5,
                            f'{value:.1f}%', ha='center', va='bottom', fontsize=7, rotation=0)
        
        ax3.set_xlabel('Utility Type')
        ax3.set_ylabel('Percentage of Total Tasks (%)')
        ax3.set_title('Performance by Utility Type\n(All Normalized by Total Tasks)')
        ax3.set_xticks(x + bar_width * 2)
        ax3.set_xticklabels([ut.replace('_', '\n').title() for ut in util_types])
        ax3.legend(loc='upper right', fontsize=8)
        ax3.grid(True, alpha=0.3)
    
    # Plot 4: Archetype Performance (Success Rate & Optimal Rate)
    ax4 = axes[1, 0]
    if results['archetype_success_rates']:
        arch_data = []
        for archetype, success_info in results['archetype_success_rates'].items():
            total_tasks = success_info['total']
            successful_tasks = success_info['successful']
            success_rate = successful_tasks / total_tasks * 100 if total_tasks > 0 else 0

            # Calculate optimal rate (top 10%)
            perf_dist = results['archetype_performance_distribution'][archetype]
            optimal = perf_dist.get('optimal', 0)
            top_5 = perf_dist.get('top_5_percent', 0)
            top_10 = perf_dist.get('top_10_percent', 0)
            optimal_rate = (optimal + top_5 + top_10) / total_tasks * 100 if total_tasks > 0 else 0

            arch_data.append((archetype, success_rate, optimal_rate, total_tasks))
        
        # Sort by success rate
        arch_data.sort(key=lambda x: x[1], reverse=True)
        
        archetypes = [arch.replace('_', ' ').title() for arch, _, _, _ in arch_data]
        success_rates = [sr for _, sr, _, _ in arch_data]
        optimal_rates = [opt for _, _, opt, _ in arch_data]
        
        y_pos = np.arange(len(archetypes))
        bar_height = 0.35
        
        bars1 = ax4.barh(y_pos - bar_height/2, success_rates, bar_height, 
                        alpha=0.7, color='lightgreen', label='Success Rate')
        bars2 = ax4.barh(y_pos + bar_height/2, optimal_rates, bar_height, 
                        alpha=0.7, color='gold', label='Optimal Rate (Top 10%)')
        
        ax4.set_yticks(y_pos)
        ax4.set_yticklabels(archetypes, fontsize=8)
        ax4.set_xlabel('Rate (%)')
        ax4.set_title('Success Rate & Optimal Rate by Archetype')
        ax4.legend(fontsize=8)
        ax4.grid(True, alpha=0.3)
        
        # Add value labels
        for i, (bar1, bar2, sr, opt, (_, _, _, count)) in enumerate(zip(bars1, bars2, success_rates, optimal_rates, arch_data)):
            ax4.text(sr + 1, i - bar_height/2, f'{sr:.1f}%', ha='left', va='center', fontsize=7)
            ax4.text(opt + 1, i + bar_height/2, f'{opt:.1f}%', ha='left', va='center', fontsize=7)
    
    # Plot 5: Search Constraint Types vs Task Success 
    ax5 = axes[1, 1]
    if results['date_constraint_vs_success']:
        # Extract data from date_constraint_vs_success: [(search_constraint_type, is_successful, is_optimal, task_id)]
        constraint_data = results['date_constraint_vs_success']
        
        # Group by search constraint type: fixed_search, flexible_range, weekends_only, avoid_weekends, unknown_date_constraint
        constraint_stats = {
            'fixed_search': {'total': 0, 'successful': 0, 'optimal': 0},
            'flexible_range': {'total': 0, 'successful': 0, 'optimal': 0},
            'weekends_only': {'total': 0, 'successful': 0, 'optimal': 0},
            'avoid_weekends': {'total': 0, 'successful': 0, 'optimal': 0},
            'unknown_date_constraint': {'total': 0, 'successful': 0, 'optimal': 0}
        }
        
        for constraint_type, is_successful, is_optimal, task_id in constraint_data:
            # Use the constraint type as is
            if constraint_type in constraint_stats:
                constraint_stats[constraint_type]['total'] += 1
                if is_successful:
                    constraint_stats[constraint_type]['successful'] += 1
                    if is_optimal:
                        constraint_stats[constraint_type]['optimal'] += 1
        
        # Prepare data for plotting - only include groups that have tasks
        constraint_types = []
        feasibility_rates = []
        optimal_rates = []
        task_counts = []
        
        # Check all constraint types in preferred order
        for ctype in ['fixed_search', 'flexible_range', 'weekends_only', 'avoid_weekends', 'unknown_date_constraint']:
            stats = constraint_stats[ctype]
            total = stats['total']
            if total > 0:  # Only include if there are tasks
                constraint_types.append(ctype)
                successful = stats['successful']
                optimal = stats['optimal']
                
                feasibility_rate = (successful / total * 100) if total > 0 else 0
                optimal_rate = (optimal / total * 100) if total > 0 else 0
                
                feasibility_rates.append(feasibility_rate)
                optimal_rates.append(optimal_rate)
                task_counts.append(total)
        
        if constraint_types:
            
            # Create bar plot
            x_pos = np.arange(len(constraint_types))
            bar_width = 0.35
            
            bars1 = ax5.bar(x_pos - bar_width/2, feasibility_rates, bar_width, 
                           alpha=0.7, color='lightgreen', label='Feasibility Rate')
            bars2 = ax5.bar(x_pos + bar_width/2, optimal_rates, bar_width,
                           alpha=0.7, color='gold', label='Optimal Rate (Top 10%)')
            
            # Add value labels on bars
            for i, (bar1, bar2, feas_rate, opt_rate, count) in enumerate(zip(bars1, bars2, feasibility_rates, optimal_rates, task_counts)):
                # Feasibility rate label
                ax5.text(bar1.get_x() + bar1.get_width()/2., bar1.get_height() + 1,
                        f'{feas_rate:.1f}%', ha='center', va='bottom', fontsize=9)
                # Optimal rate label
                ax5.text(bar2.get_x() + bar2.get_width()/2., bar2.get_height() + 1,
                        f'{opt_rate:.1f}%', ha='center', va='bottom', fontsize=9)
            
            # Format x-axis labels
            clean_labels = []
            for i, ctype in enumerate(constraint_types):
                if ctype == 'fixed_search':
                    clean_labels.append(f'Fixed Search\n(n={task_counts[i]})')
                elif ctype == 'flexible_range':
                    clean_labels.append(f'Flexible Range\n(n={task_counts[i]})')
                elif ctype == 'weekends_only':
                    clean_labels.append(f'Weekends Only\n(n={task_counts[i]})')
                elif ctype == 'avoid_weekends':
                    clean_labels.append(f'Avoid Weekends\n(n={task_counts[i]})')
                else:  # unknown_date_constraint (fallback)
                    clean_labels.append(f'Unknown Date\n(n={task_counts[i]})')
            
            ax5.set_xticks(x_pos)
            ax5.set_xticklabels(clean_labels, fontsize=9)
            ax5.set_ylabel('Success Rate (%)')
            ax5.set_title('Task Success Rate by Date Constraint Type')
            ax5.legend(fontsize=8)
            ax5.grid(True, alpha=0.3, axis='y')
        else:
            ax5.text(0.5, 0.5, 'No search constraint data\navailable for analysis', 
                     ha='center', va='center', transform=ax5.transAxes, fontsize=12)
            ax5.set_title('Search Constraint Analysis')
            ax5.axis('off')
    else:
        ax5.text(0.5, 0.5, 'No search constraint data\navailable for analysis', 
                 ha='center', va='center', transform=ax5.transAxes, fontsize=12)
        ax5.set_title('Search Constraint Analysis')
        ax5.axis('off')
    
    # Plot 6: Target Attributes vs Task Success (for maximal_attribute_satisfaction tasks)
    ax6 = axes[1, 2]
    if results['target_attributes_vs_success']:
        # Extract data from target_attributes_vs_success: [(target_attribute_count, is_successful, is_optimal, task_id)]
        target_data = results['target_attributes_vs_success']
        
        # Group by target attribute count
        target_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
        
        for target_count, is_successful, is_optimal, task_id in target_data:
            target_stats[target_count]['total'] += 1
            if is_successful:
                target_stats[target_count]['successful'] += 1
                if is_optimal:
                    target_stats[target_count]['optimal'] += 1
        
        # Sort by target attribute count and prepare data for plotting
        sorted_counts = sorted(target_stats.keys())
        target_counts = []
        success_rates = []
        optimal_rates = []
        task_totals = []
        
        for count in sorted_counts:
            stats = target_stats[count]
            total = stats['total']
            if total > 0:  # Only include if there are tasks
                target_counts.append(count)
                successful = stats['successful']
                optimal = stats['optimal']
                
                success_rate = (successful / total * 100) if total > 0 else 0
                optimal_rate = (optimal / total * 100) if total > 0 else 0
                
                success_rates.append(success_rate)
                optimal_rates.append(optimal_rate)
                task_totals.append(total)
        
        if target_counts:
            # Create scatter plot for correlation
            ax6.scatter(target_counts, success_rates, alpha=0.7, color='lightgreen', 
                       s=np.array(task_totals) * 20, label='Success Rate', marker='o')
            ax6.scatter(target_counts, optimal_rates, alpha=0.7, color='gold',
                       s=np.array(task_totals) * 20, label='Optimal Rate (Top 10%)', marker='^')
            
            # Add value labels for each point
            for i, (count, success, optimal, total) in enumerate(zip(target_counts, success_rates, optimal_rates, task_totals)):
                ax6.annotate(f'{success:.0f}%\n({total})', (count, success), 
                           xytext=(5, 5), textcoords='offset points', fontsize=8, ha='left')
                ax6.annotate(f'{optimal:.0f}%', (count, optimal), 
                           xytext=(5, -10), textcoords='offset points', fontsize=8, ha='left')
            
            # Set integer-only x-axis with placeholders for future task types
            ax6.set_xticks([5, 6, 7, 8, 9, 10])
            ax6.set_xlim(4.5, 10.5)  # Give some margin around the range
            
            ax6.set_xlabel('Number of Target Attributes')
            ax6.set_ylabel('Success Rate (%)')
            ax6.set_title('Target Attributes vs Success Rate\n(Maximal Attribute Satisfaction Tasks)')
            ax6.legend(fontsize=8)
            ax6.grid(True, alpha=0.3)
            ax6.set_ylim(0, 105)  # Give some margin above 100%
        else:
            ax6.text(0.5, 0.5, 'No target attributes data\navailable for analysis', 
                     ha='center', va='center', transform=ax6.transAxes, fontsize=12)
            ax6.set_title('Target Attributes Analysis')
            ax6.axis('off')
    else:
        ax6.text(0.5, 0.5, 'No maximal_attribute_satisfaction\ntasks found', 
                 ha='center', va='center', transform=ax6.transAxes, fontsize=12)
        ax6.set_title('Target Attributes Analysis')
        ax6.axis('off')
    
    # Plot 7: Constraint Count vs Task Success (for all tasks)
    ax7 = axes[1, 3]
    if results['constraints_vs_success']:
        # Extract data from constraints_vs_success: [(total_constraint_count, is_successful, is_optimal, task_id)]
        constraint_data = results['constraints_vs_success']
        
        # Group by constraint count
        constraint_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
        
        for constraint_count, is_successful, is_optimal, task_id in constraint_data:
            constraint_stats[constraint_count]['total'] += 1
            if is_successful:
                constraint_stats[constraint_count]['successful'] += 1
                if is_optimal:
                    constraint_stats[constraint_count]['optimal'] += 1
        
        # Prepare data for plotting
        constraint_counts = []
        success_rates = []
        optimal_rates = []
        task_totals = []
        
        for count in sorted(constraint_stats.keys()):
            stats = constraint_stats[count]
            total = stats['total']
            successful = stats['successful']
            optimal = stats['optimal']
            
            success_rate = (successful / total * 100) if total > 0 else 0
            optimal_rate = (optimal / total * 100) if total > 0 else 0
            
            constraint_counts.append(count)
            success_rates.append(success_rate)
            optimal_rates.append(optimal_rate)
            task_totals.append(total)
        
        if constraint_counts:
            # Create scatter plot for correlation
            ax7.scatter(constraint_counts, success_rates, alpha=0.7, color='lightgreen', 
                       s=np.array(task_totals) * 20, label='Success Rate', marker='o')
            ax7.scatter(constraint_counts, optimal_rates, alpha=0.7, color='gold',
                       s=np.array(task_totals) * 20, label='Optimal Rate (Top 10%)', marker='^')
            
            # Add value labels for each point
            for i, (count, success, optimal, total) in enumerate(zip(constraint_counts, success_rates, optimal_rates, task_totals)):
                ax7.annotate(f'{success:.0f}%\n({total})', (count, success), 
                            xytext=(5, 5), textcoords='offset points', fontsize=8, ha='left')
                ax7.annotate(f'{optimal:.0f}%\n({total})', (count, optimal), 
                            xytext=(5, -15), textcoords='offset points', fontsize=8, ha='left')
            
            # Set integer-only x-axis
            ax7.set_xticks(constraint_counts)
            ax7.set_xlabel('Total Constraint Count (Initial + Progressive)')
            ax7.set_ylabel('Success Rate (%)')
            ax7.set_title('Constraint Count vs Success Rate\n(All Tasks)')
            ax7.legend(fontsize=8)
            ax7.grid(True, alpha=0.3)
            ax7.set_ylim(0, 105)  # Give some margin above 100%
        else:
            ax7.text(0.5, 0.5, 'No constraint count data\navailable for analysis', 
                     ha='center', va='center', transform=ax7.transAxes, fontsize=12)
            ax7.set_title('Constraint Count Analysis')
            ax7.axis('off')
    else:
        ax7.text(0.5, 0.5, 'No constraint data found', 
                 ha='center', va='center', transform=ax7.transAxes, fontsize=12)
        ax7.set_title('Constraint Count Analysis')
        ax7.axis('off')
    
    # Plot 8: Optimization Difficulty Analysis (Metric Type & Search Complexity)
    ax8 = axes[0, 3]
    
    # Function to calculate normalized optimal rate (optimal/successful)
    def calculate_normalized_rates(data):
        """Calculate normalized optimal rate from [(category, is_successful, is_optimal, task_id)] data"""
        category_stats = defaultdict(lambda: {'total': 0, 'successful': 0, 'optimal': 0})
        
        for category, is_successful, is_optimal, task_id in data:
            category_stats[category]['total'] += 1
            if is_successful:
                category_stats[category]['successful'] += 1
                if is_optimal:
                    category_stats[category]['optimal'] += 1
        
        # Calculate normalized optimal rates
        rates = {}
        for category, stats in category_stats.items():
            successful = stats['successful']
            optimal = stats['optimal']
            rates[category] = {
                'total': stats['total'],
                'successful': successful,
                'optimal': optimal,
                'success_rate': (successful / stats['total'] * 100) if stats['total'] > 0 else 0,
                'normalized_optimal_rate': (optimal / successful * 100) if successful > 0 else 0
            }
        
        return rates
    
    # Try metric type analysis first (for continuous metric tasks)
    if results['metric_type_vs_success']:
        metric_rates = calculate_normalized_rates(results['metric_type_vs_success'])
        
        print(f"\n🎯 METRIC TYPE ANALYSIS (Continuous Tasks - Normalized Optimal Rate)")
        print("=" * 70)
        print("Metric Type       | Total | Solved | Success% | Optimal | Normalized Optimal%")
        print("-" * 75)
        
        metric_data = []
        for metric_type, stats in metric_rates.items():
            print(f"{metric_type:>16} | {stats['total']:>5} | {stats['successful']:>6} | {stats['success_rate']:>7.1f}% | {stats['optimal']:>7} | {stats['normalized_optimal_rate']:>15.1f}%")
            if stats['successful'] >= 3:  # Only plot metrics with enough solved tasks
                metric_data.append((metric_type, stats['normalized_optimal_rate'], stats['successful']))
        
        # Plot metric type analysis if we have enough data
        if len(metric_data) >= 2:
            metric_types, rates, counts = zip(*metric_data)
            
            # Clean up metric type names for display
            clean_names = []
            for mt in metric_types:
                if mt == 'minimize_cost':
                    clean_names.append('Minimize\nCost')
                elif mt == 'maximize_review':
                    clean_names.append('Maximize\nReview')
                elif mt == 'minimize_distance':
                    clean_names.append('Minimize\nDistance')
                else:
                    clean_names.append(mt.replace('_', '\n'))
            
            x_pos = np.arange(len(clean_names))
            bars = ax8.bar(x_pos, rates, alpha=0.8, color=['#1f77b4', '#ff7f0e', '#2ca02c'][:len(rates)], 
                          edgecolor='white', linewidth=1)
            
            # Add value labels
            for bar, rate, count in zip(bars, rates, counts):
                ax8.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 2,
                        f'{rate:.0f}%\n(n={count})', ha='center', va='bottom', fontsize=10, fontweight='bold')
            
            ax8.set_ylabel('Normalized Optimal Rate\n(% of Solved Tasks)', fontsize=12, fontweight='bold')
            ax8.set_title('Optimization by Metric Type\n(Continuous Tasks Only)', fontsize=12, fontweight='bold')
            ax8.set_xticks(x_pos)
            ax8.set_xticklabels(clean_names, fontsize=10)
            ax8.set_ylim(0, 110)
            ax8.grid(True, alpha=0.3, axis='y')
            
        else:
            # Fall back to complexity analysis
            if results['complexity_vs_success']:
                complexity_rates = calculate_normalized_rates(results['complexity_vs_success'])
                
                print(f"\n🔍 SEARCH COMPLEXITY ANALYSIS (Normalized Optimal Rate)")
                print("=" * 70)
                print("Complexity   | Total | Solved | Success% | Optimal | Normalized Optimal%")
                print("-" * 70)
                
                complexity_data = []
                for complexity, stats in complexity_rates.items():
                    print(f"{complexity:>10} | {stats['total']:>5} | {stats['successful']:>6} | {stats['success_rate']:>7.1f}% | {stats['optimal']:>7} | {stats['normalized_optimal_rate']:>15.1f}%")
                    if stats['successful'] >= 5:  # Need more data for complexity analysis
                        complexity_data.append((complexity, stats['normalized_optimal_rate'], stats['successful']))
                
                if len(complexity_data) >= 2:
                    complexities, rates, counts = zip(*complexity_data)
                    
                    # Order: easy, medium, hard
                    order_map = {'easy': 0, 'medium': 1, 'hard': 2}
                    sorted_data = sorted(zip(complexities, rates, counts), key=lambda x: order_map.get(x[0], 999))
                    complexities, rates, counts = zip(*sorted_data)
                    
                    x_pos = np.arange(len(complexities))
                    colors = ['#2ca02c', '#ff7f0e', '#d62728']  # green, orange, red
                    bars = ax8.bar(x_pos, rates, alpha=0.8, color=colors[:len(rates)], 
                                  edgecolor='white', linewidth=1)
                    
                    # Add value labels
                    for bar, rate, count in zip(bars, rates, counts):
                        ax8.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 2,
                                f'{rate:.0f}%\n(n={count})', ha='center', va='bottom', fontsize=10, fontweight='bold')
                    
                    ax8.set_ylabel('Normalized Optimal Rate\n(% of Solved Tasks)', fontsize=12, fontweight='bold')
                    ax8.set_title('Optimization by Search Complexity\n(All Tasks)', fontsize=12, fontweight='bold')
                    ax8.set_xticks(x_pos)
                    ax8.set_xticklabels([c.title() for c in complexities], fontsize=11)
                    ax8.set_ylim(0, 110)
                    ax8.grid(True, alpha=0.3, axis='y')
                else:
                    ax8.text(0.5, 0.5, 'Insufficient Data\nfor Analysis', 
                             ha='center', va='center', transform=ax8.transAxes, fontsize=14)
                    ax8.set_title('Optimization Difficulty Analysis')
                    ax8.axis('off')
            else:
                ax8.text(0.5, 0.5, 'No Data Available\nfor Analysis', 
                         ha='center', va='center', transform=ax8.transAxes, fontsize=14)
                ax8.set_title('Optimization Difficulty Analysis')
                ax8.axis('off')
                
    else:
        ax8.text(0.5, 0.5, 'No Metric Type Data\nAvailable', 
                 ha='center', va='center', transform=ax8.transAxes, fontsize=14)
        ax8.set_title('Metric Type Analysis')
        ax8.axis('off')
    
    
    plt.tight_layout()
    
    # Save plot
    plot_filename = f"benchmark_analysis_{subfolder_name}"
    if first_k_tasks:
        plot_filename += f"_first{first_k_tasks}"
    plot_filename += ".png"
    
    plt.savefig(plot_filename, dpi=300, bbox_inches='tight')
    print(f"📊 Analysis plots saved to: {plot_filename}")
    # plt.show()

def generate_report(results, subfolder_name, first_k_tasks):
    """Generate comprehensive analysis report"""
    
    report = []
    report.append("=" * 80)
    title = f"🏆 TRAVELPLANNER UTILITY BENCHMARK ANALYSIS - {subfolder_name.upper()}"
    if first_k_tasks:
        title += f" (FIRST {first_k_tasks} TASKS)"
    report.append(title)
    report.append("=" * 80)
    report.append("")
    
    # (2.1) Overall Performance
    report.append("📊 (2.1) OVERALL PERFORMANCE")
    report.append("-" * 40)
    
    total_tasks = results['total_tasks']
    successful = results['successful_recommendations']
    failed = results['failed_conversations']
    
    # Feasibility success rate
    feasibility_success_rate = successful / total_tasks * 100
    report.append(f"Feasibility Success Rate: {successful}/{total_tasks} ({feasibility_success_rate:.1f}%)")
    
    # Optimization success rate (performance breakdown)
    if results['performance_distribution']:
        perf_counts = dict(results['performance_distribution'])
        optimal = perf_counts.get('optimal', 0)
        top_5 = perf_counts.get('top_5_percent', 0)
        top_10 = perf_counts.get('top_10_percent', 0)
        top_20 = perf_counts.get('top_20_percent', 0)
        top_50 = perf_counts.get('top_50_percent', 0)
        
        # Cumulative rates
        optimal_rate = optimal / total_tasks * 100
        top5_cumulative = (optimal + top_5) / total_tasks * 100
        top10_cumulative = (optimal + top_5 + top_10) / total_tasks * 100
        top20_cumulative = (optimal + top_5 + top_10 + top_20) / total_tasks * 100
        top50_cumulative = (optimal + top_5 + top_10 + top_20 + top_50) / total_tasks * 100
        
        report.append(f"Optimal Performance: {optimal}/{total_tasks} ({optimal_rate:.1f}%)")
        report.append(f"Top 5% Performance: {optimal + top_5}/{total_tasks} ({top5_cumulative:.1f}%)")
        report.append(f"Top 10% Performance: {optimal + top_5 + top_10}/{total_tasks} ({top10_cumulative:.1f}%)")
        report.append(f"Top 20% Performance: {optimal + top_5 + top_10 + top_20}/{total_tasks} ({top20_cumulative:.1f}%)")
        report.append(f"Top 50% Performance: {optimal + top_5 + top_10 + top_20 + top_50}/{total_tasks} ({top50_cumulative:.1f}%)")
    
    report.append("")
    
    # (2.2) Performance by Task Archetypes  
    report.append("👥 (2.2) PERFORMANCE BY TASK ARCHETYPES")
    report.append("-" * 40)
    
    if results['archetype_success_rates']:
        # Sort by success rate
        arch_items = []
        for archetype, success_info in results['archetype_success_rates'].items():
            success_rate = success_info['successful'] / success_info['total'] * 100

            # Get utility scores if available (only for successful tasks)
            scores = results['archetype_performance'].get(archetype, [])
            if scores:
                avg_utility = statistics.mean(scores)
                std_utility = statistics.stdev(scores) if len(scores) > 1 else 0.0
            else:
                avg_utility = 0.0
                std_utility = 0.0

            arch_items.append((archetype, success_rate, avg_utility, std_utility,
                             success_info['successful'], success_info['total']))
        
        arch_items.sort(key=lambda x: x[1], reverse=True)  # Sort by success rate
        
        for archetype, success_rate, avg_util, std_util, succ_count, total_count in arch_items:
            clean_name = archetype.replace('_', ' ').title()
            report.append(f"{clean_name}:")
            report.append(f"  Success Rate: {succ_count}/{total_count} ({success_rate:.1f}%)")
            if succ_count > 0:
                report.append(f"  Utility Score: {avg_util:.3f} ± {std_util:.3f}")
            else:
                report.append(f"  Utility Score: N/A (no successful tasks)")
        
        report.append("")
    
    # (2.3) Performance by Utility Type
    report.append("⚖️ (2.3) PERFORMANCE BY UTILITY TYPE")
    report.append("-" * 40)
    
    if results['utility_type_success_rates']:
        for util_type, success_info in results['utility_type_success_rates'].items():
            success_rate = success_info['successful'] / success_info['total'] * 100

            # Get utility scores if available (only for successful tasks)
            scores = results['utility_type_performance'].get(util_type, [])
            if scores:
                avg_utility = statistics.mean(scores)
                std_utility = statistics.stdev(scores) if len(scores) > 1 else 0.0
            else:
                avg_utility = 0.0
                std_utility = 0.0

            clean_type = util_type.replace('_', ' ').title()
            report.append(f"{clean_type}:")
            report.append(f"  Success Rate: {success_info['successful']}/{success_info['total']} ({success_rate:.1f}%)")
            if success_info['successful'] > 0:
                report.append(f"  Utility Score: {avg_utility:.3f} ± {std_utility:.3f}")
            else:
                report.append(f"  Utility Score: N/A (no successful tasks)")
        
        report.append("")
    
    # (2.4) Hallucination Analysis
    report.append("🔍 (2.4) HALLUCINATION ANALYSIS")
    report.append("-" * 40)
    
    if results['hallucination_data']:
        total_calls = sum(hd['total_calls'] for hd in results['hallucination_data'])
        total_hallucinated = sum(hd['hallucinated_calls'] for hd in results['hallucination_data'])
        
        overall_error_rate = total_hallucinated / total_calls * 100 if total_calls > 0 else 0
        report.append(f"Tool Call Error Rate: {total_hallucinated}/{total_calls} ({overall_error_rate:.1f}%)")
        report.append("  (Percentage of recommend_hotel tool calls with format/validation errors)")
        report.append("")
        
        # Detailed Failure Analysis
        total_failures = results['failed_conversations']
        failure_categories = results['failure_categories']
        
        if total_failures > 0:
            report.append("DETAILED FAILURE ANALYSIS:")
            report.append(f"  Total Failed Conversations: {total_failures}")
            report.append("")
            
            # Show breakdown by category
            for category, count in failure_categories.most_common():
                percentage = count / total_failures * 100
                report.append(f"  {category}: {count} ({percentage:.1f}%)")
            
            report.append("")
            report.append("FAILURE CATEGORY DEFINITIONS:")
            report.append("  • No Recommendation: Agent never made a final recommendation call")
            report.append("  • Format Hallucination: Invalid package ID format (not pkg_XXXXXX_DD_DD_D)")
            report.append("  • Config Hallucination: Valid format but configuration not in database")
            report.append("  • Constraint Failure: Valid packages but violate user constraints")
            report.append("  • Other: Valid recommendations that failed for unknown reasons")
            report.append("")
            
            # Show examples of "No Recommendation" category failures with task_ids
            no_rec_failures = [fd for fd in results['failure_details'] if fd['category'] == 'No Recommendation']
            if no_rec_failures:
                report.append("NO RECOMMENDATION FAILURES (with task_ids):")
                for i, failure in enumerate(no_rec_failures):
                    report.append(f"  {i+1}. Task: {failure['task_id']}")
                    report.append(f"     Details: {failure['details']}")
                report.append("")
            
            # Show examples of "Other" category failures for debugging
            other_failures = [fd for fd in results['failure_details'] if fd['category'] == 'Other']
            if other_failures:
                report.append("EXAMPLES OF 'OTHER' FAILURES (for debugging):")
                for i, failure in enumerate(other_failures[:3]):  # Show first 3
                    report.append(f"  {i+1}. Task: {failure['task_id']}")
                    report.append(f"     Details: {failure['details']}")
                    if failure.get('last_recommendation'):
                        package_ids = failure['last_recommendation'].get('arguments', {}).get('package_ids', [])
                        report.append(f"     Final Recommendation: {package_ids}")
                if len(other_failures) > 3:
                    report.append(f"     ... and {len(other_failures) - 3} more")
                report.append("")
        
        
        # Error type breakdown
        all_error_types = Counter()
        for hd in results['hallucination_data']:
            all_error_types.update(hd['error_types'])
        
        if all_error_types:
            report.append("ERROR TYPE BREAKDOWN:")
            for error_type, count in all_error_types.most_common():
                error_rate = count / total_calls * 100
                report.append(f"  {error_type.replace('_', ' ').title()}: {count} ({error_rate:.1f}%)")
        
        report.append("")
    
    # (2.5) Secondary Information Requirements Analysis
    report.append("🔎 (2.5) SECONDARY INFORMATION REQUIREMENTS ANALYSIS")
    report.append("-" * 40)
    
    if results['info_requirement_success_rates']:
        # Calculate statistics for each information requirement type
        info_analysis = []
        for info_req, success_info in results['info_requirement_success_rates'].items():
            success_rate = success_info['successful'] / success_info['total'] * 100

            # Get utility scores if available (only for successful tasks)
            scores = results['info_requirement_performance'].get(info_req, [])
            if scores:
                avg_utility = statistics.mean(scores)
                std_utility = statistics.stdev(scores) if len(scores) > 1 else 0.0
            else:
                avg_utility = 0.0
                std_utility = 0.0

            # Calculate conversation length stats
            conv_lengths = results['info_requirement_conversation_lengths'][info_req]
            avg_conv_length = statistics.mean(conv_lengths) if conv_lengths else 0

            # Calculate optimal rate (top 10%)
            perf_dist = results['info_requirement_performance_distribution'][info_req]
            optimal = perf_dist.get('optimal', 0)
            top_5 = perf_dist.get('top_5_percent', 0)
            top_10 = perf_dist.get('top_10_percent', 0)
            optimal_rate = (optimal + top_5 + top_10) / success_info['total'] * 100 if success_info['total'] > 0 else 0

            info_analysis.append((
                info_req, success_rate, avg_utility, std_utility, avg_conv_length, optimal_rate,
                success_info['successful'], success_info['total']
            ))
        
        # Sort by complexity order for logical presentation
        complexity_order = {'primary_only': 1, 'secondary_hotel': 2, 'secondary_room': 3, 'multi_secondary': 4}
        info_analysis.sort(key=lambda x: complexity_order.get(x[0], 5))
        
        for info_req, success_rate, avg_util, std_util, avg_conv_len, optimal_rate, succ_count, total_count in info_analysis:
            # Format info requirement name
            if info_req == 'primary_only':
                clean_name = "Primary Info Only (search_hotels)"
            elif info_req == 'secondary_hotel':
                clean_name = "Secondary Hotel Info (get_hotel_details)"
            elif info_req == 'secondary_room':
                clean_name = "Secondary Room Info (get_room_details)"
            elif info_req == 'multi_secondary':
                clean_name = "Multi-Secondary Info (both detail functions)"
            else:
                clean_name = info_req.replace('_', ' ').title()
            
            report.append(f"{clean_name}:")
            report.append(f"  Success Rate: {succ_count}/{total_count} ({success_rate:.1f}%)")
            report.append(f"  Optimal Rate: {optimal_rate:.1f}%")
            if succ_count > 0:
                report.append(f"  Utility Score: {avg_util:.3f} ± {std_util:.3f}")
            else:
                report.append(f"  Utility Score: N/A (no successful tasks)")
            report.append(f"  Avg Conversation Length: {avg_conv_len:.1f} turns")
        
        # Calculate correlation between info complexity and success rate
        if len(info_analysis) >= 2:
            complexity_scores = []
            success_rates = []
            for info_req, success_rate, _, _, _, _, _, _ in info_analysis:
                complexity_scores.append(complexity_order.get(info_req, 5))
                success_rates.append(success_rate)
            
            if len(complexity_scores) > 1:
                correlation = np.corrcoef(complexity_scores, success_rates)[0, 1]
                report.append("")
                report.append("CORRELATION ANALYSIS:")
                report.append(f"  Info Complexity vs Success Rate: {correlation:.3f}")
                
                if correlation < -0.3:
                    report.append("  → Strong evidence: Tasks requiring secondary info are harder")
                elif correlation < -0.1:
                    report.append("  → Moderate evidence: Secondary info tasks may be harder")
                elif correlation > 0.1:
                    report.append("  → Evidence: Secondary info tasks may actually be easier")
                else:
                    report.append("  → No clear relationship between info requirements and difficulty")
        
        report.append("")
    
    # Conversation metrics
    if results['conversation_lengths']:
        report.append("💬 CONVERSATION METRICS")
        report.append("-" * 40)
        report.append(f"Average Conversation Length: {statistics.mean(results['conversation_lengths']):.1f} turns")
        report.append(f"Median Conversation Length: {statistics.median(results['conversation_lengths']):.1f} turns")
        report.append(f"Max Conversation Length: {max(results['conversation_lengths'])} turns")
        report.append(f"Min Conversation Length: {min(results['conversation_lengths'])} turns")

        # Post-preference revelation metrics
        if results['post_revelation_lengths']:
            report.append("")
            report.append("📊 POST-PREFERENCE REVELATION METRICS")
            report.append("-" * 40)
            report.append(f"Tasks with Full Preference Revelation: {len(results['post_revelation_lengths'])}/{len(results['conversation_lengths'])} ({len(results['post_revelation_lengths'])/len(results['conversation_lengths'])*100:.1f}%)")
            report.append(f"Average Turns After Full Revelation: {statistics.mean(results['post_revelation_lengths']):.1f} turns")
            report.append(f"Median Turns After Full Revelation: {statistics.median(results['post_revelation_lengths']):.1f} turns")
            report.append(f"Max Turns After Full Revelation: {max(results['post_revelation_lengths'])} turns")
            report.append(f"Min Turns After Full Revelation: {min(results['post_revelation_lengths'])} turns")

            if results['constraint_revelation_turns']:
                report.append("")
                report.append("📍 CONSTRAINT REVELATION TIMING")
                report.append(f"Average Turn of Full Revelation: {statistics.mean(results['constraint_revelation_turns']):.1f}")
                report.append(f"Median Turn of Full Revelation: {statistics.median(results['constraint_revelation_turns']):.1f}")
                report.append(f"Earliest Full Revelation: Turn {min(results['constraint_revelation_turns'])}")
                report.append(f"Latest Full Revelation: Turn {max(results['constraint_revelation_turns'])}")

                # Calculate percentage of conversation before/after revelation
                avg_revelation_turn = statistics.mean(results['constraint_revelation_turns'])
                avg_total_turns = statistics.mean(results['conversation_lengths'])
                pct_before_revelation = (avg_revelation_turn / avg_total_turns) * 100
                pct_after_revelation = 100 - pct_before_revelation
                report.append("")
                report.append(f"On average:")
                report.append(f"  • {pct_before_revelation:.1f}% of conversation occurs BEFORE full revelation")
                report.append(f"  • {pct_after_revelation:.1f}% of conversation occurs AFTER full revelation")

        report.append("")
    
    # Utility gap analysis
    if results['utility_gaps']:
        report.append("📉 UTILITY GAP ANALYSIS")
        report.append("-" * 40)
        report.append(f"Average Utility Gap: {statistics.mean(results['utility_gaps']):.4f}")
        report.append(f"Median Utility Gap: {statistics.median(results['utility_gaps']):.4f}")
        
        negative_gaps = [gap for gap in results['utility_gaps'] if gap < 0]
        if negative_gaps:
            above_optimal_rate = len(negative_gaps) / len(results['utility_gaps']) * 100
            report.append(f"Above-Optimal Solutions: {len(negative_gaps)} ({above_optimal_rate:.1f}%)")
        report.append("")
    
    report.append("=" * 80)
    report.append("Analysis completed successfully!")
    report.append("=" * 80)
    
    return "\n".join(report)

def main():
    """Main analysis function"""
    parser = argparse.ArgumentParser(
        description='Analyze TravelPlanner Benchmark Results',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python benchmark_analysis.py agent_gpt-4o_user_gpt-4o 50
  python benchmark_analysis.py agent_gpt-4o_user_gpt-4o  # analyze all tasks
  python benchmark_analysis.py my_experiment 25 --no-plots
        """
    )
    
    parser.add_argument('subfolder_name', type=str,
                       help='Name of subfolder under conversations/ to analyze')
    parser.add_argument('first_k_tasks', type=int, nargs='?', default=None,
                       help='Number of first k tasks to analyze (based on sampled_tasks.jsonl ordering). If not provided, analyzes all tasks.')
    parser.add_argument('--no-plots', action='store_true',
                       help='Skip generating plots')
    parser.add_argument('--error-analysis', action='store_true',
                       help='Generate error analysis plots instead of standard plots')
    parser.add_argument('--only-report-completed', action='store_true',
                       help='Only report stats on completed tasks (skip tasks without conversation files)')
    
    args = parser.parse_args()
    
    # Change to correct directory
    os.chdir("/Users/sunnyqin/Desktop/utility_bench")
    
    print(f"🚀 Starting TravelPlanner Benchmark Analysis")
    print(f"📂 Subfolder: {args.subfolder_name}")
    if args.first_k_tasks:
        print(f"📊 Tasks: First {args.first_k_tasks} tasks")
    else:
        print(f"📊 Tasks: All tasks")
    if args.only_report_completed:
        print(f"⚠️  Mode: Only reporting stats on completed tasks (skipping missing conversations)")
    print()
    
    # Run analysis
    results = analyze_conversations(args.subfolder_name, args.first_k_tasks, args.only_report_completed)
    
    if not results:
        return
    
    # Generate plots
    if not args.no_plots:
        try:
            if args.error_analysis:
                generate_error_analysis_plots(results, args.subfolder_name, args.first_k_tasks)
            else:
                generate_plots(results, args.subfolder_name, args.first_k_tasks)
        except Exception as e:
            print(f"⚠️ Could not generate plots: {e}")
            print("Try installing: pip install matplotlib seaborn pandas")
    
    # Generate and save report
    report = generate_report(results, args.subfolder_name, args.first_k_tasks)
    
    # Save report
    suffix = f"_first{args.first_k_tasks}" if args.first_k_tasks else "_all"
    report_filename = f"/tmp/benchmark_analysis_{args.subfolder_name}{suffix}.txt"
    with open(report_filename, 'w') as f:
        f.write(report)
    
    # Print report
    print(report)
    print(f"\n📄 Full report saved to: {report_filename}")

if __name__ == "__main__":
    main()