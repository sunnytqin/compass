import sqlite3
import os
import json
import difflib
from typing import List, Dict, Optional
from datetime import datetime, timedelta

class Permits:
    """A class to handle park permit queries and bookings."""

    def __init__(self, db_path="api_data/permits/permits.sqlite"):
        """Initializes the tool, pointing to the SQLite database."""
        project_root = os.path.join(os.path.dirname(__file__), '..', '..', '..')
        self.db_path = os.path.join(project_root, db_path)
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Database not found at {self.db_path}. Please run 'api_data/permits/create_permits_database.py' first.")
        
        # Hardcoded national parks list (matches accommodations)
        self.national_parks = [
            "Acadia National Park", "Arches National Park", "Bryce Canyon National Park",
            "Death Valley National Park", "Everglades National Park", "Glacier National Park",
            "Grand Canyon", "Grand Teton National Park", "Great Smoky Mountains National Park",
            "Hawaii Volcanoes National Park", "Joshua Tree National Park", "Mammoth Cave National Park",
            "Mount Rainier National Park", "Olympic National Park", "Rocky Mountain National Park",
            "Sequoia National Park", "Shenandoah National Park", "Yellowstone National Park",
            "Yosemite National Park", "Zion National Park"
        ]
        
        # Park short names for package ID generation
        self.park_short_names = {
            "Yosemite National Park": "yosemite",
            "Zion National Park": "zion", 
            "Grand Canyon": "grandcanyon",
            "Glacier National Park": "glacier",
            "Arches National Park": "arches",
            "Bryce Canyon National Park": "bryce",
            "Grand Teton National Park": "grandteton",
            "Sequoia National Park": "sequoia",
            "Mount Rainier National Park": "mountrainier",
            "Olympic National Park": "olympic",
            "Yellowstone National Park": "yellowstone",
            "Rocky Mountain National Park": "rockymountain",
            "Acadia National Park": "acadia",
            "Great Smoky Mountains National Park": "smokymountains",
            "Mammoth Cave National Park": "mammothcave",
            "Shenandoah National Park": "shenandoah",
            "Everglades National Park": "everglades",
            "Joshua Tree National Park": "joshuetree",
            "Death Valley National Park": "deathvalley",
            "Hawaii Volcanoes National Park": "hawaiivolcanoes"
        }

    def _calculate_location_matches(self, query: str, min_confidence: float = 0.2, max_results: int = 10) -> List[Dict]:
        """
        Calculate fuzzy location matches with confidence scores for park names.
        
        Args:
            query: The park search query
            min_confidence: Minimum confidence threshold for matches
            max_results: Maximum number of results to return
            
        Returns:
            List of matches with park_name and confidence_score
        """
        if not query or not query.strip():
            return []
        
        query_lower = query.strip().lower()
        results = []
        
        for park in self.national_parks:
            park_lower = park.lower()
            
            # Calculate different similarity metrics
            seq_similarity = difflib.SequenceMatcher(None, query_lower, park_lower).ratio()
            
            # Boost score for substring matches
            if query_lower in park_lower or park_lower in query_lower:
                substring_bonus = 0.3
            else:
                substring_bonus = 0.0
            
            # Boost score for word-level matches (handles "Smoky" -> "Great Smoky Mountains")
            query_words = query_lower.split()
            park_words = park_lower.split()
            word_matches = sum(1 for word in query_words if any(word in park_word for park_word in park_words))
            word_bonus = (word_matches / len(query_words)) * 0.4 if query_words else 0
            
            # Final confidence score
            confidence = seq_similarity + substring_bonus + word_bonus
            confidence = min(confidence, 1.0)  # Cap at 1.0
            
            # Only include if confidence is above threshold
            if confidence >= min_confidence:
                results.append({
                    "park_name": park,
                    "confidence_score": round(confidence, 3)
                })
        
        # Sort by confidence score (descending) and limit results
        results.sort(key=lambda x: x["confidence_score"], reverse=True)
        return results[:max_results]

    def list_permits(self, park: str) -> Dict:
        """
        List all available park permits and activities for a given national park.
        
        Args:
            park: The park name to search for
            
        Returns:
            Dictionary containing all permit types available for the park.
            Each permit includes a "template_name" field - use these exact 
            template_name values when calling search_permit_availability().
            
        Example flow:
            1. Call list_permits("Yosemite National Park") 
            2. Get template_name from results (e.g., "Half Dome Trail")
            3. Use that template_name in search_permit_availability("Yosemite National Park", "Half Dome Trail")
        """
        # First try exact match
        exact_match = None
        for park_name in self.national_parks:
            if park.lower().strip() == park_name.lower().strip():
                exact_match = park_name
                break
        
        if exact_match:
            matched_park = exact_match
        else:
            # Find best matching park using fuzzy matching
            matches = self._calculate_location_matches(park, min_confidence=0.3, max_results=1)
            if not matches:
                return {
                    "error": f"No parks found matching '{park}'",
                    "suggestions": self._calculate_location_matches(park, min_confidence=0.1, max_results=5)
                }
            matched_park = matches[0]["park_name"]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all templates for this park
        cursor.execute("""
            SELECT template_name, permit_type, difficulty_level, estimated_hours, 
                   group_size_limit, duration_options, requires_guide, affects_hotel_nights
            FROM permit_templates 
            WHERE park_name = ?
            ORDER BY permit_type, template_name
        """, (matched_park,))
        
        templates = cursor.fetchall()
        conn.close()
        
        if not templates:
            return {
                "error": f"No permits found for {matched_park}",
                "park_name": matched_park
            }
        
        # Organize by permit type
        day_hikes = []
        guided_tours = []
        backpacking = []
        
        for template in templates:
            template_name, permit_type, difficulty, hours, group_limit, duration_options_json, requires_guide, affects_hotel = template
            
            base_info = {
                "template_name": template_name,
                "difficulty": difficulty,
                "group_size_limit": group_limit
            }
            
            if permit_type == "hike":
                base_info["estimated_hours"] = hours
                day_hikes.append(base_info)
            elif permit_type == "tour":
                base_info["estimated_hours"] = hours
                base_info["guided"] = True
                guided_tours.append(base_info)
            elif permit_type == "backpack":
                duration_options = json.loads(duration_options_json) if duration_options_json else []
                base_info["duration_options"] = duration_options
                base_info["affects_hotel_nights"] = bool(affects_hotel)
                backpacking.append(base_info)
        
        return {
            "park_name": matched_park,
            "day_hikes": day_hikes,
            "guided_tours": guided_tours,
            "backpacking": backpacking,
            "total_attractions": len(templates)
        }

    def search_permit_availability(self, park: str, template_name: str, date_range: tuple = None, duration_days: int = None) -> Dict:
        """
        Search park permit availability for a specific permit template within a date range.
        
        Args:
            park: The national park name
            template_name: The specific trail/tour/wilderness area name. 
                          MUST use exact template_name from list_permits() results.
            date_range: Tuple of (start_date, end_date) as strings "YYYY-MM-DD"
            duration_days: For backpacking permits, specify duration (2, 3, or 5 days)
            
        Returns:
            Dictionary containing available dates with package IDs for booking permits
            
        Important: Always call list_permits() first to get valid template_name values,
        then use those exact names in this function.
        """
        # First try exact match
        exact_match = None
        for park_name in self.national_parks:
            if park.lower().strip() == park_name.lower().strip():
                exact_match = park_name
                break
        
        if exact_match:
            matched_park = exact_match
        else:
            # Find best matching park using fuzzy matching
            matches = self._calculate_location_matches(park, min_confidence=0.3, max_results=1)
            if not matches:
                return {
                    "error": f"No parks found matching '{park}'",
                    "suggestions": self._calculate_location_matches(park, min_confidence=0.1, max_results=5)
                }
            matched_park = matches[0]["park_name"]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Find the template
        cursor.execute("""
            SELECT template_id, permit_type, duration_options
            FROM permit_templates 
            WHERE park_name = ? AND template_name LIKE ?
        """, (matched_park, f"%{template_name}%"))
        
        template_result = cursor.fetchone()
        if not template_result:
            # Get available templates for suggestions
            cursor.execute("""
                SELECT template_name FROM permit_templates 
                WHERE park_name = ?
            """, (matched_park,))
            available_templates = [row[0] for row in cursor.fetchall()]
            conn.close()
            return {
                "error": f"No template found for '{template_name}' in {matched_park}",
                "available_templates": available_templates
            }
        
        template_id, permit_type, duration_options_json = template_result
        
        # Set default date range if not provided (August 2025)
        if not date_range:
            start_date = "2025-08-01"
            end_date = "2025-08-31"
        else:
            start_date, end_date = date_range
        
        # Build availability query
        if permit_type == "backpack":
            duration_options = json.loads(duration_options_json) if duration_options_json else []
            
            if duration_days:
                if duration_days not in duration_options:
                    conn.close()
                    return {
                        "error": f"Duration {duration_days} days not available for {template_name}",
                        "available_durations": duration_options
                    }
                # Search for specific duration
                cursor.execute("""
                    SELECT permit_date, duration_days
                    FROM permit_availability 
                    WHERE template_id = ? AND permit_date BETWEEN ? AND ? 
                    AND duration_days = ? AND available = 1
                    ORDER BY permit_date
                """, (template_id, start_date, end_date, duration_days))
            else:
                # Return all available durations
                cursor.execute("""
                    SELECT permit_date, duration_days
                    FROM permit_availability 
                    WHERE template_id = ? AND permit_date BETWEEN ? AND ? 
                    AND available = 1
                    ORDER BY permit_date, duration_days
                """, (template_id, start_date, end_date))
        else:
            # Day hikes and tours
            cursor.execute("""
                SELECT permit_date
                FROM permit_availability 
                WHERE template_id = ? AND permit_date BETWEEN ? AND ? 
                AND available = 1
                ORDER BY permit_date
            """, (template_id, start_date, end_date))
        
        availability_results = cursor.fetchall()
        conn.close()
        
        if not availability_results:
            return {
                "template_name": template_name,
                "permit_type": permit_type,
                "date_range": (start_date, end_date),
                "available_dates": [],
                "message": f"No availability found for {template_name} in the specified date range"
            }
        
        # Generate package IDs and format results
        park_short = self.park_short_names[matched_park]
        
        if permit_type == "backpack":
            available_windows = []
            for permit_date, duration in availability_results:
                # Extract day from date (2025-08-15 -> 15)
                day = permit_date.split('-')[2]
                # Standardized format: permit_{template_name}_{day}_{duration}d
                template_short = template_name.lower().replace(" ", "_").replace("-", "_")
                package_id = f"permit_{template_short}_{day}_{duration}d"
                
                # Calculate camping nights (duration days = duration-1 nights camping)
                start_dt = datetime.strptime(permit_date, "%Y-%m-%d")
                camping_nights = [(start_dt + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(duration-1)]
                
                available_windows.append({
                    "start_date": permit_date,
                    "duration_days": duration,
                    "package_id": package_id,
                    "nights_camping": camping_nights
                })
            
            return {
                "template_name": template_name,
                "permit_type": permit_type,
                "date_range": (start_date, end_date),
                "available_windows": available_windows,
                "total_options": len(available_windows)
            }
        else:
            # Day hikes and tours - standardized format with duration=1
            available_dates = []
            for (permit_date,) in availability_results:
                # Extract day from date (2025-08-15 -> 15)
                day = permit_date.split('-')[2]
                # Standardized format: permit_{template_name}_{day}_1d (day hikes are 1 day)
                template_short = template_name.lower().replace(" ", "_").replace("-", "_")
                package_id = f"permit_{template_short}_{day}_1d"
                
                available_dates.append({
                    "date": permit_date,
                    "package_id": package_id,
                    "available": True
                })
            
            return {
                "template_name": template_name,
                "permit_type": permit_type,
                "date_range": (start_date, end_date),
                "available_dates": available_dates,
                "total_options": len(available_dates)
            }

# Initialize the permits instance
permits = Permits()