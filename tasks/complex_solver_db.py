"""
Database management utilities for the complex ground truth solver.

This module handles database connections, schema verification, and database-related
operations for the multi-component travel planning solver.
"""

import sqlite3
import os
from typing import List


class DatabaseManager:
    """Manages database connections and schema verification for the complex solver."""
    
    def __init__(self, 
                 hotel_db_path: str = "../api_data/hotels/accommodations.sqlite",
                 flight_db_path: str = "../api_data/flights/flights.sqlite",
                 permit_db_path: str = "../api_data/permits/permits.sqlite"):
        """Initialize database manager with database paths."""
        
        # Resolve database paths
        current_dir = os.path.dirname(__file__)
        
        self.hotel_db_path = self._resolve_path(current_dir, hotel_db_path)
        self.flight_db_path = self._resolve_path(current_dir, flight_db_path)
        self.permit_db_path = self._resolve_path(current_dir, permit_db_path)
        
        # Verify databases exist and have correct schemas
        self._verify_databases_exist()
        self._verify_schemas()
    
    def _resolve_path(self, current_dir: str, db_path: str) -> str:
        """Resolve database path to absolute path."""
        if not os.path.isabs(db_path):
            return os.path.join(current_dir, db_path)
        return db_path
    
    def _verify_databases_exist(self):
        """Verify that all required databases exist."""
        if not os.path.exists(self.hotel_db_path):
            raise FileNotFoundError(f"Hotel database not found at {self.hotel_db_path}")
        if not os.path.exists(self.flight_db_path):
            raise FileNotFoundError(f"Flight database not found at {self.flight_db_path}")
        if not os.path.exists(self.permit_db_path):
            raise FileNotFoundError(f"Permit database not found at {self.permit_db_path}")
    
    def _verify_schemas(self):
        """Verify that databases have expected schemas."""
        try:
            # Verify hotel database
            self._verify_hotel_schema()
            
            # Verify flight database
            self._verify_flight_schema()
            
            # Verify permit database
            self._verify_permit_schema()

            print(f"✓ Database schemas verified successfully")
                
        except sqlite3.Error as e:
            raise ValueError(f"Database error during schema verification: {e}")
    
    def _verify_hotel_schema(self):
        """Verify hotel database schema."""
        with sqlite3.connect(self.hotel_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            hotel_tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['hotels', 'rooms', 'offers']
            for table in required_tables:
                if table not in hotel_tables:
                    raise ValueError(f"Required hotel table '{table}' not found")
    
    def _verify_flight_schema(self):
        """Verify flight database schema."""
        with sqlite3.connect(self.flight_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            flight_tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['flight_templates', 'flight_daily_pricing']
            for table in required_tables:
                if table not in flight_tables:
                    raise ValueError(f"Required flight table '{table}' not found")
    
    def _verify_permit_schema(self):
        """Verify permit database schema."""
        with sqlite3.connect(self.permit_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            permit_tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['permit_templates', 'permit_availability']
            for table in required_tables:
                if table not in permit_tables:
                    raise ValueError(f"Required permit table '{table}' not found")