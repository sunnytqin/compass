"""
Utility functions for the Complex Multi-Component Ground Truth Solver.

This module contains helper functions for:
- Flight database integration and querying
- Airport choice optimization for parks with multiple options
- Multi-component combination generation
- Cross-component utility extraction
"""

import sqlite3
import os
from typing import Dict, List, Tuple, Any, Optional, Union
from datetime import datetime, timedelta

# Import existing utilities from the hotel solver
from solver_utils import DateRange, calculate_rooms_needed


def normalize_time_value(time_str: str) -> str:
    """
    Normalize time string to zero-padded HH:MM format for reliable SQLite comparison.
    
    Args:
        time_str: Time string in various formats (e.g., "9:00", "09:00", "9:30")
        
    Returns:
        Zero-padded time string (e.g., "09:00", "09:00", "09:30")
        
    Examples:
        >>> normalize_time_value("9:00")
        "09:00"
        >>> normalize_time_value("9:30") 
        "09:30"
        >>> normalize_time_value("12:00")
        "12:00"
    """
    try:
        # Handle both H:MM and HH:MM formats
        if ':' in time_str:
            parts = time_str.split(':')
            if len(parts) == 2:
                hour = parts[0].zfill(2)  # Zero-pad hour to 2 digits
                minute = parts[1].zfill(2)  # Zero-pad minute to 2 digits
                return f"{hour}:{minute}"
        
        # If parsing fails, return original (better than crashing)
        return time_str
        
    except Exception:
        # If any error occurs, return original value
        return time_str


# Airport mapping for parks with multiple options
PARK_AIRPORTS = {
    # Parks with regional + major hub options (based on 4-hour cutoff)
    "Yosemite National Park": [
        {"code": "FAT", "name": "Fresno Yosemite International", "drive_hours": 1.5, "type": "regional"},
        {"code": "SFO", "name": "San Francisco International", "drive_hours": 4.0, "type": "major_hub"}
    ],
    "Bryce Canyon National Park": [
        {"code": "CDC", "name": "Cedar City Regional", "drive_hours": 1.5, "type": "regional"},
        {"code": "LAS", "name": "Las Vegas McCarran International", "drive_hours": 4.0, "type": "major_hub"}
    ],
    "Grand Canyon National Park": [
        {"code": "PHX", "name": "Phoenix Sky Harbor International", "drive_hours": 3.5, "type": "major_hub"},
        {"code": "LAS", "name": "Las Vegas McCarran International", "drive_hours": 4.0, "type": "major_hub"}
    ]
}

# Default single airports for all other parks (based on current database)
DEFAULT_PARK_AIRPORTS = {
    "Acadia National Park": "BGR",
    "Arches National Park": "CNY", 
    "Death Valley National Park": "LAS",  # Shares LAS with others
    "Everglades National Park": "MIA",
    "Glacier National Park": "FCA",
    "Grand Teton National Park": "JAC",
    "Great Smoky Mountains National Park": "TYS",
    "Hawaii Volcanoes National Park": "HNL",
    "Joshua Tree National Park": "LAX",
    "Mammoth Cave National Park": "LEX",
    "Mount Rainier National Park": "SEA",
    "Olympic National Park": "SEA",  # Shares SEA with Mount Rainier
    "Rocky Mountain National Park": "DEN",
    "Sequoia National Park": "FAT",  # Shares FAT with Yosemite
    "Shenandoah National Park": "DCA",
    "Yellowstone National Park": "COD",
    "Zion National Park": "LAS"  # Shares LAS with others
}


def get_airport_options_for_park(national_park: str) -> List[Dict[str, Any]]:
    """
    Get all airport options for a national park.
    
    Args:
        national_park: National park name
        
    Returns:
        List of airport option dictionaries with code, name, drive_hours, type
    """
    if national_park in PARK_AIRPORTS:
        return PARK_AIRPORTS[national_park]
    else:
        # Single airport option for other parks
        airport_code = DEFAULT_PARK_AIRPORTS.get(national_park)
        if airport_code:
            return [{
                "code": airport_code,
                "name": f"{airport_code} Airport",  # Simplified name
                "drive_hours": 2.0,  # Default assumption
                "type": "primary"
            }]
        else:
            raise ValueError(f"No airport mapping found for park: {national_park}")


def find_flight_options(
    origin_city: str, 
    national_park: str, 
    date_range: DateRange,
    constraints: Dict,
    flight_db_path: str = "../api_data/flights/flights.sqlite"
) -> List[Dict[str, Any]]:
    """
    Find all flight options for a given origin-destination pair with date range.
    
    Args:
        origin_city: Origin city airport code (e.g., "LAX")
        national_park: National park name 
        date_range: DateRange for the trip
        constraints: Parsed constraints dictionary
        flight_db_path: Path to flight database
        
    Returns:
        List of flight option dictionaries
    """
    # Resolve database path
    if not os.path.isabs(flight_db_path):
        current_dir = os.path.dirname(__file__)
        flight_db_path = os.path.join(current_dir, flight_db_path)
    
    if not os.path.exists(flight_db_path):
        raise FileNotFoundError(f"Flight database not found at {flight_db_path}")
    
    # Get all possible destination airports for this park
    airport_options = get_airport_options_for_park(national_park)
    destination_codes = [airport["code"] for airport in airport_options]
    
    print(f"    ✈️  Searching flights: {origin_city} → {destination_codes} ({date_range.start_str} to {date_range.end_str})")
    
    flight_options = []
    
    try:
        with sqlite3.connect(flight_db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Build base query for flight templates and pricing
            base_query = """
            SELECT 
                t.template_id,
                t.origin_code,
                t.origin_name,
                t.destination_code,
                t.destination_name,
                t.closest_park,
                t.outbound_departure_time,
                t.outbound_arrival_time,
                t.return_departure_time,
                t.return_arrival_time,
                t.outbound_duration,
                t.return_duration,
                t.outbound_stops,
                t.return_stops,
                t.airline_code,
                t.airline_name,
                t.booking_class,
                t.pet_cabin_allowed,
                t.changeable,
                t.has_wifi,
                t.baggage_included,
                t.seat_selection_included,
                t.base_pet_fee,
                t.base_checked_bag_fee,
                t.base_change_fee,
                p.departure_date,
                p.base_price,
                p.pet_fee,
                p.checked_bag_fee,
                p.change_fee
            FROM flight_templates t
            JOIN flight_daily_pricing p ON t.template_id = p.template_id
            WHERE t.origin_code = ?
              AND t.destination_code IN ({})
              AND p.departure_date = ?
              AND p.available = true
            """.format(",".join(["?" for _ in destination_codes]))
            
            query_params = [origin_city] + destination_codes + [date_range.start_str]
            where_clauses = []
            
            # Add flight-specific constraints
            for constraint in constraints.get('hard_constraints', []):
                attr = constraint['attribute']
                # Support both 'type' and 'operator' field names
                constraint_type = constraint.get('type') or constraint.get('operator')
                constraint_value = constraint.get('value')
                
                if not constraint_type or constraint_value is None:
                    continue  # Skip malformed constraints
                
                # Handle flight timing constraints 
                if attr in ['outbound_departure_time', 'return_departure_time']:
                    # Normalize time value to ensure proper zero-padding for SQLite comparison
                    normalized_time = normalize_time_value(str(constraint_value))
                    
                    if constraint_type == 'less_than':
                        where_clauses.append(f"t.{attr} < ?")
                        query_params.append(normalized_time)
                    elif constraint_type == 'greater_than':
                        where_clauses.append(f"t.{attr} > ?")
                        query_params.append(normalized_time)
                    elif constraint_type == 'less_than_or_equal':
                        where_clauses.append(f"t.{attr} <= ?")
                        query_params.append(normalized_time)
                    elif constraint_type == 'greater_than_or_equal':
                        where_clauses.append(f"t.{attr} >= ?")
                        query_params.append(normalized_time)
                    elif constraint_type == 'equals':
                        where_clauses.append(f"t.{attr} = ?")
                        query_params.append(normalized_time)
                
                # Handle flight attributes (with or without flight_ prefix)
                flight_attr = attr.replace('flight_', '') if attr.startswith('flight_') else attr
                
                # Boolean flight attributes
                if flight_attr in ['has_wifi', 'changeable', 'pet_cabin_allowed', 'seat_selection_included']:
                    if constraint_type == 'equals':
                        where_clauses.append(f"t.{flight_attr} = ?")
                        query_params.append(1 if constraint_value else 0)
                
                # Computed flight attributes (need special handling)
                elif flight_attr == 'is_direct':
                    if constraint_type == 'equals':
                        if constraint_value:  # Want direct flights
                            where_clauses.append("t.outbound_stops = 0 AND t.return_stops = 0")
                        else:  # Want flights with layovers
                            where_clauses.append("(t.outbound_stops > 0 OR t.return_stops > 0)")
                            
                elif flight_attr == 'has_layover':
                    if constraint_type == 'equals':
                        if constraint_value:  # Want flights with layovers
                            where_clauses.append("(t.outbound_stops > 0 OR t.return_stops > 0)")
                        else:  # Want direct flights
                            where_clauses.append("t.outbound_stops = 0 AND t.return_stops = 0")
                
                # Baggage inclusion constraints (computed from JSON array)
                elif flight_attr == 'has_carry_on_included':
                    if constraint_type == 'equals':
                        if constraint_value:  # Want flights with carry-on included
                            where_clauses.append("t.baggage_included LIKE '%carry_on%'")
                        else:  # Want flights WITHOUT carry-on (personal only)
                            where_clauses.append("t.baggage_included NOT LIKE '%carry_on%'")
                
                elif flight_attr == 'has_checked_bag_included':
                    if constraint_type == 'equals':
                        if constraint_value:  # Want flights with checked bag included
                            where_clauses.append("t.baggage_included LIKE '%checked_%'")
                        else:  # Want flights WITHOUT checked bag
                            where_clauses.append("t.baggage_included NOT LIKE '%checked_%'")
                
                # String flight attributes
                elif flight_attr == 'booking_class' and constraint_type == 'equals':
                    where_clauses.append("t.booking_class = ?")
                    query_params.append(str(constraint_value))
                
                elif flight_attr == 'airline_code' and constraint_type == 'equals':
                    where_clauses.append("t.airline_code = ?")
                    query_params.append(str(constraint_value))
            
            # Complete query
            if where_clauses:
                full_query = base_query + " AND " + " AND ".join(where_clauses)
            else:
                full_query = base_query
            
            full_query += " ORDER BY p.base_price"
            
            cursor.execute(full_query, query_params)
            flights = cursor.fetchall()
            
            print(f"    📋 Found {len(flights)} flight options")
            
            # Process flight results and add airport metadata
            for flight in flights:
                flight_dict = dict(flight)
                
                # Find the airport info for this destination
                airport_info = next(
                    (airport for airport in airport_options if airport["code"] == flight_dict["destination_code"]),
                    {"drive_hours": 2.0, "type": "primary"}  # Default fallback
                )
                flight_dict["destination_airport"] = airport_info
                
                # Calculate return date based on trip duration
                departure_date = datetime.strptime(flight_dict["departure_date"], "%Y-%m-%d")
                return_date = departure_date + timedelta(days=date_range.nights)
                flight_dict["return_date"] = return_date.strftime("%Y-%m-%d")
                
                # Calculate total flight cost (round-trip base price * number of guests)
                guests = constraints.get('guests')
                if guests is None:
                    raise ValueError("Missing required 'guests' constraint for flight cost calculation")
                flight_dict["total_flight_cost"] = flight_dict["base_price"] * guests
                
                # Add convenience attributes for utility calculations
                flight_dict["flight_is_direct"] = (flight_dict["outbound_stops"] == 0 and flight_dict["return_stops"] == 0)
                flight_dict["flight_has_layover"] = (flight_dict["outbound_stops"] > 0 or flight_dict["return_stops"] > 0)
                flight_dict["flight_total_travel_time"] = flight_dict["outbound_duration"] + flight_dict["return_duration"]
                # Parse baggage_included JSON to determine if carry-on is included
                baggage_str = flight_dict.get("baggage_included", "[]")
                try:
                    import json
                    baggage_list = json.loads(baggage_str)
                    flight_dict["has_carry_on_included"] = "carry_on" in baggage_list
                except (json.JSONDecodeError, TypeError):
                    flight_dict["has_carry_on_included"] = False
                
                flight_options.append(flight_dict)
            
    except sqlite3.Error as e:
        print(f"    ❌ Flight database error: {e}")
        
    return flight_options


def create_flight_hotel_combinations(
    flight_options: List[Dict], 
    hotel_solutions: List[Dict], 
    constraints: Dict
) -> List[Dict[str, Any]]:
    """
    Create all valid flight+hotel combinations.
    
    Args:
        flight_options: List of flight dictionaries
        hotel_solutions: List of hotel solution dictionaries (from existing solver)
        constraints: Parsed constraints dictionary
        
    Returns:
        List of combined flight+hotel solution dictionaries
    """
    combinations = []
    
    # Find hotel-to-airport drive constraints
    drive_constraints = []
    wakeup_time_constraints = []
    for constraint in constraints.get('hard_constraints', []):
        if constraint.get('attribute') == 'hotel_to_airport_drive_constraint':
            drive_constraints.append(constraint)
        elif constraint.get('attribute') == 'reasonable_lastday_wakeup_time_constraint':
            wakeup_time_constraints.append(constraint)
    
    for flight in flight_options:
        for hotel in hotel_solutions:
            # Verify date alignment (flight dates must match hotel dates)
            if (flight["departure_date"] != hotel["dates"].start_str or 
                flight["return_date"] != hotel["dates"].end_str):
                continue  # Date mismatch, skip
            
            # Calculate total cost
            total_cost = flight["total_flight_cost"] + hotel["total_cost"]
            
            # Check budget constraint
            if constraints.get('total_budget') and total_cost > constraints['total_budget']:
                continue  # Exceeds budget
            
            # Validate required constraints
            guests = constraints.get('guests')
            if guests is None:
                raise ValueError("Missing required 'guests' constraint for flight+hotel combination")

            # Create combined solution
            combination = {
                'flight_details': flight,
                'hotel_details': hotel,
                'total_cost': total_cost,
                'location': hotel['location'],
                'dates': hotel['dates'],
                'rooms_needed': hotel['rooms_needed'],
                'guests': guests
            }
            
            # Check hotel-to-airport drive time constraints
            constraint_satisfied = True
            for drive_constraint in drive_constraints:
                if not check_hotel_airport_drive_constraint(combination, drive_constraint):
                    constraint_satisfied = False
                    break
            
            if not constraint_satisfied:
                continue  # Drive time constraint not satisfied
            
            # Check wakeup time constraints
            for wakeup_constraint in wakeup_time_constraints:
                if not check_wakeup_time_constraint(combination, wakeup_constraint):
                    constraint_satisfied = False
                    break
            
            if not constraint_satisfied:
                continue  # Wakeup time constraint not satisfied
            
            combinations.append(combination)
    
    return combinations


def extract_multi_component_utility_value(combination: Dict, attribute: str) -> Any:
    """
    Extract utility values from multi-component combinations.
    
    Args:
        combination: Combined flight+hotel solution dictionary
        attribute: Utility attribute name
        
    Returns:
        Value for the attribute, or None if not found
    """
    flight_details = combination.get('flight_details', {})
    hotel_details = combination.get('hotel_details', {})
    
    # Handle total cost (multi-component)
    if attribute == 'total_cost':
        return combination.get('total_cost')
    
    # Flight attributes (prefixed)
    if attribute.startswith('flight_'):
        flight_attr = attribute.replace('flight_', '')
        
        # Direct flight attributes
        if flight_attr in ['has_wifi', 'changeable', 'pet_cabin_allowed', 'seat_selection_included',
                          'is_direct', 'has_layover', 'total_travel_time', 'has_carry_on_included']:
            return flight_details.get(flight_attr)

        # Computed boolean attributes from booking_class
        elif flight_attr == 'is_basic_economy':
            booking_class = flight_details.get('booking_class', '')
            return booking_class.lower() == 'basic economy'

        elif flight_attr == 'is_business_class':
            booking_class = flight_details.get('booking_class', '')
            return booking_class.lower() in ['business', 'business select']
        
        # Time attributes (need special handling)
        elif flight_attr in ['outbound_departure_time', 'return_departure_time']:
            return flight_details.get(flight_attr)
        
        # Booking class attribute
        elif flight_attr == 'booking_class':
            return flight_details.get('booking_class')
    
    # Hotel attributes (prefixed) - delegate to existing hotel logic
    elif attribute.startswith('hotel_'):
        hotel_attr = attribute.replace('hotel_', '')
        hotel_offer = hotel_details.get('offer_details', {})
        
        # Direct hotel attribute mapping (reuse from existing solver)
        hotel_attr_mapping = {
            'distance_to_park_km': 'distance_to_park_km',
            'review_score': 'review_score', 
            'review_count': 'review_count',
            'star_rating': 'star_rating',
            'brand': 'brand',
            'has_spa': 'has_spa',
            'has_pool': 'has_pool',
            'has_gym': 'has_gym',
            'has_restaurant': 'has_restaurant',
            'has_fridge': 'has_fridge',
            'has_kitchenette': 'has_kitchenette',
            'has_air_conditioning': 'has_air_conditioning',
            'has_parking': 'has_parking',
            'has_airport_shuttle': 'has_airport_shuttle',
            'is_pet_friendly': 'is_pet_friendly',
            'allow_children': 'allow_children',
            'is_prepayment_needed': 'is_prepayment_needed',
            'cancellation_policy': 'cancellation_policy',
            'meal_plan': 'meal_plan'
        }
        
        if hotel_attr in hotel_attr_mapping:
            db_attr = hotel_attr_mapping[hotel_attr]
            value = hotel_offer.get(db_attr)
            
            # Convert boolean to float for utility calculations
            if isinstance(value, bool):
                return float(value)
            elif isinstance(value, (int, float)):
                return float(value)
            else:
                return value
    
    # Non-prefixed attributes (for backward compatibility)
    else:
        # Try flight first, then hotel
        if attribute in flight_details:
            return flight_details[attribute]
        elif 'offer_details' in hotel_details and attribute in hotel_details['offer_details']:
            return hotel_details['offer_details'][attribute]
    
    return None


def get_hotel_coordinates_from_combination(combination: Dict) -> Tuple[float, float]:
    """
    Extract hotel coordinates from a combination.
    
    Args:
        combination: Combined flight+hotel solution dictionary
        
    Returns:
        Tuple of (latitude, longitude) for the hotel
    """
    hotel_details = combination['hotel_details']
    offer_details = hotel_details.get('offer_details', {})
    
    # Hotel coordinates should be in the offer_details from the database query
    latitude = offer_details.get('latitude')
    longitude = offer_details.get('longitude')
    
    if latitude is None or longitude is None:
        raise ValueError(f"Hotel coordinates not found for hotel {hotel_details.get('hotel_name')}")
    
    return float(latitude), float(longitude)


def check_hotel_airport_drive_constraint(combination: Dict, constraint: Dict) -> bool:
    """
    Check if a flight+hotel combination meets the hotel-to-airport drive time constraint.
    
    Args:
        combination: Combined flight+hotel solution dictionary
        constraint: Constraint specification with max_drive_time_hours
        
    Returns:
        True if constraint is satisfied, False otherwise
    """
    try:
        # Import the tools we need (avoid circular imports)
        import sys
        sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
        from tools.flights.apis import Flights
        from tools.distanceEstimator.apis import DistanceEstimator
        
        # Get constraint parameters
        constraint_value = constraint.get('value', {})
        max_drive_time_hours = float(constraint_value.get('max_drive_time_hours', None))
        
        # Get hotel coordinates
        hotel_lat, hotel_lon = get_hotel_coordinates_from_combination(combination)
        
        # Get airport code from flight details
        flight_details = combination['flight_details']
        airport_code = flight_details['destination_code']
        
        # Get airport coordinates using existing flights API
        flights_api = Flights()
        airport_info = flights_api.get_airport_coordinates(airport_code)
        
        if 'error' in airport_info:
            print(f"    ⚠️  Warning: Could not get coordinates for airport {airport_code}: {airport_info['error']}")
            return True  # Don't reject combinations due to missing airport data
        
        airport_lat = airport_info['latitude']
        airport_lon = airport_info['longitude']
        
        # Calculate driving time using existing distance calculator
        distance_calc = DistanceEstimator()
        distance_info = distance_calc.run_for_evaluation(hotel_lat, hotel_lon, airport_lat, airport_lon)
        
        # Get estimated driving time in hours
        drive_time_minutes = distance_info['estimated_driving_time_minutes']
        drive_time_hours = drive_time_minutes / 60.0
        
        # Check constraint
        constraint_satisfied = drive_time_hours <= max_drive_time_hours
        
        return constraint_satisfied
        
    except Exception as e:
        print(f"    ⚠️  Warning: Error checking drive time constraint: {e}")
        return True  # Don't reject combinations due to calculation errors


def check_wakeup_time_constraint(combination: Dict, constraint: Dict) -> bool:
    """
    Check if a flight+hotel combination meets the wakeup time constraint.
    
    Constraint rule: return_departure_time >= earliest_acceptable_wakeup + hotel_to_airport_drive + airport_buffer
    
    Args:
        combination: Combined flight+hotel solution dictionary
        constraint: Constraint specification with timing calculation parameters
        
    Returns:
        True if constraint is satisfied, False otherwise
    """
    try:
        # Import the tools we need (avoid circular imports)
        import sys
        sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
        from tools.flights.apis import Flights
        from tools.distanceEstimator.apis import DistanceEstimator
        
        # Get constraint parameters
        constraint_value = constraint.get('value', {})
        earliest_acceptable_wakeup = constraint_value.get('earliest_acceptable_wakeup', '05:00')
        airport_buffer_minutes = constraint_value.get('parameters', {}).get('airport_buffer', 120)
        
        # Get flight details
        flight_details = combination['flight_details']
        return_departure_time = flight_details.get('return_departure_time')
        
        if not return_departure_time:
            print(f"    ⚠️  Warning: No return departure time found in flight details")
            return True  # Don't reject combinations due to missing data
        
        # Convert times to minutes for calculation
        def time_to_minutes(time_str):
            """Convert HH:MM time string to minutes since midnight"""
            try:
                hours, minutes = map(int, time_str.split(':'))
                return hours * 60 + minutes
            except:
                return None
        
        wakeup_minutes = time_to_minutes(earliest_acceptable_wakeup)
        departure_minutes = time_to_minutes(return_departure_time)
        
        if wakeup_minutes is None or departure_minutes is None:
            print(f"    ⚠️  Warning: Could not parse time strings: wakeup={earliest_acceptable_wakeup}, departure={return_departure_time}")
            return True  # Don't reject combinations due to parsing errors
        
        # Calculate hotel-to-airport driving time (reuse existing logic)
        hotel_lat, hotel_lon = get_hotel_coordinates_from_combination(combination)
        airport_code = flight_details['destination_code']
        
        # Get airport coordinates using existing flights API
        flights_api = Flights()
        airport_info = flights_api.get_airport_coordinates(airport_code)
        
        if 'error' in airport_info:
            print(f"    ⚠️  Warning: Could not get coordinates for airport {airport_code}: {airport_info['error']}")
            return True  # Don't reject combinations due to missing airport data
        
        airport_lat = airport_info['latitude']
        airport_lon = airport_info['longitude']
        
        # Calculate driving time using existing distance calculator
        distance_calc = DistanceEstimator()
        distance_info = distance_calc.run_for_evaluation(hotel_lat, hotel_lon, airport_lat, airport_lon)
        
        # Get estimated driving time in minutes
        drive_time_minutes = distance_info['estimated_driving_time_minutes']
        
        # Apply the constraint rule: return_departure_time >= earliest_acceptable_wakeup + hotel_to_airport_drive + airport_buffer
        required_departure_time = wakeup_minutes + drive_time_minutes + airport_buffer_minutes
        constraint_satisfied = departure_minutes >= required_departure_time
        
        return constraint_satisfied
        
    except Exception as e:
        print(f"    ⚠️  Warning: Error checking wakeup time constraint: {e}")
        return True  # Don't reject combinations due to calculation errors


def generate_flight_hotel_package_ids(combination: Dict) -> Dict[str, str]:
    """
    Generate package IDs for multi-component bookings.
    
    Args:
        combination: Combined flight+hotel solution dictionary
        
    Returns:
        Dictionary with flight and hotel package IDs
    """
    flight_details = combination['flight_details']
    hotel_details = combination['hotel_details']
    
    # Flight package ID: flight_UA0101_BE_15_20_2 (includes passenger count, zero-padded days)
    departure_day = datetime.strptime(flight_details['departure_date'], '%Y-%m-%d').day
    return_day = datetime.strptime(flight_details['return_date'], '%Y-%m-%d').day
    # Get actual passenger count (guests) - NOT rooms_needed which is for hotels
    passengers = combination.get('guests')
    if passengers is None:
        raise ValueError("Missing 'guests' in combination for flight package ID generation")
    flight_package_id = f"flight_{flight_details['template_id']}_{departure_day:02d}_{return_day:02d}_{passengers}"
    
    # Hotel package ID: pkg_config_15_20_2 (reuse existing format)
    start_day = combination['dates'].start_str.split('-')[2]
    end_day = combination['dates'].end_str.split('-')[2]
    hotel_package_id = f"pkg_{hotel_details['offer_config_id']}_{start_day}_{end_day}_{hotel_details['rooms_needed']}"
    
    return {
        "flight_package_id": flight_package_id,
        "hotel_package_id": hotel_package_id
    }