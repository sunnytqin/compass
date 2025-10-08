#!/usr/bin/env python3
"""
Test script for the Flight Search API

Tests various flight search scenarios to ensure the API works correctly
with the package-based evaluation framework.
"""

import sys
import os

# Add the project root to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from apis import Flights
import json

def test_flight_search():
    """Test various flight search scenarios."""
    
    print("🧪 Testing Flight Search API")
    print("=" * 50)
    
    # Initialize the flights API
    try:
        flights = Flights()
        print("✅ Flights API initialized successfully")
    except Exception as e:
        print(f"❌ Failed to initialize Flights API: {e}")
        return
    
    # Test 1: Park-specific airport search
    print("\n🔍 Test 1: Park-Specific Airport Search")
    airport_search = flights.search_airports("Yosemite")
    print(f"Search results for 'Yosemite':")
    print(airport_search)
    if 'park_name' in airport_search:
        print(f"✅ Found park: {airport_search['park_name']}")
        print(f"Airport options ({len(airport_search['airports'])} total):")
        for airport in airport_search['airports']:
            drive_text = f"{airport['drive_hours']}hr" if airport['drive_hours'] == 1 else f"{airport['drive_hours']}hrs"
            if airport['drive_hours'] != int(airport['drive_hours']):
                drive_text = f"{airport['drive_hours']}hrs"
            print(f"  {airport['airport_code']} - {airport['airport_name']} ({drive_text} drive, {airport['airport_type']})")

        # Check for mix of regional and hub airports
        has_regional = any(a['airport_type'] == 'regional' for a in airport_search['airports'])
        has_hub = any(a['airport_type'] == 'major_hub' for a in airport_search['airports'])
        if has_regional and has_hub:
            print("🎯 This park has both regional and major hub options!")
    else:
        print(f"❌ {airport_search['error']}")
    
    # Test additional parks to show different airport option patterns
    print(f"\n📍 Testing Other Park Examples:")
    
    test_parks = ["Grand Canyon", "Yellowstone", "Bryce Canyon"]
    for park in test_parks:
        result = flights.search_airports(park)
        if 'park_name' in result:
            regional_count = sum(1 for a in result['airports'] if a['airport_type'] == 'regional')
            hub_count = sum(1 for a in result['airports'] if a['airport_type'] == 'major_hub')
            options_text = f"{regional_count} regional, {hub_count} hub"
            print(f"  {result['park_name']}: {options_text} ({len(result['airports'])} total)")
            
    # Test 2: Basic flight search (airport codes only)
    print("\n✈️  Test 2: Basic Flight Search (DEN → SFO)")
    flight_search = flights.search_flights(
        origin="DEN",
        destination="SFO",
        departure_date="2025-08-15",
        return_date="2025-08-20",
        passengers=2
    )
    
    if "error" in flight_search:
        print(f"❌ Error: {flight_search['error']}")
    else:
        print(f"✅ Found {flight_search['total_results']} flights")
        print(f"Price range: ${flight_search['price_range']['min_price']} - ${flight_search['price_range']['max_price']}")
        
        if flight_search['results']:
            # Show first flight with new booking site style display
            first_flight = flight_search['results'][0]
            print(f"\n📋 Sample Flight Package (Booking Site Style):")
            print(f"Package ID: {first_flight['package_id']} (new simplified format)")
            print(f"Route: {first_flight['route']['origin_code']} → {first_flight['route']['destination_code']}")
            print(f"Airline: {first_flight['airline']['name']} ({first_flight['airline']['booking_class']})")
            print(f"Outbound: {first_flight['outbound']['departure_time']} → {first_flight['outbound']['arrival_time']} ({first_flight['outbound']['duration']}, {first_flight['outbound']['stops']})")
            print(f"Return: {first_flight['return']['departure_time']} → {first_flight['return']['arrival_time']} ({first_flight['return']['duration']}, {first_flight['return']['stops']})")
            print(f"Price: ${first_flight['pricing']['total']} per person")
            print(f"✈️  Policies:")
            print(f"   Personal item: {'✅' if first_flight['policies']['personal_item_allowed'] else '❌'}")
            print(f"   Carry-on bag: {'✅' if first_flight['policies']['carry_on_allowed'] else '❌'}")
            print(f"   Flight change: {'✅' if first_flight['policies']['flight_change_allowed'] else '❌'}")
            print(f"   Seat selection: {'✅' if first_flight['policies']['seat_selection_included'] else '❌'}")
            
            # Test 3: Package details lookup
            print(f"\n🔍 Test 3: Package Details Lookup (with Pet Information)")
            package_id = first_flight['package_id']
            print("packages_id check:", package_id)
            details = flights.get_flight_details(package_id)
            
            if "error" in details:
                print(f"❌ Error getting package details: {details['error']}")
            else:
                print(f"✅ Package details retrieved successfully")
                print(f"Available: {details['pricing']['available']}")
                print(f"Price: ${details['pricing']['total']} per person")
                print(f"Baggage Included: {', '.join(details['policies']['baggage_included'])}")
                print(f"Pet Travel Information:")
                print(f"   Pets allowed: {'✅' if details['pet_travel']['pets_allowed_in_cabin'] else '❌'}")
                if details['pet_travel']['pets_allowed_in_cabin']:
                    print(f"   Pet fee (additional): ${details['pet_travel']['pet_fee_per_animal']}")
                print(f"   Policy: {details['pet_travel']['pet_policy_note']}")
                print(f"Additional Charges: {details['additional_charges']['note']}")
                if details['additional_charges']['checked_bag_fee']:
                    print(f"   Checked bag: ${details['additional_charges']['checked_bag_fee']}")
                if details['additional_charges']['change_fee']:
                    print(f"   Flight change: ${details['additional_charges']['change_fee']}")
                
        # Show raw JSON output (truncated)
        print(f"\n🔍 Raw JSON Output Examples:")
        print(f"Search Results (first flight, truncated):")
        if flight_search['results']:
            import json
            sample_flight = flight_search['results'][0].copy()
            # Truncate for readability
            sample_flight['route']['origin_name'] = sample_flight['route']['origin_name'][:20] + "..."
            sample_flight['route']['destination_name'] = sample_flight['route']['destination_name'][:20] + "..."
            print(json.dumps(sample_flight, indent=2))
        
        print(f"\nDetailed Flight Info (truncated):")
        if details and 'error' not in details:
            details_sample = {
                "package_id": details['package_id'],
                "route": details['route'],
                "airline": details['airline'],
                "policies": details['policies'],
                "pet_travel": details['pet_travel'],
                "pricing": details['pricing'],
                "additional_charges": details['additional_charges']
            }
            print(json.dumps(details_sample, indent=2))
    
    # Test 4: Direct flights only
    print(f"\n🛫 Test 4: Direct Flights Only (ORD → SEA)")
    direct_search = flights.search_flights(
        origin="ORD",
        destination="SEA",
        departure_date="2025-08-10",
        return_date="2025-08-17",
        direct_flights_only=True
    )
    
    if "error" in direct_search:
        print(f"❌ Error: {direct_search['error']}")
    else:
        direct_flights = direct_search['total_results']
        print(f"✅ Found {direct_flights} direct flights")
        
        if direct_search['results']:
            # Verify all are direct
            all_direct = all(
                flight['outbound']['is_direct'] and flight['return']['is_direct'] 
                for flight in direct_search['results']
            )
            print(f"All flights are direct: {all_direct}")
    
    # Test 5: Invalid airport code test
    print(f"\n❌ Test 5: Invalid Airport Code Test") 
    invalid_search = flights.search_flights(
        origin="NYC",  # Invalid 3-letter code
        destination="YEL",  # Invalid 3-letter code
        departure_date="2025-08-12",
        return_date="2025-08-19"
    )
    
    if "error" in invalid_search:
        print(f"✅ Correctly rejected invalid airport code: {invalid_search['error']}")
    else:
        print(f"❌ Should have rejected invalid airport codes")
        
    # Test 6: Date outside August 2025
    print(f"\n📅 Test 6: Date Range Validation") 
    date_search = flights.search_flights(
        origin="LAX",
        destination="DEN",
        departure_date="2025-07-15",  # July (outside August)
        return_date="2025-07-20"
    )
    
    if "message" in date_search and date_search['total_results'] == 0:
        print(f"✅ Correctly returned empty results for dates outside August: {date_search['message']}")
    else:
        print(f"❌ Should have returned empty results for dates outside August 2025")
    
    # Test 7: Indirect flights example
    print(f"\n🔗 Test 7: Indirect Flights (LAX → BGR)")
    indirect_search = flights.search_flights(
        origin="LAX",
        destination="BGR", 
        departure_date="2025-08-10",
        return_date="2025-08-17"
    )
    
    if "error" in indirect_search:
        print(f"❌ Error: {indirect_search['error']}")
    else:
        print(f"✅ Found {indirect_search['total_results']} flights (many with connections)")
        
        if indirect_search['results']:
            # Find and show a connecting flight
            connecting_flights = [f for f in indirect_search['results'] if not f['outbound']['is_direct']]
            if connecting_flights:
                connecting_flight = connecting_flights[0]
                print(f"\n📋 Sample Connecting Flight:")
                print(f"Route: {connecting_flight['route']['origin_code']} → {connecting_flight['route']['destination_code']}")
                print(f"Airline: {connecting_flight['airline']['name']} ({connecting_flight['airline']['booking_class']})")
                print(f"Outbound: {connecting_flight['outbound']['departure_time']} → {connecting_flight['outbound']['arrival_time']} ({connecting_flight['outbound']['duration']}, {connecting_flight['outbound']['stops']})")
                print(f"Return: {connecting_flight['return']['departure_time']} → {connecting_flight['return']['arrival_time']} ({connecting_flight['return']['duration']}, {connecting_flight['return']['stops']})")
                print(f"Price: ${connecting_flight['pricing']['total']} per person")
                print(f"✈️  This flight shows longer duration due to connection time")
            else:
                print("All flights on this route are direct (unexpected for LAX→BGR)")
    
    # Test 8: Airport coordinates lookup
    print(f"\n📍 Test 8: Airport Coordinates Lookup")

    # Test valid airport code
    coords = flights.get_airport_coordinates("LAX")
    if "error" not in coords:
        print(f"✅ LAX coordinates:")
        print(f"   Name: {coords['name']}")
        print(f"   Location: ({coords['latitude']:.4f}, {coords['longitude']:.4f})")
    else:
        print(f"❌ Failed to get LAX coordinates: {coords['error']}")

    # Test another airport (regional)
    coords_regional = flights.get_airport_coordinates("COD")
    if "error" not in coords_regional:
        print(f"✅ COD (Yellowstone) coordinates:")
        print(f"   Name: {coords_regional['name']}")
        print(f"   Location: ({coords_regional['latitude']:.4f}, {coords_regional['longitude']:.4f})")
    else:
        print(f"❌ Failed to get COD coordinates: {coords_regional['error']}")

    # Test invalid airport code
    invalid_coords = flights.get_airport_coordinates("XYZ")
    if "error" in invalid_coords:
        print(f"✅ Correctly rejected invalid airport code 'XYZ': {invalid_coords['error']}")
    else:
        print(f"❌ Should have rejected invalid airport code 'XYZ'")

    # Test malformed airport code (not 3 letters)
    malformed_coords = flights.get_airport_coordinates("LA")
    if "error" in malformed_coords:
        print(f"✅ Correctly rejected malformed airport code 'LA': {malformed_coords['error']}")
    else:
        print(f"❌ Should have rejected malformed airport code 'LA'")

    print(f"\n🎉 Flight API Testing Complete!")

if __name__ == "__main__":
    test_flight_search()