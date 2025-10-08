"""
Utility calculation module for the complex ground truth solver.

This module contains all utility calculation functions for multi-component
travel planning tasks, including continuous metrics and maximal attribute satisfaction.
"""

from typing import Dict, List, Optional


class AttributeValidationError(Exception):
    """
    Exception raised for invalid attributes in utility objectives.
    
    This is a specialized exception that should NOT be caught by general
    error handling - it indicates a configuration bug that needs immediate attention.
    """
    pass

# Import existing utilities for value extraction
from complex_solver_flight_hotel import extract_multi_component_utility_value
from complex_permit_utils import extract_permit_utility_value


class UtilityCalculator:
    """Handles utility calculations for multi-component travel planning."""
    
    @staticmethod
    def validate_maximal_satisfaction_attributes(utility_objective: Dict) -> None:
        """
        Validate that all target attributes in maximal satisfaction utility are supported.
        
        Args:
            utility_objective: Utility objective specification
            
        Raises:
            AttributeValidationError: If any target attribute is not supported
        """
        if 'target_attributes' not in utility_objective:
            return
            
        # Define supported attributes
        supported_hotel_attrs = {
            'distance_to_park_km', 'review_score', 'review_count', 'star_rating',
            'brand', 'has_spa', 'has_pool', 'has_gym', 'has_restaurant', 
            'has_fridge', 'has_kitchenette', 'has_air_conditioning', 'has_parking', 
            'has_airport_shuttle', 'is_pet_friendly', 'allow_children', 
            'is_prepayment_needed', 'cancellation_policy', 'meal_plan'
        }
        
        supported_flight_attrs = {
            'has_wifi', 'changeable', 'pet_cabin_allowed', 'seat_selection_included',
            'is_direct', 'has_layover', 'total_travel_time', 'has_carry_on_included',
            'outbound_departure_time', 'return_departure_time', 'booking_class', 'is_business_class',
            'is_basic_economy'
        }
        
        # Special attributes
        supported_special_attrs = {'total_cost'}

        # Unprefixed flight attributes (legacy/direct flight attributes)
        unprefixed_flight_attrs = {'outbound_departure_time', 'return_departure_time'}

        for target in utility_objective['target_attributes']:
            attr = target['attribute']

            if attr.startswith('hotel_'):
                hotel_attr = attr.replace('hotel_', '')
                if hotel_attr not in supported_hotel_attrs:
                    raise AttributeValidationError(f"Unsupported hotel attribute: '{attr}'. "
                                                 f"Supported hotel attributes: {sorted(supported_hotel_attrs)}")

            elif attr.startswith('flight_'):
                flight_attr = attr.replace('flight_', '')
                if flight_attr not in supported_flight_attrs:
                    raise AttributeValidationError(f"Unsupported flight attribute: '{attr}'. "
                                                 f"Supported flight attributes: {sorted(supported_flight_attrs)}")

            elif attr in supported_special_attrs:
                continue  # Special attributes are valid

            elif attr in unprefixed_flight_attrs:
                continue  # Unprefixed flight timing attributes are valid

            else:
                raise AttributeValidationError(f"Unsupported attribute: '{attr}'. "
                                             f"Attributes must start with 'hotel_', 'flight_', be one of the timing attributes {sorted(unprefixed_flight_attrs)}, "
                                             f"or be one of: {sorted(supported_special_attrs)}")
    
    @staticmethod
    def calculate_utilities(combinations: List[Dict], utility_type: str, utility_objective: Dict) -> List[float]:
        """
        Calculate utility scores for multi-component combinations.
        
        Args:
            combinations: List of flight+hotel combination dictionaries
            utility_type: Type of utility calculation 
            utility_objective: Utility objective specification
            
        Returns:
            List of utility scores corresponding to combinations
        """
        if not combinations:
            return []
        
        if utility_type == 'continuous_metric':
            return UtilityCalculator._calculate_continuous_metric_utility(combinations, utility_objective)
        elif utility_type == 'maximal_attribute_satisfaction':
            # Validate attributes before calculation
            UtilityCalculator.validate_maximal_satisfaction_attributes(utility_objective)
            return UtilityCalculator._calculate_maximal_satisfaction_utility(combinations, utility_objective)
        else:
            raise ValueError(f"Unknown utility type: {utility_type}")
    
    @staticmethod
    def calculate_utilities_with_permits(combinations: List[Dict], utility_type: str, utility_objective: Dict) -> List[float]:
        """
        Calculate utility scores for multi-component combinations including permits.
        
        Args:
            combinations: List of flight+hotel+permit combination dictionaries
            utility_type: Type of utility calculation 
            utility_objective: Utility objective specification
            
        Returns:
            List of utility scores corresponding to combinations
        """
        if not combinations:
            return []
        
        if utility_type == 'continuous_metric':
            return UtilityCalculator._calculate_continuous_metric_utility_with_permits(combinations, utility_objective)
        elif utility_type == 'maximal_attribute_satisfaction':
            # Validate attributes before calculation
            UtilityCalculator.validate_maximal_satisfaction_attributes(utility_objective)
            return UtilityCalculator._calculate_maximal_satisfaction_utility_with_permits(combinations, utility_objective)
        else:
            raise ValueError(f"Unknown utility type: {utility_type}")
    
    @staticmethod
    def _calculate_continuous_metric_utility(combinations: List[Dict], utility_objective: Dict) -> List[float]:
        """Calculate utilities for continuous metric optimization (single attribute)."""
        attr = utility_objective['attribute']
        goal = utility_objective['goal']
        
        # Collect all values for the attribute
        values = []
        for combination in combinations:
            value = extract_multi_component_utility_value(combination, attr)
            if value is not None:
                values.append(value)
        
        if not values:
            return [0.0] * len(combinations)
        
        # Calculate normalization parameters
        min_val = min(values)
        max_val = max(values)
        range_val = max_val - min_val
        
        # Calculate utility for each combination
        utilities = []
        for combination in combinations:
            value = extract_multi_component_utility_value(combination, attr)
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
    
    @staticmethod
    def _calculate_maximal_satisfaction_utility(combinations: List[Dict], utility_objective: Dict) -> List[float]:
        """Calculate utilities for maximal attribute satisfaction."""
        target_attributes = utility_objective['target_attributes']
        goal = utility_objective.get('goal', 'maximize_count')
        max_possible = len(target_attributes)
        
        if max_possible == 0:
            return [1.0] * len(combinations)
        
        utilities = []
        for combination in combinations:
            satisfied_count = 0
            
            for target in target_attributes:
                attr = target['attribute']
                operator = target['operator']
                target_value = target['value']
                
                actual_value = extract_multi_component_utility_value(combination, attr)
                if actual_value is None:
                    continue
                
                # Check if condition is satisfied
                if UtilityCalculator._is_condition_satisfied(actual_value, operator, target_value):
                    satisfied_count += 1
            
            # Normalize based on goal
            if goal == 'maximize_count':
                utility = satisfied_count / max_possible
            elif goal == 'minimize_count':
                utility = (max_possible - satisfied_count) / max_possible
            else:
                raise ValueError(f"Unknown maximal satisfaction goal: {goal}")
            
            utilities.append(utility)
        
        return utilities
    
    @staticmethod
    def _calculate_continuous_metric_utility_with_permits(combinations: List[Dict], utility_objective: Dict) -> List[float]:
        """Calculate utilities for continuous metric optimization including permits."""
        attr = utility_objective['attribute']
        goal = utility_objective['goal']
        
        # Collect all values for the attribute
        values = []
        for combination in combinations:
            # Try multi-component extraction first, then permit-specific
            value = extract_multi_component_utility_value(combination, attr)
            if value is None:
                value = extract_permit_utility_value(combination, attr)
            
            if value is not None:
                values.append(value)
        
        if not values:
            return [0.0] * len(combinations)
        
        # Calculate normalization parameters
        min_val = min(values)
        max_val = max(values)
        range_val = max_val - min_val
        
        # Calculate utility for each combination
        utilities = []
        for combination in combinations:
            # Try multi-component extraction first, then permit-specific
            value = extract_multi_component_utility_value(combination, attr)
            if value is None:
                value = extract_permit_utility_value(combination, attr)
            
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
    
    @staticmethod
    def _calculate_maximal_satisfaction_utility_with_permits(combinations: List[Dict], utility_objective: Dict) -> List[float]:
        """Calculate utilities for maximal attribute satisfaction including permits."""
        target_attributes = utility_objective['target_attributes']
        goal = utility_objective.get('goal', 'maximize_count')
        max_possible = len(target_attributes)
        
        if max_possible == 0:
            return [1.0] * len(combinations)
        
        utilities = []
        for combination in combinations:
            satisfied_count = 0
            
            for target in target_attributes:
                attr = target['attribute']
                operator = target['operator']
                target_value = target['value']
                
                # Try multi-component extraction first, then permit-specific
                actual_value = extract_multi_component_utility_value(combination, attr)
                if actual_value is None:
                    actual_value = extract_permit_utility_value(combination, attr)
                
                if actual_value is None:
                    continue
                
                # Check if condition is satisfied
                if UtilityCalculator._is_condition_satisfied(actual_value, operator, target_value):
                    satisfied_count += 1
            
            # Normalize based on goal
            if goal == 'maximize_count':
                utility = satisfied_count / max_possible
            elif goal == 'minimize_count':
                utility = (max_possible - satisfied_count) / max_possible
            else:
                raise ValueError(f"Unknown maximal satisfaction goal: {goal}")
            
            utilities.append(utility)
        
        return utilities
    
    @staticmethod
    def _is_condition_satisfied(actual_value, operator: str, target_value) -> bool:
        """Check if a condition is satisfied based on operator."""
        if operator == 'equals':
            return actual_value == target_value
        elif operator == 'greater_than_or_equal':
            if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                return actual_value >= target_value
        elif operator == 'less_than_or_equal':
            if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                return actual_value <= target_value
        elif operator == 'less_than':
            if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                return actual_value < target_value
            elif isinstance(actual_value, str) and isinstance(target_value, str):
                return actual_value < target_value
        elif operator == 'greater_than':
            if isinstance(actual_value, (int, float)) and isinstance(target_value, (int, float)):
                return actual_value > target_value
            elif isinstance(actual_value, str) and isinstance(target_value, str):
                return actual_value > target_value
        elif operator == 'not_equals':
            return actual_value != target_value
        elif operator == 'in':
            if isinstance(target_value, list):
                return actual_value in target_value
        
        return False