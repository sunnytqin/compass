import datetime

class UtilsTools:
    """Utility tools for calendar and calculator functions."""

    @staticmethod
    def get_weekday(date_str: str) -> str:
        """
        Given a date string in YYYY-MM-DD format, return the weekday name (e.g., 'Monday').
        """
        try:
            date_obj = datetime.datetime.strptime(date_str, "%Y-%m-%d")
            return date_obj.strftime("%A")
        except Exception as e:
            return f"Error: {e}"

    @staticmethod
    def calculate(expression: str) -> str:
        """
        Evaluate a basic arithmetic expression (e.g., '100 + 200 * 3').
        Returns the result as a string, or an error message.
        """
        try:
            # Only allow safe characters
            allowed = set("0123456789+-*/(). ")
            if not set(expression).issubset(allowed):
                return "Error: Invalid characters in expression."
            result = eval(expression, {"__builtins__": None}, {})
            return str(result)
        except Exception as e:
            return f"Error: {e}" 