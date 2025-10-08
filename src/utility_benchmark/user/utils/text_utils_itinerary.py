"""
Text processing utilities for the itinerary (flight + hotel + permit) user simulator.
Contains attribute mappings and text formatting functions for travel packages.
"""

ITINERARY_ATTRIBUTE_MAPPING = {
    # Budget and costs
    "total_budget": "total travel budget (flights + hotel)",
    "total_cost": "total package cost",
    
    # Flight attributes
    "origin_city": "departure city",
    "outbound_departure_time": "outbound flight departure time",
    "return_departure_time": "return flight departure time",
    "flight_has_wifi": "in-flight wifi",
    "flight_is_direct": "direct flight (no layovers)",
    "flight_seat_selection_included": "seat selection included",
    "flight_changeable": "changeable flight tickets",
    "booking_class": "flight class",
    
    # Hotel quality and ratings
    "hotel_star_rating": "hotel star rating",
    "hotel_review_score": "hotel review score",
    "hotel_review_count": "number of hotel reviews",
    "star_rating": "hotel star rating",  # Alternative form
    "review_score": "guest review score",
    "rating": "guest ratings",
    
    # Hotel location and distance
    "hotel_distance_to_park_km": "hotel distance to national park (km)",
    "distance_to_park_km": "proximity to the national park (in kms)",
    "location": "location",
    
    # Hotel amenities (has_ prefix)
    "hotel_has_spa": "hotel spa facilities",
    "hotel_has_pool": "hotel swimming pool",
    "hotel_has_restaurant": "on-site restaurant",
    "hotel_has_gym": "hotel fitness center",
    "hotel_has_airport_shuttle": "airport shuttle service",
    "has_spa": "spa facilities",
    "has_pool": "swimming pool",
    "has_restaurant": "on-site restaurant",
    "has_gym": "fitness center",
    "has_airport_shuttle": "airport shuttle service",
    "has_kitchenette": "kitchenette",
    "has_air_conditioning": "air conditioning",
    
    # Hotel policies
    "hotel_cancellation_policy": "hotel cancellation policy",
    "hotel_is_prepayment_needed": "prepayment required",
    "cancellation_policy": "cancellation policy",
    
    # Hotel characteristics
    "brand": "hotel brand",
    "bed_type": "bed type",
    "max_occupancy": "room capacity",
    
    # Complex timing constraints
    "hotel_to_airport_drive_constraint": "hotel to airport drive time limit",
    "reasonable_lastday_wakeup_time_constraint": "reasonable last day of the trip wake-up time",
    
    # Permit/Tour requirements
    "requires_guided_tour": "guided tour requirement",
    "requires_specific_trail_permit": "trail hiking permit requirement",
    "trail_name": "hiking trail",
    "permit_type": "permit type",
    
    # Other common attributes
    "national_park": "national park",
    "guests": "number of guests",
    "date": "travel dates",
    "wifi": "WiFi availability",
    "parking": "parking availability",
    "pool": "swimming pool",
    "fitness_center": "fitness facilities"
}


def get_natural_attribute_name(attribute: str) -> str:
    """Convert technical attribute name to natural language description."""
    return ITINERARY_ATTRIBUTE_MAPPING.get(attribute, attribute.replace('_', ' '))



def format_time_constraint(time_str: str, operator: str) -> str:
    """Format time constraints with simple 24hr format and AM/PM notation."""
    # Simple format: 14:00(2PM) or 09:00(9AM)
    if ":" in time_str:
        hour = int(time_str.split(":")[0])
        minute = time_str.split(":")[1]
        
        if hour == 0:
            am_pm_time = f"12:{minute}AM"
        elif hour < 12:
            am_pm_time = f"{hour}:{minute}AM"
        elif hour == 12:
            am_pm_time = f"12:{minute}PM"
        else:
            am_pm_time = f"{hour-12}:{minute}PM"
        
        formatted_time = f"{time_str}({am_pm_time})"
        
        if operator in ["less_than", "before"]:
            return f"before {formatted_time}"
        elif operator in ["greater_than", "after"]:
            return f"after {formatted_time}"
        else:
            return f"at {formatted_time}"
    return time_str


def format_complex_constraint(constraint: dict) -> str:
    """Format complex constraints (temporal_availability, timing_calculation) in natural language."""
    attribute = constraint.get('attribute', '')
    constraint_type = constraint.get('type', constraint.get('operator', ''))
    value = constraint.get('value', '')
    
    # Handle temporal availability (permits/tours)
    if constraint_type == 'temporal_availability' and isinstance(value, dict):
        permit_type = value.get('permit_type', '')
        if attribute == 'requires_guided_tour':
            return "guided tour required during the trip"
        elif attribute == 'requires_specific_trail_permit':
            trail_name = value.get('trail_name', 'specified trail')
            return f"{trail_name} hiking permit required"
    
    # Handle timing calculations
    elif constraint_type == 'timing_calculation' and isinstance(value, dict):
        if attribute == 'hotel_to_airport_drive_constraint':
            max_hours = value.get('max_drive_time_hours', '')
            if max_hours:
                return f"hotel must be within {max_hours} hour{'s' if float(max_hours) > 1 else ''} drive from airport"
        elif attribute == 'reasonable_lastday_wakeup_time_constraint':
            wakeup = value.get('earliest_acceptable_wakeup', '7:00')
            # Return just the wake-up time constraint - details about airport buffer and drive time
            # should only be mentioned if the agent specifically asks
            return f"last day wake-up time no earlier than {format_time_constraint(wakeup, 'at')}"
    
    # Default to original formatting
    return None


def format_constraints_natural_language(hard_constraints: list, start_number: int = 1) -> str:
    """Convert hard constraints JSON to natural language format with travel context."""
    if not hard_constraints:
        return "No specific hard constraints provided."
    
    formatted_constraints = []
    for i, constraint in enumerate(hard_constraints, start_number):
        if isinstance(constraint, dict):
            # Try to format complex constraints first
            complex_format = format_complex_constraint(constraint)
            if complex_format:
                constraint_text = f"\t {i}: {complex_format}"
            else:
                # Handle structured constraint objects
                attribute = constraint.get('attribute', '')
                operator = constraint.get('type', constraint.get('operator', ''))
                value = constraint.get('value', '')
                
                # Get natural attribute name
                natural_name = get_natural_attribute_name(attribute)
                
                # Special handling for specific attributes
                if attribute == 'max_occupancy':
                    constraint_text = f"\t {i}: {natural_name} per room "
                elif attribute == 'total_budget':
                    constraint_text = f"\t {i}: {natural_name} "
                elif 'departure_time' in attribute and operator and value:
                    # Format time constraints naturally
                    time_desc = format_time_constraint(str(value), operator)
                    constraint_text = f"\t {i}: {natural_name} {time_desc}"
                elif attribute.startswith('hotel_has_') or attribute.startswith('has_'):
                    # Format boolean amenity constraints
                    if value is True:
                        constraint_text = f"\t {i}: must have {natural_name}"
                    elif value is False:
                        constraint_text = f"\t {i}: must not have {natural_name}"
                    else:
                        constraint_text = f"\t {i}: {natural_name} "
                elif attribute.startswith('flight_'):
                    # Format flight boolean constraints
                    if attribute == 'flight_has_wifi' and value is True:
                        constraint_text = f"\t {i}: flight must have wifi"
                    elif attribute == 'flight_is_direct' and value is True:
                        constraint_text = f"\t {i}: must be a direct flight"
                    elif attribute == 'flight_seat_selection_included' and value is True:
                        constraint_text = f"\t {i}: flight must include seat selection"
                    elif attribute == 'flight_changeable' and value is True:
                        constraint_text = f"\t {i}: flight tickets must be changeable"
                    else:
                        constraint_text = f"\t {i}: {natural_name} "
                else:
                    # Standard formatting
                    constraint_text = f"\t {i}: {natural_name} "
                
                # Add operator and value if not already handled
                if not complex_format and 'departure_time' not in attribute and not attribute.startswith('hotel_has_') and not attribute.startswith('has_') and not attribute.startswith('flight_'):
                    if operator and value is not None:
                        op_text = operator.replace('_', ' ')
                        # Special handling for certain operators
                        if operator == 'equals':
                            if attribute == 'hotel_cancellation_policy':
                                constraint_text += f"must be {value}"
                            elif attribute == 'hotel_is_prepayment_needed':
                                constraint_text = f"\t {i}: {'prepayment required' if value else 'no prepayment required'}"
                            else:
                                constraint_text += f"is {value}"
                        elif operator in ['less_than', 'less_than_or_equal']:
                            if 'budget' in attribute or 'cost' in attribute or 'price' in attribute:
                                constraint_text += f"maximum ${value}"
                            elif 'distance' in attribute:
                                constraint_text += f"within {value} km"
                            else:
                                constraint_text += f"{op_text} {value}"
                        elif operator in ['greater_than', 'greater_than_or_equal']:
                            if 'rating' in attribute or 'score' in attribute:
                                constraint_text += f"at least {value}"
                            elif 'review_count' in attribute:
                                constraint_text += f"at least {value} reviews"
                            elif 'distance' in attribute:
                                constraint_text += f"at least {value} km away"
                            else:
                                constraint_text += f"{op_text} {value}"
                        else:
                            constraint_text += f"{op_text} {value}"
                    elif value is not None:
                        constraint_text += str(value)
                        
        elif isinstance(constraint, str):
            # Handle simple string constraints
            constraint_text = f"\t {i}: {constraint}"
        else:
            constraint_text = f"\t {i}: {str(constraint)}"
            
        formatted_constraints.append(constraint_text)
    
    return "\n".join(formatted_constraints)


def format_utility_objective_natural(utility_obj: dict) -> str:
    """Format utility objective for travel context."""
    if not utility_obj:
        return "No specific preference stated."
    
    attribute = utility_obj.get('attribute', '')
    goal = utility_obj.get('goal', '')
    
    natural_attr = get_natural_attribute_name(attribute)
    
    if goal == 'minimize':
        if 'cost' in attribute or 'price' in attribute or 'budget' in attribute:
            return f"Looking for the cheapest {natural_attr}"
        elif 'distance' in attribute:
            return f"Preferring closer {natural_attr}"
        else:
            return f"Preferring lower {natural_attr}"
    elif goal == 'maximize':
        if 'rating' in attribute or 'score' in attribute:
            return f"Looking for the highest {natural_attr}"
        elif 'review_count' in attribute:
            return f"Preferring hotels with more reviews"
        else:
            return f"Preferring higher {natural_attr}"
    
    return f"{goal} {natural_attr}"