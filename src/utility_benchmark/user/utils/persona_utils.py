"""
Persona generation and management utilities for the LLM user simulator.
Handles communication styles, revelation patterns, and behavioral guidance.
"""

import json
import os
import random
from typing import Dict, Any


class PersonaManager:
    """Manages persona generation and behavioral guidance."""
    
    def __init__(self):
        pass
    
    def _select_random_communication_style(self) -> str:
        """Select random communication style from communication_styles.json."""
        try:
            # Load from user/ directory
            current_dir = os.path.dirname(__file__)
            user_dir = os.path.dirname(current_dir)
            styles_path = os.path.join(user_dir, "communication_styles.json")
            with open(styles_path, 'r') as f:
                styles_list = json.load(f)
            
            # Randomly select one style from the list
            return random.choice(styles_list)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Warning: Could not load communication styles: {e}")
            # Fallback to a default style
            return "You are polite and friendly in your communication style."
    
    def generate_persona(self) -> Dict[str, Any]:
        """Generates a multi-dimensional persona with independent behavioral attributes.
        
        Returns persona dict with revelation patterns for progressive constraints,
        trust/repetition behavior settings, attention level, and communication style.
        """
        
        # Progressive Constraint Revelation Style (Programmatic Control)
        constraint_reveal_probability = random.uniform(0.5, 0.8)
        constraints_per_turn = 1
        
        # Trust Level for Questioning Behavior
        trust_level = random.choices(["trusting", "suspicious"], weights=[0.8, 0.2])[0]
        
        # Attention to Detail (Programmatic Control - used for constraint checking)
        # Distribution: 70% high, 20% medium, 10% low
        attention_level = random.choices(
            ["high", "medium", "low"], 
            weights=[0.6, 0.2, 0.2]
        )[0]
        
        # Communication Style
        communication_style = self._select_random_communication_style()
        
        return {
            # Progressive constraint revelation attributes
            "constraint_reveal_probability": constraint_reveal_probability,
            "constraints_per_turn": constraints_per_turn,
            
            # Trust level for questioning behavior
            "trust_level": trust_level,
            
            # Attention attributes (used for constraint checking only)
            "attention_level": attention_level,
            
            # Communication attributes
            "communication_style": communication_style
        }
    
    def generate_behavioral_guidance(self, persona: Dict[str, Any]) -> str:
        """Generate behavioral guidance focused on communication and revelation patterns."""
        guidance_parts = ["Be natural and authentic in your responses."]
        
        # Communication style guidance
        communication_style = persona.get("communication_style", "")
        if communication_style and isinstance(communication_style, str):
            guidance_parts.append(f"COMMUNICATION STYLE: {communication_style}")
        
        # Trust-level guidance
        trust_level = persona.get("trust_level", "trusting")
        if trust_level == "suspicious":
            guidance_parts.append("You tend to be cautious and may want to verify recommendations.")
        else:
            guidance_parts.append("You generally trust reasonable recommendations.")
        
        # Progressive constraint revelation style guidance
        constraints_per_turn = persona.get("constraints_per_turn", 1)
        if constraints_per_turn > 2:
            guidance_parts.append("You tend to share multiple constraints when you do speak up.")
        elif constraints_per_turn == 1:
            guidance_parts.append("You typically share one constraint at a time when revealing them.")
        
        return " ".join(guidance_parts)
    
    def apply_reveal_pattern_override(self, persona: Dict[str, Any], reveal_pattern: str) -> Dict[str, Any]:
        """Apply revelation pattern overrides to persona settings.
        
        Args:
            persona: The generated persona dict
            reveal_pattern: One of "default", "upfront", "gradual"
            
        Returns:
            Modified persona dict with revelation settings overridden if needed
        """
        if reveal_pattern == "gradual":
            # Override for minimal revelation rate
            persona["constraint_reveal_probability"] = 0.5  # Minimum probability  
            persona["constraints_per_turn"] = 1  # One constraint at a time
        elif reveal_pattern == "upfront":
            # Upfront revelation is handled in LLMUserV2 logic, no persona override needed
            pass
        # "default" uses the randomly generated values as-is
        
        return persona


def generate_questioning_instruction(persona: Dict[str, Any], questioning_triggered: bool,
                                   all_progressive_constraints_revealed: bool, current_turn: int = None) -> tuple[str, bool, int]:
    """Generate questioning and verification instructions for suspicious users.

    Suspicious users will question recommendations after all progressive constraints are revealed.

    Returns:
        tuple: (instruction_string, questioning_triggered_flag, questioning_turn_or_none)
    """
    if not _should_trigger_questioning_behavior(persona, all_progressive_constraints_revealed, questioning_triggered):
        return "", questioning_triggered, None

    instruction = "IMPORTANT BEHAVIORAL INSTRUCTION: You are feeling cautious about this recommendation and want to verify it's truly the best option. Ask the agent to double-check and confirm this is really the best recommendation considering all your requirements. Use phrases like 'Are you sure?', 'Can you double-check this?', or 'Is this really the best option?'"

    # Mark as triggered after generating instructions and return the current turn
    return instruction, True, current_turn


def _should_trigger_questioning_behavior(persona: Dict[str, Any], all_progressive_constraints_revealed: bool, 
                                       questioning_triggered: bool) -> bool:
    """Check if questioning behavior should be triggered for suspicious users.
    
    Only triggers when:
    1. User has suspicious trust level
    2. All progressive constraints have been revealed  
    3. Questioning hasn't been triggered yet
    """
    return (
        persona.get("trust_level") == "suspicious" and
        all_progressive_constraints_revealed and
        not questioning_triggered
    )