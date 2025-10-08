# User Simulators Documentation

This directory contains two parallel user simulators for different task types in the TravelPlanner Utility Maximization Benchmark.

## Simulators Overview

### 1. LLMUserV2 (`llm_user_v2.py`)
**Purpose**: Hotel-only booking tasks
- Focuses on hotel accommodation recommendations
- Uses hotel-specific prompts and text utilities
- Optimizes for single-domain constraints (hotel amenities, location, pricing)

### 2. LLMUserItinerary (`llm_user_itinerary.py`)  
**Purpose**: Comprehensive travel packages (flights + hotel + permits)
- Handles multi-domain travel planning
- Uses itinerary-specific prompts and text utilities  
- Optimizes across flights, hotels, and permit requirements

## Key Differences

### Task Format Support
- **Hotel tasks**: Simple constraint structure focused on accommodation attributes
- **Itinerary tasks**: Complex constraint structure including flight times, permit requirements, multi-component optimization

### Utility Objective Handling
- **Hotel**: Hotel amenities (`has_spa`, `has_pool`, `review_score`)
- **Itinerary**: Cross-domain attributes (`outbound_departure_time`, `flight_has_wifi`, `hotel_star_rating`, `total_budget`)

### Constraint Checking
- **Hotel**: Uses `prompts_v2.py` with hotel-focused examples
- **Itinerary**: Uses `prompts_itinerary.py` with travel package examples

### Text Processing
- **Hotel**: `text_utils.py` - Hotel-specific attribute mapping
- **Itinerary**: `text_utils_itinerary.py` - Comprehensive travel attribute mapping

## Usage Examples

### Hotel Task Usage
```python
from src.utility_benchmark.user.llm_user_v2 import LLMUserV2

hotel_task = {
    "utility_type": "continuous_metric",
    "utility_objective": {"attribute": "price", "goal": "minimize"},
    "initial_constraints": [
        {"attribute": "national_park", "type": "equals", "value": "Yosemite"},
        {"attribute": "has_pool", "type": "equals", "value": True}
    ],
    # ... other hotel task fields
}

user_sim = LLMUserV2(hotel_task, model_name="gpt-4o")
```

### Itinerary Task Usage  
```python
from src.utility_benchmark.user.llm_user_itinerary import LLMUserItinerary

itinerary_task = {
    "utility_type": "maximal_attribute_satisfaction", 
    "utility_objective": {
        "target_attributes": [
            {"attribute": "outbound_departure_time", "operator": "less_than", "value": "12:00"},
            {"attribute": "flight_has_wifi", "operator": "equals", "value": True},
            {"attribute": "hotel_has_restaurant", "operator": "equals", "value": True}
        ]
    },
    "initial_constraints": [
        {"attribute": "origin_city", "type": "equals", "value": "JFK"},
        {"attribute": "total_budget", "type": "less_than_or_equal", "value": 3200}
    ],
    # ... other itinerary task fields
}

user_sim = LLMUserItinerary(itinerary_task, model_name="gpt-4o")
```

## Shared Components

Both simulators share core utilities:
- **PersonaManager**: Handles user persona generation and behavioral guidance
- **LLMCommunicator**: Unified LLM interaction interface
- **Core Logic**: Progressive constraint revelation, termination conditions, questioning behavior

## Testing

Run the test scripts to verify functionality:
- `test_itinerary_simulator.py` - Tests itinerary simulator with sample travel package task
- Basic import and functionality testing without requiring API calls

## Integration Path

For eventual consolidation:
1. Both simulators use the same core architecture
2. Differences are isolated in prompts, text utilities, and utility objective handling
3. Can be merged using a `task_mode` parameter once itinerary simulator is proven stable
4. Shared utility classes require no changes for consolidation