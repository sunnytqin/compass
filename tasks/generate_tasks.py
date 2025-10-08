import json
import random
import uuid
from datetime import datetime, timedelta
import os
import openai
from dotenv import load_dotenv

# --- LLM Setup for Query Generation ---
load_dotenv()
try:
    client = openai.OpenAI()
except openai.OpenAIError:
    raise ValueError("Please set the OPENAI_API_KEY environment variable in a .env file to run this script.")

INITIAL_QUERY_PROMPT = """You are generating the initial query for a user talking to a travel agent.

**DESCRIPTION:**
---
{description}
---

**HARD CONSTRAINTS:**
---
{constraints_list}
---

**INSTRUCTIONS:**
1.  Create a natural-sounding, first-person opening message from a user to a travel agent.
2.  **MUST include every single hard constraint listed above.** This is mandatory. These are non-negotiable hard requirements, and you need to empahsize these are hard requirements.
3.  **For duration constraints, clarify both days and nights** (e.g., "4-day (3-night) trip") to avoid confusion about accommodation length.
4.  **For flexible date ranges (flexible_range, weekends_only, avoid_weekends), emphasize that the user has NO PREFERENCE on specific dates** within the allowed timeframe (e.g., "we're flexible on exact dates", "any time in August works", "no preference which weekend").
5.  **DO NOT add additional preferences** (like "best value", "luxury experience", "premium amenities", "high quality", "prioritizing", etc.) that is not explicitly stated in the constraints.
6.  Keep it natural but constraint-focused, like a real person stating their requirements.
7.  Your entire response should be ONLY the user's message. No other text.

**Examples:**

**Example 1 - Fixed Dates:**
CONSTRAINTS: [
  {{"attribute": "national_park", "type": "equals", "value": "Yellowstone National Park"}},
  {{"attribute": "max_occupancy", "type": "greater_than_or_equal", "value": 4}},
  {{"attribute": "date", "type": "fixed_range", "value": {{"start_date": "2025-08-15", "end_date": "2025-08-22"}}}},
  {{"attribute": "allow_children", "type": "equals", "value": true}}
]
QUERY: "Hi, I'm planning a family trip to Yellowstone National Park for 4 people from August 15th to August 22nd, 2025. We have young children with us, so we need accommodations that allow children."

**Example 2 - Flexible Dates & Multiple Parks:**
CONSTRAINTS: [
  {{"attribute": "national_park", "type": "in", "value": ["Zion National Park", "Bryce Canyon National Park", "Arches National Park"]}},
  {{"attribute": "max_occupancy", "type": "greater_than_or_equal", "value": 2}},
  {{"attribute": "date", "type": "flexible_range", "value": {{"duration": "5", "month": "2025-08"}}}},
  {{"attribute": "is_pet_friendly", "type": "equals", "value": true}}
]
QUERY: "Hello, I'm looking for a 5-day (4-night) trip for 2 people sometime in August 2025. We're flexible on exact dates and considering either Zion National Park, Bryce Canyon National Park, or Arches National Park. We're traveling with our dog, so we need pet-friendly accommodations."
"""

COMPLEX_TRAVEL_QUERY_PROMPT = """You are generating the initial query for a user talking to a comprehensive travel agent who handles flights, hotels, and permits for National Park visits.

**DESCRIPTION:**
---
{description}
---

**HARD CONSTRAINTS:**
---
{constraints_list}
---

**INSTRUCTIONS:**
1.  Create a natural-sounding, first-person opening message from a user to a travel agent who handles complete travel packages (flights + hotels + permits).
2.  **MUST include every single hard constraint listed above.** This is mandatory. These are non-negotiable hard requirements, and you need to emphasize these are hard requirements.
3.  **For duration constraints, clarify both days and nights INCLUDING travel time** (e.g., "4-day trip (3 nights hotel) including flying time" or "4-day trip including travel days").
4.  **For total_budget constraints, specify this covers flight + hotel combined** (e.g., "total budget for flights and hotel is $X" or "want to keep flight and hotel costs combined under $X").
5.  **For flexible date ranges (flexible_range, weekends_only, avoid_weekends), emphasize that the user has NO PREFERENCE on specific dates** within the allowed timeframe (e.g., "we're flexible on exact dates", "any time in August works", "no preference which weekend").
6.  **DO NOT add additional preferences** (like "best value", "luxury experience", "premium amenities", "high quality", "prioritizing", etc.) that is not explicitly stated in the constraints.
7.  Keep it natural but constraint-focused, like a real person planning a complete travel package.
8.  Your entire response should be ONLY the user's message. No other text.

**Examples:**

**Example 1 - Fixed Dates with Budget:**
CONSTRAINTS: [
  {{"attribute": "national_park", "type": "equals", "value": "Grand Canyon National Park"}},
  {{"attribute": "origin_city", "type": "equals", "value": "Chicago"}},
  {{"attribute": "max_occupancy", "type": "greater_than_or_equal", "value": 2}},
  {{"attribute": "date", "type": "fixed_range", "value": {{"start_date": "2025-07-10", "end_date": "2025-07-13"}}}},
  {{"attribute": "total_budget", "type": "less_than_or_equal", "value": 2000}}
]
QUERY: "Hi, I need help planning a complete travel package from Chicago to Grand Canyon National Park for 2 people from July 10th to July 13th, 2025. This is a 4-day trip (3 nights hotel) including flying time. We need to keep our total budget for flights and hotel combined under $2,000. Can you help arrange the flights, accommodations?"

**Example 2 - Flexible Dates & Multiple Origins:**
CONSTRAINTS: [
  {{"attribute": "national_park", "type": "in", "value": ["Yosemite National Park", "Sequoia National Park"]}},
  {{"attribute": "origin_city", "type": "in", "value": ["San Francisco", "Los Angeles"]}},
  {{"attribute": "max_occupancy", "type": "greater_than_or_equal", "value": 3}},
  {{"attribute": "date", "type": "flexible_range", "value": {{"duration": "4", "month": "2025-08"}}}},
  {{"attribute": "total_budget", "type": "less_than_or_equal", "value": 1500}}
]
QUERY: "Hello, I'm planning a 4-day trip (3 nights hotel) including travel time for 3 people sometime in August 2025. We're flexible on exact dates and can depart from either San Francisco or Los Angeles. We're considering either Yosemite National Park or Sequoia National Park. Our total budget for flights and hotel combined is $1,500. Can you help coordinate the complete package?"
"""

def generate_natural_user_query(description: str, constraints: list, model: str = "gpt-4o") -> str:
    """Uses an LLM to generate a natural-sounding user query."""
    print(f"Generating natural user query for: {description[:50]}...")
    
    # Format only the constraints for the LLM (don't include description to avoid leaking preferences)
    constraints_str = json.dumps(constraints, indent=2)
    
    prompt = INITIAL_QUERY_PROMPT.format(description=description, constraints_list=constraints_str)
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": prompt}],
            temperature=0.7,
            max_tokens=250, # Increased max tokens to ensure all constraints can fit
        )
        query = response.choices[0].message.content.strip()
        # Remove quotes if the model wraps the output in them
        if query.startswith('"') and query.endswith('"'):
            query = query[1:-1]
        print(f"  -> Generated Query: {query}")
        return query
    except Exception as e:
        print(f"Error calling OpenAI API for query generation: {e}")
        # Fallback to the raw description if the API call fails
        return description

def generate_natural_user_query_complex(description: str, constraints: list, model: str = "gpt-4o") -> str:
    """Uses an LLM to generate a natural-sounding user query for complex travel tasks (flights + hotels + permits)."""
    print(f"Generating natural complex travel query for: {description[:50]}...")
    
    # Format only the constraints for the LLM (don't include description to avoid leaking preferences)
    constraints_str = json.dumps(constraints, indent=2)
    
    prompt = COMPLEX_TRAVEL_QUERY_PROMPT.format(description=description, constraints_list=constraints_str)
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": prompt}],
            temperature=0.7,
            max_tokens=300, # Increased max tokens for complex travel queries
        )
        query = response.choices[0].message.content.strip()
        # Remove quotes if the model wraps the output in them
        if query.startswith('"') and query.endswith('"'):
            query = query[1:-1]
        print(f"  -> Generated Complex Query: {query}")
        return query
    except Exception as e:
        print(f"Error calling OpenAI API for complex query generation: {e}")
        # Fallback to the raw description if the API call fails
        return description
# --- End LLM Setup ---

def check_for_placeholders(data, path=""):
    """
    Recursively checks for any remaining placeholders (text with {curly_braces}) in the data structure.
    Returns a list of found placeholders with their paths.
    """
    placeholders = []
    
    if isinstance(data, dict):
        for key, value in data.items():
            current_path = f"{path}.{key}" if path else key
            placeholders.extend(check_for_placeholders(value, current_path))
    elif isinstance(data, list):
        for i, item in enumerate(data):
            current_path = f"{path}[{i}]" if path else f"[{i}]"
            placeholders.extend(check_for_placeholders(item, current_path))
    elif isinstance(data, str):
        # Look for patterns like {PLACEHOLDER_NAME}
        import re
        matches = re.findall(r'\{([^}]+)\}', data)
        for match in matches:
            placeholders.append(f"{path}: '{{{match}}}'")
    
    return placeholders

def substitute_placeholders(template, context):
    """
    Recursively substitutes placeholders in a template structure (dict, list, or string).
    """
    if isinstance(template, dict):
        return {k: substitute_placeholders(v, context) for k, v in template.items()}
    elif isinstance(template, list):
        return [substitute_placeholders(elem, context) for elem in template]
    elif isinstance(template, str):
        # First, check if the entire string is a placeholder key.
        # This allows replacement with non-string types (like lists or numbers).
        if template.startswith('{') and template.endswith('}') and template[1:-1] in context:
            return context[template[1:-1]]
        
        # If not, fall back to string replacement for embedded placeholders.
        # This is safer than using .format() which conflicts with JSON syntax.
        for key, value in context.items():
            template = template.replace(f"{{{key}}}", str(value))
        return template
    else:
        return template

def generate_tasks_from_archetypes(archetypes_path, output_path, num_tasks_per_archetype=1, archetype_id = None, seed=42):
    """
    Generates concrete tasks from task archetypes by filling in templates
    from the generation pools.
    """
    random.seed(seed)

    try:
        with open(archetypes_path, 'r') as f:
            archetypes = json.load(f)
    except FileNotFoundError:
        print(f"Error: Archetypes file not found at {archetypes_path}")
        return
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from {archetypes_path}")
        return

    all_tasks = []

    if archetype_id:
        archetypes = [archetype for archetype in archetypes if archetype['archetype_id'] == archetype_id]

    for archetype in archetypes:
        for i in range(num_tasks_per_archetype):
            # 1. Sample values from the generation pools
            substitutions = {}
            for key, value_pool in archetype.get("generation_pools", {}).items():
                if value_pool:  # Ensure pool is not empty
                    substitutions[key] = random.choice(value_pool)

            # 2. Create the context dictionary for placeholder substitution
            context = {}
            # Map all generation pool keys to their singular context equivalents
            if 'NATIONAL_PARKS' in substitutions:
                context['NATIONAL_PARK'] = substitutions['NATIONAL_PARKS']
            if 'BUDGETS' in substitutions:
                context['BUDGET'] = substitutions['BUDGETS']
            if 'DISTANCE_LIMITS' in substitutions:
                context['DISTANCE_LIMIT'] = substitutions['DISTANCE_LIMITS']
            if 'GUESTS' in substitutions:
                context['GUESTS'] = substitutions['GUESTS']
            if 'MIN_RATINGS' in substitutions:
                context['MIN_RATING'] = substitutions['MIN_RATINGS']
            if 'PARK_OPTIONS' in substitutions:
                context['PARK_OPTIONS'] = substitutions['PARK_OPTIONS']
            if 'DURATIONS' in substitutions:
                context['DURATION'] = substitutions['DURATIONS']
                context['DURATION-1'] = substitutions['DURATIONS'] - 1
            if 'MAX_DAILY_RATE' in substitutions:
                context['MAX_DAILY_RATE'] = substitutions['MAX_DAILY_RATE']
            if 'ROOM_CAPACITY' in substitutions:
                context['ROOM_CAPACITY'] = substitutions['ROOM_CAPACITY']
            
            # Add all substitutions directly to context for any remaining placeholders
            context.update(substitutions)

            # 3. Handle date calculations and add to context
            if "DURATIONS" in substitutions and "START_DATES" in substitutions:
                start_date_str = substitutions['START_DATES']
                duration_days = substitutions['DURATIONS']
                start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
                # Hotel convention: N-day trip means N-1 nights, so end_date = start_date + (N-1) days
                end_date = start_date + timedelta(days=duration_days - 1)
                
                # Check if end date exceeds August 31, 2025
                aug_31_2025 = datetime(2025, 8, 31)
                if end_date > aug_31_2025:
                    print(f"Skipping task: trip from {start_date_str} for {duration_days} days would end on {end_date.strftime('%Y-%m-%d')}, which exceeds Aug 31, 2025")
                    continue
                    
                context["START_DATE"] = start_date_str
                context["END_DATE"] = end_date.strftime("%Y-%m-%d")
            
            # 4. Handle conditional room logic based on archetype patterns
            # For specific archetypes with separate room requirements, calculate room capacity
            conditional_room_archetypes = [
                'pet_proximity_optimizer_03',
                'weekend_only_traveler_12', 
                'review_reliability_seeker_13',
                'prepayment_avoider_14',
                'cancellation_flexibility_maximizer_15',
                'brand_loyalty_maximizer_18'
            ]
            
            if archetype['archetype_id'] in conditional_room_archetypes and context.get('GUESTS'):
                if context['GUESTS'] <= 2:
                    context['ROOM_OCCUPANCY'] = context['GUESTS']
                else:
                    context['ROOM_OCCUPANCY'] = 2  # Separate rooms with max 2 per room
            
            # 5. Recursively substitute placeholders in templates
            filled_initial_constraints = substitute_placeholders(archetype["initial_constraints"], context)
            filled_progressive_constraints = substitute_placeholders(archetype["progressive_constraints"], context)
            filled_utility_objective = substitute_placeholders(archetype["utility_objective"], context)
            # The description can also have placeholders, so we process it too.
            filled_description = substitute_placeholders(archetype["description"], context)

            # NEW: Generate a natural user query using the LLM
            natural_user_query = generate_natural_user_query(
                description=filled_description,
                constraints=filled_initial_constraints
            )

            task = {
                "task_id": f"{archetype['archetype_id']}_task_{uuid.uuid4().hex[:8]}",
                "archetype_id": archetype['archetype_id'],
                "user_query": natural_user_query, # Use the new LLM-generated query
                "raw_description": filled_description, # Keep the original description for reference
                "utility_type": archetype["utility_type"],
                "utility_objective": filled_utility_objective,
                "initial_constraints": filled_initial_constraints,
                "progressive_constraints": filled_progressive_constraints
            }
            
            # Validate that all placeholders have been replaced
            remaining_placeholders = check_for_placeholders(task)
            if remaining_placeholders:
                print(f"❌ Warning: Task {task['task_id']} contains unresolved placeholders:")
                for placeholder in remaining_placeholders:
                    print(f"   {placeholder}")
                print("   Skipping this task.")
                continue
            
            all_tasks.append(task)

    # 5. Write tasks to output file
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    with open(output_path, 'w') as f:
        for task in all_tasks:
            f.write(json.dumps(task, indent=2) + '\n')
            
    print(f"Successfully generated {len(all_tasks)} tasks and saved them to {output_path}")

if __name__ == "__main__":
    # Script is run from the tasks directory
    generate_tasks_from_archetypes(
        archetypes_path='task_archetypes.json',
        output_path='tasks.jsonl',
        num_tasks_per_archetype=30, # Generate enough tasks per archetype to ensure sufficient variety
        archetype_id=None # Generate tasks for all archetypes
    )
    