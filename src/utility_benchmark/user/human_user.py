class HumanUser:
    """A user simulator that gets feedback from a human via the command line."""
    def __init__(self):
        pass

    def get_initial_query(self) -> str:
        """Gets the initial query from a human user."""
        print("Please enter your initial travel request:")
        user_input = input("You: ")
        return user_input

    def generate_response(self, **kwargs) -> str:
        """
        Gets feedback from a human user via the command line.
        The conversation_history, eval_results, and turn info are ignored for the human user.
        """
        user_input = input("You: ")
        return {"dialogue": user_input,
                "terminating_condition": ""}