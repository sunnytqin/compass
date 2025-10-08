import sqlite3
import os
import json
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import difflib

def format_duration(minutes: int) -> str:
    """Format duration from minutes to '2hrs45mins' format."""
    hours = minutes // 60
    mins = minutes % 60
    if hours == 0:
        return f"{mins}mins"
    elif mins == 0:
        return f"{hours}hrs"
    else:
        return f"{hours}hrs{mins:02d}mins"

def format_stops(stops: int) -> str:
    """Format number of stops for display."""
    if stops == 0:
        return "direct"
    elif stops == 1:
        return "1 stop"
    else:
        return f"{stops} stops"

def parse_baggage_policy(baggage_json: str) -> Dict[str, bool]:
    """Parse baggage JSON into boolean flags for front page display."""
    try:
        baggage_list = json.loads(baggage_json)
        return {
            "personal_item_allowed": "personal" in baggage_list,
            "carry_on_allowed": "carry_on" in baggage_list
        }
    except:
        return {
            "personal_item_allowed": False,
            "carry_on_allowed": False
        }

def format_baggage_policy(baggage_json: str) -> List[str]:
    """Format baggage JSON into human-readable strings."""
    try:
        baggage_list = json.loads(baggage_json)
        formatted = []
        
        if "personal" in baggage_list:
            formatted.append("1 Personal Item")
        if "carry_on" in baggage_list:
            formatted.append("1 Carry-on Item")
        if "checked_1" in baggage_list:
            formatted.append("1 Checked Bag")
        if "checked_2" in baggage_list:
            formatted.append("2 Checked Bags")
            
        return formatted if formatted else ["No baggage included"]
    except:
        return ["No baggage included"]

class Flights:
    """A class to handle flight search and booking queries."""

    def __init__(self, db_path="api_data/flights/flights.sqlite"):
        """Initializes the tool, pointing to the SQLite database."""
        project_root = os.path.join(os.path.dirname(__file__), '..', '..', '..')
        self.db_path = os.path.join(project_root, db_path)
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database not found at {self.db_path}. Please run 'api_data/flights/create_flight_database.py' first.")
        
        # Airport codes (static data from database)
        self.origin_airports = ["LAX", "DEN", "ORD", "JFK", "DFW"]
        
        self.destination_airports = [
            "COD", "SFO", "LAS", "PHX", "FCA", "CNY", "LEX", "BGR", 
            "SEA", "CDC", "JAC", "FAT", "TYS", "DCA", "MIA", "HNL",
            "DEN", "LAX"  # These also serve as destinations for national parks
        ]
        
        # Park-to-airport mapping with realistic driving times (4-hour cutoff)
        self.park_airports = {
            "Yosemite National Park": [
                {"code": "FAT", "name": "Fresno Yosemite International Airport", "city": "Fresno", "drive_hours": 1.5, "type": "regional"},
                {"code": "SFO", "name": "San Francisco International Airport", "city": "San Francisco", "drive_hours": 4.0, "type": "major_hub"}
            ],
            "Joshua Tree National Park": [
                {"code": "LAX", "name": "Los Angeles International Airport", "city": "Los Angeles", "drive_hours": 2.5, "type": "major_hub"}
            ],
            "Rocky Mountain National Park": [
                {"code": "DEN", "name": "Denver International Airport", "city": "Denver", "drive_hours": 2.0, "type": "major_hub"}
            ],
            "Yellowstone National Park": [
                {"code": "COD", "name": "Yellowstone Regional Airport", "city": "Cody", "drive_hours": 1.0, "type": "regional"}
            ],
            "Zion National Park": [
                {"code": "LAS", "name": "Harry Reid International Airport", "city": "Las Vegas", "drive_hours": 2.5, "type": "major_hub"}
            ],
            "Death Valley National Park": [
                {"code": "LAS", "name": "Harry Reid International Airport", "city": "Las Vegas", "drive_hours": 2.0, "type": "major_hub"}
            ],
            "Grand Canyon National Park": [
                {"code": "PHX", "name": "Phoenix Sky Harbor International Airport", "city": "Phoenix", "drive_hours": 3.5, "type": "major_hub"},
                {"code": "LAS", "name": "Harry Reid International Airport", "city": "Las Vegas", "drive_hours": 4.0, "type": "major_hub"}
            ],
            "Glacier National Park": [
                {"code": "FCA", "name": "Glacier Park International Airport", "city": "Kalispell", "drive_hours": 0.5, "type": "regional"}
            ],
            "Arches National Park": [
                {"code": "CNY", "name": "Canyonlands Field Airport", "city": "Moab", "drive_hours": 0.5, "type": "regional"}
            ],
            "Mammoth Cave National Park": [
                {"code": "LEX", "name": "Blue Grass Airport", "city": "Lexington", "drive_hours": 2.0, "type": "regional"}
            ],
            "Acadia National Park": [
                {"code": "BGR", "name": "Bangor International Airport", "city": "Bangor", "drive_hours": 1.5, "type": "regional"}
            ],
            "Olympic National Park": [
                {"code": "SEA", "name": "Seattle-Tacoma International Airport", "city": "Seattle", "drive_hours": 2.5, "type": "major_hub"}
            ],
            "Mount Rainier National Park": [
                {"code": "SEA", "name": "Seattle-Tacoma International Airport", "city": "Seattle", "drive_hours": 2.0, "type": "major_hub"}
            ],
            "Bryce Canyon National Park": [
                {"code": "CDC", "name": "Cedar City Regional Airport", "city": "Cedar City", "drive_hours": 1.5, "type": "regional"},
                {"code": "LAS", "name": "Harry Reid International Airport", "city": "Las Vegas", "drive_hours": 4.0, "type": "major_hub"}
            ],
            "Grand Teton National Park": [
                {"code": "JAC", "name": "Jackson Hole Airport", "city": "Jackson", "drive_hours": 0.5, "type": "regional"}
            ],
            "Sequoia National Park": [
                {"code": "FAT", "name": "Fresno Yosemite International Airport", "city": "Fresno", "drive_hours": 1.5, "type": "regional"}
            ],
            "Great Smoky Mountains National Park": [
                {"code": "TYS", "name": "McGhee Tyson Airport", "city": "Knoxville", "drive_hours": 1.0, "type": "regional"}
            ],
            "Shenandoah National Park": [
                {"code": "DCA", "name": "Ronald Reagan Washington National Airport", "city": "Washington", "drive_hours": 2.0, "type": "major_hub"}
            ],
            "Everglades National Park": [
                {"code": "MIA", "name": "Miami International Airport", "city": "Miami", "drive_hours": 1.5, "type": "major_hub"}
            ],
            "Hawaii Volcanoes National Park": [
                {"code": "HNL", "name": "Daniel K. Inouye International Airport", "city": "Honolulu", "drive_hours": 5.0, "type": "major_hub"}
            ]
        }
        
        # Airport coordinates for distance calculations
        self.airport_coordinates = {
            # Major origin hubs
            "LAX": {"lat": 33.9422, "lon": -118.4036, "name": "Los Angeles International Airport"},
            "DEN": {"lat": 39.8563, "lon": -104.6764, "name": "Denver International Airport"},
            "ORD": {"lat": 41.9803, "lon": -87.9090, "name": "Chicago O'Hare International Airport"},
            "JFK": {"lat": 40.6446, "lon": -73.7797, "name": "John F. Kennedy International Airport"},
            "DFW": {"lat": 32.8981, "lon": -97.0337, "name": "Dallas/Fort Worth International Airport"},
            
            # National park destination airports
            "COD": {"lat": 44.5171, "lon": -109.0227, "name": "Yellowstone Regional Airport"},
            "SFO": {"lat": 37.6191, "lon": -122.3816, "name": "San Francisco International Airport"},
            "LAS": {"lat": 36.0831, "lon": -115.1482, "name": "Harry Reid International Airport"},
            "PHX": {"lat": 33.4352, "lon": -112.0101, "name": "Phoenix Sky Harbor International Airport"},
            "FCA": {"lat": 48.3068, "lon": -114.2521, "name": "Glacier Park International Airport"},
            "CNY": {"lat": 38.7613, "lon": -109.7449, "name": "Canyonlands Field Airport"},
            "LEX": {"lat": 38.0374, "lon": -84.6034, "name": "Blue Grass Airport"},
            "BGR": {"lat": 44.8080, "lon": -68.8166, "name": "Bangor International Airport"},
            "SEA": {"lat": 47.4484, "lon": -122.3086, "name": "Seattle-Tacoma International Airport"},
            "CDC": {"lat": 37.6956, "lon": -113.0988, "name": "Cedar City Regional Airport"},
            "JAC": {"lat": 43.6088, "lon": -110.7376, "name": "Jackson Hole Airport"},
            "FAT": {"lat": 36.7782, "lon": -119.7165, "name": "Fresno Yosemite International Airport"},
            "TYS": {"lat": 35.8065, "lon": -83.9982, "name": "McGhee Tyson Airport"},
            "DCA": {"lat": 38.8501, "lon": -77.0392, "name": "Ronald Reagan Washington National Airport"},
            "MIA": {"lat": 25.7923, "lon": -80.2823, "name": "Miami International Airport"},
            "HNL": {"lat": 21.3187, "lon": -157.9254, "name": "Daniel K. Inouye International Airport"}
        }
        
        # Create a flattened list of all airport codes for validation
        self.all_airports = []
        for airports in self.park_airports.values():
            for airport in airports:
                if airport["code"] not in self.all_airports:
                    self.all_airports.append(airport["code"])
        
        # Add the origin airports that might not serve parks directly
        for code in self.origin_airports:
            if code not in self.all_airports:
                self.all_airports.append(code)

    def _calculate_airport_matches(self, query: str, min_confidence: float = 0.3, max_results: int = 10) -> List[Dict]:
        """
        Calculate fuzzy airport matches with confidence scores.
        
        Args:
            query: The location/airport search query
            min_confidence: Minimum confidence threshold for matches
            max_results: Maximum number of results to return
            
        Returns:
            List of matches with airport_code, airport_name, city, confidence_score
        """
        if not query or not query.strip():
            return []
        
        query_lower = query.strip().lower()
        results = []
        
        for airport_code, info in self.airport_info.items():
            # Check matches against airport code, name, city, and parks
            search_strings = [
                airport_code.lower(),
                info["name"].lower(), 
                info["city"].lower()
            ] + [park.lower() for park in info.get("parks", [])]
            
            best_confidence = 0.0
            
            for search_str in search_strings:
                # Calculate similarity
                seq_similarity = difflib.SequenceMatcher(None, query_lower, search_str).ratio()
                
                # Boost for substring matches
                if query_lower in search_str or search_str in query_lower:
                    substring_bonus = 0.3
                else:
                    substring_bonus = 0.0
                
                # Boost for word matches
                query_words = query_lower.split()
                search_words = search_str.split()
                word_matches = sum(1 for word in query_words if any(word in search_word for search_word in search_words))
                word_bonus = (word_matches / len(query_words)) * 0.4 if query_words else 0
                
                confidence = seq_similarity + substring_bonus + word_bonus
                confidence = min(confidence, 1.0)
                
                if confidence > best_confidence:
                    best_confidence = confidence
            
            if best_confidence >= min_confidence:
                results.append({
                    "airport_code": airport_code,
                    "airport_name": info["name"],
                    "city": info["city"],
                    "national_parks": info.get("parks", []),
                    "confidence_score": round(best_confidence, 3)
                })
        
        # Sort by confidence and limit results
        results.sort(key=lambda x: x["confidence_score"], reverse=True)
        return results[:max_results]

    def search_airports(self, park_name: str) -> Dict:
        """
        Search for airports serving a specific national park with driving times.
        
        Args:
            park_name: National park name (e.g., "Yosemite", "Yosemite National Park")
            
        Returns:
            Dictionary with airport options and driving information
        """
        
        # Normalize park name for fuzzy matching
        park_name_lower = park_name.lower().strip()
        
        # Try exact match first
        exact_match = None
        for park in self.park_airports.keys():
            if park_name_lower == park.lower():
                exact_match = park
                break
        
        # If no exact match, try fuzzy matching
        if not exact_match:
            best_match = None
            best_score = 0
            
            for park in self.park_airports.keys():
                park_lower = park.lower()
                
                # Check for substring matches
                if park_name_lower in park_lower or any(word in park_lower for word in park_name_lower.split()):
                    # Calculate simple similarity score
                    common_words = set(park_name_lower.split()) & set(park_lower.split())
                    score = len(common_words) / max(len(park_name_lower.split()), len(park_lower.split()))
                    
                    if score > best_score:
                        best_score = score
                        best_match = park
            
            if best_match and best_score > 0.3:  # Minimum confidence threshold
                exact_match = best_match
        
        if not exact_match:
            return {
                "query": park_name,
                "park_found": False,
                "error": f"No national park found matching '{park_name}'",
                "available_parks": list(self.park_airports.keys())
            }
        
        # Get airport options for the matched park
        airports = self.park_airports[exact_match]
        
        # Sort by driving time (closest first)
        sorted_airports = sorted(airports, key=lambda x: x["drive_hours"])
        
        # Simplify airport information to just the essentials
        simple_airports = []
        for airport in sorted_airports:
            simple_airports.append({
                "airport_code": airport["code"],
                "airport_name": airport["name"], 
                "city": airport["city"],
                "drive_hours": airport["drive_hours"],
                "airport_type": airport["type"]
            })
        
        return {
            "park_name": exact_match,
            "airports": simple_airports
        }

    def _find_best_airport_match(self, query: str) -> Optional[str]:
        """Find the best airport code match for a query."""
        matches = self._calculate_airport_matches(query, min_confidence=0.5, max_results=1)
        return matches[0]["airport_code"] if matches else None
    
    def get_airport_coordinates(self, airport_code: str) -> Dict:
        """
        Get coordinates (latitude/longitude) for an airport by its 3-letter code.
        
        Args:
            airport_code: 3-letter airport code (e.g., 'LAX', 'COD', 'SFO')
            
        Returns:
            Dictionary with airport coordinates and name, or error message
        """
        if not airport_code or len(airport_code.strip()) != 3:
            return {"error": "Airport code must be a valid 3-letter code"}
        
        airport_code = airport_code.strip().upper()
        
        if airport_code not in self.airport_coordinates:
            return {
                "error": f"Airport code '{airport_code}' not found",
                "available_airports": list(self.airport_coordinates.keys())
            }
        
        airport_info = self.airport_coordinates[airport_code]
        return {
            "airport_code": airport_code,
            "name": airport_info["name"],
            "latitude": airport_info["lat"],
            "longitude": airport_info["lon"]
        }

    def search_flights(
        self,
        origin: str,
        destination: str, 
        departure_date: str,
        return_date: str,
        passengers: int = 1,
        max_price: Optional[int] = None,
        airline_preference: Optional[str] = None,
        booking_class: Optional[str] = None,
        direct_flights_only: bool = False
    ) -> Dict:
        """
        Search for flights based on criteria.
        
        Args:
            origin: Origin airport code (3-letter code only)
            destination: Destination airport code (3-letter code only)
            departure_date: Departure date in YYYY-MM-DD format
            return_date: Return date in YYYY-MM-DD format
            passengers: Number of passengers (default: 1)
            max_price: Maximum acceptable price per person
            airline_preference: Preferred airline code (UA, AA, DL, WN, B6)
            booking_class: Preferred booking class
            direct_flights_only: Only show direct flights (no connections)
            
        Returns:
            Dictionary with flight packages and metadata
        """
        
        # Validate airport codes (must be 3-letter codes)
        if not origin or len(origin.strip()) != 3:
            return {"error": "Origin must be a valid 3-letter airport code"}
        
        if not destination or len(destination.strip()) != 3:
            return {"error": "Destination must be a valid 3-letter airport code"}
        
        origin_code = origin.strip().upper()
        dest_code = destination.strip().upper()
        
        # Check if airport codes exist in our system
        if origin_code not in self.all_airports:
            return {"error": f"Airport code '{origin_code}' not supported"}
        
        if dest_code not in self.all_airports:
            return {"error": f"Airport code '{dest_code}' not supported"}
        
        if origin_code == dest_code:
            return {"error": "Origin and destination cannot be the same"}
        
        # Validate dates and ensure they're in August 2025
        try:
            dep_date = datetime.strptime(departure_date, "%Y-%m-%d")
            ret_date = datetime.strptime(return_date, "%Y-%m-%d")
        except ValueError:
            return {"error": "Invalid date format. Please use YYYY-MM-DD"}
        
        # Check if dates are in August 2025
        if dep_date.year != 2025 or dep_date.month != 8:
            return {"results": [], "total_results": 0, "message": "No flights available outside August 2025"}
        
        if ret_date.year != 2025 or ret_date.month != 8:
            return {"results": [], "total_results": 0, "message": "No flights available outside August 2025"}
        
        if ret_date <= dep_date:
            return {"error": "Return date must be after departure date"}
        
        # Build SQL query
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Base query joining templates and pricing (departure-date-only pricing)
        query = """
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
            p.departure_date,
            p.base_price,
            p.pet_fee,
            p.checked_bag_fee,
            p.change_fee,
            p.available
        FROM flight_templates t
        JOIN flight_daily_pricing p ON t.template_id = p.template_id
        WHERE t.origin_code = ? 
          AND t.destination_code = ?
          AND p.departure_date = ?
          AND p.available = 1
        """
        
        params = [origin_code, dest_code, departure_date]
        
        # Add filters
        if max_price:
            query += " AND p.base_price <= ?"
            params.append(max_price)
        
        if airline_preference:
            query += " AND t.airline_code = ?"
            params.append(airline_preference.upper())
        
        if booking_class:
            query += " AND LOWER(t.booking_class) LIKE ?"
            params.append(f"%{booking_class.lower()}%")
        
        if direct_flights_only:
            query += " AND t.outbound_stops = 0 AND t.return_stops = 0"
        
        query += " ORDER BY p.base_price ASC"
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        
        # Generate flight packages (dynamically insert return_date)
        packages = []
        for row in results:
            # Calculate total price (no pet fees on front page)
            base_price = row[23]  # p.base_price per person
            total_price = base_price * passengers
            
            # Generate simplified package ID with zero-padded date integers
            template_id = row[0]  # t.template_id
            dep_day = dep_date.day
            ret_day = ret_date.day
            package_id = f"flight_{template_id}_{dep_day:02d}_{ret_day:02d}_{passengers}"
            
            # Parse baggage policy for front page display
            baggage_policy = parse_baggage_policy(row[20])  # t.baggage_included
            
            package = {
                "package_id": package_id,
                "route": {
                    "origin_code": row[1],
                    "origin_name": row[2],
                    "destination_code": row[3], 
                    "destination_name": row[4]
                },
                "outbound": {
                    "departure_time": row[6],
                    "arrival_time": row[7],
                    "duration": format_duration(row[10]),  # Formatted duration
                    "duration_minutes": row[10],
                    "stops": format_stops(row[12]),  # Formatted stops
                    "stops_count": row[12],
                    "is_direct": row[12] == 0
                },
                "return": {
                    "departure_time": row[8],
                    "arrival_time": row[9], 
                    "duration": format_duration(row[11]),  # Formatted duration
                    "duration_minutes": row[11],
                    "stops": format_stops(row[13]),  # Formatted stops
                    "stops_count": row[13],
                    "is_direct": row[13] == 0
                },
                "dates": {
                    "departure_date": departure_date,
                    "return_date": return_date
                },
                "airline": {
                    "code": row[14],
                    "name": row[15],
                    "booking_class": row[16]
                },
                # Front page display fields
                "policies": {
                    "personal_item_allowed": baggage_policy["personal_item_allowed"],
                    "carry_on_allowed": baggage_policy["carry_on_allowed"],
                    "flight_change_allowed": bool(row[18]),  # t.changeable
                    "seat_selection_included": bool(row[21])  # t.seat_selection_included
                },
                "pricing": {
                    "total": total_price,
                    "per_person": base_price
                }
            }
            
            packages.append(package)
        
        return {
            "search_criteria": {
                "origin": origin_code,
                "destination": dest_code,
                "departure_date": departure_date,
                "return_date": return_date,
                "passengers": passengers,
                "filters": {
                    "max_price": max_price,
                    "airline_preference": airline_preference,
                    "booking_class": booking_class,
                    "direct_flights_only": direct_flights_only
                }
            },
            "results": packages,
            "total_results": len(packages),
            "price_range": {
                "min_price": min(p["pricing"]["total"] for p in packages) if packages else 0,
                "max_price": max(p["pricing"]["total"] for p in packages) if packages else 0
            }
        }

    def get_flight_details(self, package_id: str) -> Dict:
        """
        Get detailed information about a specific flight package.
        
        Args:
            package_id: The flight package ID
            
        Returns:
            Detailed flight package information
        """
        
        # Parse package ID to extract template_id, dates, and passengers
        # New format: flight_UA0101_E_15_20_2 (flight_templateid_depday_retday_passengers)
        if not package_id.startswith("flight_"):
            return {"error": "Invalid package ID format"}
        
        parts = package_id[7:].split("_")  # Remove "flight_" prefix
        if len(parts) < 4:
            return {"error": "Invalid package ID format"}
        
        # Last three parts are day integers and passenger count
        try:
            dep_day = int(parts[-3])  # 15
            ret_day = int(parts[-2])  # 20
            passengers = int(parts[-1])  # 2
        except ValueError:
            return {"error": "Invalid date/passenger format in package ID"}
        
        # Convert to full dates (August 2025)
        try:
            dep_formatted = f"2025-08-{dep_day:02d}"
            ret_formatted = f"2025-08-{ret_day:02d}"
        except ValueError:
            return {"error": "Invalid date values in package ID"}
        
        # Template ID is everything except the last three parts
        template_id = "_".join(parts[:-3])
        
        # Query database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT 
            t.*,
            p.base_price,
            p.pet_fee,
            p.checked_bag_fee,
            p.change_fee,
            p.available
        FROM flight_templates t
        JOIN flight_daily_pricing p ON t.template_id = p.template_id
        WHERE t.template_id = ?
          AND p.departure_date = ?
        """, (template_id, dep_formatted))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return {"error": f"Flight package not found: {package_id}"}
        
        # Parse detailed baggage policy
        baggage_policy = parse_baggage_policy(result[20])  # t.baggage_included
        
        # Build detailed response with complete information
        return {
            "package_id": package_id,
            "route": {
                "origin_code": result[1],
                "origin_name": result[2],
                "destination_code": result[3],
                "destination_name": result[4]
            },
            "schedule": {
                "outbound": {
                    "departure_time": result[6],
                    "arrival_time": result[7],
                    "duration": format_duration(result[10]),  # Formatted duration
                    "duration_minutes": result[10],
                    "stops": format_stops(result[12]),  # Formatted stops
                    "stops_count": result[12],
                    "is_direct": result[12] == 0
                },
                "return": {
                    "departure_time": result[8], 
                    "arrival_time": result[9],
                    "duration": format_duration(result[11]),  # Formatted duration
                    "duration_minutes": result[11],
                    "stops": format_stops(result[13]),  # Formatted stops  
                    "stops_count": result[13],
                    "is_direct": result[13] == 0
                }
            },
            "dates": {
                "departure_date": dep_formatted,
                "return_date": ret_formatted
            },
            "airline": {
                "code": result[14],
                "name": result[15],
                "booking_class": result[16]
            },
            # Complete policies including pet information
            "policies": {
                "personal_item_allowed": baggage_policy["personal_item_allowed"],
                "carry_on_allowed": baggage_policy["carry_on_allowed"],
                "checked_bags_included": "checked_1" in json.loads(result[20] or "[]"),
                "flight_change_allowed": bool(result[18]),  # t.changeable
                "seat_selection_included": bool(result[21]),  # t.seat_selection_included
                "has_wifi": bool(result[19]),  # t.has_wifi
                "baggage_included": format_baggage_policy(result[20])  # Human-readable format
            },
            # Pet travel information (separate section for clarity)
            "pet_travel": {
                "pets_allowed_in_cabin": bool(result[17]),  # t.pet_cabin_allowed
                "pet_fee_per_animal": result[26] if result[17] and result[26] else None,  # Only show if pets allowed
                "pet_policy_note": "Pet fee is charged per animal and is in addition to the base ticket price" if result[17] else "Pets not allowed in cabin on this flight"
            },
            # Base pricing (no additional fees included)
            "pricing": {
                "total": result[25],  # p.base_price (per person, no extras)
                "per_person": result[25],
                "available": bool(result[29])  # p.available
            },
            # Additional charges (not included in price calculation)
            "additional_charges": {
                "checked_bag_fee": result[27] if result[27] else None,
                "change_fee": result[28] if result[28] else None,
                "pet_fee": result[26] if result[17] and result[26] else None,
                "note": "Additional charges are not included in the displayed price"
            }
        }