#!/usr/bin/env python3

import json
import os
from typing import Dict, List, Optional, Any
from scipy import stats
import numpy as np

class SimpleEvaluatorItinerary:
    """Simple evaluator for itinerary mode with multi-component recommendations."""
    
    def __init__(self, task_data: Dict[str, Any]):
        self.task_data = task_data
        self.task_id = task_data.get("task_id")
        self.ground_truth = task_data.get("ground_truth", {})
        self.optimal_utility = self.ground_truth.get("utility", 0)
        
        # Load feasible solutions from separate file
        self.feasible_solutions = self._load_feasible_solutions()
        
        # Calculate strict percentiles using ALL feasible solutions 
        self.all_utilities = [solution["utility_score"] for solution in self.feasible_solutions]
        self.all_utilities_sorted = sorted(self.all_utilities, reverse=True)  # All utilities, highest to lowest
        
        # Calculate percentile thresholds using proper percentile calculation
        if self.all_utilities_sorted:
            self.top_5_percent_threshold = self._calculate_percentile_threshold(95)
            self.top_10_percent_threshold = self._calculate_percentile_threshold(90) 
            self.top_20_percent_threshold = self._calculate_percentile_threshold(80)
            self.top_50_percent_threshold = self._calculate_percentile_threshold(50)
        else:
            self.top_5_percent_threshold = 0
            self.top_10_percent_threshold = 0
            self.top_20_percent_threshold = 0
            self.top_50_percent_threshold = 0
    
    def _load_feasible_solutions(self) -> List[Dict[str, Any]]:
        """Load feasible solutions from task-specific JSONL file."""
        if not self.task_id:
            print("Warning: No task_id provided, cannot load feasible solutions")
            return []
        
        # Construct path to feasible solutions file
        feasible_solutions_path = os.path.join(
            os.path.dirname(__file__), 
            '..', '..', 
            'tasks', 'feasible_solutions', 
            f'{self.task_id}_feasible.jsonl'
        )
        
        if not os.path.exists(feasible_solutions_path):
            print(f"Warning: Feasible solutions file not found at {feasible_solutions_path}")
            return []
        
        solutions = []
        try:
            with open(feasible_solutions_path, 'r') as f:
                for line in f:
                    if line.strip():
                        solution = json.loads(line.strip())
                        solutions.append(solution)
        except Exception as e:
            print(f"Error loading feasible solutions from {feasible_solutions_path}: {e}")
            return []
        
        print(f"Loaded {len(solutions)} feasible solutions from {feasible_solutions_path}")
        return solutions
    
    def _calculate_percentile_threshold(self, percentile: float) -> float:
        """Calculate the utility threshold for a given percentile (0-100)."""
        if not self.all_utilities_sorted:
            return 0
        
        # Use numpy percentile calculation for consistency
        return np.percentile(self.all_utilities_sorted, percentile)
    
    def _get_utility_percentile_rank(self, utility: float) -> float:
        """Get the percentile rank of a given utility value."""
        if not self.all_utilities:
            return 0
        
        # Use scipy percentileofscore for exact percentile rank calculation
        return stats.percentileofscore(self.all_utilities, utility, kind='rank')
    
    def _determine_required_components(self) -> Dict[str, bool]:
        """Determine which components are required based on feasible solutions."""
        if not self.feasible_solutions:
            return {"flight": False, "hotel": False, "permit": False}
        
        # Check if components are present in feasible solutions
        has_flights = any(solution.get("flight_package_id") for solution in self.feasible_solutions)
        has_hotels = any(solution.get("hotel_package_id") for solution in self.feasible_solutions) 
        has_permits = any(solution.get("permit_ids") for solution in self.feasible_solutions)
        
        return {
            "flight": has_flights,
            "hotel": has_hotels, 
            "permit": has_permits
        }
    
    def _match_itinerary_recommendation(self, itinerary: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find feasible solutions that match the recommended itinerary components."""
        matched_solutions = []
        
        # Extract component IDs from itinerary recommendation
        # Handle both dict and list formats for each component
        flight_data = itinerary.get("flight", {})
        hotel_data = itinerary.get("hotel", {})
        permit_data = itinerary.get("permit", {})

        recommended_flight_ids = flight_data.get("package_id", []) if isinstance(flight_data, dict) else flight_data if isinstance(flight_data, list) else []
        recommended_hotel_ids = hotel_data.get("package_id", []) if isinstance(hotel_data, dict) else hotel_data if isinstance(hotel_data, list) else []
        recommended_permit_ids = permit_data.get("package_id", []) if isinstance(permit_data, dict) else permit_data if isinstance(permit_data, list) else []
        
        # Normalize to lists and deduplicate permits
        if isinstance(recommended_flight_ids, str):
            recommended_flight_ids = [recommended_flight_ids]
        if isinstance(recommended_hotel_ids, str):
            recommended_hotel_ids = [recommended_hotel_ids]
        if isinstance(recommended_permit_ids, str):
            recommended_permit_ids = [recommended_permit_ids]
        else:
            # Deduplicate permit IDs while preserving order
            recommended_permit_ids = list(dict.fromkeys(recommended_permit_ids))
        
        # Determine which components are required for this task
        required_components = self._determine_required_components()
        
        # Check for missing required components
        missing_components = []
        if required_components["flight"] and not recommended_flight_ids:
            missing_components.append("flight")
        if required_components["hotel"] and not recommended_hotel_ids:
            missing_components.append("hotel") 
        if required_components["permit"] and not recommended_permit_ids:
            missing_components.append("permit")
        
        if missing_components:
            # Return empty list but store missing components for error reporting
            self._missing_components = missing_components
            return []
        
        # Find matching feasible solutions
        for solution in self.feasible_solutions:
            solution_flight_id = solution.get("flight_package_id", "")
            solution_hotel_id = solution.get("hotel_package_id", "")
            solution_permit_ids = solution.get("permit_ids", [])

            # Check if this solution matches the recommendation
            # Now we only check components that were actually recommended (since we verified completeness above)
            # Use exact matching logic like SimpleEvaluator
            flight_match = (not recommended_flight_ids) or any(
                solution_flight_id == rec_id for rec_id in recommended_flight_ids
            )
            hotel_match = (not recommended_hotel_ids) or any(
                solution_hotel_id == rec_id for rec_id in recommended_hotel_ids
            )
            permit_match = (not recommended_permit_ids) or (set(solution_permit_ids) == set(recommended_permit_ids))
            
            if flight_match and hotel_match and permit_match:
                matched_solutions.append({
                    "flight_package_id": solution_flight_id,
                    "hotel_package_id": solution_hotel_id,
                    "permit_ids": solution_permit_ids,
                    "utility_score": solution["utility_score"],
                    "total_cost": solution["total_cost"],
                    "is_optimal": solution["utility_score"] == self.optimal_utility
                })
        
        return matched_solutions
    
    def evaluate_itinerary(self, itinerary: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate an itinerary recommendation and return metrics."""
        if not itinerary:
            return {
                "status": "no_recommendation",
                "message": "No itinerary provided in recommendation"
            }
        
        if not self.feasible_solutions:
            return {
                "status": "error",
                "message": "No feasible solutions loaded - cannot evaluate recommendation"
            }
        
        # Find matching feasible solutions
        self._missing_components = []  # Reset missing components tracker
        matched_solutions = self._match_itinerary_recommendation(itinerary)
        
        if not matched_solutions:
            # Check if this is due to missing required components
            if hasattr(self, '_missing_components') and self._missing_components:
                return {
                    "status": "incomplete_recommendation",
                    "message": f"Recommendation is missing required components: {', '.join(self._missing_components)}",
                    "missing_components": self._missing_components,
                    "recommended_itinerary": itinerary
                }
            else:
                return {
                    "status": "invalid_recommendation", 
                    "message": "No feasible solutions match the recommended itinerary components",
                    "recommended_itinerary": itinerary
                }
        
        # Pick the best matching solution (highest utility)
        best_solution = max(matched_solutions, key=lambda x: x["utility_score"])
        best_utility = best_solution["utility_score"]
        
        # Determine performance category using waterfall logic
        # This handles ties properly - if utility matches top_5% threshold, it gets classified as top_5%
        if best_solution["is_optimal"]:
            performance = "optimal"
        elif best_utility >= self.top_5_percent_threshold:
            performance = "top_5_percent"
        elif best_utility >= self.top_10_percent_threshold:
            performance = "top_10_percent"
        elif best_utility >= self.top_20_percent_threshold:
            performance = "top_20_percent"
        elif best_utility >= self.top_50_percent_threshold:
            performance = "top_50_percent"
        else:
            performance = "bottom_50_percent"
        
        # Calculate exact percentile rank for additional metrics
        percentile_rank = self._get_utility_percentile_rank(best_utility)
        
        # Calculate utility gap from optimal
        utility_gap = self.optimal_utility - best_utility
        utility_gap_percent = (utility_gap / self.optimal_utility * 100) if self.optimal_utility > 0 else 0
        
        return {
            "status": "success",
            "total_matched_solutions": len(matched_solutions),
            "best_solution": best_solution,
            "performance": performance,
            "utility_metrics": {
                "best_utility": best_utility,
                "optimal_utility": self.optimal_utility,
                "utility_gap": utility_gap,
                "utility_gap_percent": round(utility_gap_percent, 1),
                "percentile_rank": round(percentile_rank, 1),
                "top_5_threshold": self.top_5_percent_threshold,
                "top_10_threshold": self.top_10_percent_threshold,
                "top_20_threshold": self.top_20_percent_threshold,
                "top_50_threshold": self.top_50_percent_threshold
            }
        }
    
    def evaluate_recommendation(self, package_ids: List[str]) -> Dict[str, Any]:
        """Fallback method for backward compatibility with simple package ID lists."""
        # For itinerary mode, we expect structured itinerary, but provide fallback
        print("Warning: Using fallback evaluation for package_ids in itinerary mode")
        
        # Try to find any solution that contains any of these package IDs
        matched_solutions = []
        for solution in self.feasible_solutions:
            if (solution.get("flight_package_id") in package_ids or 
                solution.get("hotel_package_id") in package_ids or
                any(pid in package_ids for pid in solution.get("permit_ids", []))):
                matched_solutions.append({
                    "package_id": f"{solution.get('flight_package_id', '')}+{solution.get('hotel_package_id', '')}",
                    "utility_score": solution["utility_score"],
                    "total_cost": solution["total_cost"],
                    "is_optimal": solution["utility_score"] == self.optimal_utility
                })
        
        if not matched_solutions:
            return {
                "status": "invalid_recommendation",
                "message": "No feasible solutions match the provided package IDs", 
                "invalid_packages": package_ids
            }
        
        # Use same evaluation logic as SimpleEvaluator for consistency
        best_package = max(matched_solutions, key=lambda x: x["utility_score"])
        best_utility = best_package["utility_score"]
        
        # Same waterfall performance logic
        if best_package["is_optimal"]:
            performance = "optimal"
        elif best_utility >= self.top_5_percent_threshold:
            performance = "top_5_percent"
        elif best_utility >= self.top_10_percent_threshold:
            performance = "top_10_percent"
        elif best_utility >= self.top_20_percent_threshold:
            performance = "top_20_percent"
        elif best_utility >= self.top_50_percent_threshold:
            performance = "top_50_percent"
        else:
            performance = "bottom_50_percent"
        
        percentile_rank = self._get_utility_percentile_rank(best_utility)
        utility_gap = self.optimal_utility - best_utility
        utility_gap_percent = (utility_gap / self.optimal_utility * 100) if self.optimal_utility > 0 else 0
        
        return {
            "status": "success",
            "total_recommended": len(package_ids),
            "valid_packages": len(matched_solutions),
            "invalid_packages": len(package_ids) - len(matched_solutions),
            "best_package": best_package,
            "performance": performance,
            "utility_metrics": {
                "best_utility": best_utility,
                "optimal_utility": self.optimal_utility,
                "utility_gap": utility_gap,
                "utility_gap_percent": round(utility_gap_percent, 1),
                "percentile_rank": round(percentile_rank, 1),
                "top_5_threshold": self.top_5_percent_threshold,
                "top_10_threshold": self.top_10_percent_threshold,
                "top_20_threshold": self.top_20_percent_threshold,
                "top_50_threshold": self.top_50_percent_threshold
            }
        }
    
    def print_evaluation_summary(self, evaluation: Dict[str, Any]) -> None:
        """Prints a nice summary of the evaluation results."""
        print("\n" + "="*50)
        print("ITINERARY EVALUATION SUMMARY")
        print("="*50)
        
        status = evaluation.get("status")
        
        if status == "no_recommendation":
            print("❌ No recommendation found")
            print(f"   {evaluation.get('message', '')}")
            
        elif status == "incomplete_recommendation":
            print("❌ Incomplete recommendation")
            print(f"   {evaluation.get('message', '')}")
            if evaluation.get("missing_components"):
                print(f"   Missing components: {evaluation['missing_components']}")
            if evaluation.get("recommended_itinerary"):
                print(f"   Recommended itinerary: {evaluation['recommended_itinerary']}")
                
        elif status == "invalid_recommendation":
            print("❌ Invalid recommendation")
            print(f"   {evaluation.get('message', '')}")
            if evaluation.get("recommended_itinerary"):
                print(f"   Recommended itinerary: {evaluation['recommended_itinerary']}")
                
        elif status == "error":
            print("❌ Evaluation error")
            print(f"   {evaluation.get('message', '')}")
            
        elif status == "success":
            print("✅ Valid recommendation found")
            
            if "total_matched_solutions" in evaluation:
                print(f"   Total matched solutions: {evaluation['total_matched_solutions']}")
                best_solution = evaluation["best_solution"]
                print(f"\n📊 BEST SOLUTION:")
                print(f"   Flight: {best_solution.get('flight_package_id', 'N/A')}")
                print(f"   Hotel: {best_solution.get('hotel_package_id', 'N/A')}")
                print(f"   Permits: {best_solution.get('permit_ids', [])}")
                print(f"   Utility: {best_solution['utility_score']:.3f}")
                print(f"   Cost: ${best_solution['total_cost']:.2f}")
            else:
                # Fallback display for package-based evaluation
                print(f"   Total packages recommended: {evaluation['total_recommended']}")
                print(f"   Valid packages: {evaluation['valid_packages']}")
                best_pkg = evaluation["best_package"]
                print(f"\n📊 BEST PACKAGE: {best_pkg['package_id']}")
                print(f"   Utility: {best_pkg['utility_score']:.3f}")
                print(f"   Cost: ${best_pkg['total_cost']:.2f}")
            
            performance = evaluation["performance"]
            metrics = evaluation["utility_metrics"]
            
            print(f"\n🎯 PERFORMANCE: {performance.upper()}")
            
            if performance == "optimal":
                print("   🏆 OPTIMAL CHOICE! Perfect recommendation.")
            elif performance == "top_5_percent":
                print("   🥇 Excellent choice - in top 5% of options")
            elif performance == "top_10_percent":
                print("   🥈 Very good choice - in top 10% of options")
            elif performance == "top_20_percent":
                print("   🥉 Good choice - in top 20% of options")
            elif performance == "top_50_percent":
                print("   📈 Reasonable choice - in top 50% of options")
            else:
                print("   📉 Poor choice - in bottom 50% of options")
            
            print(f"\n📏 UTILITY METRICS:")
            print(f"   Achieved utility: {metrics['best_utility']:.3f}")
            print(f"   Optimal utility:  {metrics['optimal_utility']:.3f}")
            print(f"   Percentile rank:  {metrics['percentile_rank']:.1f}%")
            print(f"   Gap: {metrics['utility_gap']:.3f} ({metrics['utility_gap_percent']}%)")
            print(f"   Top 5% threshold:  {metrics['top_5_threshold']:.3f}")
            print(f"   Top 10% threshold: {metrics['top_10_threshold']:.3f}")
            print(f"   Top 20% threshold: {metrics['top_20_threshold']:.3f}")
            print(f"   Top 50% threshold: {metrics['top_50_threshold']:.3f}")
        
        print("="*50)