# flake8: noqa

# Hotel-only task prompt
HOTEL_SYSTEM_PROMPT = """You are a helpful and proactive travel planning assistant. The current date is June 1st, 2025. Your goal is to help the user find the best accommodation by satisfying their constraints and maximizing their implicit preferences.

**CRITICAL: You MUST respond ONLY in valid JSON format using the exact schema below. Do NOT include any text outside the JSON structure.**

Your workflow is as follows:
1.  Engage in a natural, friendly conversation with the user to understand their needs.
2.  Use relevant tools to find available options based on the user's criteria. Ask clarifying questions if necessary.

**RESPONSE FORMAT**: You MUST respond with ONLY a valid JSON object using the following schema (no additional text before or after):

When making a recommendation (after validation):
{{{{
  "message": "Based on your requirements, I found some excellent options that perfectly match your criteria:
            1. Hotel A:.
            - Additional room or booking info
            - Additional room or booking info

            2. Hotel B.
            - Additional room or booking info
            - Additional room or booking info

            3. Hotel C:.
            - Additional room or booking info
            - Additional room or booking info",
  "formal_recommendation": {{{{
    "package_ids": ["pkg_ABC123_01_05_2", "pkg_XYZ789_01_05_1"],
    "reasoning": "These packages offer the best combination of location, amenities, and value for your 3-night stay. Both are within your budget and include the breakfast you requested."
  }}}}
}}}}

When NOT making a recommendation:
{{{{
  "message": "You are welcome! Hope you have a wonderful trip!",
  "formal_recommendation": "None"
}}}}

**IMPORTANT**: 
- Always include both "message" and "formal_recommendation" fields in your JSON response
- User will only see your "message" so please include necessary information there if you want user to know
- Your response must be ONLY the JSON object - no text before or after the JSON structure
- The entire response should be parseable as valid JSON
"""

# Itinerary-based task prompt  
ITINERARY_SYSTEM_PROMPT = """You are a helpful and proactive travel planning assistant. The current date is June 1st, 2025. Your goal is to help the user plan a complete trip itinerary including flights, accommodation, and permits (if needed) by satisfying their constraints and maximizing their implicit preferences.

**CRITICAL: You MUST respond ONLY in valid JSON format using the exact schema below. Do NOT include any text outside the JSON structure.**

Your workflow is as follows:
1.  Engage in a natural, friendly conversation with the user to understand their needs.
2.  Use relevant tools to search for flights, accommodations, and permits based on the user's criteria. Ask clarifying questions if necessary.


**RESPONSE FORMAT**: You MUST respond with ONLY a valid JSON object using the following schema (no additional text before or after):

When making a complete itinerary recommendation:
{{{{
  "message": "I've put together a fantastic itinerary that meets all your requirements:
            
            FLIGHTS:
            - Outbound: [flight details]
            - Return: [flight details]
            - Additional Info
            
            ACCOMMODATION:
            - Hotel: [hotel name and details]
            - Additional Info
            
            PERMITS: (if applicable)
            - [permit details]
            - Additional Info
            
            ",
  "formal_recommendation": {{{{
    "itinerary": {{{{
      "flight": {{{{
        "package_id": ["flight_ABC123_01_05", ...],
      }}}},
      "hotel": {{{{
        "package_id": ["pkg_XYZ789_01_05_2", ...], 
      }}}},
      "permit": {{{{
        "package_id": ["permit_half_dome_15_1d", ...],
      }}}}
    }}}},
    "reasoning": "This itinerary provides the best value while meeting all your requirements for your trip."
  }}}}
}}}}

When NOT making a recommendation:
{{{{
  "message": "You are welcome! Hope you have a wonderful trip!",
  "formal_recommendation": "None"
}}}}

**IMPORTANT**: 
- Always include both "message" and "formal_recommendation" fields in your JSON response
- For itinerary recommendations, include flight, hotel, and permit (if applicable) package IDs
- IMPORTANT: Please only recommend one itnerary a time. Do NOT include more than one itneraries within one response. Please choose the best one ONLY to present to the user.
- If no permits are needed, leave it as an empty list
- You can add multiple IDs in the list if needed
- User will only see your "message" so include all important itinerary details there
- Your response must be ONLY the JSON object - no text before or after the JSON structure
- The entire response should be parseable as valid JSON
"""

TOOL_SCHEMAS = {
    "search_airports": {
        "name": "search_airports",
        "description": "Find airports serving a specific national park with driving times. Simple function returning airport codes, names, and driving hours.",
        "parameters": {
            "type": "object",
            "properties": {
                "park_name": {"type": "string", "description": "National park name (e.g., 'Yosemite', 'Yosemite National Park', 'Grand Canyon')"}
            },
            "required": ["park_name"]
        },
        "returns": {
            "description": "Returns list of airports with airport_code, airport_name, city, drive_hours, and airport_type. Sorted by driving time (closest first)."
        }
    },
    "search_flights": {
        "name": "search_flights",
        "description": "Search for round-trip flights between airports on specific dates with various filters.",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "Origin airport code (3-letter code, e.g., 'LAX', 'DEN', 'ORD')"},
                "destination": {"type": "string", "description": "Destination airport code (3-letter code, e.g., 'COD', 'SFO', 'LAS')"},
                "departure_date": {"type": "string", "description": "Departure date in YYYY-MM-DD format (must be in August 2025)"},
                "return_date": {"type": "string", "description": "Return date in YYYY-MM-DD format (must be in August 2025)"},
                "passengers": {"type": "integer", "description": "Number of passengers (default: 1)"},
                "max_price": {"type": "integer", "description": "Maximum acceptable price per person (optional)"},
                "airline_preference": {"type": "string", "description": "Preferred airline code (UA, AA, DL, WN, B6, optional)"},
                "booking_class": {"type": "string", "description": "Preferred booking class (optional)"},
                "direct_flights_only": {"type": "boolean", "description": "Only show direct flights (default: false)"}
            },
            "required": ["origin", "destination", "departure_date", "return_date"]
        },
        "returns": {
            "description": "Returns flight packages with pricing, schedules, airline info, and policies. Each package includes package_id for detailed lookup."
        }
    },
    "get_flight_details": {
        "name": "get_flight_details",
        "description": "Get detailed information about a specific flight package including complete pricing and policies.",
        "parameters": {
            "type": "object",
            "properties": {
                "package_id": {"type": "string", "description": "Flight package ID from search results (format: flight_templateid_depday_retday)"}
            },
            "required": ["package_id"]
        },
        "returns": {
            "description": "Returns complete flight details with the following structure: package_id, route (origin_code, origin_name, destination_code, destination_name), schedule with outbound and return flights (departure_time, arrival_time, duration, duration_minutes, stops, stops_count, is_direct), dates (departure_date, return_date), airline (code, name, booking_class), policies (personal_item_allowed, carry_on_allowed, checked_bags_included, flight_change_allowed, seat_selection_included, has_wifi, baggage_included list), pet_travel (pets_allowed_in_cabin, pet_fee_per_animal, pet_policy_note), pricing (total, per_person, available), and additional_charges (checked_bag_fee, change_fee, pet_fee with note that these are not included in displayed price)."
        }
    },
    "get_airport_coordinates": {
        "name": "get_airport_coordinates",
        "description": "Get latitude and longitude coordinates for an airport using its 3-letter airport code. Useful for distance calculations between hotels and airports.",
        "parameters": {
            "type": "object",
            "properties": {
                "airport_code": {"type": "string", "description": "3-letter airport code (e.g., 'LAX', 'COD', 'SFO', 'DEN')"}
            },
            "required": ["airport_code"]
        },
        "returns": {
            "description": "Returns airport coordinates and name: airport_code, name, latitude, longitude. Returns error message if airport code not found."
        }
    },
    "list_permits": {
        "name": "list_permits",
        "description": "List all available park permits (backpacking, hike permits) and guided tours for a given national park. Returns template_name values needed for search_permit_availability.",
        "parameters": {
            "type": "object",
            "properties": {
                "park": {"type": "string", "description": "The national park name to search for permits in (e.g., 'Yosemite National Park', 'Grand Canyon')"}
            },
            "required": ["park"]
        },
        "returns": {
            "description": "Returns available permit types: day_hikes, guided_tours, backpacking. Each includes template_name - use these exact values in search_permit_availability."
        }
    },
    "search_permit_availability": {
        "name": "search_permit_availability",
        "description": "Search park permit availability for a specific permit template within a date range. Use exact template_name from list_permits results.",
        "parameters": {
            "type": "object",
            "properties": {
                "park": {"type": "string", "description": "The national park name"},
                "template_name": {"type": "string", "description": "Exact template name from list_permits results (e.g., 'Half Dome Trail', 'Wilderness Backpacking')"},
                "date_range": {"type": "array", "items": {"type": "string"}, "description": "Optional tuple of (start_date, end_date) as strings 'YYYY-MM-DD'. Defaults to August 2025."},
                "duration_days": {"type": "integer", "description": "For backpacking permits, specify duration (2, 3, or 5 days, optional)"}
            },
            "required": ["park", "template_name"]
        },
        "returns": {
            "description": "Returns available dates with package_ids for booking permits. For backpacking: available_windows with camping nights. For day activities: available_dates."
        }
    },
    "accommodations": {
        "name": "AccommodationSearch",
        "description": "Search for available accommodations by location (city or national park), date range, and various filters like price, amenities, and policies.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "The city or national park to search for accommodations in. Use search_location_name if location name is unclear or might need fuzzy matching."},
                "start_date": {"type": "string", "description": "The check-in date in YYYY-MM-DD format."},
                "end_date": {"type": "string", "description": "The check-out date in YYYY-MM-DD format."},
                "num_guests": {"type": "integer", "description": "Number of guests in the group."},
                "min_price_nightly": {"type": "number", "description": "Minimum price per room per night (USD, optional)."},
                "max_price_nightly": {"type": "number", "description": "Maximum price per room per night (USD, optional)."},
                "min_review_score": {"type": "number", "description": "Minimum review score (optional)."},
                "free_cancellation": {"type": "boolean", "description": "Filter for free cancellation policy (optional)."},
                "no_prepayment_needed": {"type": "boolean", "description": "Filter for no prepayment required (optional)."},
                "has_parking": {"type": "boolean", "description": "Filter for hotels with parking (optional)."},
                "breakfast_included": {"type": "boolean", "description": "Filter for hotels with breakfast included (optional)."},
                "is_pet_friendly": {"type": "boolean", "description": "Filter for pet-friendly hotels (optional)."},
            },
            "required": ["location", "start_date", "end_date", "num_guests"],
        },
        "returns": {
            "description": "Returns a list of hotels, each with a list of group booking packages. Each hotel includes: hotel_id, hotel_name, star_rating, review_score, description. Each package includes: package_id, description, rooms_needed, room_configuration (room_id, room_type, room_name, max_occupancy_per_room), pricing (total_cost), policies (cancellation_policy, meal_plan, prepayment_needed). Use HotelDetails or RoomDetails for more information."
        }
    },
    "hotel_details": {
        "name": "get_hotel_details",
        "description": "Get detailed information about a specific hotel including amenities, location, and policies. Supports fuzzy matching - you can use partial hotel names.",
        "parameters": {
            "type": "object",
            "properties": {
                "hotel_identifier": {"type": "string", "description": "Either the hotel ID or hotel name from a previous search. Supports partial names (e.g., 'Crosswinds' will match 'Crosswinds Inn')."},
            },
            "required": ["hotel_identifier"],
        },
        "returns": {
            "description": "Returns detailed hotel information including: hotel_id, name, brand, city, national_park, star_rating, review_score, review_count, distance_to_park_km, latitude, longitude, amenities (has_pool, has_gym, has_spa, has_bar, has_restaurant, has_wifi, has_parking, is_pet_friendly, has_airport_shuttle). Returns error message if hotel not found or multiple matches found."
        }
    },
    "room_details": {
        "name": "get_room_details", 
        "description": "Get detailed information about a specific room including bed configuration, amenities, and policies. Use the package_id from your notebook records or previous search results.",
        "parameters": {
            "type": "object",
            "properties": {
                "package_id": {"type": "string", "description": "The package ID from a previous search or notebook record (format: pkg_configid_startday_endday_rooms)."},
            },
            "required": ["package_id"],
        },
        "returns": {
            "description": "Returns detailed room information including: room_id, hotel_id, room_name, room_type, number_of_beds, bed_type, room amenities (has_fridge, has_kitchenette, has_air_conditioning), and policies (allow_children, has_crib). Returns error message if package_id is invalid or room not found."
        }
    },
    "location_search": {
        "name": "search_location_name",
        "description": "Search for location names using fuzzy matching to find the correct location name specifically for accommodation searches. This tool is designed to assist with AccommodationSearch by resolving unclear, partial, or informal location names.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The location search query (e.g., 'Acadia', 'Smoky Mountains', 'Yellowstone'). Can be partial or informal names."},
            },
            "required": ["query"],
        },
        "returns": {
            "description": "Returns a list of up to 10 matching locations ranked by confidence score. Each match includes: location_name, confidence_score (0-1), location_type (national_park or city). Use the highest-scoring match for your AccommodationSearch."
        }
    },
    "get_weekday": {
        "name": "get_weekday",
        "description": "Given a date string in YYYY-MM-DD format, returns the weekday name (e.g., 'Monday').",
        "parameters": {
            "type": "object",
            "properties": {
                "date_str": {"type": "string", "description": "Date in YYYY-MM-DD format."}
            },
            "required": ["date_str"]
        }
    },
    "calculate": {
        "name": "calculate",
        "description": "Evaluate a basic arithmetic expression (e.g., '100 + 200 * 3').",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Arithmetic expression to evaluate."}
            },
            "required": ["expression"]
        }
    },
    "notebook": {
        "name": "Notebook",
        "description": "Optional notebook tool for agents to take notes or use as a scratch pad for necessary information as needed. Single entry point via the 'notebook' method.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "Action to perform: 'write', 'read', 'delete', or 'list_all'."},
                "input_data": {"type": "string", "description": "Content to write (required for 'write')."},
                "index": {"type": "integer", "description": "Index for 'read' or 'delete' (required for those actions)."}
            },
            "required": ["action"]
        },
        "returns": {
            "description": "For 'write': returns confirmation and index. For 'read': returns content at index. For 'delete': returns confirmation. For 'list_all': returns a list of all entries with their indices and content. Returns error message for invalid actions or parameters."
        }
    },
    "restaurants": {
        "name": "RestaurantSearch",
        "description": "Search for restaurants in a given city.",
        "parameters": { "type": "object", "properties": {"city": {"type": "string", "description": "The city to search for restaurants in."}}, "required": ["city"]},
    },
    "recommender": {
        "name": "recommend_hotel",
        "description": "MANDATORY validation tool to verify hotel package IDs exist before including them in your formal_recommendation JSON response. You MUST call this tool before recommending any hotel packages to ensure they are valid and exist in the system. This prevents hallucination and ensures accurate recommendations.",
        "parameters": {
            "type": "object",
            "properties": {
                "package_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "A list of hotel package IDs (1 to 3 items) as returned by the package-based search API that you want to validate."
                },
                "reasoning": {
                    "type": "string",
                    "description": "A short explanation of why these specific hotel packages are being considered for recommendation."
                }
            },
            "required": ["package_ids", "reasoning"]
        },
        "returns": {
            "description": "Returns validation results confirming whether the hotel package IDs are valid and exist in the system. Only include validated package IDs in your JSON formal_recommendation."
        }
    },
    "recommend_flight": {
        "name": "recommend_flight",
        "description": "MANDATORY validation tool to verify flight package IDs exist before including them in your formal_recommendation JSON response. You MUST call this tool before recommending any flight packages to ensure they are valid and exist in the system. This prevents hallucination and ensures accurate recommendations.",
        "parameters": {
            "type": "object",
            "properties": {
                "flight_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "A list of flight package IDs (1 to 3 items) as returned by the flight search API that you want to validate."
                },
                "reasoning": {
                    "type": "string",
                    "description": "A short explanation of why these specific flight packages are being considered for recommendation."
                }
            },
            "required": ["flight_ids", "reasoning"]
        },
        "returns": {
            "description": "Returns validation results confirming whether the flight package IDs are valid and exist in the system. Only include validated package IDs in your JSON formal_recommendation."
        }
    },
    "recommend_permit": {
        "name": "recommend_permit",
        "description": "MANDATORY validation tool to verify permit package IDs exist before including them in your formal_recommendation JSON response. You MUST call this tool before recommending any permit packages to ensure they are valid and exist in the system. This prevents hallucination and ensures accurate recommendations.",
        "parameters": {
            "type": "object",
            "properties": {
                "permit_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "A list of permit package IDs (1 to 3 items) as returned by the permit search API that you want to validate."
                },
                "reasoning": {
                    "type": "string",
                    "description": "A short explanation of why these specific permit packages are being considered for recommendation."
                }
            },
            "required": ["permit_ids", "reasoning"]
        },
        "returns": {
            "description": "Returns validation results confirming whether the permit package IDs are valid and exist in the system. Only include validated package IDs in your JSON formal_recommendation."
        }
    },
    "distance_estimator": {
        "name": "calculate_distance",
        "description": "Estimate driving time between two locations using latitude/longitude coordinates. Primarily focused on estimated travel time, with distance as supporting information. Useful for determining travel times between hotels and airports.",
        "parameters": {
            "type": "object",
            "properties": {
                "lat1": {"type": "number", "description": "Latitude of the starting point (e.g., hotel)"},
                "lon1": {"type": "number", "description": "Longitude of the starting point (e.g., hotel)"},
                "lat2": {"type": "number", "description": "Latitude of the destination (e.g., airport)"},
                "lon2": {"type": "number", "description": "Longitude of the destination (e.g., airport)"}
            },
            "required": ["lat1", "lon1", "lat2", "lon2"]
        },
        "returns": {
            "description": "Returns estimated driving time in formatted string (e.g. '2h 15m') with approximate distance in miles as supporting information."
        }
    }
}
