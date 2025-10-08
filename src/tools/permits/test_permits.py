#!/usr/bin/env python3
"""
Test script for the permits API.
"""

import sys
import os
import json

# Add the project root to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from src.tools.permits.apis import permits

def test_list_permits():
    """Test the list_permits function."""
    print("=== Testing list_permits ===")
    
    # Test exact park name
    print("\n1. Testing exact park name: 'Yosemite National Park'")
    result = permits.list_permits("Yosemite National Park")
    print(json.dumps(result, indent=2))
    
    # Test fuzzy matching
    print("\n2. Testing fuzzy matching: 'Yosemite'")
    result = permits.list_permits("Yosemite")
    print(json.dumps(result, indent=2))
    
    # Test another park with tours
    print("\n3. Testing park with tours: 'Yellowstone'")
    result = permits.list_permits("Yellowstone")
    print(json.dumps(result, indent=2))
    
    # Test invalid park
    print("\n4. Testing invalid park: 'Disneyland'")
    result = permits.list_permits("Disneyland")
    print(json.dumps(result, indent=2))

def test_search_permit_availability():
    """Test the search_permit_availability function."""
    print("\n\n=== Testing search_permit_availability ===")
    
    # Test day hike availability
    print("\n1. Testing day hike availability: Half Dome Trail")
    result = permits.search_permit_availability(
        park="Yosemite National Park",
        template_name="Half Dome Trail",
        date_range=("2025-08-01", "2025-08-31")
    )
    print(json.dumps(result, indent=2))
    
    # Test guided tour availability
    print("\n2. Testing guided tour availability: Geyser Basin Tour")
    result = permits.search_permit_availability(
        park="Yellowstone",
        template_name="Geyser Basin Tour",
        date_range=("2025-08-01", "2025-08-31")
    )
    print(json.dumps(result, indent=2))
    
    # Test backpacking availability with specific duration
    print("\n3. Testing backpacking availability: Wilderness Backpacking (3 days)")
    result = permits.search_permit_availability(
        park="Yosemite",
        template_name="Wilderness Backpacking",
        duration_days=3,
        date_range=("2025-08-01", "2025-08-31")
    )
    print(json.dumps(result, indent=2))
    
    # Test backpacking availability without specifying duration
    print("\n4. Testing backpacking availability: Wilderness Backpacking (all durations)")
    result = permits.search_permit_availability(
        park="Yosemite",
        template_name="Wilderness Backpacking",
        date_range=("2025-08-01", "2025-08-31")
    )
    print(json.dumps(result, indent=2))
    
    # Test invalid template
    print("\n5. Testing invalid template: Space Mountain")
    result = permits.search_permit_availability(
        park="Yosemite",
        template_name="Space Mountain",
        date_range=("2025-08-01", "2025-08-31")
    )
    print(json.dumps(result, indent=2))

def test_package_id_format():
    """Test that package IDs follow the correct format."""
    print("\n\n=== Testing Package ID Format ===")
    
    # Get some availability results and check package ID format
    result = permits.search_permit_availability(
        park="Yosemite",
        template_name="Half Dome Trail",
        date_range=("2025-08-01", "2025-08-31")
    )
    
    if result.get("available_dates"):
        sample_package_id = result["available_dates"][0]["package_id"]
        print(f"Sample day hike package ID: {sample_package_id}")
        print(f"Expected format: permit_{{template_name}}_{{day}}_1d")
        
    # Test backpacking package ID
    result = permits.search_permit_availability(
        park="Yosemite",
        template_name="Wilderness Backpacking",
        duration_days=3,
        date_range=("2025-08-01", "2025-08-31")
    )
    
    if result.get("available_windows"):
        sample_package_id = result["available_windows"][0]["package_id"]
        print(f"Sample backpacking package ID: {sample_package_id}")
        print(f"Expected format: permit_{{template_name}}_{{day}}_{{duration}}d")

def test_realistic_scenarios():
    """Test realistic agent scenarios."""
    print("\n\n=== Testing Realistic Agent Scenarios ===")
    
    # Scenario 1: Agent wants to find cheapest 5-day trip with Half Dome
    print("\n1. Scenario: Find 5-day trip with Half Dome permit")
    print("Agent discovers permits first:")
    permits_list = permits.list_permits("Yosemite")
    print(f"Found {len(permits_list.get('day_hikes', []))} day hikes available")
    
    print("Agent checks Half Dome availability:")
    availability = permits.search_permit_availability(
        park="Yosemite",
        template_name="Half Dome Trail",
        date_range=("2025-08-10", "2025-08-20")
    )
    available_dates = [item["date"] for item in availability.get("available_dates", [])]
    print(f"Half Dome available on: {available_dates[:5]}")  # Show first 5
    
    # Scenario 2: Agent wants Half Dome + 3-day backpacking
    print("\n2. Scenario: Half Dome + 3-day wilderness backpacking")
    print("Checking backpacking availability:")
    backpack_availability = permits.search_permit_availability(
        park="Yosemite",
        template_name="Wilderness Backpacking",
        duration_days=3,
        date_range=("2025-08-10", "2025-08-20")
    )
    
    if backpack_availability.get("available_windows"):
        sample_window = backpack_availability["available_windows"][0]
        print(f"Sample 3-day backpacking: {sample_window['start_date']} (camping nights: {sample_window['nights_camping']})")
        print(f"Package ID: {sample_window['package_id']}")

if __name__ == "__main__":
    test_list_permits()
    test_search_permit_availability()
    test_package_id_format()
    test_realistic_scenarios()