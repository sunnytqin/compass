"""
Ground Truth Solver v2 for TravelPlanner Utility Maximization Benchmark

This version works with the new 3-table schema (hotels, rooms, offers) and handles:
- Total budget constraints with room allocation logic
- Flexible dates and locations
- Group booking constraints (same_hotel)
- Complex utility calculations
"""

import sqlite3
import json
import os
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime, timedelta

from solver_utils import (
    DateRange, calculate_rooms_needed, calculate_total_cost,
    parse_date_constraint, parse_location_constraint, extract_constraints_by_type,
    build_sql_constraint_clause, group_offers_by_configuration, find_feasible_hotel_solutions
)


class GroundTruthSolverV2:
    """
    Ground truth solver for travel planning tasks using real accommodation data.
    
    Works with 3-table schema: hotels, rooms, offers
    Handles total budget constraints and flexible bookings.
    """
    
    def __init__(self, db_path: str = "../api_data/hotels/accommodations.sqlite"):
        """Initialize the solver with database path."""
        
        # Resolve database path
        if not os.path.isabs(db_path):
            current_dir = os.path.dirname(__file__)
            self.db_path = os.path.join(current_dir, db_path)
        else:
            self.db_path = db_path
            
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database not found at {self.db_path}")
            
        # Verify database schema
        self._verify_schema()
    
    def _verify_schema(self):
        """Verify that the database has the expected 3-table schema."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check for required tables
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
                
                required_tables = ['hotels', 'rooms', 'offers']
                for table in required_tables:
                    if table not in tables:
                        raise ValueError(f"Required table '{table}' not found in database")
                
                print(f"✓ Database schema verified: {required_tables}")
                
        except sqlite3.Error as e:
            raise ValueError(f"Database error during schema verification: {e}")
    
    def solve_task(self, task: Dict) -> Dict:
        """
        Main entry point: finds ground truth optimal solution for a task.
        
        Args:
            task: Task dictionary with initial_constraints, progressive_constraints, 
                  utility_type, and utility_objective
            
        Returns:
            Dictionary with optimal_choice, utility, feasible_count, etc.
        """
        print(f"\n🔍 Solving task: {task['task_id']}")
        
        try:
            # 1. Combine and parse constraints
            all_constraints = task.get('initial_constraints', []) + task.get('progressive_constraints', [])
            constraints = extract_constraints_by_type(all_constraints)
            print(f"  📋 Parsed constraints: location={bool(constraints['location'])}, "
                  f"date={bool(constraints['date'])}, budget=${constraints['total_budget']}, "
                  f"guests={constraints['guests']}")
            
            # 2. Find all feasible solutions across locations and dates
            feasible_solutions = self._find_all_feasible_solutions(constraints)
            
            if not feasible_solutions:
                print("  ❌ No feasible accommodations found")
                return {
                    "optimal_choice": None,
                    "utility": 0.0,
                    "feasible_count": 0,
                    "error": "No accommodations satisfy the constraints"
                }
            
            # Check if task has appropriate number of feasible solutions for optimization
            if len(feasible_solutions) < 10:
                print(f"  ⚠️  Task too simple: only {len(feasible_solutions)} feasible solutions (minimum 10 required)")
                return {
                    "optimal_choice": None,
                    "utility": 0.0,
                    "feasible_count": 0,
                    "error": f"Task too simple for optimization: only {len(feasible_solutions)} feasible solutions (minimum 10 required)"
                }

            if len(feasible_solutions) > 50000:
                print(f"  ⚠️  Task too hard: {len(feasible_solutions)} feasible solutions exceed maximum (50000)")
                return {
                    "optimal_choice": None,
                    "utility": 0.0,
                    "feasible_count": 0,
                    "error": f"Task too hard for optimization: {len(feasible_solutions)} feasible solutions exceed maximum (50000)"
                }

            print(f"  ✅ Found {len(feasible_solutions)} feasible solutions")
            
            # 3. Calculate utilities for all feasible solutions using new format
            utilities = self._calculate_utilities(feasible_solutions, task['utility_type'], task['utility_objective'])
            
            # 3.5. Check if task has too many optimal solutions (applies to both task types)
            complexity_error = self._check_task_complexity(utilities, task['utility_type'])
            if complexity_error:
                print(f"  ⚠️  {complexity_error}")
                return {
                    "optimal_choice": None,
                    "utility": 0.0,
                    "feasible_count": 0,
                    "error": complexity_error
                }
            
            # 4. Find optimal solution
            optimal_idx = max(range(len(utilities)), key=lambda i: utilities[i])
            optimal_solution = feasible_solutions[optimal_idx]
            optimal_utility = utilities[optimal_idx]
            
            print(f"  🎯 Optimal: {optimal_solution['hotel_name']} in {optimal_solution['location']}")
            print(f"      Cost: ${optimal_solution['total_cost']:.2f}, Utility: {optimal_utility:.3f}")
            
            # 5. Generate feasible packages with utilities
            feasible_packages = {}
            for i, (solution, utility) in enumerate(zip(feasible_solutions, utilities)):
                # Generate package ID using same format as search API
                start_day = solution['dates'].start_str.split('-')[2]
                end_day = solution['dates'].end_str.split('-')[2]
                package_id = f"pkg_{solution['offer_config_id']}_{start_day}_{end_day}_{solution['rooms_needed']}"
                
                feasible_packages[package_id] = {
                    "utility_score": round(utility, 2),
                    "total_cost": round(solution['total_cost'], 2),
                    "rooms_needed": solution['rooms_needed'],
                    "is_optimal": (i == optimal_idx)
                }
            
            # 6. Build result
            result = {
                "optimal_choice": {
                    "hotel_id": optimal_solution['hotel_id'],
                    "hotel_name": optimal_solution['hotel_name'],
                    "room_type": optimal_solution['room_type'],
                    "location": optimal_solution['location'],
                    "dates": {
                        "start_date": optimal_solution['dates'].start_str,
                        "end_date": optimal_solution['dates'].end_str,
                        "nights": optimal_solution['dates'].nights
                    },
                    "rooms_needed": optimal_solution['rooms_needed'],
                    "total_cost": optimal_solution['total_cost'],
                    "price_per_room_per_night": optimal_solution['price_per_room_per_night']
                },
                "utility": optimal_utility,
                "feasible_count": len(feasible_solutions),
                "feasible_packages": feasible_packages,
                "utilities_by_solution": {
                    i: round(utility, 3) for i, utility in enumerate(utilities)
                }
            }
            
            return result
            
        except Exception as e:
            print(f"  ❌ Error solving task: {e}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": str(e)
            }
    
    def _find_all_feasible_solutions(self, constraints: Dict) -> List[Dict]:
        """
        Find all feasible solutions across possible locations and date ranges.
        
        Args:
            constraints: Parsed constraints dictionary
            
        Returns:
            List of feasible solution dictionaries
        """
        feasible_solutions = []
        
        # Generate possible locations
        if constraints['location']:
            possible_locations = parse_location_constraint(constraints['location'])
        else:
            raise ValueError("Location constraint is required")
        
        # Generate possible date ranges
        if constraints['date']:
            possible_date_ranges = parse_date_constraint(constraints['date'])
        else:
            raise ValueError("Date constraint is required")
        
        print(f"  🔍 Searching {len(possible_locations)} locations × {len(possible_date_ranges)} date ranges")
        
        # Search each combination
        for location in possible_locations:
            for date_range in possible_date_ranges:
                solutions = find_feasible_hotel_solutions(
                    location, date_range, constraints, self.db_path, include_coordinates=False
                )
                feasible_solutions.extend(solutions)
        
        return feasible_solutions
    
    
    def _calculate_utilities(self, solutions: List[Dict], utility_type: str, utility_objective: Dict) -> List[float]:
        """
        Calculate utility scores for all feasible solutions using new utility system.
        
        Args:
            solutions: List of feasible solution dictionaries
            utility_type: Type of utility calculation ('continuous_metric' or 'maximal_attribute_satisfaction')
            utility_objective: Utility objective specification
            
        Returns:
            List of utility scores corresponding to solutions
        """
        if not solutions:
            return []
        
        if utility_type == 'continuous_metric':
            return self._calculate_continuous_metric_utility(solutions, utility_objective)
        elif utility_type == 'maximal_attribute_satisfaction':
            return self._calculate_maximal_satisfaction_utility(solutions, utility_objective)
        else:
            raise ValueError(f"Unknown utility type: {utility_type}")
    
    def _calculate_continuous_metric_utility(self, solutions: List[Dict], utility_objective: Dict) -> List[float]:
        """
        Calculate utilities for continuous metric optimization (single attribute).
        
        Args:
            solutions: List of feasible solution dictionaries
            utility_objective: Dict with 'attribute' and 'goal' (minimize/maximize)
            
        Returns:
            List of utility scores (0.0 to 1.0)
        """
        attr = utility_objective['attribute']
        goal = utility_objective['goal']
        
        # Collect all values for the attribute
        values = []
        for solution in solutions:
            value = self._extract_utility_value(solution, attr)
            if value is not None:
                values.append(value)
        
        if not values:
            return [0.0] * len(solutions)
        
        # Calculate normalization parameters
        min_val = min(values)
        max_val = max(values)
        range_val = max_val - min_val
        
        # Calculate utility for each solution
        utilities = []
        for solution in solutions:
            value = self._extract_utility_value(solution, attr)
            if value is None:
                utilities.append(0.0)
                continue
            
            # Normalize to [0, 1]
            if range_val == 0:
                normalized = 1.0  # All values are the same
            else:
                normalized = (value - min_val) / range_val
            
            # Apply goal direction
            if goal == "minimize":
                normalized = 1.0 - normalized
            
            utilities.append(normalized)
        
        return utilities
    
    def _calculate_maximal_satisfaction_utility(self, solutions: List[Dict], utility_objective: Dict) -> List[float]:
        """
        Calculate utilities for maximal attribute satisfaction (count satisfied attributes).
        
        Args:
            solutions: List of feasible solution dictionaries  
            utility_objective: Dict with 'target_attributes' list and 'goal' (always 'maximize_count')
            
        Returns:
            List of utility scores (normalized count of satisfied attributes)
        """
        target_attributes = utility_objective['target_attributes']
        max_possible = len(target_attributes)
        
        if max_possible == 0:
            return [1.0] * len(solutions)
        
        utilities = []
        for solution in solutions:
            satisfied_count = 0
            
            for target in target_attributes:
                attr = target['attribute']
                operator = target['operator']
                target_value = target['value']
                
                actual_value = self._extract_utility_value(solution, attr)
                if actual_value is None:
                    continue
                
                # Check if condition is satisfied
                is_satisfied = False
                if operator == 'equals':
                    is_satisfied = actual_value == target_value
                elif operator == 'greater_than_or_equal':
                    # Only apply to numeric values
                    if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                        is_satisfied = actual_value >= target_value
                elif operator == 'less_than_or_equal':
                    # Only apply to numeric values
                    if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                        is_satisfied = actual_value <= target_value
                elif operator == 'not_equals':
                    is_satisfied = actual_value != target_value
                elif operator == 'in':
                    # For brand lists: check if actual_value in target_value (list)
                    if isinstance(target_value, list):
                        is_satisfied = actual_value in target_value
                elif operator == 'contains':
                    # For bed_type substrings: check if target_value in actual_value (string)
                    if isinstance(actual_value, str) and isinstance(target_value, str):
                        is_satisfied = target_value in actual_value
                
                if is_satisfied:
                    satisfied_count += 1
            
            # Normalize to [0, 1]
            utility = satisfied_count / max_possible
            utilities.append(utility)
        
        return utilities
    
    def _extract_utility_value(self, solution: Dict, attribute: str) -> Optional[float]:
        """
        Extract the value for a utility attribute from a solution.
        
        Args:
            solution: Solution dictionary
            attribute: Utility attribute name
            
        Returns:
            Numeric value for the attribute, or None if not found
        """
        offer = solution['offer_details']
        
        # Special handling for computed attributes
        if attribute == 'price':
            return solution['price_per_room_per_night']
        
        # Direct attribute mapping
        attr_mapping = {
            'distance_to_park_km': 'distance_to_park_km',
            'review_score': 'review_score',
            'review_count': 'review_count',
            'star_rating': 'star_rating',
            'brand': 'brand',
            'has_spa': 'has_spa',
            'has_pool': 'has_pool',
            'has_gym': 'has_gym', 
            'has_restaurant': 'has_restaurant',
            'has_kitchenette': 'has_kitchenette',
            'has_air_conditioning': 'has_air_conditioning',
            'has_parking': 'has_parking',
            'has_airport_shuttle': 'has_airport_shuttle',
            'has_fridge': 'has_fridge',  # Fixed typo
            'has_crib': 'has_crib',  # Added missing attribute
            'number_of_beds': 'number_of_beds',  # Added missing attribute
            'bed_type': 'bed_type',
            'is_pet_friendly': 'is_pet_friendly',  # Added missing attribute
            'allow_children': 'allow_children',  # Added missing attribute
            'max_occupancy': 'max_occupancy',  # Added missing attribute
            'is_prepayment_needed': 'is_prepayment_needed',  # Added missing attribute
            'cancellation_policy': 'cancellation_policy',  # Added missing attribute
            'meal_plan': 'meal_plan'  # Added missing attribute
        }
        
        if attribute in attr_mapping:
            db_attr = attr_mapping[attribute]
            value = offer.get(db_attr)
            
            # Convert boolean to float
            if isinstance(value, bool):
                return float(value)
            elif isinstance(value, (int, float)):
                return float(value)
            elif isinstance(value, str):
                # For string attributes, return as-is for equality comparisons
                # The maximal_attribute_satisfaction utility can handle string equality directly
                return value
        
        return None
    
    def _check_task_complexity(self, utilities: List[float], utility_type: str) -> Optional[str]:
        """
        Check if a task is too easy due to too many optimal solutions.
        
        For both continuous_metric and maximal-attribute-satisfaction tasks, if the top 20 percentile 
        all have the same (optimal) utility score, the task is considered too easy since agents can get lucky.
        
        Args:
            utilities: List of utility scores for all feasible solutions
            utility_type: Type of utility calculation
            
        Returns:
            Error message if task should be rejected, None if task is acceptable
        """
        # Apply this check to both task types
        if utility_type not in ['continuous_metric', 'maximal_attribute_satisfaction']:
            return None
            
        if not utilities or len(utilities) < 5:
            return None  # Other checks will handle this
            
        # Sort utilities in descending order to analyze distribution
        sorted_utilities = sorted(utilities, reverse=True)
        optimal_utility = sorted_utilities[0]
        
        # Calculate 20th percentile cutoff (index of 20% from top)
        top_20_percent_index = max(0, int(0.2 * len(utilities)) - 1)
        top_20_percent_cutoff = sorted_utilities[top_20_percent_index]
        
        # If the optimal utility equals the 20th percentile cutoff, 
        # it means at least 20% of solutions have optimal utility
        if optimal_utility == top_20_percent_cutoff and optimal_utility > 0:
            optimal_count = sum(1 for u in utilities if u == optimal_utility)
            total_count = len(utilities)
            optimal_percentage = (optimal_count / total_count) * 100
            
            return (f"Task too easy for {utility_type}: "
                   f"{optimal_count}/{total_count} solutions ({optimal_percentage:.1f}%) "
                   f"have optimal utility {optimal_utility:.3f}")
        
        return None


def solve_all_tasks(tasks_file: str = "tasks.jsonl", output_file: str = "tasks_with_ground_truth_v2.jsonl"):
    """
    Solve all tasks using the new ground truth solver.
    
    Args:
        tasks_file: Input file with tasks (pretty-printed JSON format)
        output_file: Output file for results
    """
    solver = GroundTruthSolverV2()
    
    # Load tasks from pretty-printed JSON format
    with open(tasks_file, 'r') as f:
        content = f.read().strip()
    
    # Parse pretty-printed JSON by splitting on task boundaries
    task_strings = []
    current_task = ''
    brace_count = 0
    for line in content.split('\n'):
        current_task += line + '\n'
        brace_count += line.count('{') - line.count('}')
        if brace_count == 0 and current_task.strip():
            task_strings.append(current_task.strip())
            current_task = ''
    
    tasks = []
    for i, task_str in enumerate(task_strings):
        try:
            task = json.loads(task_str)
            tasks.append(task)
        except json.JSONDecodeError as e:
            print(f"Error parsing task {i+1}: {e}")
            continue
    
    print(f"📝 Loaded {len(tasks)} tasks")

    # Solve each task
    solved_tasks = []
    successful = 0
    
    for i, task in enumerate(tasks):
        print(f"\n{'='*60}")
        print(f"Task {i+1}/{len(tasks)}")
        
        try:
            ground_truth = solver.solve_task(task)
            
            # Only save tasks with feasible solutions (non-empty feasibility set)
            if ground_truth['feasible_count'] > 0:
                task['ground_truth'] = ground_truth
                successful += 1
                solved_tasks.append(task)
                print(f"✅ Task {task['task_id']}: {ground_truth['feasible_count']} feasible solutions, optimal utility: {ground_truth['utility']:.3f}")
            else:
                print(f"⏭️  Task {task['task_id']}: SKIPPED - no feasible solutions")
            
        except Exception as e:
            print(f"❌ Error solving task {task['task_id']}: {e}")
            task['ground_truth'] = {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": str(e)
            }
            solved_tasks.append(task)
    
    # Save results
    with open(output_file, 'w') as f:
        for task in solved_tasks:
            f.write(json.dumps(task) + '\n')
    
    print(f"\n{'='*60}")
    print(f"🎉 Completed! Successfully solved {successful}/{len(tasks)} tasks")
    print(f"📄 Results saved to {output_file}")
    
    return solved_tasks


if __name__ == "__main__":
    # Test with a small subset first
    solve_all_tasks() 