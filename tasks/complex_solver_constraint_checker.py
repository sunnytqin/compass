"""
Constraint Checker Module for Complex Ground Truth Solver

This module provides comprehensive constraint validation for flight+hotel+permit combinations.
It checks all user constraints against the proposed itineraries to ensure they are feasible.
"""

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime


class ConstraintChecker:
    """
    Validates flight+hotel+permit combinations against user constraints.
    """
    
    @staticmethod
    def check_all_constraints(combination: Dict, constraints: Dict) -> Tuple[bool, List[str]]:
        """
        Check all constraints for a given combination.
        
        Args:
            combination: Combined flight+hotel+permit solution dictionary
            constraints: Parsed constraints dictionary with hard_constraints list
            
        Returns:
            Tuple of (is_valid, list_of_violations)
        """
        violations = []
        
        # Process all hard constraints
        for constraint in constraints.get('hard_constraints', []):
            is_satisfied, violation_msg = ConstraintChecker.check_single_constraint(
                combination, constraint
            )
            if not is_satisfied:
                violations.append(violation_msg)
        
        # Check parsed constraints (budget, guests, etc.)
        # Note: Budget is already checked in create_flight_hotel_combinations
        # But we'll double-check here for completeness
        if constraints.get('total_budget'):
            total_cost = combination.get('total_cost', 0)
            if total_cost > constraints['total_budget']:
                violations.append(f"Total cost ${total_cost} exceeds budget ${constraints['total_budget']}")
        
        return len(violations) == 0, violations
    
    @staticmethod
    def check_single_constraint(combination: Dict, constraint: Dict) -> Tuple[bool, str]:
        """
        Check a single constraint against a combination.
        
        Args:
            combination: Combined flight+hotel+permit solution dictionary
            constraint: Single constraint dictionary with attribute, type, and value
            
        Returns:
            Tuple of (is_satisfied, violation_message)
        """
        attr = constraint.get('attribute')
        constraint_type = constraint.get('type') or constraint.get('operator')
        constraint_value = constraint.get('value')
        
        # Delegate to specific constraint checkers based on attribute
        if attr == 'date':
            return ConstraintChecker.check_date_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'origin_city':
            return ConstraintChecker.check_origin_city_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'national_park':
            return ConstraintChecker.check_national_park_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'guests':
            return ConstraintChecker.check_guests_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'flight_changeable':
            return ConstraintChecker.check_flight_changeable_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'flight_has_wifi':
            return ConstraintChecker.check_flight_wifi_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'flight_is_direct':
            return ConstraintChecker.check_flight_direct_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'outbound_departure_time':
            return ConstraintChecker.check_outbound_departure_time_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'hotel_has_restaurant':
            return ConstraintChecker.check_hotel_restaurant_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'hotel_review_count':
            return ConstraintChecker.check_hotel_review_count_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'hotel_review_score':
            return ConstraintChecker.check_hotel_review_score_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'hotel_star_rating':
            return ConstraintChecker.check_hotel_star_rating_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'total_budget':
            return ConstraintChecker.check_budget_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'requires_guided_tour':
            return ConstraintChecker.check_guided_tour_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'requires_multi_day_hikes':
            return ConstraintChecker.check_multi_day_hikes_constraint(combination, constraint_type, constraint_value)
        
        elif attr == 'requires_specific_trail_permit':
            return ConstraintChecker.check_specific_trail_permit_constraint(combination, constraint_type, constraint_value)
        
        # Timing calculation constraints are already handled in create_flight_hotel_combinations
        elif attr in ['hotel_to_airport_drive_constraint', 'reasonable_lastday_wakeup_time_constraint']:
            # These are already filtered in the combination creation step
            return True, ""
        
        else:
            # Unknown constraint - log but don't fail
            print(f"    ⚠️  Warning: Unknown constraint attribute: {attr}")
            return True, ""
    
    # Date Constraints
    @staticmethod
    def check_date_constraint(combination: Dict, constraint_type: str, constraint_value: Dict) -> Tuple[bool, str]:
        """Check date constraints (fixed_range or flexible_range)."""
        flight_details = combination.get('flight_details', {})
        hotel_details = combination.get('hotel_details', {})
        
        departure_date = flight_details.get('departure_date')
        return_date = flight_details.get('return_date')
        hotel_dates = hotel_details.get('dates')
        
        if constraint_type == 'fixed_range':
            # Flight dates must exactly match trip dates
            start_date = constraint_value.get('start_date')
            end_date = constraint_value.get('end_date')
            
            if departure_date != start_date:
                return False, f"Flight departure date {departure_date} doesn't match trip start {start_date}"
            if return_date != end_date:
                return False, f"Flight return date {return_date} doesn't match trip end {end_date}"
            
            # Hotel dates must be within range
            if hotel_dates:
                if hotel_dates.start_str < start_date or hotel_dates.end_str > end_date:
                    return False, f"Hotel dates {hotel_dates.start_str} to {hotel_dates.end_str} not within trip dates"
        
        elif constraint_type == 'flexible_range':
            # Dates must be within the allowed month/range
            month = constraint_value.get('month')  # Format: "2025-08"
            if departure_date and not departure_date.startswith(month):
                return False, f"Flight departure date {departure_date} not in month {month}"
            if return_date and not return_date.startswith(month):
                return False, f"Flight return date {return_date} not in month {month}"
        
        return True, ""
    
    # Flight Constraints
    @staticmethod
    def check_origin_city_constraint(combination: Dict, constraint_type: str, value: str) -> Tuple[bool, str]:
        """Check origin city constraint."""
        flight_details = combination.get('flight_details', {})
        origin_code = flight_details.get('origin_code')
        
        if constraint_type == 'equals':
            if origin_code != value:
                return False, f"Flight origin {origin_code} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_flight_changeable_constraint(combination: Dict, constraint_type: str, value: bool) -> Tuple[bool, str]:
        """Check if flight is changeable."""
        flight_details = combination.get('flight_details', {})
        is_changeable = flight_details.get('changeable', False)
        
        if constraint_type == 'equals':
            if bool(is_changeable) != bool(value):
                return False, f"Flight changeability {is_changeable} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_flight_wifi_constraint(combination: Dict, constraint_type: str, value: bool) -> Tuple[bool, str]:
        """Check if flight has wifi."""
        flight_details = combination.get('flight_details', {})
        has_wifi = flight_details.get('has_wifi', False)
        
        if constraint_type == 'equals':
            if bool(has_wifi) != bool(value):
                return False, f"Flight wifi availability {has_wifi} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_flight_direct_constraint(combination: Dict, constraint_type: str, value: bool) -> Tuple[bool, str]:
        """Check if flight is direct."""
        flight_details = combination.get('flight_details', {})
        # Check both outbound and return flights
        outbound_stops = flight_details.get('outbound_stops', 0)
        return_stops = flight_details.get('return_stops', 0)
        is_direct = (outbound_stops == 0 and return_stops == 0)
        
        if constraint_type == 'equals':
            if is_direct != bool(value):
                return False, f"Flight direct status {is_direct} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_outbound_departure_time_constraint(combination: Dict, constraint_type: str, value: str) -> Tuple[bool, str]:
        """Check outbound departure time constraint."""
        flight_details = combination.get('flight_details', {})
        departure_time = flight_details.get('outbound_departure_time')
        
        if constraint_type == 'less_than':
            if departure_time and departure_time >= value:
                return False, f"Outbound departure time {departure_time} is not before {value}"
        
        return True, ""
    
    # Hotel Constraints
    @staticmethod
    def check_national_park_constraint(combination: Dict, constraint_type: str, value: str) -> Tuple[bool, str]:
        """Check national park location constraint."""
        location = combination.get('location')
        
        if constraint_type == 'equals':
            if location != value:
                return False, f"Hotel location {location} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_guests_constraint(combination: Dict, constraint_type: str, value: int) -> Tuple[bool, str]:
        """Check guests constraint."""
        hotel_details = combination.get('hotel_details', {})
        rooms_needed = hotel_details.get('rooms_needed', 1)
        offer_details = hotel_details.get('offer_details', {})
        max_occupancy = offer_details.get('max_occupancy', 1)
        
        # Check if rooms_booked * max_occupancy >= guests
        capacity = rooms_needed * max_occupancy
        
        if constraint_type == 'equals':
            if capacity < value:
                return False, f"Hotel capacity {capacity} (rooms:{rooms_needed} x occupancy:{max_occupancy}) insufficient for {value} guests"
        
        return True, ""
    
    @staticmethod
    def check_hotel_restaurant_constraint(combination: Dict, constraint_type: str, value: bool) -> Tuple[bool, str]:
        """Check if hotel has restaurant."""
        hotel_details = combination.get('hotel_details', {})
        offer_details = hotel_details.get('offer_details', {})
        has_restaurant = offer_details.get('has_restaurant', False)
        
        if constraint_type == 'equals':
            if bool(has_restaurant) != bool(value):
                return False, f"Hotel restaurant availability {has_restaurant} doesn't match required {value}"
        
        return True, ""
    
    @staticmethod
    def check_hotel_review_count_constraint(combination: Dict, constraint_type: str, value: int) -> Tuple[bool, str]:
        """Check hotel review count constraint."""
        hotel_details = combination.get('hotel_details', {})
        offer_details = hotel_details.get('offer_details', {})
        review_count = offer_details.get('review_count', 0)
        
        if constraint_type == 'greater_than_or_equal':
            if review_count < value:
                return False, f"Hotel review count {review_count} is less than required {value}"
        elif constraint_type == 'greater_than':
            if review_count <= value:
                return False, f"Hotel review count {review_count} is not greater than {value}"
        
        return True, ""
    
    @staticmethod
    def check_hotel_review_score_constraint(combination: Dict, constraint_type: str, value: float) -> Tuple[bool, str]:
        """Check hotel review score constraint."""
        hotel_details = combination.get('hotel_details', {})
        offer_details = hotel_details.get('offer_details', {})
        review_score = offer_details.get('review_score', 0.0)
        
        if constraint_type == 'greater_than_or_equal':
            if review_score < value:
                return False, f"Hotel review score {review_score} is less than required {value}"
        elif constraint_type == 'greater_than':
            if review_score <= value:
                return False, f"Hotel review score {review_score} is not greater than {value}"
        
        return True, ""
    
    @staticmethod
    def check_hotel_star_rating_constraint(combination: Dict, constraint_type: str, value: float) -> Tuple[bool, str]:
        """Check hotel star rating constraint."""
        hotel_details = combination.get('hotel_details', {})
        offer_details = hotel_details.get('offer_details', {})
        star_rating = offer_details.get('star_rating', 0.0)
        
        if constraint_type == 'greater_than_or_equal':
            if star_rating < value:
                return False, f"Hotel star rating {star_rating} is less than required {value}"
        elif constraint_type == 'greater_than':
            if star_rating <= value:
                return False, f"Hotel star rating {star_rating} is not greater than {value}"
        
        return True, ""
    
    # Financial Constraints
    @staticmethod
    def check_budget_constraint(combination: Dict, constraint_type: str, value: float) -> Tuple[bool, str]:
        """Check total budget constraint (flight + hotel, excluding permits)."""
        flight_details = combination.get('flight_details', {})
        hotel_details = combination.get('hotel_details', {})
        
        flight_cost = flight_details.get('total_flight_cost', 0)
        hotel_cost = hotel_details.get('total_cost', 0)
        total_cost = flight_cost + hotel_cost  # Excluding permits per specification
        
        if constraint_type == 'less_than_or_equal':
            if total_cost > value:
                return False, f"Total cost ${total_cost} (flight:${flight_cost} + hotel:${hotel_cost}) exceeds budget ${value}"
        elif constraint_type == 'less_than':
            if total_cost >= value:
                return False, f"Total cost ${total_cost} is not less than budget ${value}"
        
        return True, ""
    
    # Permit Constraints
    @staticmethod
    def check_guided_tour_constraint(combination: Dict, constraint_type: str, value: Dict) -> Tuple[bool, str]:
        """Check if permits include guided tours."""
        permit_details = combination.get('permit_details', [])
        
        if constraint_type == 'temporal_availability':
            # Check if any permit is of type "tour"
            has_tour = any(permit.get('type') == 'tour' for permit in permit_details)
            if not has_tour:
                return False, "No guided tour permit found (requires permit type 'tour')"
        
        return True, ""
    
    @staticmethod
    def check_multi_day_hikes_constraint(combination: Dict, constraint_type: str, value: Dict) -> Tuple[bool, str]:
        """Check if there are multiple hiking permits."""
        permit_details = combination.get('permit_details', [])
        
        if constraint_type == 'multi_permit_coordination':
            # Check if there are at least two permits of type "hike"
            hike_permits = [p for p in permit_details if p.get('type') == 'hike']
            if len(hike_permits) < 2:
                return False, f"Insufficient hiking permits: found {len(hike_permits)}, need at least 2"
        
        return True, ""
    
    @staticmethod
    def check_specific_trail_permit_constraint(combination: Dict, constraint_type: str, value: Dict) -> Tuple[bool, str]:
        """Check if permits include specific trail names."""
        permit_details = combination.get('permit_details', [])
        
        if constraint_type == 'temporal_availability':
            # Extract the trail name from the value (this might need adjustment based on actual structure)
            required_trail = value.get('trail_name') or value.get('name') or value.get('value')
            if required_trail:
                # Check if any permit name contains the required trail
                has_trail = any(
                    required_trail.lower() in permit.get('name', '').lower() 
                    for permit in permit_details
                )
                if not has_trail:
                    return False, f"No permit found for trail: {required_trail}"
        
        return True, ""


def validate_combination(combination: Dict, constraints: Dict) -> Dict:
    """
    Validate a flight+hotel+permit combination against all constraints.
    
    Args:
        combination: Combined solution dictionary
        constraints: Parsed constraints dictionary
        
    Returns:
        Dictionary with validation results
    """
    is_valid, violations = ConstraintChecker.check_all_constraints(combination, constraints)
    
    return {
        'is_valid': is_valid,
        'violations': violations,
        'violation_count': len(violations)
    }