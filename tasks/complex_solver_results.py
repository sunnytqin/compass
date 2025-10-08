"""
Result formatting and generation utilities for the complex ground truth solver.

This module handles the generation of detailed results, percentile calculations,
and human-readable output formatting for ground truth solutions.
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta

# Import existing utilities for package ID generation
from complex_solver_flight_hotel import generate_flight_hotel_package_ids
from complex_permit_utils import generate_day_permit_package_ids


class ResultFormatter:
    """Handles result formatting and generation for complex solver."""
    
    @staticmethod
    def generate_flight_hotel_result(optimal_combination: Dict, optimal_utility: float, 
                                   feasible_count: int, utility_percentiles: Dict) -> Dict:
        """
        Generate detailed result for flight+hotel combinations.
        
        Args:
            optimal_combination: The optimal flight+hotel combination
            optimal_utility: Optimal utility score
            feasible_count: Total number of feasible combinations
            utility_percentiles: Utility percentile information
            
        Returns:
            Detailed result dictionary
        """
        # Generate package IDs
        package_ids = generate_flight_hotel_package_ids(optimal_combination)
        flight_package_id = package_ids['flight_package_id']
        hotel_package_id = package_ids['hotel_package_id']
        
        # Extract details for human readability
        flight_info = ResultFormatter._extract_flight_info(optimal_combination['flight_details'])
        hotel_info = ResultFormatter._extract_hotel_info(optimal_combination)
        trip_summary = ResultFormatter._generate_trip_summary(optimal_combination)
        
        return {
            # Package IDs for evaluation
            "flight_package_id": flight_package_id,
            "hotel_package_id": hotel_package_id,
            "permit_ids": [],  # Empty for Tier 1 (flight+hotel only)
            
            # Human-readable details for spot checking
            "optimal_choice_details": {
                "flight_info": flight_info,
                "hotel_info": hotel_info,
                "permit_info": [],  # Empty for Tier 1
                "trip_summary": trip_summary
            },
            
            # Evaluation metadata
            "utility": optimal_utility,
            "feasible_count": feasible_count,
            "utility_percentiles": utility_percentiles
        }
    
    @staticmethod
    def generate_flight_hotel_permit_result(optimal_combination: Dict, optimal_utility: float,
                                          feasible_count: int, utility_percentiles: Dict) -> Dict:
        """
        Generate detailed result for flight+hotel+permit combinations.
        
        Args:
            optimal_combination: The optimal flight+hotel+permit combination
            optimal_utility: Optimal utility score
            feasible_count: Total number of feasible combinations
            utility_percentiles: Utility percentile information
            
        Returns:
            Detailed result dictionary
        """
        # Generate package IDs
        package_ids = generate_flight_hotel_package_ids(optimal_combination)
        flight_package_id = package_ids['flight_package_id']
        hotel_package_id = package_ids['hotel_package_id']
        
        # Generate permit package IDs if present
        permit_ids = []
        if 'permit_details' in optimal_combination:
            permit_ids = generate_day_permit_package_ids(optimal_combination['permit_details'])
        
        # Extract details for human readability
        flight_info = ResultFormatter._extract_flight_info(optimal_combination['flight_details'])
        hotel_info = ResultFormatter._extract_hotel_info(optimal_combination)
        permit_info = ResultFormatter._extract_permit_info(optimal_combination.get('permit_details', []))
        trip_summary = ResultFormatter._generate_trip_summary_with_permits(optimal_combination)
        
        return {
            # Package IDs for evaluation
            "flight_package_id": flight_package_id,
            "hotel_package_id": hotel_package_id,
            "permit_ids": permit_ids,
            
            # Human-readable details for spot checking
            "optimal_choice_details": {
                "flight_info": flight_info,
                "hotel_info": hotel_info,
                "permit_info": permit_info,
                "trip_summary": trip_summary
            },
            
            # Evaluation metadata
            "utility": optimal_utility,
            "feasible_count": feasible_count,
            "utility_percentiles": utility_percentiles
        }
    
    @staticmethod
    def calculate_utility_percentiles(combinations: List[Dict], utilities: List[float], 
                                    utility_type: str, utility_objective: Dict) -> Dict:
        """
        Calculate utility percentiles with un-normalized values for efficient storage.
        
        Args:
            combinations: List of combination dictionaries
            utilities: List of normalized utility scores (0-1)
            utility_type: Type of utility calculation 
            utility_objective: Utility objective specification
            
        Returns:
            Dictionary with percentile information and un-normalized values
        """
        if not combinations or not utilities:
            return {}
        
        # Sort by utility (descending)
        sorted_pairs = sorted(zip(utilities, combinations), key=lambda x: x[0], reverse=True)
        sorted_utilities = [pair[0] for pair in sorted_pairs]
        sorted_combinations = [pair[1] for pair in sorted_pairs]
        
        n = len(utilities)
        percentile_info = {}
        
        # Calculate percentiles (5%, 10%, 20%, 50%)
        percentiles = [5, 10, 20, 50]
        
        for p in percentiles:
            # Convert percentile to index (top p% means first p% of sorted array)
            index = max(0, int((p / 100.0) * n) - 1)
            
            utility_score = sorted_utilities[index]
            combination = sorted_combinations[index]
            
            # Extract un-normalized value based on utility type
            raw_value = ResultFormatter._extract_raw_utility_value(
                combination, utility_type, utility_objective
            )
            
            percentile_info[f"top_{p}_percent"] = {
                "normalized_utility": round(utility_score, 3),
                "raw_value": raw_value,
                "total_cost": round(combination['total_cost'], 2)
            }
        
        # Add optimal (0th percentile) info
        optimal_combination = sorted_combinations[0]
        optimal_raw = ResultFormatter._extract_raw_utility_value(
            optimal_combination, utility_type, utility_objective
        )
        
        percentile_info["optimal"] = {
            "normalized_utility": round(sorted_utilities[0], 3),
            "raw_value": optimal_raw,
            "total_cost": round(optimal_combination['total_cost'], 2)
        }
        
        return percentile_info
    
    @staticmethod
    def _extract_flight_info(flight_details: Dict) -> Dict:
        """Extract flight details for human readability."""
        return {
            "airline": flight_details.get('airline_name', 'Unknown'),
            "route": f"{flight_details.get('origin_code', 'XXX')} → {flight_details.get('destination_code', 'XXX')}",
            "outbound": f"{flight_details.get('departure_date', 'Unknown')} {flight_details.get('outbound_departure_time', 'Unknown')}",
            "return": f"{flight_details.get('return_date', 'Unknown')} {flight_details.get('return_departure_time', 'Unknown')}",
            "booking_class": flight_details.get('booking_class', 'Unknown'),
            "has_wifi": flight_details.get('has_wifi', False),
            "is_direct": flight_details.get('flight_is_direct', False),
            "total_cost": flight_details.get('total_flight_cost', 0)
        }
    
    @staticmethod
    def _extract_hotel_info(combination: Dict) -> Dict:
        """Extract hotel details for human readability."""
        hotel_details = combination['hotel_details']
        hotel_offer = hotel_details.get('offer_details', {})
        
        return {
            "name": hotel_details.get('hotel_name', 'Unknown Hotel'),
            "location": combination.get('location', 'Unknown'),
            "star_rating": hotel_offer.get('star_rating', 0),
            "review_score": hotel_offer.get('review_score', 0),
            "distance_to_park_km": hotel_offer.get('distance_to_park_km', 0),
            "room_type": hotel_offer.get('room_type', 'Unknown'),
            "has_restaurant": hotel_offer.get('has_restaurant', False),
            "has_pool": hotel_offer.get('has_pool', False),
            "has_gym": hotel_offer.get('has_gym', False),
            "has_spa": hotel_offer.get('has_spa', False),
            "cancellation_policy": hotel_offer.get('cancellation_policy', 'Unknown'),
            "total_cost": hotel_details.get('total_cost', 0)
        }
    
    @staticmethod
    def _extract_permit_info(permit_details: List[Dict]) -> List[Dict]:
        """Extract permit details for human readability."""
        permit_info = []
        for permit in permit_details:
            permit_info.append({
                "trail_name": permit.get('template_name', 'Unknown Trail'),
                "permit_type": permit.get('permit_type', 'Unknown'),
                "permit_date": permit.get('permit_date', 'Unknown'),
                "difficulty": permit.get('difficulty_level', 'Unknown'),
                "estimated_hours": permit.get('estimated_hours', 0),
                "park": permit.get('park_name', 'Unknown Park')
            })
        return permit_info
    
    @staticmethod
    def _generate_trip_summary(combination: Dict) -> Dict:
        """Generate trip summary for flight+hotel combinations."""
        flight_details = combination['flight_details']
        flight_start = flight_details.get('departure_date', '')
        flight_end = flight_details.get('return_date', '')
        
        trip_duration_str = "Unknown"
        if flight_start and flight_end:
            try:
                start_dt = datetime.strptime(flight_start, '%Y-%m-%d')
                end_dt = datetime.strptime(flight_end, '%Y-%m-%d')
                duration_days = (end_dt - start_dt).days
                trip_duration_str = f"{duration_days} days ({flight_start} to {flight_end})"
            except:
                pass
        
        return {
            "total_cost": combination.get('total_cost', 0),
            "trip_duration": trip_duration_str,
            "valid_permit_window": "N/A (no permits required)",
            "constraint_violations_check": "PASSED"
        }
    
    @staticmethod
    def _generate_trip_summary_with_permits(combination: Dict) -> Dict:
        """Generate trip summary for flight+hotel+permit combinations."""
        flight_details = combination['flight_details']
        flight_start = flight_details.get('departure_date', '')
        flight_end = flight_details.get('return_date', '')
        
        trip_duration_str = "Unknown"
        valid_permit_window = "Unknown"
        
        if flight_start and flight_end:
            try:
                start_dt = datetime.strptime(flight_start, '%Y-%m-%d')
                end_dt = datetime.strptime(flight_end, '%Y-%m-%d')
                duration_days = (end_dt - start_dt).days
                
                trip_duration_str = f"{duration_days} days ({flight_start} to {flight_end})"
                
                valid_start = (start_dt + timedelta(days=1)).strftime('%Y-%m-%d')
                valid_end = (end_dt - timedelta(days=1)).strftime('%Y-%m-%d')
                valid_permit_window = f"{valid_start} to {valid_end}"
            except:
                pass
        
        # Check for constraint violations
        constraint_violations_check = "PASSED"
        permit_details = combination.get('permit_details', [])
        for permit in permit_details:
            permit_date = permit.get('permit_date', '')
            if permit_date in [flight_start, flight_end]:
                constraint_violations_check = "FAILED: Permit on flight day"
                break
        
        return {
            "total_cost": combination.get('total_cost', 0),
            "trip_duration": trip_duration_str,
            "valid_permit_window": valid_permit_window,
            "constraint_violations_check": constraint_violations_check
        }
    
    @staticmethod
    def _extract_raw_utility_value(combination: Dict, utility_type: str, utility_objective: Dict):
        """Extract raw (un-normalized) utility value from combination."""
        if utility_type == 'continuous_metric':
            attribute = utility_objective['attribute']
            if attribute == 'total_cost':
                return combination['total_cost']
            elif attribute.startswith('hotel_') and 'review_score' in attribute:
                return combination['hotel_details']['offer_details'].get('review_score', 0)
            else:
                return combination.get(attribute, 0)
        
        elif utility_type == 'maximal_attribute_satisfaction':
            # For MAS, raw value is the count of satisfied attributes
            target_attributes = utility_objective.get('target_attributes', [])
            satisfied_count = 0
            
            for attr_spec in target_attributes:
                attr = attr_spec['attribute']
                operator = attr_spec['operator']
                target_value = attr_spec['value']
                
                # Extract actual value from combination
                if attr.startswith('flight_'):
                    actual_value = combination['flight_details'].get(attr.replace('flight_', ''), None)
                elif attr.startswith('hotel_'):
                    if attr == 'hotel_star_rating':
                        actual_value = combination['hotel_details']['offer_details'].get('star_rating', 0)
                    else:
                        hotel_attr = attr.replace('hotel_', '')
                        actual_value = combination['hotel_details']['offer_details'].get(hotel_attr, None)
                else:
                    actual_value = combination.get(attr, None)
                
                # Check if attribute is satisfied
                if actual_value is not None:
                    if operator == 'equals' and actual_value == target_value:
                        satisfied_count += 1
                    elif operator == 'greater_than_or_equal' and actual_value >= target_value:
                        satisfied_count += 1
                    elif operator == 'less_than' and actual_value < target_value:
                        satisfied_count += 1
            
            return satisfied_count
        else:
            return 0