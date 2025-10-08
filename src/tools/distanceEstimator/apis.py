"""
Distance Estimator Tool

Simple tool for estimating driving times between two lat/lon coordinates.
Primarily used by agents to estimate travel times between locations like hotels and airports.
"""

from typing import Dict
from math import radians, cos, sin, asin, sqrt


class DistanceEstimator:
    """
    Simple distance estimator tool for agents.
    Takes two lat/lon coordinates and returns estimated driving time (with distance as supporting info).
    """
    
    def __init__(self):
        """Initialize the distance estimator."""
    
    def haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate the great circle distance between two points 
        on the earth (specified in decimal degrees).
        Returns distance in kilometers.
        """
        # convert decimal degrees to radians 
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])

        # haversine formula 
        dlon = lon2 - lon1 
        dlat = lat2 - lat1 
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a)) 
        r = 6371  # Radius of earth in kilometers
        return c * r
    
    def calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> Dict:
        """
        Calculate driving distance and time between two lat/lon coordinates.
        
        Args:
            lat1, lon1: Starting point coordinates
            lat2, lon2: Ending point coordinates
            
        Returns:
            Dictionary with distance and time information
        """
        # Calculate straight-line distance
        straight_distance_km = self.haversine_distance(lat1, lon1, lat2, lon2)
        
        # Estimate driving distance (typically 1.3x straight-line)
        driving_distance_km = straight_distance_km * 1.3
        driving_distance_miles = driving_distance_km * 0.621371
        
        # Estimate driving time (assuming average 60 mph / 97 kph)
        driving_time_hours = driving_distance_km / 97
        driving_time_minutes = int(driving_time_hours * 60)
        
        return {
            'straight_line_distance_km': round(straight_distance_km, 2),
            'estimated_driving_distance_km': round(driving_distance_km, 2),
            'estimated_driving_distance_miles': round(driving_distance_miles, 2),
            'estimated_driving_time_minutes': driving_time_minutes,
            'estimated_driving_time_formatted': f"{driving_time_minutes // 60}h {driving_time_minutes % 60}m" if driving_time_minutes >= 60 else f"{driving_time_minutes}m"
        }
    
    def run(self, lat1: float, lon1: float, lat2: float, lon2: float) -> str:
        """
        Main function for agent use. Returns estimated driving time.
        
        Args:
            lat1, lon1: Starting point coordinates (e.g., hotel)
            lat2, lon2: Ending point coordinates (e.g., airport)
            
        Returns:
            Formatted string focused on estimated driving time
        """
        result = self.calculate_distance(lat1, lon1, lat2, lon2)
        
        return (f"Estimated driving time: {result['estimated_driving_time_formatted']} "
                f"(approximately {result['estimated_driving_distance_miles']} miles)")
    
    def run_for_evaluation(self, lat1: float, lon1: float, lat2: float, lon2: float) -> Dict:
        """
        Function for evaluation/solver use. Returns detailed dictionary.
        
        Args:
            lat1, lon1: Starting point coordinates
            lat2, lon2: Ending point coordinates
            
        Returns:
            Detailed dictionary with all distance information
        """
        return self.calculate_distance(lat1, lon1, lat2, lon2)