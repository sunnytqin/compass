"""
Task routing and classification utilities for the complex ground truth solver.

This module handles task analysis, routing to appropriate solvers, and
complexity validation for multi-component travel planning tasks.
"""

from typing import Dict, List, Optional

# Import existing utilities for constraint and permit parsing
from solver_utils import extract_constraints_by_type
from complex_permit_utils import extract_permit_constraints_from_task


class TaskRouter:
    """Handles task classification and routing for the complex solver."""
    
    @staticmethod
    def classify_task(task: Dict) -> str:
        """
        Classify task into tier levels based on complexity.
        
        Args:
            task: Task dictionary
            
        Returns:
            Task classification: 'flight_hotel', 'flight_hotel_permit', etc.
        """
        # Check for permit-related constraints (Tier 2)
        if TaskRouter.requires_permit_integration(task):
            return 'flight_hotel_permit'
        elif TaskRouter.requires_flight_integration(task):
            return 'flight_hotel'
        else:
            return 'hotel_only'  # Fallback
    
    @staticmethod
    def requires_permit_integration(task: Dict) -> bool:
        """
        Determine if task requires permit integration (Tier 2).
        
        Args:
            task: Task dictionary
            
        Returns:
            True if permits are required
        """
        permit_constraints = extract_permit_constraints_from_task(task)
        return len(permit_constraints) > 0
    
    @staticmethod
    def requires_flight_integration(task: Dict) -> bool:
        """
        Determine if task requires flight integration.
        For now, assume all complex tasks need flights.
        
        Args:
            task: Task dictionary
            
        Returns:
            True if flights are required
        """
        return True  # All complex tasks require flight+hotel coordination
    
    @staticmethod
    def parse_task_constraints(task: Dict) -> Dict:
        """
        Parse and combine all task constraints.
        
        Args:
            task: Task dictionary
            
        Returns:
            Parsed constraints dictionary
        """
        all_constraints = task.get('initial_constraints', []) + task.get('progressive_constraints', [])
        constraints = extract_constraints_by_type(all_constraints)
        
        print(f"  📋 Parsed constraints: location={bool(constraints['location'])}, "
              f"date={bool(constraints['date'])}, budget=${constraints['total_budget']}, "
              f"guests={constraints['guests']}")
        
        return constraints
    
    @staticmethod
    def extract_origin_city(constraints: Dict) -> Optional[str]:
        """
        Extract origin city from constraints.
        
        Args:
            constraints: Parsed constraints dictionary
            
        Returns:
            Origin city string or None
        """
        for constraint in constraints.get('hard_constraints', []):
            if constraint['attribute'] == 'origin_city' and constraint['type'] == 'equals':
                return constraint['value']
        return None
    
    @staticmethod
    def validate_task_complexity(feasible_count: int, task_type: str) -> Optional[str]:
        """
        Validate that task has appropriate complexity for optimization.
        
        Args:
            feasible_count: Number of feasible combinations
            task_type: Type of task ('flight_hotel', 'flight_hotel_permit')
            
        Returns:
            Error message if task is too simple/easy, None otherwise
        """
        min_combinations = 10
        max_combinations = 50000 if task_type == 'flight_hotel_permit' else 50000
        
        if feasible_count < min_combinations:
            return (f"Task too simple for optimization: only {feasible_count} "
                   f"feasible combinations (minimum {min_combinations} required)")
        
        if feasible_count > max_combinations:
            return (f"Task too hard for optimization: {feasible_count} "
                   f"feasible combinations exceed maximum ({max_combinations})")
        
        return None
    
    @staticmethod
    def check_utility_complexity(utilities: List[float], utility_type: str) -> Optional[str]:
        """
        Check if a task is too easy due to too many optimal solutions.
        
        Args:
            utilities: List of utility scores
            utility_type: Type of utility function
            
        Returns:
            Error message if task is too easy, None otherwise
        """
        if utility_type not in ['continuous_metric', 'maximal_attribute_satisfaction']:
            return None
            
        if not utilities or len(utilities) < 5:
            return None
            
        # Sort utilities in descending order
        sorted_utilities = sorted(utilities, reverse=True)
        optimal_utility = sorted_utilities[0]
        
        # Calculate 20th percentile cutoff
        top_20_percent_index = max(0, int(0.2 * len(utilities)) - 1)
        top_20_percent_cutoff = sorted_utilities[top_20_percent_index]
        
        # Check if too many solutions have optimal utility
        if optimal_utility == top_20_percent_cutoff and optimal_utility > 0:
            optimal_count = sum(1 for u in utilities if u == optimal_utility)
            total_count = len(utilities)
            optimal_percentage = (optimal_count / total_count) * 100
            
            return (f"Task too easy for {utility_type}: "
                   f"{optimal_count}/{total_count} combinations ({optimal_percentage:.1f}%) "
                   f"have optimal utility {optimal_utility:.3f}")
        
        return None