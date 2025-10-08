import re
from typing import List


class Recommender:
    def __init__(self):
        """Initializes the Recommender tool."""
        pass

    def recommend_hotel(self, package_ids: List[str], reasoning: str) -> str:
        """
        Recommends one or more group booking packages by their unique package IDs.

        Args:
            package_ids: A list of package IDs (as returned by the package-based search API).
            reasoning: A short explanation for why these packages are being recommended.

        Returns:
            A formatted string with details of approved recommendations and a list of rejected ones.
        """
        if not isinstance(package_ids, list):
            raise ValueError("Recommendation rejected. 'package_ids' must be a list of strings.")

        if not package_ids:
            raise ValueError("Recommendation rejected. No package IDs provided.")
        
        if len(package_ids) > 3:
            raise ValueError("Recommendation rejected. You cannot recommend more than three options.")

        # Validate package ID format: pkg_XXXXXX_DD_DD_D (6 alphanumeric chars, dates, room count)
        package_id_pattern = re.compile(r'^pkg_[A-Z0-9]{6}_\d{2}_\d{2}_\d+$')
        
        # Validate all package IDs and throw error for any invalid ones
        for pkg_id in package_ids:
            if not isinstance(pkg_id, str) or not pkg_id:
                raise ValueError(f"Recommendation rejected. Package ID must be a non-empty string, got: {pkg_id}")
            if not package_id_pattern.match(pkg_id):
                raise ValueError(f"Recommendation rejected. Invalid package ID format: {pkg_id}. Expected format: pkg_XXXXXX_DD_DD_D (e.g., pkg_YX3TF5_08_15_1)")
        
        approved_packages = package_ids

        # All validations passed, format successful recommendation response
        response_parts = ["Recommendation approved for the following package IDs:"]
        for pkg in approved_packages:
            response_parts.append(f"- {pkg}")
        
        # print(f"[Recommendation Processed] package_ids: {package_ids}, reasoning: '{reasoning}'")
        return "\n".join(response_parts)

    def recommend_flight(self, flight_ids: List[str], reasoning: str) -> str:
        """
        Recommends one or more flight packages by their unique flight IDs.

        Args:
            flight_ids: A list of flight IDs (e.g., ["flight_UA1549_BE_26_29"]).
            reasoning: A short explanation for why these flights are being recommended.

        Returns:
            A formatted string with details of approved recommendations.
        """
        if not isinstance(flight_ids, list):
            raise ValueError("Recommendation rejected. 'flight_ids' must be a list of strings.")

        if not flight_ids:
            raise ValueError("Recommendation rejected. No flight IDs provided.")
        
        if len(flight_ids) > 3:
            raise ValueError("Recommendation rejected. You cannot recommend more than three options.")

        # Validate flight ID format: flight_{5letterflightnumber}_{moreletters}_{DD}_{DD}_{passengers}
        flight_id_pattern = re.compile(r'^flight_[A-Z0-9]{5,}_[A-Z]+_\d{2}_\d{2}_\d+$')
        
        # Validate all flight IDs and throw error for any invalid ones
        for flight_id in flight_ids:
            if not isinstance(flight_id, str) or not flight_id:
                raise ValueError(f"Recommendation rejected. Flight ID must be a non-empty string, got: {flight_id}")
            if not flight_id_pattern.match(flight_id):
                raise ValueError(f"Recommendation rejected. Invalid flight ID format: {flight_id}. Expected format: flight_{{5+letters}}_{{LETTERS}}_{{DD}}_{{DD}}_{{passengers}} (e.g., flight_UA1549_BE_26_29_2)")
        
        approved_flights = flight_ids

        # All validations passed, format successful recommendation response
        response_parts = ["Recommendation approved for the following flight IDs:"]
        for flight in approved_flights:
            response_parts.append(f"- {flight}")
        
        return "\n".join(response_parts)

    def recommend_permit(self, permit_ids: List[str], reasoning: str) -> str:
        """
        Recommends one or more permit packages by their unique permit IDs.

        Args:
            permit_ids: A list of permit IDs (e.g., ["permit_mist_trail_26_1d"]).
            reasoning: A short explanation for why these permits are being recommended.

        Returns:
            A formatted string with details of approved recommendations.
        """
        if not isinstance(permit_ids, list):
            raise ValueError("Recommendation rejected. 'permit_ids' must be a list of strings.")

        if not permit_ids:
            raise ValueError("Recommendation rejected. No permit IDs provided.")
        
        if len(permit_ids) > 3:
            raise ValueError("Recommendation rejected. You cannot recommend more than three options.")

        # Validate permit ID format: permit_{trail_name_with_underscores}_{DD}_{N}d
        permit_id_pattern = re.compile(r'^permit_[a-z_]+_\d{2}_\d+d$')
        
        # Validate all permit IDs and throw error for any invalid ones
        for permit_id in permit_ids:
            if not isinstance(permit_id, str) or not permit_id:
                raise ValueError(f"Recommendation rejected. Permit ID must be a non-empty string, got: {permit_id}")
            if not permit_id_pattern.match(permit_id):
                raise ValueError(f"Recommendation rejected. Invalid permit ID format: {permit_id}. Expected format: permit_{{trail_name}}_{{DD}}_{{N}}d (e.g., permit_mist_trail_26_1d)")
        
        approved_permits = permit_ids

        # All validations passed, format successful recommendation response
        response_parts = ["Recommendation approved for the following permit IDs:"]
        for permit in approved_permits:
            response_parts.append(f"- {permit}")
        
        return "\n".join(response_parts)

    def run(self, *args, **kwargs):
        """
        The `run` method is a standard entry point for all tools.
        For the Recommender tool, it calls `recommend_hotel` by default.
        Use specific methods for other recommendation types:
        - recommend_hotel() for hotel package recommendations
        - recommend_flight() for flight package recommendations
        - recommend_permit() for permit package recommendations
        """
        return self.recommend_hotel(*args, **kwargs) 