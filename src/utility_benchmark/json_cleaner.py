"""JSON cleaner for handling malformed JSON from LLM outputs with model-specific handling."""
import json
import re
from typing import Optional, Dict, Any


def extract_json_from_response(content: str, model_name: str = "") -> Optional[Dict[str, Any]]:
    """
    Extract JSON object from response content using multiple strategies.

    Handles model-specific formatting issues and applies multiple fallback strategies
    to find and parse valid JSON in LLM outputs.

    Args:
        content: The raw response content from the model
        model_name: Name of the model (for model-specific handling)

    Returns:
        Dictionary containing the parsed JSON, or None if no valid JSON found
    """
    if not content:
        return None

    # Pre-processing: Fix common formatting issues and control characters

    # 1. Fix quadruple braces - universal fix for all models
    # Many models copy the escaped JSON format from prompts
    content = content.replace('{{{{', '{').replace('}}}}', '}')
    # Remove any remaining triple braces
    content = content.replace('{{{', '{').replace('}}}', '}')

    # 2. Qwen-specific formatting issues
    if "qwen" in model_name.lower():
        # Fix unescaped newlines in JSON strings (common Qwen issue)
        # This needs to be done carefully to avoid breaking valid JSON

        def fix_json_string_newlines(json_str):
            """Fix unescaped newlines within JSON string values."""
            result = []
            i = 0
            in_string = False
            escape_next = False

            while i < len(json_str):
                char = json_str[i]

                if escape_next:
                    result.append(char)
                    escape_next = False
                elif char == '\\' and in_string:
                    result.append(char)
                    escape_next = True
                elif char == '"' and not escape_next:
                    in_string = not in_string
                    result.append(char)
                elif in_string:
                    # We're inside a string - escape newlines and other special chars
                    if char == '\n':
                        result.append('\\n')
                    elif char == '\r':
                        result.append('\\r')
                    elif char == '\t':
                        result.append('\\t')
                    else:
                        result.append(char)
                else:
                    # Outside string, keep as is
                    result.append(char)

                i += 1

            return ''.join(result)

        content = fix_json_string_newlines(content)

    # 3. Handle control characters and Unicode issues that break JSON parsing
    # Replace common Unicode arrows and special chars that can cause issues
    content = content.replace('→', '->')  # Unicode arrow to ASCII
    content = content.replace('←', '<-')  # Unicode arrow to ASCII
    content = content.replace('↑', '^')   # Unicode arrow to ASCII
    content = content.replace('↓', 'v')   # Unicode arrow to ASCII
    content = content.replace(''', "'")   # Smart quote to regular quote
    content = content.replace(''', "'")   # Smart quote to regular quote
    content = content.replace('"', '"')   # Smart quote to regular quote
    content = content.replace('"', '"')   # Smart quote to regular quote
    content = content.replace('—', '-')   # Em dash to hyphen
    content = content.replace('–', '-')   # En dash to hyphen
    content = content.replace('✓', '[OK]')  # Checkmark to text
    content = content.replace('✗', '[X]')   # Cross mark to text
    content = content.replace('✔', '[OK]')  # Heavy checkmark to text

    # Remove/replace any remaining control characters (ASCII 0-31 except tab, newline, carriage return)
    def clean_control_chars(text):
        # Keep tab (9), newline (10), carriage return (13), but remove other control chars
        cleaned = ""
        for char in text:
            char_code = ord(char)
            if char_code < 32 and char_code not in [9, 10, 13]:
                # Replace with space or remove entirely
                cleaned += " "
            else:
                cleaned += char
        return cleaned

    content = clean_control_chars(content)

    # Strategy 1: Try to parse entire response as JSON
    try:
        result = json.loads(content)
        return result
    except json.JSONDecodeError:
        pass

    # Strategy 2: Use JSONDecoder to find valid JSON starting positions
    decoder = json.JSONDecoder()
    idx = 0
    while idx < len(content):
        # Find next potential JSON start
        start_idx = content.find('{', idx)
        if start_idx == -1:
            break

        try:
            # Try to decode JSON starting at this position
            obj, end_idx = decoder.raw_decode(content, start_idx)
            if isinstance(obj, dict) and ('message' in obj or 'formal_recommendation' in obj):
                return obj
            idx = start_idx + end_idx
        except json.JSONDecodeError:
            idx = start_idx + 1

    # Strategy 2b: Fallback to regex for finding balanced braces with deep nesting
    def find_balanced_json_objects(text):
        """Find JSON objects with balanced braces supporting arbitrary nesting depth."""
        results = []
        i = 0
        while i < len(text):
            if text[i] == '{':
                brace_count = 0
                start = i
                j = i
                while j < len(text):
                    if text[j] == '{':
                        brace_count += 1
                    elif text[j] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            # Found complete JSON object
                            candidate = text[start:j+1]
                            try:
                                parsed = json.loads(candidate)
                                if isinstance(parsed, dict):
                                    results.append(parsed)
                            except json.JSONDecodeError:
                                pass
                            break
                    j += 1
                i = j + 1
            else:
                i += 1
        return results

    balanced_objects = find_balanced_json_objects(content)

    for obj in reversed(balanced_objects):  # Try last match first
        if 'message' in obj or 'formal_recommendation' in obj:
            return obj

    # Strategy 3: Try to find JSON between specific markers or at the end
    # Look for JSON that appears after the main text
    lines = content.strip().split('\n')

    for i in range(len(lines)):
        remaining_content = '\n'.join(lines[i:])
        if remaining_content.strip().startswith('{'):
            try:
                result = json.loads(remaining_content.strip())
                return result
            except json.JSONDecodeError:
                continue

    return None


def clean_llm_json(response: str, model_name: str = "") -> dict:
    """
    Clean and parse JSON from LLM outputs that may have formatting issues.

    This is a simpler wrapper around extract_json_from_response that raises
    an exception if no JSON is found (for backward compatibility).

    Args:
        response: Raw JSON string from LLM
        model_name: Name of the model (for model-specific handling)

    Returns:
        Parsed JSON as dictionary

    Raises:
        ValueError: If no valid JSON structure found
    """
    result = extract_json_from_response(response, model_name)
    if result is None:
        raise ValueError("No valid JSON structure found in response")
    return result


# Example usage and testing
if __name__ == "__main__":
    # Test case 1: Quadruple braces
    test1 = '''{{{{
  "message": "Your confirmed itinerary is locked in",
  "formal_recommendation": {{{{
    "itinerary": {{{{
      "flight": {{{{
        "package_id": ["flight_AA1234"]
      }}}}
    }}}}
  }}}}
}}}}'''

    # Test case 2: Unescaped newlines
    test2 = '''{"message": "I've put together a fantastic itinerary that meets all your requirements:

            FLIGHTS:
            - Outbound: United Airlines flight 0849",
 "formal_recommendation": {
    "itinerary": {
      "flight": {
        "package_id": ["flight_UA0849"]
      }
    }
  }
}'''

    print("Test 1 (quadruple braces):")
    try:
        result1 = clean_llm_json(test1)
        print("✓ Successfully parsed:", json.dumps(result1, indent=2)[:200] + "...")
    except Exception as e:
        print("✗ Failed:", e)

    print("\nTest 2 (unescaped newlines):")
    try:
        result2 = clean_llm_json(test2)
        print("✓ Successfully parsed:", json.dumps(result2, indent=2)[:200] + "...")
    except Exception as e:
        print("✗ Failed:", e)
