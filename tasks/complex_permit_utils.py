"""
Permit utility functions for the Complex Multi-Component Ground Truth Solver.

This module handles Tier 2 day permit functionality:
- Day hike permits (permit_type="hike")  
- Guided tour permits (permit_type="tour")
- Single and multi-permit coordination
- Hidden constraint validation for permits

Excludes Tier 3 backpacking functionality.
"""

import sqlite3
import os
import json
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime, timedelta

# Import existing utilities
from solver_utils import DateRange, extract_constraints_by_type


def find_day_permit_options(
    national_park: str,
    constraints: Dict,
    permit_db_path: str = "../api_data/permits/permits.sqlite"
) -> List[Dict[str, Any]]:
    """
    Find day permit options (hike/tour) for a given park and constraints.
    
    Args:
        national_park: National park name
        constraints: Parsed constraints dictionary
        permit_db_path: Path to permits database
        
    Returns:
        List of day permit option dictionaries
    """
    # Resolve database path
    if not os.path.isabs(permit_db_path):
        current_dir = os.path.dirname(__file__)
        permit_db_path = os.path.join(current_dir, permit_db_path)
    
    if not os.path.exists(permit_db_path):
        raise FileNotFoundError(f"Permits database not found at {permit_db_path}")
    
    permit_options = []
    
    try:
        with sqlite3.connect(permit_db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Query for day permits only (hike and tour types)
            base_query = """
            SELECT 
                t.template_id,
                t.park_name,
                t.template_name,
                t.permit_type,
                t.difficulty_level,
                t.estimated_hours,
                t.group_size_limit,
                t.requires_guide,
                a.permit_date
            FROM permit_templates t
            JOIN permit_availability a ON t.template_id = a.template_id
            WHERE t.park_name = ? 
              AND t.permit_type IN ('hike', 'tour')
              AND a.available = 1
            """
            
            query_params = [national_park]
            
            # Add date constraint if specified
            date_constraints = constraints.get('date')
            if date_constraints:
                if isinstance(date_constraints, list) and len(date_constraints) > 0:
                    date_constraint = date_constraints[0]  # Take first date constraint
                    if date_constraint.get('type') in ['flexible_range', 'fixed_range']:
                        # Parse date range from constraint value
                        value = date_constraint.get('value', {})
                        if 'start_date' in value and 'end_date' in value:
                            base_query += " AND a.permit_date BETWEEN ? AND ?"
                            query_params.extend([value['start_date'], value['end_date']])
                        elif 'month' in value:
                            # Handle flexible month constraints (e.g., "2025-08")
                            month_str = value['month']
                            if month_str == "2025-08":
                                base_query += " AND a.permit_date BETWEEN ? AND ?"
                                query_params.extend(["2025-08-01", "2025-08-31"])
            
            base_query += " ORDER BY t.template_name, a.permit_date"
            
            cursor.execute(base_query, query_params)
            permits = cursor.fetchall()
            
            # print(f"    🎫 Found {len(permits)} day permit options for {national_park}")
            
            # Process permits and create standardized format
            for permit in permits:
                permit_dict = dict(permit)
                
                # Generate standardized package_id
                template_short = permit_dict['template_name'].lower().replace(" ", "_").replace("-", "_")
                day = permit_dict['permit_date'].split('-')[2]
                package_id = f"permit_{template_short}_{day}_1d"  # Day permits are 1 day duration
                
                permit_dict['package_id'] = package_id
                permit_dict['duration_days'] = 1  # All day permits are 1 day
                
                permit_options.append(permit_dict)
            
    except sqlite3.Error as e:
        print(f"    ❌ Permits database error: {e}")
        
    return permit_options


def filter_permits_by_requirements(permit_options: List[Dict], permit_requirements: Dict) -> List[Dict]:
    """
    Filter permit options based on specific trail/tour requirements.
    
    Args:
        permit_options: List of permit dictionaries
        permit_requirements: Requirements dictionary from parse_permit_requirements
        
    Returns:
        Filtered list of permit dictionaries
    """
    if not permit_requirements:
        return permit_options
    
    filtered_permits = []
    specific_trails = permit_requirements.get('specific_trails', [])
    specific_tours = permit_requirements.get('specific_tours', [])
    
    for permit in permit_options:
        permit_type = permit.get('permit_type')
        template_name = permit.get('template_name', '')
        
        # Check trail-specific requirements
        if permit_type == 'hike' and specific_trails:
            if template_name in specific_trails:
                filtered_permits.append(permit)
        # Check tour-specific requirements
        elif permit_type == 'tour' and specific_tours:
            # For tours, check if requirements match
            for tour_req in specific_tours:
                requires_guide = tour_req.get('requires_guide', True)
                if permit.get('requires_guide', False) == requires_guide:
                    filtered_permits.append(permit)
                    break
        # If no specific requirements, include all permits
        elif not specific_trails and not specific_tours:
            filtered_permits.append(permit)
    
    return filtered_permits


def generate_single_permit_combinations(permit_options: List[Dict]) -> List[List[Dict]]:
    """
    Generate single permit combinations (one permit per combination).
    
    Args:
        permit_options: List of permit dictionaries
        
    Returns:
        List of single-permit combinations
    """
    return [[permit] for permit in permit_options]


def generate_multi_day_permit_combinations(permit_options: List[Dict]) -> List[List[Dict]]:
    """
    Generate multi-day permit combinations (multiple permits on different dates).
    
    Args:
        permit_options: List of permit dictionaries
        
    Returns:
        List of multi-permit combinations
    """
    combinations = []
    
    # Generate pairs of permits (for 2-permit tasks)
    for i in range(len(permit_options)):
        for j in range(i + 1, len(permit_options)):
            permit1 = permit_options[i]
            permit2 = permit_options[j]
            
            # Only combine permits on different dates (enforced by check_day_permit_conflicts later)
            if permit1['permit_date'] != permit2['permit_date']:
                combinations.append([permit1, permit2])
    
    return combinations


def validate_permit_constraint_type(constraint: Dict) -> bool:
    """
    Check if a constraint is a permit-related constraint for Tier 2.
    
    Args:
        constraint: Constraint dictionary
        
    Returns:
        True if constraint is permit-related, False otherwise
    """
    constraint_type = constraint.get('type', '')
    
    # Tier 2 permit constraint types
    tier2_types = [
        'temporal_availability',      # Single trail/tour requirement
        'multi_permit_coordination'   # Multiple day permits
    ]
    
    return constraint_type in tier2_types


def check_day_permit_conflicts(permits: List[Dict]) -> bool:
    """
    Check for same-day permit conflicts.
    
    Args:
        permits: List of permit dictionaries
        
    Returns:
        True if no conflicts, False if conflicts exist
    """
    if len(permits) <= 1:
        return True  # Single or no permits = no conflicts
    
    # Check for same-day conflicts
    permit_dates = [permit['permit_date'] for permit in permits]
    unique_dates = set(permit_dates)
    
    if len(permit_dates) != len(unique_dates):
        return False  # Duplicate dates = conflict
    
    return True


def check_valid_permit_dates(permits: List[Dict], flight_start: str, flight_end: str) -> bool:
    """
    Combined validation: permits must be within trip dates AND not on flight days.
    Valid permit window = [flight_start + 1 day, flight_end - 1 day]
    
    Args:
        permits: List of permit dictionaries
        flight_start: Flight departure date (YYYY-MM-DD)
        flight_end: Flight return date (YYYY-MM-DD)
        
    Returns:
        True if all permits fall within valid window, False otherwise
    """
    if not permits:
        return True  # No permits = no violations
    
    # Calculate valid permit window
    start_date = datetime.strptime(flight_start, '%Y-%m-%d')
    end_date = datetime.strptime(flight_end, '%Y-%m-%d')
    
    valid_start = start_date + timedelta(days=1)  # Day after arrival
    valid_end = end_date - timedelta(days=1)      # Day before departure
    
    # Check each permit date
    for permit in permits:
        permit_date = datetime.strptime(permit['permit_date'], '%Y-%m-%d')
        if not (valid_start <= permit_date <= valid_end):
            return False  # Permit outside valid window
    
    return True


def extract_permit_constraints_from_task(task: Dict) -> List[Dict]:
    """
    Extract permit-related constraints from task.
    
    Args:
        task: Task dictionary
        
    Returns:
        List of permit constraint dictionaries
    """
    permit_constraints = []
    
    all_constraints = task.get('initial_constraints', []) + task.get('progressive_constraints', [])
    
    for constraint in all_constraints:
        if validate_permit_constraint_type(constraint):
            permit_constraints.append(constraint)
    
    return permit_constraints


def parse_permit_requirements(permit_constraints: List[Dict]) -> Dict:
    """
    Parse permit requirements from constraints.
    
    Args:
        permit_constraints: List of permit constraint dictionaries
        
    Returns:
        Dictionary with parsed permit requirements
    """
    requirements = {
        'specific_trails': [],
        'specific_tours': [],
        'multi_permit_required': False,
        'max_permits': 1
    }
    
    for constraint in permit_constraints:
        constraint_type = constraint.get('type')
        value = constraint.get('value', {})
        
        if constraint_type == 'temporal_availability':
            permit_type = value.get('permit_type')
            
            if permit_type == 'hike' and 'trail_name' in value:
                requirements['specific_trails'].append(value['trail_name'])
            elif permit_type == 'tour':
                requirements['specific_tours'].append({
                    'requires_guide': value.get('requires_guide', True)
                })
                
        elif constraint_type == 'multi_permit_coordination':
            requirements['multi_permit_required'] = True
            permits_list = value.get('permits', [])
            requirements['max_permits'] = len(permits_list)
            
            for permit_spec in permits_list:
                if permit_spec.get('permit_type') == 'hike' and 'trail_name' in permit_spec:
                    requirements['specific_trails'].append(permit_spec['trail_name'])
    
    return requirements


def generate_day_permit_package_ids(permits: List[Dict]) -> List[str]:
    """
    Generate standardized package IDs for day permits.
    
    Args:
        permits: List of permit dictionaries
        
    Returns:
        List of package ID strings
    """
    package_ids = []
    
    for permit in permits:
        # Use existing package_id from permit (already generated in standardized format)
        if 'package_id' in permit:
            package_ids.append(permit['package_id'])
        else:
            # Fallback generation if package_id not present
            template_short = permit['template_name'].lower().replace(" ", "_").replace("-", "_")
            day = permit['permit_date'].split('-')[2]
            package_id = f"permit_{template_short}_{day}_1d"
            package_ids.append(package_id)
    
    return package_ids


def create_flight_hotel_permit_combinations(
    flight_options: List[Dict],
    hotel_solutions: List[Dict],
    permit_combinations: List[List[Dict]],
    constraints: Dict
) -> List[Dict[str, Any]]:
    """
    Create all valid flight+hotel+permit combinations.
    
    Args:
        flight_options: List of flight dictionaries
        hotel_solutions: List of hotel solution dictionaries
        permit_combinations: List of permit combination lists (each inner list is one combination)
        constraints: Parsed constraints dictionary
        
    Returns:
        List of combined flight+hotel+permit solution dictionaries
    """
    combinations = []
    
    for flight in flight_options:
        for hotel in hotel_solutions:
            # Verify flight-hotel date alignment
            if (flight["departure_date"] != hotel["dates"].start_str or 
                flight["return_date"] != hotel["dates"].end_str):
                continue  # Date mismatch, skip
            
            for permit_combo in permit_combinations:
                # Check permit date validity (combined flight day + trip coverage check)
                if not check_valid_permit_dates(permit_combo, flight["departure_date"], flight["return_date"]):
                    continue  # Invalid permit dates
                
                # Check same-day permit conflicts
                if not check_day_permit_conflicts(permit_combo):
                    continue  # Permit conflicts
                
                # Calculate total cost (flight + hotel + permits)
                permit_cost = sum(15.0 for _ in permit_combo)  # Assume $15 per permit
                total_cost = flight["total_flight_cost"] + hotel["total_cost"] + permit_cost
                
                # Check budget constraint
                if constraints.get('total_budget') and total_cost > constraints['total_budget']:
                    continue  # Exceeds budget
                
                # Validate required constraints
                guests = constraints.get('guests')
                if guests is None:
                    raise ValueError("Missing required 'guests' constraint for flight+hotel+permit combination")

                # Create combined solution
                combination = {
                    'flight_details': flight,
                    'hotel_details': hotel,
                    'permit_details': permit_combo,
                    'total_cost': total_cost,
                    'location': hotel['location'],
                    'dates': hotel['dates'],
                    'rooms_needed': hotel['rooms_needed'],
                    'guests': guests
                }
                
                combinations.append(combination)
    
    return combinations


def extract_permit_utility_value(combination: Dict, attribute: str) -> Any:
    """
    Extract permit-related utility values from combinations.
    
    Args:
        combination: Combined flight+hotel+permit solution dictionary
        attribute: Utility attribute name
        
    Returns:
        Value for the attribute, or None if not found
    """
    permit_details = combination.get('permit_details', [])
    
    if not permit_details:
        return None
    
    # Permit-specific attributes
    if attribute.startswith('permit_'):
        permit_attr = attribute.replace('permit_', '')
        
        # For multi-permit scenarios, check if any permit satisfies the condition
        for permit in permit_details:
            if permit_attr == 'type' and 'permit_type' in permit:
                return permit['permit_type']
            elif permit_attr in permit:
                return permit[permit_attr]
    
    # Total permit count
    elif attribute == 'permit_count':
        return len(permit_details)
    
    # Specific trail/tour checks
    elif attribute == 'has_specific_trail':
        return any(permit.get('permit_type') == 'hike' for permit in permit_details)
    elif attribute == 'has_guided_tour':
        return any(permit.get('permit_type') == 'tour' and permit.get('requires_guide', False) for permit in permit_details)
    
    return None