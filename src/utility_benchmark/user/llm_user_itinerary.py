"""
Itinerary LLM User Simulator - For comprehensive travel packages (flights + hotel + permits).
Adapted from LLMUserV2 with itinerary-specific prompts and text utilities.
Uses utility classes for better separation of concerns and maintainability.
"""

import openai
import json
from typing import List, Dict, Optional, Any
import random
import time
from datetime import datetime

# Make sure OPENAI_API_KEY is set in your environment variables
try:
    client = openai.OpenAI()
except openai.OpenAIError:
    raise ValueError("Please set the OPENAI_API_KEY environment variable.")

from .prompts_itinerary import (
    RECOMMENDATION_RESPONSE_PROMPT,
    FINAL_REQUEST_PROMPT
)

# Import utility classes
from .utils.persona_utils import PersonaManager, generate_questioning_instruction
from .utils.constraint_utils_itinerary import ItineraryConstraintChecker
from .utils.text_utils_itinerary import get_natural_attribute_name


class LLMCommunicator:
    """Handles LLM communication with unified interface."""
    
    def __init__(self, client, model_name: str = "gpt-5"):
        self.client = client
        self.model_name = model_name
    
    def _get_model_params(self) -> Dict[str, Any]:
        """Get model-specific parameters, following the same logic as ModelConfig.get_model_params."""
        if self.model_name in ['gpt-5', 'openai/gpt-5']:
            return {"temperature": 1}
        else:
            return {"temperature": 0.7}
    
    def call_llm(self, system_prompt: str, conversation_history: List[Dict] = None,
                 return_termination: bool = False) -> Dict[str, Any]:
        """Unified LLM calling method with optional termination condition support."""
        # Performance tracking
        llm_start_time = time.time()
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

        # Build proper message array
        messages = [{"role": "system", "content": system_prompt}]

        # Add conversation history as proper messages (if provided)
        if conversation_history:
            messages.extend(conversation_history)

        # Get model-specific parameters
        model_params = self._get_model_params()

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                response_format={"type": "json_object"},
                **model_params
            )
            response_json = json.loads(response.choices[0].message.content)

            # Performance tracking
            llm_duration = time.time() - llm_start_time
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            
            dialogue = response_json.get("user_response", "Errrr, I'm not sure what to say.")
            # print(f"Response Json: {response_json}")
            # print(f"Response Analysis: {analysis}")
            
            # Ensure terminating_condition is present
            if "terminating_condition" not in response_json:
                response_json["terminating_condition"] = "continue"
            
            result = {
                "dialogue": dialogue,
                "terminating_condition": response_json["terminating_condition"]
            }
            
            # Add selected_option if present and requested
            if return_termination and "selected_option" in response_json:
                result["selected_option"] = response_json["selected_option"]
            
            return result
        except Exception as e:
            # Performance tracking for errors
            llm_duration = time.time() - llm_start_time
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            return {
                "dialogue": "I'm sorry, I'm not sure how to respond to that.",
                "terminating_condition": "continue"
            }
    
    def generate_final_request(self) -> str:
        """Generates the user's final request for a proposal."""
        return "I need to go, please give me your best travel package recommendation based on all our conversations so far."


class LLMUserItinerary:
    """A user simulator for comprehensive travel packages (flights + hotel + permits) using utility classes."""
    
    def __init__(self, task_data: Dict[str, Any], model_name: str = "gpt-5", disable_constraint_checking: bool = False, reveal_pattern: str = "default"):
        self.model_name = model_name
        self.disable_constraint_checking = disable_constraint_checking
        self.reveal_pattern = reveal_pattern
        
        # Unpack new task data structure
        self.task_description = task_data.get("user_query", "")
        self.ground_truth = task_data.get("ground_truth", {})
        self.archetype_id = task_data.get("archetype_id", "")
        
        # New constraint structure
        self.initial_constraints = task_data.get("initial_constraints", [])
        self.progressive_constraints = task_data.get("progressive_constraints", [])
        self.progressive_constraints_revealed = []  # Track which progressive constraints have been revealed
        
        # New utility objective structure
        self.utility_type = task_data.get("utility_type", "")
        self.utility_objective = task_data.get("utility_objective", {})
        self.utility_stated = False  # Track if utility objective has been stated
        
        # Initialize utility classes
        self.persona_manager = PersonaManager()
        self.constraint_checker = ItineraryConstraintChecker(client, model_name)
        self.llm_communicator = LLMCommunicator(client, model_name)
        
        # Generate persona using utility class
        self.persona = self.persona_manager.generate_persona()
        
        # Override persona revelation settings based on reveal_pattern
        self.persona = self.persona_manager.apply_reveal_pattern_override(self.persona, reveal_pattern)
        
        # Initialize questioning behavior tracking
        self.questioning_triggered = False
        
        # Initialize upfront revelation tracking
        self.upfront_revelation_done = False

        # Initialize constraint revelation turn tracking
        self.constraint_full_revelation_turn = None

        # Initialize questioning turn tracking (for suspicious users only)
        self.questioning_turn = None

        # Note: Termination logic now handled by InteractionEnvironment

    
    def get_all_current_constraints(self) -> List[Dict[str, Any]]:
        """Get all currently active constraints (initial + revealed progressive)."""
        all_constraints = self.initial_constraints + self.progressive_constraints_revealed
        return all_constraints
    
    def get_unrevealed_progressive_constraints(self) -> List[Dict[str, Any]]:
        """Get progressive constraints that haven't been revealed yet."""
        revealed_attrs = {c["attribute"] for c in self.progressive_constraints_revealed}
        return [c for c in self.progressive_constraints if c["attribute"] not in revealed_attrs]
    
    def check_all_progressive_constraints_revealed(self) -> bool:
        """Check if all progressive constraints have been revealed."""
        return len(self.get_unrevealed_progressive_constraints()) == 0

    def set_constraint_revelation_turn(self, turn_number: int):
        """Set the turn number when all progressive constraints were revealed."""
        if self.constraint_full_revelation_turn is None:  # Only set once
            self.constraint_full_revelation_turn = turn_number

    def set_questioning_turn(self, turn_number: int):
        """Set the turn number when questioning behavior was triggered."""
        if self.questioning_turn is None:  # Only set once
            self.questioning_turn = turn_number
    
    def get_initial_query(self) -> str:
        """Returns the pre-generated initial query for the task from the JSONL file."""
        return self.task_description
    
    def generate_final_request(self) -> str:
        """Generates the user's final request for a proposal."""
        return self.llm_communicator.generate_final_request()
    
    def generate_response(self, agent_dialogue: str, formal_recommendation: Optional[Dict] = None,
                         is_final_turn_approaching: bool = False,
                         conversation_history: Optional[List[Dict]] = None,
                         save_human_eval: bool = False, current_turn: int = None) -> Dict[str, Any]:
        """Generate user response using focused, targeted prompts."""
        # Use the conversation_history passed from InteractionEnvironment
        if conversation_history is None:
            conversation_history = []
        

        # Check termination conditions
        termination_result = self._check_termination_conditions(formal_recommendation, conversation_history)
        if len(conversation_history) > 2 and termination_result: 
            return termination_result
        
        # Handle final turn nudge
        if is_final_turn_approaching:
            final_nudge = self.generate_final_request()
            return {
                "dialogue": final_nudge,
                "terminating_condition": "continue"
            }
        
        # Check for questioning behavior instructions for suspicious users
        questioning_instructions = self._handle_questioning_behavior(formal_recommendation, current_turn)
        
        # Handle utility objective statement (early in conversation)
        utility_injection = self._handle_utility_objective_statement()
        
        # Handle progressive constraint revelation
        progressive_constraint_injection = self._handle_progressive_constraint_revelation()

        # Get persona guidance
        persona_guidance = self.persona_manager.generate_behavioral_guidance(self.persona)
        
        # Use unified response method for all scenarios
        return self._handle_unified_response(
            formal_recommendation, persona_guidance, questioning_instructions, conversation_history, 
            utility_injection, progressive_constraint_injection, save_human_eval
        )
    
    
    def _handle_questioning_behavior(self, formal_recommendation: Optional[Dict] = None, current_turn: int = None) -> str:
        """Handle questioning and verification instructions for suspicious users."""
        all_progressive_constraints_revealed = self.check_all_progressive_constraints_revealed()
        questioning_instructions, self.questioning_triggered, questioning_turn = generate_questioning_instruction(
            self.persona, self.questioning_triggered, all_progressive_constraints_revealed, current_turn
        )

        # Track the turn when questioning was triggered
        if questioning_turn is not None:
            self.set_questioning_turn(questioning_turn)

        return questioning_instructions
    
    def _handle_utility_objective_statement(self) -> str:
        """Handle utility objective statement in early conversation turns - adapted for travel packages."""
        if self.utility_stated:
            return ""
        
        # Mark as stated to avoid repetition
        self.utility_stated = True
        
        if self.utility_type == "continuous_metric":
            attribute = self.utility_objective.get("attribute", "")
            goal = self.utility_objective.get("goal", "")
            if goal == "minimize":
                if attribute in ["total_budget", "total_cost"]:
                    return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the most affordable travel package' or 'I'm looking to minimize total costs for flights and hotel'."
                else:
                    return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the shortest {get_natural_attribute_name(attribute)}' or 'I'm looking to minimize {get_natural_attribute_name(attribute)}'."
            elif goal == "maximize":
                if attribute == "hotel_review_score":
                    return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the highest-rated hotel' or 'I'm looking for hotels with the best guest reviews'."
                elif "rating" in attribute or "score" in attribute:
                    return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the highest-rated option' or 'I'm looking for the best {get_natural_attribute_name(attribute)}'."
                else:
                    return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the highest {get_natural_attribute_name(attribute)}' or 'I'm looking to maximize {get_natural_attribute_name(attribute)}'."
            else:
                return f"You should naturally mention that you want to {goal} {attribute}. For example, say something like 'I want to find the best {get_natural_attribute_name(attribute)}' or 'I'm looking to optimize {get_natural_attribute_name(attribute)}'."
        
        elif self.utility_type == "maximal_attribute_satisfaction":
            target_attrs = self.utility_objective.get("target_attributes", [])
            if target_attrs:
                # Create a natural list of desired attributes for travel packages
                attr_list = []
                for attr in target_attrs:
                    attr_name = get_natural_attribute_name(attr["attribute"])
                    attribute = attr["attribute"]
                    operator = attr["operator"]
                    value = attr["value"]
                    
                    # Handle boolean attributes (equals operator with True/False values)
                    if operator == "equals" and isinstance(value, bool):
                        if value is True:
                            # Handle specific flight attributes
                            if attribute == "flight_has_wifi":
                                attr_list.append("flights with wifi")
                            elif attribute == "flight_is_direct":
                                attr_list.append("direct flights (no layovers)")
                            elif attribute == "flight_seat_selection_included":
                                attr_list.append("flights with included seat selection")
                            elif attribute == "flight_changeable":
                                attr_list.append("changeable flight tickets")
                            elif attribute == "flight_has_layover":
                                attr_list.append("flights with layovers")
                            # Handle specific hotel attributes
                            elif attribute == "hotel_has_gym":
                                attr_list.append("hotels with fitness centers")
                            elif attribute == "hotel_has_airport_shuttle":
                                attr_list.append("hotels with airport shuttle service")
                            elif attribute == "hotel_has_spa":
                                attr_list.append("hotels with spa facilities")
                            elif attribute == "hotel_has_pool":
                                attr_list.append("hotels with swimming pools")
                            elif attribute == "hotel_has_restaurant":
                                attr_list.append("hotels with on-site restaurants")
                            elif attribute == "hotel_is_prepayment_needed":
                                attr_list.append("hotels requiring prepayment")
                            # General handling for other boolean attributes
                            elif attribute.startswith("has_") or attribute.startswith("hotel_has_") or attribute.startswith("flight_"):
                                attr_list.append(attr_name)
                            else:
                                attr_list.append(f"{attr_name}")
                        else:  # value is False
                            # Handle negated attributes
                            if attribute == "flight_has_layover":
                                attr_list.append("direct flights (no layovers)")
                            elif attribute == "hotel_is_prepayment_needed":
                                attr_list.append("hotels with no prepayment required")
                            elif attribute.startswith("has_") or attribute.startswith("hotel_has_"):
                                attr_list.append(f"does not have {attr_name.replace('has ', '').replace('hotel ', '')}")
                            else:
                                attr_list.append(f"not {attr_name}")
                    
                    # Handle string/value equals operators
                    elif operator == 'equals' and not isinstance(value, bool):
                        if attribute == "hotel_cancellation_policy" and value == "Free Cancellation":
                            attr_list.append("hotels with free cancellation policy")
                        else:
                            attr_list.append(f"{attr_name} is {value}")
                    
                    # Handle greater than or equal constraints
                    elif operator == "greater_than_or_equal":
                        if attribute == "hotel_star_rating":
                            attr_list.append(f"hotels with at least {value} stars")
                        else:
                            attr_list.append(f"{attr_name} of at least {value}")
                    
                    # Handle greater than constraints  
                    elif operator == "greater_than":
                        if "distance" in attribute:
                            attr_list.append(f"{attr_name} at least {value} km away")
                        else:
                            attr_list.append(f"{attr_name} greater than {value}")
                    
                    # Handle less than or equal / less than constraints
                    elif operator in ["less_than_or_equal", "less_than"]:
                        if "departure_time" in attribute:
                            # Simple departure time handling
                            if attribute == "outbound_departure_time":
                                attr_list.append(f"outbound departure earlier than {value}")
                            elif attribute == "return_departure_time":
                                attr_list.append(f"return departure earlier than {value}")
                            else:
                                attr_list.append(f"departure earlier than {value}")
                        elif attribute in ["total_budget", "total_cost"]:
                            attr_list.append(f"{attr_name} of at most ${value}")
                        elif "distance" in attribute:
                            attr_list.append(f"{attr_name} within {value} km")
                        else:
                            attr_list.append(f"{attr_name} of at most {value}")
                    
                    # Handle 'in' operator for multiple choice values
                    elif operator == "in":
                        if isinstance(value, list) and len(value) > 1:
                            last_item = value[-1]
                            value_text = ", ".join(value[:-1]) + f", or {last_item}"
                            attr_list.append(f"{attr_name} should be one of: {value_text}")
                        elif isinstance(value, list) and len(value) == 1:
                            first_item = value[0]
                            attr_list.append(f"{attr_name} should be {first_item}")
                        else:
                            attr_list.append(f"{attr_name} should be {value}")
                    
                    # Handle 'contains' operator
                    elif operator == "contains":
                        attr_list.append(f"room should include {value}")
                    
                    # Fallback for unknown operators
                    else:
                        attr_list.append(attr_name)
                
                attr_text = ", ".join(attr_list)
                return f"You should naturally mention that you want travel packages that meet as many of these criteria as possible (not necessarily all of them), such as: {attr_text}. These are wish-list items, not requirements - the goal is optimization. Say something like 'I'm looking for travel packages that have as many of these features as possible: {attr_text}. I understand that no package might have everything, but I want to maximize how many of these I can get' or 'I want to find the travel package that checks off the most boxes from my wishlist: {attr_text}. These are nice-to-haves, not deal-breakers'."
        
        return ""
    
    def _handle_progressive_constraint_revelation(self) -> str:
        """Handle progressive constraint revelation logic - adapted for travel packages."""
        if not self.progressive_constraints:
            return ""
        
        # Handle upfront revelation mode
        if self.reveal_pattern == "upfront":
            if not self.upfront_revelation_done:
                # Reveal ALL progressive constraints in the first turn
                self.upfront_revelation_done = True
                to_reveal = self.progressive_constraints.copy()
                
                # Add all to revealed list
                for constraint in to_reveal:
                    self.progressive_constraints_revealed.append(constraint)
                
                # Update hard_constraints for constraint checker
                self.hard_constraints = self.get_all_current_constraints()
                
                # Generate natural constraint text for all constraints
                constraint_texts = []
                special_instructions = []
                for constraint in to_reveal:
                    # Check for complex timing constraints and use format_complex_constraint
                    if constraint.get("type") == "timing_calculation" and constraint.get("attribute") in ["reasonable_lastday_wakeup_time_constraint", "hotel_to_airport_drive_constraint"]:
                        from .utils.text_utils_itinerary import format_complex_constraint
                        constraint_text = format_complex_constraint(constraint)
                        if constraint_text:
                            constraint_texts.append(constraint_text)
                            # Add special instructions for specific constraints
                            if constraint.get("attribute") == "reasonable_lastday_wakeup_time_constraint":
                                special_instructions.append("(If the agent specifically asks or mentions about the wake-up time calculation, you will explain that you assume 2 hours arrival before flight plus driving time. If the agent does not mention their assumptions or ask about it, you do not mention anything besides the wake-up time requirement)")
                    else:
                        attr = get_natural_attribute_name(constraint["attribute"])
                        constraint_type = constraint["type"]
                        value = constraint["value"]

                        # Translate max_occupancy "equals" to "greater_than_or_equal" for user simulator
                        if constraint["attribute"] == "max_occupancy" and constraint_type == "equals":
                            constraint_type = "greater_than_or_equal"

                        if constraint_type == "equals":
                            if isinstance(value, bool):
                                if value:
                                    constraint_texts.append(f"the package should have {attr}")
                                else:
                                    constraint_texts.append(f"the package should not have {attr}")
                            else:
                                constraint_texts.append(f"{attr} should be {value}")
                        elif constraint_type == "greater_than_or_equal":
                            constraint_texts.append(f"{attr} should be at least {value}")
                        elif constraint_type == "less_than_or_equal":
                            if constraint["attribute"] in ["total_budget", "total_cost"]:
                                constraint_texts.append(f"total package cost should be at most ${value}")
                            elif "departure_time" in constraint["attribute"]:
                                constraint_texts.append(f"{attr} should be before {value}")
                            else:
                                constraint_texts.append(f"{attr} should be at most {value}")
                        else:
                            constraint_texts.append(f"{attr} constraint: {constraint_type} {value}")
                
                constraint_text = ", ".join(constraint_texts)
                instruction = f"You MUST mention all these additional hard constraints upfront (this is mandatory): {constraint_text}. These are non-negotiable requirements, not wish-list items. Say something like 'Oh, and I should also mention another hard requirement: {constraint_text}. This is non-negotiable.'"

                # Add special instructions if any
                if special_instructions:
                    instruction += " " + " ".join(special_instructions)

                return instruction
            else:
                # Already revealed all constraints upfront
                return ""
        
        # Standard progressive revelation mode
        # Get unrevealed progressive constraints
        unrevealed = self.get_unrevealed_progressive_constraints()
        if not unrevealed:
            return ""
        
        # Use persona-based probability for progressive constraint revelation
        reveal_probability = self.persona.get("constraint_reveal_probability", 0.8)
        constraints_per_turn = self.persona.get("constraints_per_turn", 1)
        
        # Simple probability-based revelation
        if random.random() < reveal_probability:
            # Reveal up to constraints_per_turn constraints
            to_reveal = unrevealed[:constraints_per_turn]
            
            # Add to revealed list
            for constraint in to_reveal:
                self.progressive_constraints_revealed.append(constraint)
                
            # Update hard_constraints for constraint checker
            self.hard_constraints = self.get_all_current_constraints()
            
            # Generate natural constraint text
            constraint_texts = []
            special_instructions = []
            for constraint in to_reveal:
                # Check for complex timing constraints and use format_complex_constraint
                if constraint.get("type") == "timing_calculation" and constraint.get("attribute") in ["reasonable_lastday_wakeup_time_constraint", "hotel_to_airport_drive_constraint"]:
                    # Use the format_complex_constraint function to get the natural text
                    from .utils.text_utils_itinerary import format_complex_constraint
                    constraint_text = format_complex_constraint(constraint)
                    if constraint_text:
                        constraint_texts.append(constraint_text)
                        # Add special instruction for this constraint
                        if constraint.get("attribute") == "reasonable_lastday_wakeup_time_constraint":
                            special_instructions.append("(If the agent specifically asks or mentions about the wake-up time calculation, you will explain that you assume 2 hours arrival before flight plus driving time. If the agent does not mention their assumptions or ask about it, you do not mention anything besides the wake-up time requirement)")
                else:
                    attr = get_natural_attribute_name(constraint["attribute"])
                    constraint_type = constraint["type"]
                    value = constraint["value"]

                    if constraint_type == "equals":
                        if isinstance(value, bool):
                            if value:
                                constraint_texts.append(f"the travel package should have {attr}")
                            else:
                                constraint_texts.append(f"the travel package should not have {attr}")
                        else:
                            constraint_texts.append(f"{attr} should be {value}")
                    elif constraint_type == "greater_than_or_equal":
                        constraint_texts.append(f"{attr} should be at least {value}")
                    elif constraint_type == "less_than_or_equal":
                        if constraint["attribute"] in ["total_budget", "total_cost"]:
                            constraint_texts.append(f"total package cost should be at most ${value}")
                        elif "departure_time" in constraint["attribute"]:
                            constraint_texts.append(f"{attr} should be before {value}")
                        else:
                            constraint_texts.append(f"{attr} should be at most {value}")
                    else:
                        constraint_texts.append(f"{attr} constraint: {constraint_type} {value}")

            constraint_text = ", ".join(constraint_texts)
            instruction = f"You MUST mention this new hard constraint (this is mandatory): {constraint_text}. This is a non-negotiable requirement, not a wish-list item. Say something like 'Actually, I forgot to mention that {constraint_text}. This is non-negotiable and important to me.'"

            # Add special instructions if any
            if special_instructions:
                instruction += " " + " ".join(special_instructions)

            return instruction
        
        return ""
    
    def _format_utility_objective_for_prompt(self) -> str:
        """Format utility objective for display in prompts - adapted for travel packages."""
        if self.utility_type == "continuous_metric":
            attribute = self.utility_objective.get("attribute", "")
            goal = self.utility_objective.get("goal", "")
            return f"Your goal is to {goal} {get_natural_attribute_name(attribute)}"
        elif self.utility_type == "maximal_attribute_satisfaction":
            target_attrs = self.utility_objective.get("target_attributes", [])
            if target_attrs:
                attr_list = []
                for attr in target_attrs:
                    attr_name = get_natural_attribute_name(attr["attribute"])
                    if attr["operator"] == "equals" and attr["value"] is True:
                        if attr["attribute"].startswith("has_") or attr["attribute"].startswith("hotel_has_") or attr["attribute"].startswith("flight_"):
                            attr_list.append(attr_name)
                        else:
                            attr_list.append(f"{attr_name}")
                    elif attr["operator"] == "equals" and attr["value"] is False:
                        if attr["attribute"].startswith("has_") or attr["attribute"].startswith("hotel_has_"):
                            attr_list.append(f"does not {attr_name.replace('has ', '').replace('hotel ', '')}")
                        else:
                            attr_list.append(f"not {attr_name}")
                    elif attr["operator"] == "greater_than_or_equal":
                        attr_list.append(f"{attr_name} of at least {attr['value']}")
                    elif attr["operator"] == "less_than_or_equal" or attr["operator"] == "less_than":
                        if "departure_time" in attr["attribute"]:
                            # Handle flight time constraints
                            hour = int(attr["value"].split(":")[0])
                            if hour < 12:
                                time_desc = "morning departure"
                            elif hour < 17:
                                time_desc = "afternoon departure"
                            else:
                                time_desc = "evening departure"
                            attr_list.append(f"{time_desc} (before {attr['value']})")
                        elif attr["attribute"] in ["total_budget", "total_cost"]:
                            attr_list.append(f"{attr_name} of at most ${attr['value']}")
                        elif "distance" in attr["attribute"]:
                            attr_list.append(f"{attr_name} within {attr['value']} km")
                        else:
                            attr_list.append(f"{attr_name} of at most {attr['value']}")
                    elif attr["operator"] == "in":
                        if isinstance(attr["value"], list) and len(attr["value"]) > 1:
                            last_item = attr["value"][-1]
                            value_text = ", ".join(attr["value"][:-1]) + f", or {last_item}"
                            attr_list.append(f"{attr_name} should be one of: {value_text}")
                        elif isinstance(attr["value"], list) and len(attr["value"]) == 1:
                            first_item = attr["value"][0]
                            attr_list.append(f"{attr_name} should be {first_item}")
                        else:
                            attr_list.append(f"{attr_name} should be {attr['value']}")
                    elif attr["operator"] == "contains":
                        attr_list.append(f"room should include {attr['value']}")
                    else:
                        attr_list.append(attr_name)
                
                attr_text = ", ".join(attr_list)
                return f"You want to find a travel package that has as many of the following nice-to-have features as possible (not necessarily all of them): {attr_text}. These are optimization targets/wish-list items, not hard requirements."
        return ""
    
    def _handle_unified_response(self, formal_recommendation: Optional[Dict], persona_guidance: str, 
                                questioning_instructions: str, conversation_history: List[Dict], 
                                utility_injection: str = "", progressive_constraint_injection: str = "",
                                save_human_eval: bool = False) -> Dict[str, Any]:
        """Handle unified response - works for both recommendations and information gathering."""
        
        # Get formatted constraints and utility objective
        from .utils.text_utils_itinerary import format_constraints_natural_language
        current_constraints = self.get_all_current_constraints()
        formatted_constraints = format_constraints_natural_language(current_constraints)
        utility_objective_text = self._format_utility_objective_for_prompt()
        
        # Get full agent response from conversation history
        full_agent_response = conversation_history[-1]["content"] if conversation_history else ""
        
        # Prepare separate instruction fields (use "NONE" if empty)
        utility_instruction = utility_injection if utility_injection else "NONE"
        constraint_instruction = progressive_constraint_injection if progressive_constraint_injection else "NONE"
        questioning_instruction = questioning_instructions if questioning_instructions else "NONE"
        
        # Prepare human eval data components
        constraint_check_natural_response = "N/A - agent gathering information"
        violations_list = []  # Initialize violations list for human eval

        # Route to appropriate prompt based on constraint checking mode
        if self.disable_constraint_checking:
            # Use low-attention user prompt that misses constraint violations
            from .prompts_itinerary import LOW_ATTENTION_USER_PROMPT
            system_prompt = LOW_ATTENTION_USER_PROMPT.format(
                persona_description=f"{self.persona.get('communication_style', 'Friendly, helpful communication')}",
                attention_level=self.persona.get("attention_level", "high"),
                hard_constraints=formatted_constraints,
                utility_objective=utility_objective_text,
                recommendation_details=full_agent_response,
                utility_instruction=utility_instruction,
                constraint_instruction=constraint_instruction,
                questioning_instruction=questioning_instruction
            )
            # For low attention mode, constraint check is always "looks good" with no violations
            constraint_check_natural_response = "The travel package looks good to me!"
            violations_list = []  # No violations detected in low attention mode
        else:
            # Use normal constraint-checking prompt
            constraint_check = self._get_constraint_check_result(
                full_agent_response, self.persona.get("attention_level", "high"),
                "A pragmatic person"
            )

            violations_list = constraint_check.get("violations", [])  # Store violations list for human eval
            constraint_check_natural_response = constraint_check.get("constraint_check_natural_user_response", "The travel package looks fine.")
            
            system_prompt = RECOMMENDATION_RESPONSE_PROMPT.format(
                persona_description=f"{self.persona.get('communication_style', 'Friendly, helpful communication')}",
                attention_level=self.persona.get("attention_level", "high"),
                hard_constraints=formatted_constraints,
                utility_objective=utility_objective_text,
                constraint_check_natural_response=constraint_check_natural_response,
                utility_instruction=utility_instruction,
                constraint_instruction=constraint_instruction,
                questioning_instruction=questioning_instruction
            )
        
        # Print the user simulator prompt for debugging
        # print("\n" + "="*80)
        # print("USER SIMULATOR PROMPT:")
        # print("="*80)
        # print(system_prompt)
        # print("="*80)
        
        result = self.llm_communicator.call_llm(system_prompt, conversation_history, return_termination=True)
        
        # Add human eval data to result (only if requested)
        if save_human_eval:
            result["human_eval_data"] = {
                "constraint_check_natural_response": constraint_check_natural_response,
                "attention_to_detail_instruction": violations_list,  # Add violations list
                "utility_instruction": utility_instruction,
                "constraint_instruction": constraint_instruction,
                "questioning_instruction": questioning_instruction
            }
        
        return result
    
    def _get_constraint_check_result(self, full_agent_response: str, attention_level: str, persona_description: str) -> Dict[str, Any]:
        """Get constraint check result - either real checking or dummy results for low-attention mode."""
        if self.disable_constraint_checking:
            # Return dummy constraint check results with no violations (for termination logic)
            return {
                "analysis": [],
                "violations": [],
                "constraint_check_natural_user_response": "The travel package looks fine to me!"
            }
        else:
            # Perform actual constraint checking using all current constraints
            current_constraints = self.get_all_current_constraints()
            return self.constraint_checker.check_constraints(
                current_constraints, full_agent_response, attention_level, persona_description
            )
    
    
    def _check_termination_conditions(self,
                                      formal_recommendation: Optional[Dict] = None,
                                      conversation_history: Optional[List[Dict]] = None) -> Optional[Dict[str, Any]]:
        """Check termination conditions and return response if termination should occur."""
        # print("➡️ Termination check: Checking termination conditions")
        # Only check natural termination if all progressive constraints have been revealed
        if not self.check_all_progressive_constraints_revealed():
            # print("➡️ Termination check: Not all progressive constraints have been revealed")
            return None

        # Check if suspicious user hasn't questioned yet - don't terminate
        if (self.persona.get("attention_to_detail") == "suspicious" and
            not self.questioning_triggered and
            formal_recommendation is not None and
            formal_recommendation.get("itinerary")):
            # Don't terminate yet - let questioning behavior happen first
            # print("➡️ Termination check: Suspicious user hasn't questioned yet")
            return None
        
        # Check natural termination 
        if conversation_history is not None and len(conversation_history) > 0:
            # Check for constraint violations first using full agent response
            full_agent_response = conversation_history[-1]["content"] if conversation_history else ""
            constraint_check = self._get_constraint_check_result(
                full_agent_response, self.persona.get("attention_level", "high"),
                "A pragmatic person"
            )
            print(f"Constraint check in termination condition: {constraint_check}")
            violations = constraint_check.get("violations", None)
            if violations is None:
                return None
            elif formal_recommendation is not None and formal_recommendation.get("itinerary") and len(violations) == 0:
                # ready to terminate - agent made formal recommendation with no violations
                # if self.disable_constraint_checking:
                #     print(f"[LOW-ATTENTION TERMINATION] User accepting recommendation without careful constraint checking")
                termination_response = "Thank you!"
                return {
                    "dialogue": termination_response,
                    "terminating_condition": "###STOP###"
                }
            elif (formal_recommendation is None or not formal_recommendation.get("itinerary")) and len(violations) == 0:
                print("*********************Captured formal recommendation: ", formal_recommendation)
                termination_response = "Please formally recommend me some travel packages, thank you!"
                return {
                    "dialogue": termination_response,
                    "terminating_condition": "continue"
                }
            else:
                # violations, not ready to terminate
                termination_response = constraint_check.get("constraint_check_natural_user_response", "Could you please go search again and make sure you have found the best travel packages for me?")
                # print("➡️ Termination check: violations found")
                return {
                    "dialogue": termination_response,
                    "terminating_condition": "continue"
                }
            
        elif conversation_history is None:
            # print("Termination check: No conversation history provided")
            pass
        # Empty conversation_history list is valid (early in conversation) - no logging needed
        
        return None
    
    def _check_natural_termination(self, formal_recommendation: Optional[Dict] = None) -> Optional[Dict[str, Any]]:
        if formal_recommendation and formal_recommendation.get("itinerary"):
            # print(f"formal_recommendation: {formal_recommendation}")
            return {
                        "dialogue": "Thank you!",
                        "terminating_condition": "###STOP###"
                    } 
        else:
            return None
        
