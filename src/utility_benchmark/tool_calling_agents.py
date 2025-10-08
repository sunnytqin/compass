import os
import sys
import json
import openai
import litellm
from anthropic import Anthropic
from typing import List, Dict, Any, Optional
import importlib
import time
from datetime import datetime

from src.utility_benchmark.prompts import TOOL_SCHEMAS
from src.utility_benchmark.token_tracker import TokenTracker
from src.utility_benchmark.model_handlers import ModelHandler, ModelConfig
from src.utility_benchmark.json_cleaner import extract_json_from_response


# Ensure the parent directory is in the system path to find other modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# --- Setup sys.path ---
# This setup is crucial for dynamically loading tool modules
original_cwd = os.getcwd()
# Change to the directory of this file to handle relative paths correctly
os.chdir(os.path.dirname(os.path.abspath(__file__)))
# Add the tools directory to the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'tools')))
# Restore original CWD
os.chdir(original_cwd)


# Model configuration is now handled in model_handlers.py

# --- Tool Utilities ---
def to_string(data) -> str:
    """Converts tool output to a string format."""
    if data is None:
        return str(None)
    # The original script returned pandas DataFrames for some tools.
    # In a real scenario, you might format this better, but for now, str() is fine.
    return str(data)

def get_tool_call_id(tool_call):
    """Get tool call ID from either dict format (Claude) or object format (Qwen)."""
    if hasattr(tool_call, 'id'):
        return tool_call.id
    return tool_call.get('id')

def get_tool_call_name(tool_call):
    """Get function name from either dict format (Claude) or object format (Qwen)."""
    if hasattr(tool_call, 'function'):
        return tool_call.function.name
    return tool_call['function']['name']

def get_tool_call_arguments(tool_call):
    """Get function arguments from either dict format (Claude) or object format (Qwen)."""
    if hasattr(tool_call, 'function'):
        return tool_call.function.arguments
    return tool_call['function']['arguments']

class ToolAgent:
    def __init__(self, model_name: str = "gpt-4o", tools_list: List[str] = None, **model_kwargs):
        self.model_name = model_name
        self.tools_list = tools_list or []
        
        # Initialize model handler for unified model management
        self.model_handler = ModelHandler(model_name, **model_kwargs)
        self.provider = self.model_handler.provider
        self.use_direct_client = self.model_handler.use_direct_client
        
        # Keep these for backward compatibility
        self.anthropic_client = self.model_handler.anthropic_client
        self.model_params = self.model_handler.model_params
        
        self.schemas = TOOL_SCHEMAS
        self.func_name_to_tool_key = self._create_function_mapping()

        self.tools_map = self._load_tools(self.tools_list)
        self.tool_definitions = self._create_tool_definitions()
        self.notebook = self.tools_map.get('notebook')
        
        # Initialize token tracker for this agent
        self.token_tracker = TokenTracker()
    
    def _create_function_mapping(self) -> Dict[str, str]:
        """Creates a mapping from function names to tool keys."""
        mapping = {}
        
        # Direct mappings for most tools
        for k, v in self.schemas.items():
            func_name = v.get('name', '')
            if func_name:
                mapping[func_name] = k
        
        # Special mappings for utils functions that map to the same tool
        mapping['get_weekday'] = 'utils'
        mapping['calculate'] = 'utils'
        
        # Special mappings for accommodations functions
        mapping['AccommodationSearch'] = 'accommodations'
        mapping['get_hotel_details'] = 'accommodations'
        mapping['get_room_details'] = 'accommodations'
        mapping['search_location_name'] = 'accommodations'
        
        # Special mappings for flights functions
        mapping['search_airports'] = 'flights'
        mapping['search_flights'] = 'flights'
        mapping['get_flight_details'] = 'flights'
        mapping['get_airport_coordinates'] = 'flights'
        
        # Special mappings for permits functions
        mapping['list_permits'] = 'permits'
        mapping['search_permit_availability'] = 'permits'
        
        # Special mappings for distance estimator
        mapping['calculate_distance'] = 'distance_estimator'
        
        # Special mappings for additional recommendation tools
        mapping['recommend_flight'] = 'recommender'
        mapping['recommend_permit'] = 'recommender'
        
        return mapping

    def _load_tools(self, tools_list: List[str]) -> Dict[str, Any]:
        """Dynamically imports and instantiates tool classes."""
        class_name_map = {
            "flights": "Flights",
            "permits": "Permits",
            "distance_estimator": "DistanceEstimator",
            "attractions": "Attractions",
            "accommodations": "Accommodations",
            "restaurants": "Restaurants",
            "googleDistanceMatrix": "GoogleDistanceMatrix",
            "cities": "Cities",
            "notebook": "Notebook",
            "planner": "Planner",
            "recommender": "Recommender",
            "utils": "UtilsTools",
        }
        tools_map = {}
        for tool_name in tools_list:
            if tool_name not in class_name_map:
                 # print(f"Warning: Tool '{tool_name}' is not a known tool and will be skipped.")
                 continue
            try:
                # The module path is now relative to the `tools` directory
                # Handle special case for distanceEstimator (camelCase directory)
                module_name = "distanceEstimator" if tool_name == "distance_estimator" else tool_name
                module = importlib.import_module(f"tools.{module_name}.apis")
                
                class_name = class_name_map.get(tool_name)
               
                tools_map[tool_name] = getattr(module, class_name)()

            except (ModuleNotFoundError, AttributeError) as e:
                print(f"Warning: Could not load tool '{tool_name}': {e}")
        return tools_map


    def _execute_tool(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """Executes a tool and returns the output as a string."""
        # print(f"\n🔧 [TOOL DEBUG] Attempting to call tool: '{tool_name}'")
        # print(f"🔧 [TOOL DEBUG] Arguments: {tool_args}")

        # Performance tracking
        tool_start_time = time.time()
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

        tool_output = ""
        try:
            tool_key = self.func_name_to_tool_key.get(tool_name)
            # print(f"🔧 [TOOL DEBUG] Mapped to tool_key: '{tool_key}'")
            
            if not tool_key:
                error_msg = f"Error: Tool with function name '{tool_name}' not found."
                # print(f"❌ [TOOL DEBUG] {error_msg}")
                # print(f"🔧 [TOOL DEBUG] Available function mappings: {list(self.func_name_to_tool_key.keys())}")
                return error_msg

            tool_instance = self.tools_map.get(tool_key)
            if not tool_instance:
                error_msg = f"Error: Tool implementation for '{tool_key}' not found."
                # print(f"❌ [TOOL DEBUG] {error_msg}")
                # print(f"🔧 [TOOL DEBUG] Available tools: {list(self.tools_map.keys())}")
                return error_msg

            # print(f"🔧 [TOOL DEBUG] Found tool instance: {type(tool_instance).__name__}")
            
            # Special handling for utils tools with specific method calls
            if tool_key == 'utils':
                # print(f"🔧 [TOOL DEBUG] Executing utils tool method: {tool_name}")
                if tool_name == 'get_weekday':
                    tool_output = tool_instance.get_weekday(**tool_args)
                elif tool_name == 'calculate':
                    tool_output = tool_instance.calculate(**tool_args)
                else:
                    error_msg = f"Error: Unknown utils method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for accommodations tools with specific method calls
            elif tool_key == 'accommodations':
                # print(f"🔧 [TOOL DEBUG] Executing accommodations tool method: {tool_name}")
                if tool_name == 'AccommodationSearch':
                    tool_output = tool_instance.search_hotels(**tool_args)
                elif tool_name == 'get_hotel_details':
                    tool_output = tool_instance.get_hotel_details(**tool_args)
                elif tool_name == 'get_room_details':
                    tool_output = tool_instance.get_room_details(**tool_args)
                elif tool_name == 'search_location_name':
                    tool_output = tool_instance.search_location_name(**tool_args)
                else:
                    error_msg = f"Error: Unknown accommodations method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for notebook tool
            elif tool_key == 'notebook':
                # print(f"🔧 [TOOL DEBUG] Executing notebook tool method: {tool_name}")
                if tool_name == 'Notebook':
                    tool_output = tool_instance.notebook(**tool_args)
                else:
                    error_msg = f"Error: Unknown notebook method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for flights tool
            elif tool_key == 'flights':
                # print(f"🔧 [TOOL DEBUG] Executing flights tool method: {tool_name}")
                if tool_name == 'search_airports':
                    tool_output = tool_instance.search_airports(**tool_args)
                elif tool_name == 'search_flights':
                    tool_output = tool_instance.search_flights(**tool_args)
                elif tool_name == 'get_flight_details':
                    tool_output = tool_instance.get_flight_details(**tool_args)
                elif tool_name == 'get_airport_coordinates':
                    tool_output = tool_instance.get_airport_coordinates(**tool_args)
                else:
                    error_msg = f"Error: Unknown flights method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for permits tool
            elif tool_key == 'permits':
                # print(f"🔧 [TOOL DEBUG] Executing permits tool method: {tool_name}")
                if tool_name == 'list_permits':
                    tool_output = tool_instance.list_permits(**tool_args)
                elif tool_name == 'search_permit_availability':
                    tool_output = tool_instance.search_permit_availability(**tool_args)
                else:
                    error_msg = f"Error: Unknown permits method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for distance estimator tool
            elif tool_key == 'distance_estimator':
                # print(f"🔧 [TOOL DEBUG] Executing distance estimator tool method: {tool_name}")
                if tool_name == 'calculate_distance':
                    tool_output = tool_instance.run(**tool_args)
                else:
                    error_msg = f"Error: Unknown distance estimator method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # Special handling for recommender tool
            elif tool_key == 'recommender':
                # print(f"🔧 [TOOL DEBUG] Executing recommender tool method: {tool_name}")
                if tool_name == 'recommend_hotel':
                    tool_output = tool_instance.recommend_hotel(**tool_args)
                elif tool_name == 'recommend_flight':
                    tool_output = tool_instance.recommend_flight(**tool_args)
                elif tool_name == 'recommend_permit':
                    tool_output = tool_instance.recommend_permit(**tool_args)
                else:
                    error_msg = f"Error: Unknown recommender method '{tool_name}'"
                    # print(f"❌ [TOOL DEBUG] {error_msg}")
                    return error_msg
            # The `run` method in each tool's API is the designated entry point.
            elif hasattr(tool_instance, 'run'):
                # print(f"🔧 [TOOL DEBUG] Executing tool using 'run' method")
                tool_output = tool_instance.run(**tool_args)
            else:
                # Fallback for older tools that might not have a `run` method,
                # though the current standard is to use `run`.
                # This assumes the tool class itself is callable.
                # print(f"🔧 [TOOL DEBUG] Executing tool as callable")
                tool_output = tool_instance(**tool_args)
            
            # print(f"✅ [TOOL DEBUG] Tool execution successful!")
            # print(f"🔧 [TOOL DEBUG] Raw output type: {type(tool_output)}")
            # print(f"🔧 [TOOL DEBUG] Raw output (first 500 chars): {str(tool_output)[:500]}...")
            
            if tool_key == 'recommender':
                # print("\n--- Recommender Tool Output ---")
                # print(tool_output)
                # print("-----------------------------\n")
                pass

            final_output = to_string(tool_output)
            # print(f"🔧 [TOOL DEBUG] Final output length: {len(final_output)} chars")
            # print(f"🔧 [TOOL DEBUG] Tool call completed successfully\n")

            # Performance tracking
            tool_duration = time.time() - tool_start_time
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

            return final_output

        except Exception as e:
            error_msg = f"Error executing tool {tool_name}: {e}"
            # print(f"❌ [TOOL DEBUG] Exception occurred: {e}")
            # print(f"❌ [TOOL DEBUG] Exception type: {type(e)}")
            import traceback
            # print(f"❌ [TOOL DEBUG] Traceback: {traceback.format_exc()}")
            # print(f"❌ [AGENT] Error executing tool '{tool_name}': {e}")

            # Performance tracking for errors
            tool_duration = time.time() - tool_start_time
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

            return error_msg

    def _convert_tools_for_anthropic(self, tool_definitions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert OpenAI tool format to Anthropic tool format."""
        anthropic_tools = []
        for tool_def in tool_definitions:
            if tool_def.get("type") == "function":
                function = tool_def["function"]
                anthropic_tool = {
                    "name": function["name"],
                    "description": function.get("description", ""),
                    "input_schema": function.get("parameters", {})
                }
                anthropic_tools.append(anthropic_tool)
        return anthropic_tools
    
    def _convert_messages_for_anthropic(self, messages: List[Dict[str, Any]]) -> tuple:
        """Convert LiteLLM message format to Anthropic format (system + messages)."""
        system_message = ""
        anthropic_messages = []
        
        for msg in messages:
            if msg.get("role") == "system":
                system_message = msg.get("content", "")
            elif msg.get("role") in ["user", "assistant"]:
                # Handle tool calls in assistant messages
                if msg.get("tool_calls"):
                    content = []
                    if msg.get("content"):
                        content.append({"type": "text", "text": msg["content"]})
                    
                    for tool_call in msg["tool_calls"]:
                        content.append({
                            "type": "tool_use",
                            "id": get_tool_call_id(tool_call),
                            "name": get_tool_call_name(tool_call),
                            "input": json.loads(get_tool_call_arguments(tool_call))
                        })
                    
                    anthropic_messages.append({
                        "role": "assistant",
                        "content": content
                    })
                elif msg.get("content"):
                    anthropic_messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
            elif msg.get("role") == "tool":
                # Convert tool response
                anthropic_messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": msg["tool_call_id"],
                        "content": msg["content"]
                    }]
                })
        
        return system_message, anthropic_messages
    
    def _extract_json_from_response(self, content: str) -> Optional[Dict[str, Any]]:
        """
        Extract JSON object from response content using multiple strategies.

        Delegates to json_cleaner.extract_json_from_response for comprehensive
        model-specific JSON cleaning and extraction.

        Args:
            content: The raw response content from the model

        Returns:
            Dictionary containing the parsed JSON, or None if no valid JSON found
        """
        # Debug information for Claude and Gemini models
        if "claude" in self.model_name.lower() or "gemini" in self.model_name.lower():
            model_type = "CLAUDE" if "claude" in self.model_name.lower() else "GEMINI"
            print(f"🔍 [{model_type} DEBUG] Content length: {len(content)} chars")
            print(f"🔍 [{model_type} DEBUG] Starts with '{{': {content.strip().startswith('{')} | Ends with '}}': {content.strip().endswith('}')}")
            # Show first and last 100 chars to debug structure
            if len(content) > 200:
                print(f"🔍 [{model_type} DEBUG] First 100 chars: {repr(content[:100])}")
                print(f"🔍 [{model_type} DEBUG] Last 100 chars: {repr(content[-100:])}")

        # Use the centralized JSON cleaner module
        return extract_json_from_response(content, self.model_name)

    def _convert_anthropic_response_to_litellm_format(self, response) -> Dict[str, Any]:
        """Convert Anthropic response to LiteLLM format."""
        content = ""
        tool_calls = []

        # Debug logging for Claude responses
        if hasattr(response, 'content'):
            # print(f"[CLAUDE DEBUG] Response has content attribute, {len(response.content)} blocks")
            for i, block in enumerate(response.content):
                if hasattr(block, 'type'):
                    # print(f"[CLAUDE DEBUG] Block {i}: type={block.type}")
                    if block.type == "text":
                        text = getattr(block, 'text', '')
                        # print(f"[CLAUDE DEBUG] Text block length: {len(text)} chars")
                        content += text
                    elif block.type == "tool_use":
                        tool_calls.append({
                            "id": block.id,
                            "type": "function",
                            "function": {
                                "name": block.name,
                                "arguments": json.dumps(block.input)
                            }
                        })
        else:
            print(f"[CLAUDE DEBUG] Response does not have 'content' attribute")
            print(f"[CLAUDE DEBUG] Response type: {type(response)}")
            print(f"[CLAUDE DEBUG] Response attributes: {dir(response)}")

        print(f"[CLAUDE DEBUG] Final content length: {len(content)} chars")
        print(f"[CLAUDE DEBUG] Tool calls: {len(tool_calls)}")

        return {
            "role": "assistant",
            "content": content if content else None,
            "tool_calls": tool_calls if tool_calls else None
        }

    def get_agent_response(self, messages: List[Dict], turn_number: int = 1) -> Dict[str, Any]:
        """
        Gets the agent's response for the current turn, including any necessary tool calls.
        This method will loop until a final response for the user is generated.
        It returns the final message content and a list of tool calls made.
        """
        # print(f"\n🤖 [AGENT DEBUG] Getting agent response for turn {turn_number}...")
        # print(f"🤖 [AGENT DEBUG] Model: {self.model_name}, Provider: {self.provider}")
        # print(f"🤖 [AGENT DEBUG] Number of messages in history: {len(messages)}")

        local_messages = list(messages) # Make a copy to avoid modifying the history in place
        tool_calls_this_turn = []
        turn_token_metrics = []  # Track token metrics for each API call in this turn

        # Track cumulative time for this agent turn
        agent_llm_time = 0.0
        agent_tool_time = 0.0
        llm_call_count = 0

        while True:
            try:
                # print(f"\n🤖 [AGENT DEBUG] Starting LLM call #{llm_call_count + 1}...")
                # print(f"🤖 [AGENT DEBUG] Current message count: {len(local_messages)}")

                # Track LLM call timing
                llm_start_time = time.time()
                llm_call_count += 1
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                # print(f"🤖 [AGENT DEBUG] Timestamp: {timestamp}")

                if self.use_direct_client and self.anthropic_client:
                    # Use direct Anthropic client
                    # print(f"🤖 [AGENT DEBUG] Using direct Anthropic client...")

                    system_message, anthropic_messages = self._convert_messages_for_anthropic(local_messages)
                    anthropic_tools = self._convert_tools_for_anthropic(self.tool_definitions)

                    # Prepare call parameters
                    call_params = {
                        "model": self.model_name,
                        "messages": anthropic_messages,
                        "max_tokens": 4096,  # Anthropic requires max_tokens
                        **{k: v for k, v in self.model_params.items() if k not in ["model"]}
                    }

                    if system_message:
                        call_params["system"] = system_message

                    if anthropic_tools:
                        call_params["tools"] = anthropic_tools

                    # Remove response_format for Anthropic (not supported)
                    call_params.pop("response_format", None)

                    response = self.anthropic_client.messages.create(**call_params)
                    response_message = self._convert_anthropic_response_to_litellm_format(response)

                    # Create mock response object for token tracking
                    mock_response = type('MockResponse', (), {
                        'usage': type('Usage', (), {
                            'prompt_tokens': getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
                            'completion_tokens': getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
                            'total_tokens': (getattr(response.usage, 'input_tokens', 0) + getattr(response.usage, 'output_tokens', 0)) if hasattr(response, 'usage') else 0
                        })()
                    })()

                    api_call_metrics = self.token_tracker.extract_token_metrics(
                        mock_response, turn_number, self.model_name
                    )
                    turn_token_metrics.append(api_call_metrics)

                else:
                    # Use ModelHandler for all other models (including vLLM)
                    # print(f"🤖 [AGENT DEBUG] Using ModelHandler for {self.provider} provider...")
                    # print(f"🤖 [AGENT DEBUG] Number of tools available: {len(self.tool_definitions)}")

                    # Remove response_format for Qwen models - conflicts with thinking mode
                    completion_kwargs = {
                        "messages": local_messages,
                        "tools": self.tool_definitions,
                    }

                    # Only add response_format for non-Qwen models
                    if "qwen" not in self.model_name.lower():
                        completion_kwargs["response_format"] = {"type": "json_object"}
                        # print(f"🤖 [AGENT DEBUG] Response format: JSON object")
                    else:
                        print(f"🤖 [AGENT DEBUG] Response format: None (Qwen model)")

                    # print(f"🤖 [AGENT DEBUG] Calling model_handler.create_completion()...")
                    response_message, usage_stats = self.model_handler.create_completion(**completion_kwargs)
                    # print(f"🤖 [AGENT DEBUG] Received response from model_handler")
                    
                    
                    # Create mock response object for token tracking compatibility
                    mock_response = type('MockResponse', (), {
                        'usage': type('Usage', (), usage_stats)()
                    })()
                    
                    # Track token metrics for this API call
                    api_call_metrics = self.token_tracker.extract_token_metrics(
                        mock_response, turn_number, self.model_name
                    )
                    turn_token_metrics.append(api_call_metrics)
                
                # Track LLM completion time
                llm_duration = time.time() - llm_start_time
                agent_llm_time += llm_duration
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

                # Extract token count from the last metric if available
                token_count = "unknown"
                if turn_token_metrics:
                    last_metric = turn_token_metrics[-1]
                    if isinstance(last_metric, dict) and 'total_tokens' in last_metric:
                        token_count = last_metric['total_tokens']


                # print(f"🤖 [AGENT DEBUG] Response received successfully from {self.provider}")
                # print(f"🤖 [AGENT DEBUG] Response has tool_calls: {response_message.get('tool_calls') is not None}")
                # if response_message.get('tool_calls'):
                #     print(f"🤖 [AGENT DEBUG] Number of tool calls: {len(response_message.get('tool_calls'))}")
            except litellm.ContextWindowExceededError as e:
                # Re-raise context window errors to be handled at task level
                raise e
            except Exception as e:
                # Enhanced error handling for different providers
                error_msg = f"Error calling {self.provider} model '{self.model_name}': {e}"
                print(f"❌ [AGENT ERROR] {error_msg}")
                
                # Return error response in expected format
                return {
                    "dialogue": f"I encountered an error: {error_msg}",
                    "formal_recommendation": None,
                    "tool_calls": [],
                    "tool_responses": [],
                    "token_metrics": self._empty_turn_metrics(turn_number)
                }


            if not response_message.get("tool_calls"):
                # print(f"🤖 [AGENT DEBUG] No tool calls in response, preparing final response...")
                
                # Print summary of all tool calls made this turn
                if tool_calls_this_turn:
                    # print(f"\n[AGENT TOOL CALLS SUMMARY] Made {len(tool_calls_this_turn)} tool call(s) this turn:")
                    for i, call in enumerate(tool_calls_this_turn):
                        args = json.loads(get_tool_call_arguments(call)) if get_tool_call_arguments(call) else {}
                        # print(f"  {i+1}. {get_tool_call_name(call)} - Args: {args}")
                        pass
                else:
                    # print(f"\n[AGENT TOOL CALLS SUMMARY] No tool calls made this turn")
                    pass
                
                # Extract ONLY tool responses from this turn (not from conversation history)
                # Tool responses are only the ones we added during this turn's loop
                tool_responses = []
                # Find where the current turn started in local_messages
                turn_start_index = len(messages)  # Everything after the original conversation history
                for i in range(turn_start_index, len(local_messages)):
                    msg = local_messages[i]
                    if isinstance(msg, dict) and msg.get("role") == "tool":
                        tool_responses.append({
                            "tool_call_id": msg.get("tool_call_id"),
                            "name": msg.get("name"),
                            "content": msg.get("content")
                        })
                
                # Parse JSON response to extract formal recommendation
                formal_recommendation = None
                dialogue_content = response_message.get("content")
                
                # Enhanced JSON extraction with multiple strategies
                json_response = self._extract_json_from_response(response_message.get("content"))
                
                if json_response:
                    dialogue_content = json_response.get("message", response_message.get("content"))

                    # Extract formal recommendation
                    formal_rec = json_response.get("formal_recommendation")
                    if formal_rec and formal_rec != "None":
                        formal_recommendation = formal_rec

                        # Count packages based on structure (hotel vs itinerary mode)
                        if isinstance(formal_rec, dict):
                            if 'itinerary' in formal_rec:
                                # Itinerary mode: count packages from flight, hotel, and permit components
                                itinerary = formal_rec.get('itinerary', {})

                                # Safely extract package_ids from each component
                                flight_data = itinerary.get('flight', {})
                                hotel_data = itinerary.get('hotel', {})
                                permit_data = itinerary.get('permit', {})

                                # Handle both dict and list cases for each component
                                flight_packages = flight_data.get('package_id', []) if isinstance(flight_data, dict) else []
                                hotel_packages = hotel_data.get('package_id', []) if isinstance(hotel_data, dict) else []
                                permit_packages = permit_data.get('package_id', []) if isinstance(permit_data, dict) else []

                                total_packages = (
                                    len(flight_packages) +
                                    len(hotel_packages) +
                                    len(permit_packages)
                                )
                                print(f"✅ [JSON] Successfully extracted formal recommendation: {total_packages} packages (itinerary mode)")
                            else:
                                # Hotel mode: count packages from package_ids directly
                                package_count = len(formal_rec.get('package_ids', []))
                                print(f"✅ [JSON] Successfully extracted formal recommendation: {package_count} packages (hotel mode)")
                        elif isinstance(formal_rec, list):
                            # Handle case where formal_rec is a list of package IDs
                            package_count = len(formal_rec)
                            print(f"✅ [JSON] Successfully extracted formal recommendation: {package_count} packages (list format)")
                        else:
                            print(f"⚠️ [JSON] Unexpected formal_recommendation type: {type(formal_rec)}")
                    else:
                        print(f"📝 [JSON] Valid JSON found but no formal recommendation")
                else:
                    # No valid JSON found, use original content as dialogue
                    print(f"⚠️ [JSON] No valid JSON structure found in response")
                    # Show full response for Claude debugging
                    full_content = response_message.get("content", "")
                    if self.provider == "anthropic" or "claude" in self.model_name.lower():
                        # print(f"⚠️ [CLAUDE DEBUG] Full response content:")
                        print(f"Content type: {type(full_content)}")
                        print(f"Content length: {len(full_content)} chars")
                        if full_content:
                            # Show first 1000 chars for Claude debugging
                            print(f"Content preview: {full_content[:1000]}")
                        else:
                            print("Content is empty or None")
                    else:
                        # For non-Claude models, show shorter sample
                        sample_content = full_content
                        if len(sample_content) > 300:
                            sample_content = sample_content[:300] + "..."
                        print(f"⚠️ [RESPONSE SAMPLE]: {sample_content}")
                    pass
                
                # Calculate aggregated token metrics for this turn
                aggregated_turn_metrics = self._aggregate_turn_token_metrics(
                    turn_token_metrics, turn_number
                )
                
                # Print agent turn summary
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                total_agent_time = agent_llm_time + agent_tool_time
                # print(f"[AGENT SUMMARY] {timestamp} Turn complete in {total_agent_time:.2f}s "
                #       f"(LLM: {agent_llm_time:.2f}s/{llm_call_count} calls, Tools: {agent_tool_time:.2f}s/{len(tool_calls_this_turn)} calls)")

                final_response = {
                    "dialogue": dialogue_content,
                    "formal_recommendation": formal_recommendation,
                    "tool_calls": tool_calls_this_turn,
                    "tool_responses": tool_responses,
                    "token_metrics": aggregated_turn_metrics
                }
                return final_response
            else:
                # Execute tool calls and append results to the local message history
                # print(f"🤖 [AGENT DEBUG] Agent wants to make {len(response_message.get('tool_calls'))} tool call(s)")

                tool_batch_start = time.time()
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

                local_messages.append(response_message)
                tool_calls_this_turn.extend(response_message.get("tool_calls"))

                for i, tool_call in enumerate(response_message.get("tool_calls")):
                    # print(f"🤖 [AGENT DEBUG] Processing tool call {i+1}/{len(response_message.get('tool_calls'))}")
                    # print(f"🤖 [AGENT DEBUG] Tool call ID: {get_tool_call_id(tool_call)}")
                    # print(f"🤖 [AGENT DEBUG] Function name: {get_tool_call_name(tool_call)}")
                    # print(f"🤖 [AGENT DEBUG] Raw arguments: {get_tool_call_arguments(tool_call)}")

                    try:
                        parsed_args = json.loads(get_tool_call_arguments(tool_call))
                        # print(f"🤖 [AGENT DEBUG] Parsed arguments: {parsed_args}")
                    except json.JSONDecodeError as e:
                        # print(f"❌ [AGENT DEBUG] Failed to parse tool arguments: {e}")
                        parsed_args = {}

                    # Debug print for tool call tracking
                    tool_call_number = len(tool_calls_this_turn) + 1
                    # print(f"[TOOL CALL #{tool_call_number}] {get_tool_call_name(tool_call)} - Args: {parsed_args}")

                    tool_output = self._execute_tool(
                        get_tool_call_name(tool_call),
                        parsed_args
                    )
                    local_messages.append({
                        "tool_call_id": get_tool_call_id(tool_call),
                        "role": "tool",
                        "name": get_tool_call_name(tool_call),
                        "content": tool_output,
                    })

                # Track tool batch time
                tool_batch_duration = time.time() - tool_batch_start
                agent_tool_time += tool_batch_duration
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                # print(f"🤖 [AGENT DEBUG] Tool batch completed in {tool_batch_duration:.2f}s")
                # print(f"🤖 [AGENT DEBUG] Looping back for next LLM call...")

    def _aggregate_turn_token_metrics(self, turn_token_metrics: List[Dict[str, Any]], turn_number: int) -> Dict[str, Any]:
        """
        Aggregate token metrics from multiple API calls within a single turn.
        
        Args:
            turn_token_metrics: List of token metrics from each API call in the turn
            turn_number: Current turn number
            
        Returns:
            Aggregated token metrics for the entire turn
        """
        if not turn_token_metrics:
            return self._empty_turn_metrics(turn_number)
        
        # Sum up all token counts across API calls in this turn
        total_prompt_tokens = sum(m.get("prompt_tokens", 0) for m in turn_token_metrics)
        total_completion_tokens = sum(m.get("completion_tokens", 0) for m in turn_token_metrics)
        total_reasoning_tokens = sum(m.get("reasoning_tokens", 0) for m in turn_token_metrics)
        total_visible_tokens = sum(m.get("visible_tokens", 0) for m in turn_token_metrics)
        total_tokens = sum(m.get("total_tokens", 0) for m in turn_token_metrics)
        total_cost = sum(m.get("cost", 0) for m in turn_token_metrics)
        
        # Calculate turn-level metrics
        test_time_compute_ratio = (total_reasoning_tokens / total_completion_tokens) if total_completion_tokens > 0 else 0.0
        
        # Check if any API call used a thinking model
        is_thinking_model = any(m.get("is_thinking_model", False) for m in turn_token_metrics)
        
        return {
            "turn_number": turn_number,
            "model_name": self.model_name,
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "reasoning_tokens": total_reasoning_tokens,
            "visible_tokens": total_visible_tokens,
            "total_tokens": total_tokens,
            "test_time_compute_ratio": test_time_compute_ratio,
            "cost": total_cost,
            "is_thinking_model": is_thinking_model,
            "api_calls_count": len(turn_token_metrics),
            "api_call_details": turn_token_metrics
        }
    
    def _empty_turn_metrics(self, turn_number: int) -> Dict[str, Any]:
        """Return empty turn metrics structure for error cases."""
        return {
            "turn_number": turn_number,
            "model_name": self.model_name,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
            "visible_tokens": 0,
            "total_tokens": 0,
            "test_time_compute_ratio": 0.0,
            "cost": 0.0,
            "is_thinking_model": False,
            "api_calls_count": 0,
            "api_call_details": []
        }
    
    def get_conversation_token_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive token usage summary for the entire conversation.
        
        Returns:
            Dictionary containing conversation-level token analytics
        """
        return self.token_tracker.get_conversation_summary()

    def _create_tool_definitions(self) -> List[Dict[str, Any]]:
        """Creates the OpenAI-compatible tool definitions from the tool list."""
        tool_definitions = []
        
        # Create a mapping of which schemas belong to which tools
        tool_to_schemas = {
            'accommodations': ['accommodations', 'hotel_details', 'room_details', 'location_search'],
            'flights': ['search_airports', 'search_flights', 'get_flight_details', 'get_airport_coordinates'],
            'permits': ['list_permits', 'search_permit_availability'],
            'distance_estimator': ['distance_estimator'],
            'notebook': ['notebook'],
            'recommender': ['recommender', 'recommend_flight', 'recommend_permit'],
            'utils': ['get_weekday', 'calculate'],
        }
        
        for tool_key in self.tools_list:
            if tool_key in tool_to_schemas:
                for schema_key in tool_to_schemas[tool_key]:
                    if schema_key in self.schemas:
                        schema = dict(self.schemas[schema_key])  # Make a copy
                        schema.pop('inname', None)  # Remove inname if present
                        tool_definitions.append({"type": "function", "function": schema})
        
        return tool_definitions


if __name__ == '__main__':
    # This script is now intended to be used as a module.
    # The main interaction loop is in environment.py
    # print("This script defines the ToolAgent and is not meant to be run directly.")
    # print("Please run 'python utility_benchmark/environment.py' to start an interactive session.")
    pass 