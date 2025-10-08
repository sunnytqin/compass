"""
Utility functions for the TravelPlanner Ground Truth Solver.

This module contains helper functions for:
- Room allocation calculations
- Date range generation  
- Constraint parsing and validation
- Cost calculations
"""

import math
import calendar
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any, Optional, Union


class DateRange:
    """Represents a date range with start and end dates."""
    
    def __init__(self, start_date: Union[str, datetime], end_date: Union[str, datetime]):
        if isinstance(start_date, str):
            self.start = datetime.strptime(start_date, "%Y-%m-%d")
        else:
            self.start = start_date
            
        if isinstance(end_date, str):
            self.end = datetime.strptime(end_date, "%Y-%m-%d")
        else:
            self.end = end_date
    
    @property
    def nights(self) -> int:
        """Calculate number of nights for this date range.
        
        Hotel convention: For an N-day trip, there are N-1 nights of accommodation.
        The date range end date is calculated as start + (N-1) days, so:
        (end - start).days directly gives us the nights of accommodation.
        Example: 4-day trip: Aug 1 to Aug 4 gives (Aug 4 - Aug 1).days = 3 nights.
        """
        return (self.end - self.start).days
    
    @property
    def start_str(self) -> str:
        """Return start date as string."""
        return self.start.strftime("%Y-%m-%d")
    
    @property  
    def end_str(self) -> str:
        """Return end date as string."""
        return self.end.strftime("%Y-%m-%d")
    
    def __repr__(self):
        return f"DateRange({self.start_str} to {self.end_str}, {self.nights} nights)"


def calculate_rooms_needed(guests: int, max_occupancy: int) -> int:
    """
    Calculate minimum number of rooms needed for a group.
    
    Args:
        guests: Total number of guests
        max_occupancy: Maximum occupancy per room
        
    Returns:
        Minimum number of rooms needed
        
    Examples:
        >>> calculate_rooms_needed(6, 4)
        2
        >>> calculate_rooms_needed(8, 4) 
        2
        >>> calculate_rooms_needed(10, 4)
        3
    """
    if guests <= 0:
        return 0
    if max_occupancy <= 0:
        raise ValueError("max_occupancy must be positive")
    
    return math.ceil(guests / max_occupancy)


def calculate_total_cost(rooms_needed: int, price_per_room_per_night: float, num_nights: int) -> float:
    """
    Calculate total cost for a stay.
    
    Args:
        rooms_needed: Number of rooms required
        price_per_room_per_night: Price per room per night
        num_nights: Number of nights
        
    Returns:
        Total cost for the stay
    """
    return rooms_needed * price_per_room_per_night * num_nights


def generate_weekend_ranges(year: int, month: int) -> List[DateRange]:
    """
    Generate all weekend date ranges in a given month.
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)
        
    Returns:
        List of DateRange objects for weekends (Friday to Sunday)
    """
    weekends = []
    cal = calendar.monthcalendar(year, month)
    
    for week in cal:
        # Find Friday (index 4) in the week
        friday_day = week[4]  # Friday is at index 4
        if friday_day > 0:  # Valid day in this month
            try:
                friday = datetime(year, month, friday_day)
                sunday = friday + timedelta(days=2)
                
                # Only include if Sunday is also in the same month
                if sunday.month == month:
                    weekends.append(DateRange(friday, sunday + timedelta(days=1)))  # +1 to make end exclusive
            except ValueError:
                # Invalid date, skip
                continue
    
    return weekends


def generate_weekends_only_periods(year: int, month: int, duration: int) -> List[DateRange]:
    """
    Generate weekend-only periods: exactly Friday-Saturday-Sunday (3 days, 2 nights).
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)
        duration: Ignored - weekends_only is always 3 days, 2 nights
        
    Returns:
        List of DateRange objects for Friday-Sunday weekend periods
    """
    weekend_periods = []
    cal = calendar.monthcalendar(year, month)
    
    for week in cal:
        # Find Friday (index 4) in the week
        friday_day = week[4]  # Friday is at index 4
        if friday_day > 0:  # Valid day in this month
            try:
                friday = datetime(year, month, friday_day)
                # Weekend: Friday-Saturday-Sunday (3 days, 2 nights)
                # Hotel convention: 3-day trip = start + (3-1) days = start + 2 days
                sunday = friday + timedelta(days=2)  # Friday + 2 = Sunday (end date)
                
                # Only include if the entire weekend (Sunday) is within the month
                if sunday.month == month:
                    weekend_periods.append(DateRange(friday, sunday))
            except ValueError:
                # Invalid date, skip
                continue
    
    return weekend_periods


def generate_weekday_periods(year: int, month: int, duration: int) -> List[DateRange]:
    """
    Generate weekday periods of specified duration that avoid weekends.
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)  
        duration: Length of stay in days
        
    Returns:
        List of DateRange objects for weekday periods
    """
    weekday_periods = []
    days_in_month = calendar.monthrange(year, month)[1]
    
    for day in range(1, days_in_month - duration + 2):
        try:
            start_date = datetime(year, month, day)
            # Hotel convention: N-day trip means N days total, N-1 nights
            end_date = start_date + timedelta(days=duration - 1)
            
            # Check if this period avoids weekends
            if _period_avoids_weekends(start_date, end_date):
                weekday_periods.append(DateRange(start_date, end_date))
        except ValueError:
            continue
    
    return weekday_periods


def generate_consecutive_periods(year: int, month: int, min_duration: int) -> List[DateRange]:
    """
    Generate all possible consecutive periods of at least min_duration days.
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)
        min_duration: Minimum duration in days
        
    Returns:
        List of DateRange objects for consecutive periods
    """
    periods = []
    days_in_month = calendar.monthrange(year, month)[1]
    
    # Generate periods of min_duration, min_duration+1, etc.
    for duration in range(min_duration, min(days_in_month + 1, min_duration + 14)):  # Cap at reasonable length
        for start_day in range(1, days_in_month - duration + 2):
            try:
                start_date = datetime(year, month, start_day)
                end_date = start_date + timedelta(days=duration)
                
                # Ensure we don't go beyond the month
                if end_date.month == month or start_day + duration <= days_in_month:
                    periods.append(DateRange(start_date, min(end_date, datetime(year, month, days_in_month) + timedelta(days=1))))
            except ValueError:
                continue
    
    return periods


def generate_flexible_periods(year: int, month: int, duration: int) -> List[DateRange]:
    """
    Generate all possible periods of exact duration in a month.
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)
        duration: Exact duration in days
        
    Returns:
        List of DateRange objects
    """
    periods = []
    days_in_month = calendar.monthrange(year, month)[1]
    
    for start_day in range(1, days_in_month - duration + 2):
        try:
            start_date = datetime(year, month, start_day)
            # Hotel convention: N-day trip means N days total, N-1 nights
            end_date = start_date + timedelta(days=duration - 1)
            
            # Ensure end date doesn't exceed month bounds
            if end_date.day <= days_in_month and end_date.month == month:
                periods.append(DateRange(start_date, end_date))
        except ValueError:
            continue
    
    return periods


def generate_flexible_duration_periods(start_date: Union[str, datetime], min_duration: int, max_duration: int) -> List[DateRange]:
    """
    Generate periods with variable duration from a fixed start date.
    
    Args:
        start_date: Fixed start date (string or datetime)
        min_duration: Minimum duration in days
        max_duration: Maximum duration in days
        
    Returns:
        List of DateRange objects with varying durations
    """
    if isinstance(start_date, str):
        start = datetime.strptime(start_date, "%Y-%m-%d")
    else:
        start = start_date
        
    periods = []
    
    for duration in range(min_duration, max_duration + 1):
        try:
            # Hotel convention: N-day trip means N days total, N-1 nights
            end_date = start + timedelta(days=duration - 1)
            periods.append(DateRange(start, end_date))
        except ValueError:
            continue
    
    return periods


def _period_avoids_weekends(start_date: datetime, end_date: datetime) -> bool:
    """
    Check if a period avoids weekends (no Saturday or Sunday nights).
    
    Args:
        start_date: Start of period
        end_date: End of period (exclusive)
        
    Returns:
        True if period avoids weekends
    """
    current = start_date
    while current < end_date:
        # Check if current day is Saturday (5) or Sunday (6)
        if current.weekday() >= 5:
            return False
        current += timedelta(days=1)
    return True


# def _period_includes_weekends(start_date: datetime, end_date: datetime) -> bool:
#     """
#     Check if a period includes at least one weekend day (Saturday or Sunday).
    
#     Args:
#         start_date: Start of period
#         end_date: End of period (exclusive)
        
#     Returns:
#         True if period includes weekends
#     """
#     current = start_date
#     while current < end_date:
#         # Check if current day is Saturday (5) or Sunday (6)
#         if current.weekday() >= 5:
#             return True
#         current += timedelta(days=1)
#     return False


def parse_date_constraint(constraint: Dict) -> List[DateRange]:
    """
    Parse a date constraint and generate all possible date ranges.
    
    Args:
        constraint: Date constraint dictionary
        
    Returns:
        List of possible DateRange objects
        
    Examples:
        >>> constraint = {
        ...     "type": "fixed_range",
        ...     "value": {"start_date": "2025-08-01", "end_date": "2025-08-05"}
        ... }
        >>> ranges = parse_date_constraint(constraint)
        >>> len(ranges)
        1
    """
    constraint_type = constraint['type']
    value = constraint['value']
    
    if constraint_type == 'fixed_range':
        start_date = value['start_date']
        end_date = value['end_date']
        return [DateRange(start_date, end_date)]
    
    elif constraint_type == 'weekend_range':
        month_str = value['month']  # e.g., "2025-08"
        year, month = map(int, month_str.split('-'))
        return generate_weekend_ranges(year, month)
    
    elif constraint_type == 'avoid_weekends':
        month_str = value['month']
        duration = value['duration']
        year, month = map(int, month_str.split('-'))
        return generate_weekday_periods(year, month, duration)
    
    elif constraint_type == 'weekends_only':
        month_str = value['month']
        duration = value['duration']
        year, month = map(int, month_str.split('-'))
        return generate_weekends_only_periods(year, month, duration)
    
    # elif constraint_type == 'consecutive_days':
    #     month_str = value['month']
    #     min_duration = value['min_duration']
    #     year, month = map(int, month_str.split('-'))
    #     return generate_consecutive_periods(year, month, min_duration)
    
    elif constraint_type == 'flexible_range':
        if 'start_options' in value:
            # Handle flexible_range with specific start date options
            duration = value['duration']
            start_options = value['start_options']
            periods = []
            for start_date in start_options:
                start = datetime.strptime(start_date, "%Y-%m-%d")
                # Hotel convention: N-day trip means N days total, N-1 nights
                end_date = start + timedelta(days=duration - 1)
                periods.append(DateRange(start, end_date))
            return periods
        else:
            # Handle flexible_range with month (existing functionality)
            month_str = value['month']
            duration = value['duration']
            year, month = map(int, month_str.split('-'))
            return generate_flexible_periods(year, month, duration)
    
    # elif constraint_type == 'flexible_duration':
    #     start_date = value['start_date']
    #     min_duration = value['min_duration']
    #     max_duration = value['max_duration']
    #     return generate_flexible_duration_periods(start_date, min_duration, max_duration)
    
    # elif constraint_type == 'flexible_start_dates':
    #     # Handle the case where tasks use flexible_start_dates instead of flexible_range with start_options
    #     duration = value['duration']
    #     start_options = value['start_options']
    #     periods = []
    #     for start_date in start_options:
    #         start = datetime.strptime(start_date, "%Y-%m-%d")
    #         # Hotel convention: N-day trip means N days total, N-1 nights
    #         end_date = start + timedelta(days=duration - 1)
    #         periods.append(DateRange(start, end_date))
    #     return periods
    
    else:
        raise ValueError(f"Unknown date constraint type: {constraint_type}")


def parse_location_constraint(constraint: Dict) -> List[str]:
    """
    Parse a location constraint and return possible locations.
    
    Args:
        constraint: Location constraint dictionary
        
    Returns:
        List of possible national park names
        
    Examples:
        >>> constraint = {"type": "equals", "value": "Yellowstone National Park"}
        >>> parse_location_constraint(constraint)
        ['Yellowstone National Park']
        
        >>> constraint = {"type": "in", "value": ["Zion National Park", "Bryce Canyon National Park"]}
        >>> parse_location_constraint(constraint)
        ['Zion National Park', 'Bryce Canyon National Park']
    """
    constraint_type = constraint['type']
    value = constraint['value']
    
    if constraint_type == 'equals':
        return [value]
    elif constraint_type == 'in':
        return value
    else:
        raise ValueError(f"Unknown location constraint type: {constraint_type}")


def extract_constraints_by_type(constraints: List[Dict]) -> Dict[str, Any]:
    """
    Extract and categorize constraints by type.
    
    Args:
        constraints: List of constraint dictionaries
        
    Returns:
        Dictionary with categorized constraints
    """
    result = {
        'location': None,
        'date': None,
        'total_budget': None,
        'guests': None,
        'hard_constraints': []
    }
    
    for constraint in constraints:
        attr = constraint['attribute']
        
        if attr == 'national_park':
            result['location'] = constraint
        elif attr == 'date':
            result['date'] = constraint
        elif attr == 'total_budget':
            result['total_budget'] = constraint['value']
        elif attr == 'guests':
            result['guests'] = constraint['value']
        elif attr == 'max_occupancy':
            result['hard_constraints'].append(constraint)
        # elif attr == 'group_booking':
        #     # Extract guest count from group booking constraint
        #     if 'guests' in constraint['value']:
        #         result['guests'] = constraint['value']['guests']
        #     result['hard_constraints'].append(constraint)
        else:
            result['hard_constraints'].append(constraint)
    
    return result


def build_sql_constraint_clause(constraint: Dict, table_prefix: str = "") -> Tuple[str, List]:
    """
    Build SQL WHERE clause and parameters for a constraint.
    
    Args:
        constraint: Constraint dictionary
        table_prefix: Table prefix for column names (e.g., "h." for hotels table)
        
    Returns:
        Tuple of (where_clause, parameters)
    """
    attr = constraint['attribute']
    # Support both 'type' and 'operator' field names
    constraint_type = constraint.get('type') or constraint.get('operator')
    value = constraint.get('value')
    
    if not constraint_type or value is None:
        return "", []  # Skip malformed constraints
    
    # Map constraint attributes to database columns
    attr_mapping = {
        'national_park': 'national_park',
        'max_occupancy': 'max_occupancy',
        'allow_children': 'allow_children',
        'is_pet_friendly': 'is_pet_friendly',
        'has_spa': 'has_spa',
        'has_pool': 'has_pool',
        'has_gym': 'has_gym',
        'has_restaurant': 'has_restaurant',
        'has_kitchenette': 'has_kitchenette',
        'has_air_conditioning': 'has_air_conditioning',
        'has_parking': 'has_parking',
        'has_airport_shuttle': 'has_airport_shuttle',
        'star_rating': 'star_rating',
        'review_score': 'review_score',
        'review_count': 'review_count',
        'number_of_beds': 'number_of_beds',
        'distance_to_park_km': 'distance_to_park_km',
        'has_fridge': 'has_fridge',
        'has_crib': 'has_crib',
        'bed_type': 'bed_type',
        'is_prepayment_needed': 'is_prepayment_needed',
        'cancellation_policy': 'cancellation_policy',
        'meal_plan': 'meal_plan'
    }
    
    if attr not in attr_mapping:
        return "", []
    
    db_column = f"{table_prefix}{attr_mapping[attr]}"
    
    if constraint_type == "equals":
        return f"{db_column} = ?", [value]
    elif constraint_type == "not_equals":
        return f"{db_column} != ?", [value]
    elif constraint_type == "less_than_or_equal":
        return f"{db_column} <= ?", [value]
    elif constraint_type == "greater_than_or_equal":
        return f"{db_column} >= ?", [value]
    elif constraint_type == "less_than":
        return f"{db_column} < ?", [value]
    elif constraint_type == "greater_than":
        return f"{db_column} > ?", [value]
    elif constraint_type == "in":
        placeholders = ",".join(["?" for _ in value])
        return f"{db_column} IN ({placeholders})", value
    
    return "", [] 


def group_offers_by_configuration(offers: List, required_nights: int) -> List[Dict]:
    """
    Group offers by configuration and calculate aggregated prices.
    Only includes configurations that have offers for ALL required nights.
    
    This function is shared between the search API and ground truth solver
    to ensure identical package generation logic.
    
    Args:
        offers: List of daily offer rows/dicts from database (one per night of accommodation)
        required_nights: Number of nights needed for the stay
        
    Returns:
        List of offer configuration dictionaries with aggregated data
        
    Note: Each offer represents a night of accommodation. For a 3-night stay,
    we need exactly 3 offers (not 4 for a 4-day date range).
    """
    # Group offers by configuration key
    offer_groups = {}
    
    for offer in offers:
        # Create configuration key (same logic as ground truth solver)
        # Handle both sqlite3.Row objects and regular dicts
        def safe_get(obj, key):
            if hasattr(obj, 'keys') and key in obj.keys():
                return obj[key]
            elif hasattr(obj, '__getitem__'):
                try:
                    return obj[key]
                except (KeyError, TypeError):
                    return None
            else:
                return getattr(obj, key, None)
        
        config_key = (
            safe_get(offer, 'offer_config_id'),
            safe_get(offer, 'hotel_id'),
            safe_get(offer, 'hotel_name'),
            safe_get(offer, 'star_rating'), 
            safe_get(offer, 'review_score'),
            safe_get(offer, 'distance_to_park_km'),
            safe_get(offer, 'national_park'),
            safe_get(offer, 'room_id'),
            safe_get(offer, 'room_type'),
            safe_get(offer, 'cancellation_policy'),
            safe_get(offer, 'meal_plan'),
            safe_get(offer, 'max_occupancy')
        )
        
        if config_key not in offer_groups:
            # Convert to dict for consistent handling
            if hasattr(offer, 'keys'):
                offer_dict = dict(offer)
            else:
                offer_dict = offer
                
            offer_groups[config_key] = {
                'offer_data': offer_dict,
                'daily_prices': [],
                'dates': set(),
                'min_rooms_available': float('inf')
            }
        
        # Collect daily data
        group = offer_groups[config_key]
        date = safe_get(offer, 'date')
        price = safe_get(offer, 'price')
        rooms_available = safe_get(offer, 'rooms_available')
        
        # Collect daily data
        group['daily_prices'].append(price)
        group['dates'].add(date)
        
        # Track minimum rooms available
        if rooms_available and rooms_available < group['min_rooms_available']:
            group['min_rooms_available'] = rooms_available
    
    # Filter and aggregate (only configs with enough nights)
    valid_configs = []
    for config_key, group_data in offer_groups.items():
        # Check if we have offers for all required nights
        if len(group_data['daily_prices']) != required_nights:
            continue
        
        # Calculate aggregated pricing
        total_price = sum(group_data['daily_prices'])
        avg_price_per_night = total_price / len(group_data['daily_prices'])
        
        # Create final configuration
        config = {
            'offer_data': group_data['offer_data'],
            'total_price': round(total_price, 2),
            'avg_price_per_night': round(avg_price_per_night, 2),
            'rooms_available': int(group_data['min_rooms_available']) if group_data['min_rooms_available'] != float('inf') else 1,
            'nights_available': len(group_data['daily_prices'])
        }
        
        valid_configs.append(config)
    
    return valid_configs


def find_feasible_hotel_solutions(
    location: str, 
    date_range: DateRange, 
    constraints: Dict,
    hotel_db_path: str,
    include_coordinates: bool = False
) -> List[Dict]:
    """
    Find feasible hotel solutions for a specific location and date range.
    Shared implementation used by both ground truth solvers.
    
    Args:
        location: National park name
        date_range: Specific date range  
        constraints: Parsed constraints dictionary
        hotel_db_path: Path to hotel database
        include_coordinates: Whether to include latitude/longitude in query (needed for complex solver)
        
    Returns:
        List of feasible hotel solutions
    """
    import sqlite3
    
    # Build SQL query to find offers for this location and date range
    coordinate_fields = ""
    if include_coordinates:
        coordinate_fields = """
            h.latitude,
            h.longitude,"""
    
    base_query = f"""
    SELECT 
        h.hotel_id,
        h.name as hotel_name,
        h.brand,
        h.national_park,
        h.distance_to_park_km,{coordinate_fields}
        h.star_rating,
        h.review_score,
        h.review_count,
        h.has_spa,
        h.has_pool,
        h.has_gym,
        h.has_restaurant,
        h.has_parking,
        h.has_airport_shuttle,
        h.is_pet_friendly,
        r.room_id,
        r.room_type,
        r.number_of_beds,
        r.bed_type,
        r.has_fridge,
        r.has_kitchenette,
        r.has_air_conditioning,
        r.allow_children,
        o.max_occupancy,
        o.price,
        o.date,
        o.offer_config_id,
        o.cancellation_policy,
        o.is_prepayment_needed,
        o.meal_plan,
        o.rooms_available
    FROM hotels h
    JOIN rooms r ON h.hotel_id = r.hotel_id
    JOIN offers o ON r.room_id = o.room_id
    WHERE h.national_park = ?
      AND o.date >= ?
      AND o.date < ?
    """
    
    query_params = [location, date_range.start_str, date_range.end_str]
    where_clauses = []
    
    # Add hard constraints (unified handling for both prefixed and non-prefixed attributes)
    for constraint in constraints['hard_constraints']:
        # Skip non-hotel constraints
        if constraint['attribute'] in ['group_booking', 'origin_city', 'hotel_to_airport_drive_constraint']:
            continue
            
        # Handle hotel_ prefixed constraints (from complex solver)
        if constraint['attribute'].startswith('hotel_'):
            # Strip hotel_ prefix for database query
            attr = constraint['attribute'].replace('hotel_', '')
            constraint_modified = {**constraint, 'attribute': attr}
            
            clause, params = build_sql_constraint_clause(constraint_modified, "")
            if clause:
                # Add table prefixes
                if attr in ['national_park', 'distance_to_park_km', 'star_rating', 'review_score', 'review_count',
                           'has_spa', 'has_pool', 'has_gym', 'has_restaurant', 'has_parking', 'has_airport_shuttle', 'is_pet_friendly', 'brand']:
                    clause = clause.replace(attr, f"h.{attr}")
                elif attr in ['number_of_beds', 'bed_type', 'has_kitchenette', 'has_air_conditioning', 'allow_children']:
                    clause = clause.replace(attr, f"r.{attr}")
                elif attr in ['max_occupancy', 'cancellation_policy', 'meal_plan', 'is_prepayment_needed']:
                    clause = clause.replace(attr, f"o.{attr}")
                
                where_clauses.append(clause)
                query_params.extend(params)
        
        # Handle non-prefixed hotel attributes (for backward compatibility)
        elif constraint['attribute'] in ['star_rating', 'has_spa', 'has_pool', 'has_gym', 'has_restaurant',
                                       'has_parking', 'has_airport_shuttle', 'is_pet_friendly', 'allow_children',
                                       'max_occupancy', 'cancellation_policy', 'meal_plan', 'number_of_beds', 
                                       'bed_type', 'has_kitchenette', 'has_air_conditioning', 'is_prepayment_needed',
                                       'distance_to_park_km', 'review_score', 'review_count', 'brand']:
            clause, params = build_sql_constraint_clause(constraint, "")
            if clause:
                attr = constraint['attribute']
                if attr in ['star_rating', 'has_spa', 'has_pool', 'has_gym', 'has_restaurant', 'has_parking', 
                           'has_airport_shuttle', 'is_pet_friendly', 'distance_to_park_km', 'review_score', 
                           'review_count', 'brand']:
                    clause = clause.replace(attr, f"h.{attr}")
                elif attr in ['allow_children', 'number_of_beds', 'bed_type', 'has_kitchenette', 'has_air_conditioning']:
                    clause = clause.replace(attr, f"r.{attr}")
                elif attr in ['max_occupancy', 'cancellation_policy', 'meal_plan', 'is_prepayment_needed']:
                    clause = clause.replace(attr, f"o.{attr}")
                
                where_clauses.append(clause)
                query_params.extend(params)
    
    # Complete query
    if where_clauses:
        full_query = base_query + " AND " + " AND ".join(where_clauses)
    else:
        full_query = base_query
    
    feasible_solutions = []
    
    try:
        with sqlite3.connect(hotel_db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(full_query, query_params)
            offers = cursor.fetchall()
            
            print(f"    📍 {location} ({date_range.start_str} to {date_range.end_str}): {len(offers)} raw offers")
            
            # Group offers by configuration (reuse existing logic)
            offer_configs = group_offers_by_configuration(offers, date_range.nights)
            
            print(f"    📋 Found {len(offer_configs)} unique offer configurations")

            # Calculate feasibility for each offer configuration
            for config_data in offer_configs:
                offer = config_data['offer_data']
                avg_price = config_data['avg_price_per_night']
                total_price_for_stay = config_data['total_price']
                
                # Calculate room allocation
                if constraints['guests']:
                    rooms_needed = calculate_rooms_needed(constraints['guests'], offer['max_occupancy'])
                else:
                    rooms_needed = 1
                
                # Calculate total hotel cost
                total_hotel_cost = total_price_for_stay * rooms_needed
                
                # For complex solver (with coordinates), budget constraint is checked at combination level
                # For simple solver (without coordinates), check budget constraint here
                if not include_coordinates and constraints.get('total_budget') and total_hotel_cost > constraints['total_budget']:
                    continue  # Exceeds budget
                
                # Check room availability
                if config_data['rooms_available'] < rooms_needed:
                    continue
                
                # Create feasible hotel solution
                solution = {
                    'hotel_id': offer['hotel_id'],
                    'hotel_name': offer['hotel_name'],
                    'room_id': offer['room_id'],
                    'room_type': offer['room_type'],
                    'location': location,
                    'dates': date_range,
                    'rooms_needed': rooms_needed,
                    'price_per_room_per_night': avg_price,
                    'total_cost': total_hotel_cost,
                    'offer_details': offer,
                    'offer_config_id': offer.get('offer_config_id'),
                    'cancellation_policy': offer.get('cancellation_policy'),
                    'meal_plan': offer.get('meal_plan')
                }
                
                feasible_solutions.append(solution)
            
            print(f"    ✅ {len(feasible_solutions)} feasible solutions found")
            
    except sqlite3.Error as e:
        print(f"    ❌ Hotel database error: {e}")
        
    return feasible_solutions 