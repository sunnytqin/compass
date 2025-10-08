"""
Complex Ground Truth Solver for TravelPlanner Multi-Component Benchmark

This solver handles flight+hotel coordination for Tier 1 complex archetypes:
- Budget minimizers (minimize total flight+hotel cost)
- Amenity maximizers (maximize satisfied attributes across components)
- Business travel optimizers (temporal constraints + amenities)
- Inconvenience minimizers (minimize bad attributes)

Future extensibility: Permits (Tier 2/3) and timing calculations
"""

import json
import os
import random
import re
from typing import Dict, List, Optional

# Import existing hotel solver utilities
from solver_utils import (
    DateRange, parse_date_constraint, parse_location_constraint,
    find_feasible_hotel_solutions
)

# Import new multi-component utilities
from complex_solver_flight_hotel import (
    find_flight_options, create_flight_hotel_combinations,
    generate_flight_hotel_package_ids
)

# Import permit utilities for Tier 2
from complex_permit_utils import (
    find_day_permit_options, generate_single_permit_combinations, generate_multi_day_permit_combinations,
    parse_permit_requirements, create_flight_hotel_permit_combinations,
    extract_permit_constraints_from_task, filter_permits_by_requirements,
    generate_day_permit_package_ids
)

# Import modular components
from complex_solver_db import DatabaseManager
from complex_solver_utility_calculation import UtilityCalculator, AttributeValidationError
from complex_solver_results import ResultFormatter
from complex_solver_task_routing import TaskRouter


class ComplexGroundTruthSolver:
    """
    Ground truth solver for multi-component travel planning tasks.
    
    Handles flight+hotel coordination with airport choice optimization.
    Built to leverage existing hotel solver infrastructure while adding flight capabilities.
    """
    
    def __init__(self, 
                 hotel_db_path: str = "../api_data/hotels/accommodations.sqlite",
                 flight_db_path: str = "../api_data/flights/flights.sqlite",
                 permit_db_path: str = "../api_data/permits/permits.sqlite"):
        """Initialize the solver with database paths."""
        
        # Initialize database manager
        self.db_manager = DatabaseManager(hotel_db_path, flight_db_path, permit_db_path)
        
        # Store database paths for convenience
        self.hotel_db_path = self.db_manager.hotel_db_path
        self.flight_db_path = self.db_manager.flight_db_path
        self.permit_db_path = self.db_manager.permit_db_path
    
    
    def _save_feasible_solutions(self, task_id: str, combinations: List[Dict], 
                               utility_type: str, utility_objective: Dict, 
                               has_permits: bool = False) -> None:
        """
        Save all feasible solutions to JSONL file for later evaluation.
        
        Args:
            task_id: Unique task identifier
            combinations: List of feasible combination dictionaries
            utility_type: Type of utility function
            utility_objective: Utility objective specification
            has_permits: Whether combinations include permit details
        """
        import os
        
        # Create directory if it doesn't exist
        os.makedirs('feasible_solutions', exist_ok=True)
        
        # Calculate utilities for all combinations
        if has_permits:
            utilities = UtilityCalculator.calculate_utilities_with_permits(
                combinations, utility_type, utility_objective
            )
        else:
            utilities = UtilityCalculator.calculate_utilities(
                combinations, utility_type, utility_objective
            )
        
        # Write to JSONL file
        output_path = f'feasible_solutions/{task_id}_feasible.jsonl'
        print(f"  💾 Saving {len(combinations)} feasible solutions to {output_path}")
        
        with open(output_path, 'w') as f:
            for combo, utility in zip(combinations, utilities):
                # Generate package IDs
                package_ids = generate_flight_hotel_package_ids(combo)
                
                # Extract permit IDs if present
                permit_ids = []
                if has_permits and 'permit_details' in combo:
                    permit_ids = generate_day_permit_package_ids(combo['permit_details'])
                
                solution = {
                    'flight_package_id': package_ids['flight_package_id'],
                    'hotel_package_id': package_ids['hotel_package_id'],
                    'permit_ids': permit_ids,
                    'utility_score': utility,
                    'total_cost': combo['total_cost']
                }
                f.write(json.dumps(solution) + '\n')


    def save_feasible_solutions_for_task(self, task: Dict, ground_truth: Dict) -> None:
        """
        Save feasible solutions for a validated task that has already been solved.

        This method should be called externally after a task passes all validation checks.

        Args:
            task: Task dictionary with task_id and utility information
            ground_truth: Solved ground truth containing feasible combinations
        """
        # Extract combinations from the ground truth result
        if 'optimal_choice_details' not in ground_truth:
            print(f"  ⚠️  No optimal_choice_details found in ground truth for task {task['task_id']}")
            return

        # We need to re-solve the task to get the combinations for saving
        # This is a bit inefficient but ensures we have the complete combination data
        temp_result = self.solve_task(task, save_feasible_solutions=True)
        print(f"  💾 Feasible solutions saved for validated task: {task['task_id']}")


    def solve_task(self, task: Dict, save_feasible_solutions: bool = False) -> Dict:
        """
        Main entry point: finds ground truth optimal solution for multi-component tasks.

        Args:
            task: Task dictionary with initial_constraints, progressive_constraints,
                  utility_type, and utility_objective
            save_feasible_solutions: Whether to save feasible solutions to disk (default: False)

        Returns:
            Dictionary with optimal_choice, utility, feasible_count, etc.
        """
        print(f"\\n🔍 Solving multi-component task: {task['task_id']}")
        
        try:
            # 1. Resolve placeholders if they exist
            task = self._resolve_placeholders(task)
            
            # 2. Parse task constraints
            constraints = TaskRouter.parse_task_constraints(task)
            
            # 2. Classify and route task
            task_type = TaskRouter.classify_task(task)
            
            if task_type == 'flight_hotel_permit':
                return self._solve_flight_hotel_permit_task(task, constraints, save_feasible_solutions)
            elif task_type == 'flight_hotel':
                return self._solve_flight_hotel_task(task, constraints, save_feasible_solutions)
            else:
                raise NotImplementedError("Hotel-only tasks not supported in complex solver")
                
        except AttributeValidationError:
            # Re-raise attribute validation errors - these are configuration bugs
            # that should stop execution immediately
            raise
        except Exception as e:
            print(f"  ❌ Error solving task: {e}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": str(e)
            }
    
    
    def _solve_flight_hotel_task(self, task: Dict, constraints: Dict, save_feasible_solutions: bool = False) -> Dict:
        """
        Solve a task that requires flight+hotel coordination.

        Args:
            task: Task dictionary
            constraints: Parsed constraints dictionary
            save_feasible_solutions: Whether to save feasible solutions to disk

        Returns:
            Solution dictionary
        """
        # 1. Get origin city from constraints
        origin_city = TaskRouter.extract_origin_city(constraints)
        if not origin_city:
            raise ValueError("Origin city constraint is required for flight+hotel tasks")
        
        # 2. Find all feasible flight+hotel combinations
        feasible_combinations = self._find_all_feasible_flight_hotel_combinations(
            origin_city, constraints
        )
        
        if not feasible_combinations:
            print("  ❌ No feasible flight+hotel combinations found")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": "No flight+hotel combinations satisfy the constraints"
            }
        
        # Check task complexity
        complexity_error = TaskRouter.validate_task_complexity(len(feasible_combinations), 'flight_hotel')
        if complexity_error:
            print(f"  ⚠️  {complexity_error}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": complexity_error
            }
        
        print(f"  ✅ Found {len(feasible_combinations)} feasible flight+hotel combinations")

        # Save all feasible solutions for evaluation (if requested)
        if save_feasible_solutions:
            self._save_feasible_solutions(
                task['task_id'], feasible_combinations,
                task['utility_type'], task['utility_objective'],
                has_permits=False
            )
        
        # 3. Calculate utilities for all feasible combinations
        utilities = UtilityCalculator.calculate_utilities(
            feasible_combinations, task['utility_type'], task['utility_objective']
        )
        
        # 4. Check utility complexity
        complexity_error = TaskRouter.check_utility_complexity(utilities, task['utility_type'])
        if complexity_error:
            print(f"  ⚠️  {complexity_error}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": complexity_error
            }
        
        # 5. Find optimal combination
        optimal_idx = max(range(len(utilities)), key=lambda i: utilities[i])
        optimal_combination = feasible_combinations[optimal_idx]
        optimal_utility = utilities[optimal_idx]
        
        print(f"  🎯 Optimal: Flight {optimal_combination['flight_details']['template_id']} + "
              f"Hotel {optimal_combination['hotel_details']['hotel_name']} in {optimal_combination['location']}")
        print(f"      Total Cost: ${optimal_combination['total_cost']:.2f}, Utility: {optimal_utility:.3f}")
        
        # 6. Generate detailed result
        utility_percentiles = ResultFormatter.calculate_utility_percentiles(
            feasible_combinations, utilities, task['utility_type'], task['utility_objective']
        )
        
        result = ResultFormatter.generate_flight_hotel_result(
            optimal_combination, optimal_utility, len(feasible_combinations), utility_percentiles
        )
        
        return result
    
    def _solve_flight_hotel_permit_task(self, task: Dict, constraints: Dict, save_feasible_solutions: bool = False) -> Dict:
        """
        Solve a Tier 2 task that requires flight+hotel+permit coordination.

        Args:
            task: Task dictionary
            constraints: Parsed constraints dictionary
            save_feasible_solutions: Whether to save feasible solutions to disk

        Returns:
            Solution dictionary
        """
        # 1. Get origin city from constraints
        origin_city = TaskRouter.extract_origin_city(constraints)
        if not origin_city:
            raise ValueError("Origin city constraint is required for flight+hotel+permit tasks")
        
        # 2. Find all feasible flight+hotel combinations (reuse Tier 1 logic)
        flight_hotel_combinations = self._find_all_feasible_flight_hotel_combinations(
            origin_city, constraints
        )
        
        if not flight_hotel_combinations:
            print("  ❌ No feasible flight+hotel combinations found")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": "No flight+hotel combinations satisfy the constraints"
            }
        
        print(f"  ✅ Found {len(flight_hotel_combinations)} feasible flight+hotel combinations")
        
        # 3. Find permit options for each location
        all_combinations = []
        
        for fh_combo in flight_hotel_combinations:
            location = fh_combo['location']
            flight_dates = (fh_combo['flight_details']['departure_date'], fh_combo['flight_details']['return_date'])
            
            # Find day permit options for this location
            permit_options = find_day_permit_options(location, constraints, self.permit_db_path)
            
            if not permit_options:
                continue  # No permits available for this location
            
            # Parse permit requirements from task
            permit_constraints = extract_permit_constraints_from_task(task)
            permit_requirements = parse_permit_requirements(permit_constraints)
            
            # Filter permits by specific trail/tour requirements
            filtered_permit_options = filter_permits_by_requirements(permit_options, permit_requirements)
            
            if not filtered_permit_options:
                print(f"    ⚠️  No permits match specific requirements for {location}")
                continue  # No permits match the specific requirements
            
            # Generate permit combinations based on requirements
            if permit_requirements['multi_permit_required']:
                permit_combinations = generate_multi_day_permit_combinations(filtered_permit_options)
            else:
                permit_combinations = generate_single_permit_combinations(filtered_permit_options)
            
            # Create flight+hotel+permit combinations
            fhp_combinations = create_flight_hotel_permit_combinations(
                [fh_combo['flight_details']], 
                [fh_combo['hotel_details']], 
                permit_combinations,
                constraints
            )
            
            all_combinations.extend(fhp_combinations)
        
        if not all_combinations:
            print("  ❌ No feasible flight+hotel+permit combinations found")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": "No flight+hotel+permit combinations satisfy the constraints"
            }
        
        # Check task complexity
        complexity_error = TaskRouter.validate_task_complexity(len(all_combinations), 'flight_hotel_permit')
        if complexity_error:
            print(f"  ⚠️  {complexity_error}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": complexity_error
            }
        
        print(f"  ✅ Found {len(all_combinations)} feasible flight+hotel+permit combinations")

        # Save all feasible solutions for evaluation (if requested)
        if save_feasible_solutions:
            self._save_feasible_solutions(
                task['task_id'], all_combinations,
                task['utility_type'], task['utility_objective'],
                has_permits=True
            )
        
        # 4. Calculate utilities for all feasible combinations
        utilities = UtilityCalculator.calculate_utilities_with_permits(
            all_combinations, task['utility_type'], task['utility_objective']
        )
        
        # 5. Check utility complexity
        complexity_error = TaskRouter.check_utility_complexity(utilities, task['utility_type'])
        if complexity_error:
            print(f"  ⚠️  {complexity_error}")
            return {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": complexity_error
            }
        
        # 6. Find optimal combination
        optimal_idx = max(range(len(utilities)), key=lambda i: utilities[i])
        optimal_combination = all_combinations[optimal_idx]
        optimal_utility = utilities[optimal_idx]
        
        print(f"  🎯 Optimal: Flight {optimal_combination['flight_details']['template_id']} + " +
              f"Hotel {optimal_combination['hotel_details']['hotel_name']} + " +
              f"{len(optimal_combination['permit_details'])} permit(s) in {optimal_combination['location']}")
        print(f"      Total Cost: ${optimal_combination['total_cost']:.2f}, Utility: {optimal_utility:.3f}")
        
        # 7. Generate detailed result
        utility_percentiles = ResultFormatter.calculate_utility_percentiles(
            all_combinations, utilities, task['utility_type'], task['utility_objective']
        )
        
        result = ResultFormatter.generate_flight_hotel_permit_result(
            optimal_combination, optimal_utility, len(all_combinations), utility_percentiles
        )
        
        return result
    
    
    def _find_all_feasible_flight_hotel_combinations(self, origin_city: str, constraints: Dict) -> List[Dict]:
        """
        Find all feasible flight+hotel combinations across locations and dates.
        
        Args:
            origin_city: Origin city airport code
            constraints: Parsed constraints dictionary
            
        Returns:
            List of feasible combination dictionaries
        """
        feasible_combinations = []
        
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
        
        # For each location and date range combination
        for location in possible_locations:
            for date_range in possible_date_ranges:
                # Find flight options
                flight_options = find_flight_options(
                    origin_city, location, date_range, constraints, self.flight_db_path
                )
                
                # Find hotel options (reuse existing logic)
                hotel_solutions = find_feasible_hotel_solutions(
                    location, date_range, constraints, self.hotel_db_path, include_coordinates=True
                )
                
                # Create flight+hotel combinations
                combinations = create_flight_hotel_combinations(
                    flight_options, hotel_solutions, constraints
                )
                
                feasible_combinations.extend(combinations)
                
                print(f"    ✅ {location} ({date_range.start_str} to {date_range.end_str}): "
                      f"{len(flight_options)} flights × {len(hotel_solutions)} hotels = {len(combinations)} combinations")
        
        return feasible_combinations
    
    
    def _resolve_placeholders(self, task: Dict) -> Dict:
        """
        Resolve template placeholders in task using generation_pools.
        
        Args:
            task: Task dictionary potentially containing placeholders
            
        Returns:
            Task dictionary with placeholders resolved
        """
        # Check if task has generation_pools
        if 'generation_pools' not in task:
            return task
            
        # Make a deep copy to avoid modifying the original
        resolved_task = json.loads(json.dumps(task))
        generation_pools = task['generation_pools']
        
        # Create replacement mapping
        replacements = {}
        
        # Handle simple single-value pools
        if 'ORIGIN_CITIES' in generation_pools:
            replacements['{ORIGIN_CITY}'] = random.choice(generation_pools['ORIGIN_CITIES'])
            
        if 'DURATIONS' in generation_pools:
            replacements['{DURATION}'] = random.choice(generation_pools['DURATIONS'])
            
        if 'BUDGETS' in generation_pools:
            replacements['{BUDGET}'] = random.choice(generation_pools['BUDGETS'])
            
        # Handle complex PARK_MULTI_TRAIL_PAIRS
        if 'PARK_MULTI_TRAIL_PAIRS' in generation_pools:
            selected_pair = random.choice(generation_pools['PARK_MULTI_TRAIL_PAIRS'])
            replacements['{NATIONAL_PARK}'] = selected_pair['park']
            replacements['{TRAIL_1}'] = selected_pair['trail_1']
            replacements['{TRAIL_2}'] = selected_pair['trail_2']
            
        # Handle other trail patterns
        if 'TRAIL_NAMES' in generation_pools:
            replacements['{TRAIL_NAME}'] = random.choice(generation_pools['TRAIL_NAMES'])
            
        print(f"  📝 Resolving placeholders: {list(replacements.keys())}")
        for placeholder, value in replacements.items():
            print(f"     {placeholder} → {value}")
        
        # Apply replacements to the entire task dictionary
        task_str = json.dumps(resolved_task)
        for placeholder, value in replacements.items():
            # Keep numeric values as numbers, not strings
            if isinstance(value, (int, float)):
                task_str = task_str.replace(f'"{placeholder}"', str(value))
            else:
                task_str = task_str.replace(placeholder, str(value))
        resolved_task = json.loads(task_str)
        
        # Remove generation_pools from resolved task
        if 'generation_pools' in resolved_task:
            del resolved_task['generation_pools']
            
        return resolved_task


def solve_complex_tasks(tasks_file: str = "tasks.jsonl", output_file: str = "tasks_with_ground_truth_complex.jsonl"):
    """
    Solve all tasks using the complex ground truth solver.
    
    Args:
        tasks_file: Input file with tasks
        output_file: Output file for results
    """
    solver = ComplexGroundTruthSolver()
    
    # Load tasks from JSON format
    with open(tasks_file, 'r') as f:
        content = f.read().strip()
    
    # Parse tasks (handle both JSONL and pretty-printed JSON)
    tasks = []
    if content.startswith('['):
        # JSON array format
        tasks = json.loads(content)
    else:
        # JSONL format
        for line in content.split('\\n'):
            if line.strip():
                try:
                    task = json.loads(line.strip())
                    tasks.append(task)
                except json.JSONDecodeError as e:
                    print(f"Error parsing task line: {e}")
                    continue
    
    print(f"📝 Loaded {len(tasks)} tasks for complex solver")

    # Solve each task
    solved_tasks = []
    successful = 0
    
    for i, task in enumerate(tasks):
        print(f"\\n{'='*60}")
        print(f"Task {i+1}/{len(tasks)}")
        
        try:
            ground_truth = solver.solve_task(task)
            
            # Only save tasks with feasible solutions
            if ground_truth['feasible_count'] > 0:
                task['ground_truth'] = ground_truth
                successful += 1
                solved_tasks.append(task)
                print(f"✅ Task {task.get('task_id', i)}: {ground_truth['feasible_count']} feasible combinations, "
                      f"optimal utility: {ground_truth['utility']:.3f}")
            else:
                print(f"⏭️  Task {task.get('task_id', i)}: SKIPPED - no feasible combinations")
            
        except AttributeValidationError as e:
            # Re-raise attribute validation errors - these should stop the entire process
            print(f"\n🚨 CRITICAL ERROR - Invalid attribute configuration in task {task.get('task_id', i)}:")
            print(f"    {e}")
            print(f"\nPlease fix the task configuration and try again.")
            raise
        except Exception as e:
            print(f"❌ Error solving task {task.get('task_id', i)}: {e}")
            task['ground_truth'] = {
                "optimal_choice": None,
                "utility": 0.0,
                "feasible_count": 0,
                "error": str(e)
            }
            solved_tasks.append(task)
    
    # Save results
    with open(output_file, 'w') as f:
        json.dump(solved_tasks, f, indent=2)
    
    print(f"\\n{'='*60}")
    print(f"🎉 Completed! Successfully solved {successful}/{len(tasks)} tasks")
    print(f"📄 Results saved to {output_file}")
    
    return solved_tasks


if __name__ == "__main__":
    # Test with complex tasks
    solve_complex_tasks()