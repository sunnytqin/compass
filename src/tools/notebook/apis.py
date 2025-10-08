from pandas import DataFrame
from typing import Any, Union, List, Dict

class Notebook:
    """
    Minimal notebook tool for agents to write, read, delete, and list all entries.
    Supports both DataFrame and string content. Single entry point via the `notebook` method.
    """
    def __init__(self) -> None:
        self.data: List[Any] = []

    def notebook(self, action: str, input_data: Union[DataFrame, str, None] = None, index: int = None) -> Any:
        """
        Unified notebook tool interface.
        Args:
            action: 'write', 'read', 'delete', or 'list_all'
            input_data: DataFrame or string (required for 'write')
            index: int (required for 'read' and 'delete')
        Returns:
            Result of the action or error message
        """
        if action == 'write':
            if input_data is None:
                return "Error: 'input_data' is required for write."
            self.data.append(input_data)
            return f"Entry added to notebook at index {len(self.data)-1}."
        elif action == 'read':
            if index is None or not (0 <= index < len(self.data)):
                return f"Error: Invalid index {index}."
            entry = self.data[index]
            if isinstance(entry, DataFrame):
                return entry.to_string(index=False)
            else:
                return str(entry)
        elif action == 'delete':
            if index is None or not (0 <= index < len(self.data)):
                return f"Error: Invalid index {index}."
            del self.data[index]
            return f"Entry {index} deleted from notebook."
        elif action == 'list_all':
            results = []
            for idx, entry in enumerate(self.data):
                if isinstance(entry, DataFrame):
                    content_str = entry.to_string(index=False)
                else:
                    content_str = str(entry)
                results.append({"index": idx, "Content": content_str})
            return results
        else:
            return f"Error: Unsupported action '{action}'. Supported actions: write, read, delete, list_all."
    
    
