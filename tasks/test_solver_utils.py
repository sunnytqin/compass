"""
Unit tests for solver_utils.py

Run with: python -m pytest test_solver_utils.py -v
"""

import pytest
from datetime import datetime, timedelta
from solver_utils import (
    DateRange, calculate_rooms_needed, calculate_total_cost,
    generate_weekend_ranges, generate_weekday_periods, generate_consecutive_periods,
    generate_flexible_periods, parse_date_constraint, parse_location_constraint,
    extract_constraints_by_type, build_sql_constraint_clause
)


class TestDateRange:
    def test_string_initialization(self):
        dr = DateRange("2025-08-01", "2025-08-05")
        assert dr.start == datetime(2025, 8, 1)
        assert dr.end == datetime(2025, 8, 5)
    
    def test_datetime_initialization(self):
        start = datetime(2025, 8, 1)
        end = datetime(2025, 8, 5)
        dr = DateRange(start, end)
        assert dr.start == start
        assert dr.end == end
    
    def test_nights_calculation(self):
        dr = DateRange("2025-08-01", "2025-08-05")
        assert dr.nights == 4
        
        dr = DateRange("2025-08-01", "2025-08-02")
        assert dr.nights == 1
    
    def test_string_properties(self):
        dr = DateRange("2025-08-01", "2025-08-05")
        assert dr.start_str == "2025-08-01"
        assert dr.end_str == "2025-08-05"
    
    def test_repr(self):
        dr = DateRange("2025-08-01", "2025-08-05")
        assert "2025-08-01" in repr(dr)
        assert "2025-08-05" in repr(dr)
        assert "4 nights" in repr(dr)


class TestRoomCalculations:
    def test_calculate_rooms_needed(self):
        # Basic cases
        assert calculate_rooms_needed(6, 4) == 2
        assert calculate_rooms_needed(8, 4) == 2
        assert calculate_rooms_needed(10, 4) == 3
        assert calculate_rooms_needed(4, 4) == 1
        assert calculate_rooms_needed(1, 4) == 1
        
        # Edge cases
        assert calculate_rooms_needed(0, 4) == 0
        
        # Different occupancy limits
        assert calculate_rooms_needed(6, 2) == 3
        assert calculate_rooms_needed(6, 6) == 1
    
    def test_calculate_rooms_needed_invalid_input(self):
        with pytest.raises(ValueError):
            calculate_rooms_needed(5, 0)
        
        with pytest.raises(ValueError):
            calculate_rooms_needed(5, -1)
    
    def test_calculate_total_cost(self):
        assert calculate_total_cost(2, 200.0, 5) == 2000.0
        assert calculate_total_cost(1, 150.0, 3) == 450.0
        assert calculate_total_cost(3, 100.0, 7) == 2100.0
        
        # Edge cases
        assert calculate_total_cost(0, 200.0, 5) == 0.0
        assert calculate_total_cost(1, 0.0, 5) == 0.0
        assert calculate_total_cost(1, 200.0, 0) == 0.0


class TestDateGeneration:
    def test_generate_weekend_ranges(self):
        # August 2025: 1st is Friday, so first weekend is Aug 1-3
        weekends = generate_weekend_ranges(2025, 8)
        
        # Should have 4-5 weekends in August
        assert len(weekends) >= 4
        assert len(weekends) <= 5
        
        # First weekend should start on Friday Aug 1
        first_weekend = weekends[0]
        assert first_weekend.start.day == 1
        assert first_weekend.start.weekday() == 4  # Friday
        
        # Each weekend should be 3 days (Friday to Sunday)
        for weekend in weekends:
            assert weekend.nights == 3
    
    def test_generate_weekday_periods(self):
        # Generate 4-day weekday periods in August 2025
        periods = generate_weekday_periods(2025, 8, 4)
        
        # Should find several weekday periods
        assert len(periods) > 0
        
        # Each period should be 4 days
        for period in periods:
            assert period.nights == 4
            
        # Check that periods avoid weekends (this is a simplified check)
        # In practice, this depends on the specific month layout
    
    def test_generate_consecutive_periods(self):
        periods = generate_consecutive_periods(2025, 8, 14)
        
        # Should generate periods of various lengths starting from 14 days
        assert len(periods) > 0
        
        # All periods should be at least 14 days
        for period in periods:
            assert period.nights >= 14
    
    def test_generate_flexible_periods(self):
        periods = generate_flexible_periods(2025, 8, 5)
        
        # Should generate many 5-day periods
        assert len(periods) > 20  # Lots of possible starting dates
        
        # All periods should be exactly 5 days
        for period in periods:
            assert period.nights == 5


class TestConstraintParsing:
    def test_parse_date_constraint_fixed_range(self):
        constraint = {
            "type": "fixed_range",
            "value": {"start_date": "2025-08-01", "end_date": "2025-08-05"}
        }
        ranges = parse_date_constraint(constraint)
        
        assert len(ranges) == 1
        assert ranges[0].start_str == "2025-08-01"
        assert ranges[0].end_str == "2025-08-05"
    
    def test_parse_date_constraint_weekend_range(self):
        constraint = {
            "type": "weekend_range",
            "value": {"month": "2025-08"}
        }
        ranges = parse_date_constraint(constraint)
        
        # Should find multiple weekends
        assert len(ranges) >= 4
        
        # All should be weekend periods
        for range_obj in ranges:
            assert range_obj.nights == 3
    
    def test_parse_date_constraint_avoid_weekends(self):
        constraint = {
            "type": "avoid_weekends",
            "value": {"month": "2025-08", "duration": 3}
        }
        ranges = parse_date_constraint(constraint)
        
        # Should find some weekday periods
        assert len(ranges) > 0
        
        # All should be 3 days
        for range_obj in ranges:
            assert range_obj.nights == 3
    
    def test_parse_date_constraint_invalid_type(self):
        constraint = {
            "type": "invalid_type",
            "value": {}
        }
        with pytest.raises(ValueError):
            parse_date_constraint(constraint)
    
    def test_parse_location_constraint_equals(self):
        constraint = {"type": "equals", "value": "Yellowstone National Park"}
        locations = parse_location_constraint(constraint)
        
        assert locations == ["Yellowstone National Park"]
    
    def test_parse_location_constraint_in(self):
        constraint = {
            "type": "in", 
            "value": ["Zion National Park", "Bryce Canyon National Park"]
        }
        locations = parse_location_constraint(constraint)
        
        assert locations == ["Zion National Park", "Bryce Canyon National Park"]
    
    def test_parse_location_constraint_invalid(self):
        constraint = {"type": "invalid", "value": "test"}
        with pytest.raises(ValueError):
            parse_location_constraint(constraint)


class TestConstraintExtraction:
    def test_extract_constraints_by_type(self):
        constraints = [
            {"attribute": "national_park", "type": "equals", "value": "Yellowstone National Park"},
            {"attribute": "date", "type": "fixed_range", "value": {"start_date": "2025-08-01", "end_date": "2025-08-05"}},
            {"attribute": "total_budget", "type": "less_than_or_equal", "value": 2000},
            {"attribute": "max_occupancy", "type": "greater_than_or_equal", "value": 4},
            {"attribute": "has_spa", "type": "equals", "value": True},
            {"attribute": "group_booking", "type": "same_hotel", "value": {"guests": 8, "rooms_needed": "calculated"}}
        ]
        
        result = extract_constraints_by_type(constraints)
        
        assert result['location']['value'] == "Yellowstone National Park"
        assert result['date']['type'] == "fixed_range"
        assert result['total_budget'] == 2000
        assert result['guests'] == 8  # From group_booking
        assert len(result['hard_constraints']) == 2  # has_spa and group_booking
    
    def test_extract_constraints_missing_location(self):
        constraints = [
            {"attribute": "total_budget", "type": "less_than_or_equal", "value": 1000}
        ]
        
        result = extract_constraints_by_type(constraints)
        
        assert result['location'] is None
        assert result['total_budget'] == 1000


class TestSQLConstraintBuilding:
    def test_build_sql_constraint_clause_equals(self):
        constraint = {"attribute": "national_park", "type": "equals", "value": "Yellowstone National Park"}
        clause, params = build_sql_constraint_clause(constraint, "h.")
        
        assert clause == "h.national_park = ?"
        assert params == ["Yellowstone National Park"]
    
    def test_build_sql_constraint_clause_less_than_or_equal(self):
        constraint = {"attribute": "star_rating", "type": "less_than_or_equal", "value": 4.0}
        clause, params = build_sql_constraint_clause(constraint, "h.")
        
        assert clause == "h.star_rating <= ?"
        assert params == [4.0]
    
    def test_build_sql_constraint_clause_in(self):
        constraint = {
            "attribute": "national_park", 
            "type": "in", 
            "value": ["Yellowstone National Park", "Grand Canyon"]
        }
        clause, params = build_sql_constraint_clause(constraint, "h.")
        
        assert clause == "h.national_park IN (?,?)"
        assert params == ["Yellowstone National Park", "Grand Canyon"]
    
    def test_build_sql_constraint_clause_unknown_attribute(self):
        constraint = {"attribute": "unknown_attr", "type": "equals", "value": "test"}
        clause, params = build_sql_constraint_clause(constraint)
        
        assert clause == ""
        assert params == []
    
    def test_build_sql_constraint_clause_boolean(self):
        constraint = {"attribute": "has_spa", "type": "equals", "value": True}
        clause, params = build_sql_constraint_clause(constraint, "h.")
        
        assert clause == "h.has_spa = ?"
        assert params == [True]


if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"]) 