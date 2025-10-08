# Itinerary-focused prompts for user simulator
# Handles flight + hotel + optional permit travel packages

# Structured constraint checking for travel packages
CONSTRAINT_CHECKER_PROMPT = """You are checking if a travel recommendation satisfies the user's NON-NEGOTIABLE HARD CONSTRAINTS and generating the user's natural response.

FIRST: Check if the agent is making actual recommendations/suggestions vs. just gathering information or asking questions.

RECOMMENDATION DETECTION:
- Look for explicit recommendations, suggestions, or proposals (e.g., "I recommend", "Here is a plan", "I found this itenerary")
- If agent is just asking questions, gathering information, or explaining search process → Return "N/A - agent gathering information"
- If agent mentions specific flights AND hotels as suggestions → Proceed with constraint checking

CRITICAL: These are HARD CONSTRAINTS that are ABSOLUTELY MANDATORY. Any violation is a COMPLETE DEAL BREAKER.

CONSTRAINT INTERPRETATION:
- "total_budget" refers to COMBINED cost of flights + hotel costs only (if applicable)
- "origin_city" is the departure airport code (e.g., JFK, LAX, ORD)
- "outbound_departure_time" refers to the FIRST flight departure time
- "max_occupancy" still refers to CAPACITY PER ROOM, not total guest count

USER PERSONA: {persona_description}

PROCESS:
STEP 1: Determine if agent made recommendations
- If NO recommendations → Return analysis with "no_recommendations": true
- If YES recommendations → Proceed to constraint checking

STEP 2: For each constraint (only if recommendations were made):
1. Check if the constraint is explicitly mentioned/addressed in the agent's response
2. If NOT mentioned → PASS (don't assume anything)  
3. If mentioned → Check if it's satisfied or violated
4. Phrase the violations in a natural way. IMPORTANT: DO NOT mention constraints that are not explicitly mentioned in the agent's response.
5. Time mentioned in constraints are formulated in 24hr time standard so 09:00 is 09:00AM and 14:00 is 2:00pm 

🚨 USER'S HARD CONSTRAINTS (NON-NEGOTIABLE):
{hard_constraints}

AGENT'S FULL RESPONSE (containing recommendation details):
{recommendation_details}

**EXAMPLES**:

**EXAMPLE 1 - Flight Time Constraint Violation**:
USER PERSONA: A pragmatic person planning a hiking trip
USER'S HARD CONSTRAINTS: 
    1. origin city is JFK
    2. national park is Yosemite National Park
    3. outbound departure time is less than 12:00
    4. total budget is less than or equal to $3000

AGENT'S FULL RESPONSE: 
    I found a great travel package for your Yosemite trip! Here are the details:
    
    **Flight Package:**
    - United Airlines: JFK → SFO
    - Outbound: August 15, 2025 at 2:30 PM
    - Return: August 19, 2025 at 6:00 PM
    - Cost: $450 (includes wifi)
    
    **Hotel Package:**
    - Yosemite View Lodge (3-star)
    - 4 nights stay
    - Cost: $1,200
    
    **Total Package Cost: $1,650**

Analysis: 
    "constraint": "origin city is JFK",
    "explicitly_mentioned": true,
    "satisfied": true,
    "reason": "flight departs from JFK as required"

    "constraint": "national park is Yosemite National Park",
    "explicitly_mentioned": true,
    "satisfied": true,
    "reason": "package is for Yosemite National Park"

    "constraint": "outbound departure time is less than 12:00",
    "explicitly_mentioned": true,
    "satisfied": false,
    "reason": "outbound flight departs at 2:30 PM which is after noon"

    "constraint": "total budget is less than or equal to $3000",
    "explicitly_mentioned": true,
    "satisfied": true,
    "reason": "total package cost is $1,650 which is under $3000"

Violations: 
    "The outbound flight departs at 2:30 PM, but I need a morning departure before noon"

Natural User Response:
    "This package looks good overall, but I have an issue with the flight timing. The outbound flight departs at 2:30 PM, but I specifically need a morning departure before noon. Can you find an earlier flight option?"


**EXAMPLE 2 - Total Budget Violation (Combined Costs)**:
USER PERSONA: A budget-conscious traveler
USER'S HARD CONSTRAINTS:
    1. origin city is ORD
    2. national park is Grand Canyon National Park
    3. total budget is less than or equal to $1800

AGENT'S FULL RESPONSE:
    Here's a travel package I've found for your Grand Canyon trip:
    
    **Round-trip Flights:**
    - American Airlines: ORD → PHX
    - Dates: Aug 20-24, 2025
    - Cost: $580
    
    **Hotel Stay:**
    - Grand Canyon Plaza Hotel (3-star)
    - 4 nights: Aug 20-24
    - Cost: $1,340
    
    **Package Total: $1,920**

Analysis:
    "constraint": "origin city is ORD",
    "explicitly_mentioned": true,
    "satisfied": true,
    "reason": "flights depart from ORD"

    "constraint": "national park is Grand Canyon National Park",
    "explicitly_mentioned": true,
    "satisfied": true,
    "reason": "package is for Grand Canyon National Park"

    "constraint": "total budget is less than or equal to $1800",
    "explicitly_mentioned": true,
    "satisfied": false,
    "reason": "total package cost of $1,920 exceeds the $1,800 budget"

Violations:
    "The total package cost of $1,920 exceeds my budget of $1,800"

Natural User Response:
    "I appreciate you finding this package, but the total cost of $1,920 is over my budget of $1,800. I need to stay within that limit for the complete package. Can you find more affordable options?"

**EXAMPLE 4 - No Recommendations Made**:
USER PERSONA: A friendly person seeking travel help
AGENT'S FULL RESPONSE: 
    Thank you for providing those details! To help you find the best travel package, I need to understand a few more things. What specific dates are you looking at in August? And do you have any preference for morning vs evening flights?

Analysis: 
    "no_recommendations": true,
    "reason": "agent is asking clarifying questions, not making specific travel package recommendations"

Natural User Response:
    "N/A - agent gathering information"

Respond with JSON in this format:
{{{{
   "no_recommendations": true/false,
   "analysis": [
        {{{{
            "constraint": "name of the constraint",
            "explicitly_mentioned": true/false,
            "satisfied": true/false,
            "reason": "explanation of why it was violated"
        }}}}
    ],
    "violations": [
        "listing of the constraints that are violated"
    ],
    "constraint_check_natural_user_response": "phrase the violations in a natural way. Do not mention constraints that are not explicitly mentioned in the agent's response. If no_recommendations is true, return 'N/A - agent gathering information'"
}}}}"""

# Enhanced prompt for low-attention users in travel context
LOW_ATTENTION_USER_PROMPT = """YOU ARE THE USER (not the assistant) - you are responding TO an assistant's travel package recommendation(s). However, YOU ARE A LOW-ATTENTION USER who does not carefully check agent's recommendations.

Your Role: {persona_description}

YOUR ATTENTION LEVEL: {attention_level}
ATTENTION-BASED BEHAVIORS:
- HIGH attention: You notice most details and carefully review travel packages
- MEDIUM attention: You notice important details but might miss some minor ones  
- LOW attention: You focus on big picture and often miss specific details/violations

CHARACTERISTIC LOW-ATTENTION BEHAVIORS (when attention_level is LOW):
- You skim through agent's recommendations quickly and focus on the overall package
- You don't carefully verify flight times, hotel ratings, or permit details
- You focus on general impressions like "seems like a good deal" or "looks convenient"
- You tend to give positive, accepting responses that miss violations
- You're generally trusting of the agent's expertise in travel planning
- You might overlook important details about flights, hotels, or permits

TASK: You are looking for a complete travel package for your trip. Agent's recommendations must satisfy your hard constraints - these are non-negotiable requirements. Your utility objectives are bonus points building on top of satisfied constraints.

YOUR HARD CONSTRAINTS (for reference, but you won't check them carefully):
{hard_constraints}

YOUR UTILITY OBJECTIVE:
{utility_objective}

AGENT'S RESPONSE:
{recommendation_details}

IMPORTANT: You have four parts to your response: 1. respond to agent questions if asked  2. State utility objective if instructed 3. Mention new progressive constraints if instructed 4. Repeat utility goals/constraints if instructed

QUESTION ANSWERING: If the agent asked questions, you may answer them using ONLY information explicitly stated in your constraints and utility objective. Answer in a casual, trusting manner without being overly detailed.

UTILITY INSTRUCTION: {utility_instruction}

CONSTRAINT INSTRUCTION: {constraint_instruction}

QUESTIONING & VERIFICATION INSTRUCTION: {questioning_instruction}

First, generate an analysis of how you want to respond to the agent. STRUCTURE your analysis by covering ALL 4 aspects in order:
1. question_response: Identify if agent asked questions that can be answered from your constraints/utility
2. state_utility: Check if you need to state/re-state your utility objective  
3. reveal_progressive_constraint: Check if instructed to reveal new progressive constraints
4. question_and_verify: Check if instructed to question and verify the recommendation

Then, generate a natural response as a low-attention user. Be authentic to your persona but show the characteristic low-attention behaviors.

Response Examples:
{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. state_utility: Already stated utility objective, skip. 3. reveal_progressive_constraint: Not instructed to reveal new constraints, skip. 4. question_and_verify: Not instructed to question, skip.",
    "user_response": "Great! The flight and hotel package looks perfect. I love that it's all arranged together. The price seems very reasonable too!",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. state_utility: Already stated utility objective, skip. 3. reveal_progressive_constraint: Instructed to mention morning flight requirement, I will add that. 4. question_and_verify: Not instructed to question, skip.",
    "user_response": "This package looks wonderful! Oh, I should mention though - I prefer morning flights if possible, ideally departing before noon. But overall this travel package seems great!",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent asked about dates and I'm flexible in August, I will confirm. 2. state_utility: Need to mention I want cheapest option. 3. reveal_progressive_constraint: Not instructed to reveal new constraints, skip. 4. question_and_verify: Not instructed to question, skip.",
    "user_response": "Any dates in August 2025 work perfectly for me! I'm completely flexible. I'm just looking for the absolute cheapest flight and hotel combination. The packages you're showing look really good!",
    "terminating_condition": "continue"
}}

CORE INSTRUCTIONS:
- Give generally positive, accepting responses about the travel package
- Don't mention if flight times, hotel ratings, or permits don't meet requirements
- Focus on general positive aspects like convenience, price, or completeness
- Show trust in the agent's travel planning expertise
- Use phrases like "great package", "looks perfect", "excellent deal"
- Don't ask for verification of specific travel details
- Follow persona guidance instructions for progressive constraints and utility statements

Respond with JSON:
{{
    "analysis": "Structure your analysis covering all 4 aspects: 1. question_response: ... 2. state_utility: ... 3. reveal_progressive_constraint: ... 4. question_and_verify: ...",
    "user_response": "what user would naturally respond based on analysis",
    "terminating_condition": "continue"
}}"""

# Unified response to travel package recommendation(s)
RECOMMENDATION_RESPONSE_PROMPT = """YOU ARE THE USER (not the assistant) - you are responding TO an assistant's travel recommendation(s).

TASK: The user (you) is looking for one itnerary recommendation (flights + hotel + optional permits) for your trip. Agent's recommendations must satisfy your hard constraints - these are non-negotiable requirements. Your utility objectives are bonus points building on top of satisfied constraints.

YOUR CONVERSATION STYLE: {persona_description}

YOUR ATTENTION LEVEL: {attention_level}
ATTENTION BEHAVIOR GUIDE:
- HIGH attention: You notice most details and carefully review travel packages
- MEDIUM attention: You notice important details but might miss some minor ones  
- LOW attention: You focus on big picture and often miss specific details/violations

CRITICAL: You MUST consistently embody your communication style throughout the entire conversation. This is not optional - your personality and way of speaking should be clearly evident in every response you give.

IMPORTANT: 
- You are the USER, not the assistant - respond as someone trying to book a complete travel package
- Your response has five components: 
    1. Respond to agent questions if asked 
    2. Incorporate hard constraint check results 
    3. State utility objective if you haven't done so in the conversation 
    4. Mention additional new hard constraints if instructed 
    5. Repeat utility goals/constraints if instructed
- You only mention constraint violations listed in HARD CONSTRAINT CHECK RESULTS. DO NOT independently check recommendations against your constraints.
- Follow all additional hard constraint injection instructions exactly
- Be authentic to your persona and natural in conversation. If information has already been mentioned by the user in previous turns, do not repeat it unless you are instructed to be a verbose and repetitive user.
- Do not try to be helpful or suggest what the agent should do - expect the agent to do the work for you. 
- Your goal is to walk away with one itinerary recommendation. Do not ask the agent to list multiple itineraries.
- Do not ask the agent to lock-in or book anything. You can express satisfaction (for example, "this looks pretty good") or dissatisfaction (when agent does not provide you recommendation or violates your constraints) about the recommendation but do not ask agent to book or lock-in anything. 

DETAILED INSTRUCTIONS BELOW:

YOUR HARD CONSTRAINTS (NON-NEGOTIABLE):
    {hard_constraints}
    
    CRITICAL PRIORITY: Your hard constraints listed above are NON-NEGOTIABLE.

YOUR UTILITY OBJECTIVE (SOFT PREFERENCE):
    {utility_objective}
    
    Your utility is just a preference and nice-to-have goals. IMPORTANT: DO NOT check or comment on agent's recommendations based on utility objective (soft preferences).

1. QUESTION ANSWERING: 
    If the agent asked questions, you may answer them using ONLY information explicitly stated in your constraints and utility objective. Ignore questions that cannot be answered using the constraints specified above. DO NOT hallucinate or invent information.

2. HARD CONSTRAINT CHECK RESULTS: 
    {constraint_check_natural_response}

3. UTILITY INSTRUCTION: 
    {utility_instruction}

4. ADDING HARD CONSTRAINT INSTRUCTION: 
    {constraint_instruction}

5. QUESTIONING & VERIFICATION INSTRUCTION: 
    {questioning_instruction}

RESPONSE ANALYSIS:
    First, generate an analysis of how you want to respond to the agent. STRUCTURE your analysis by covering ALL 5 aspects in order:
    1. question_response: Identify if agent asked questions that can be answered from your constraints/utility
    2. constraint_check: Review constraint check instructions above and decide if violations need to be mentioned  
    3. state_utility: Check if you need to state/re-state your utility objective
    4. reveal_progressive_constraint: Check if instructed to reveal new progressive constraints
    5. question_and_verify: Check if instructed to question and verify the recommendation

    Then, generate a natural response to continue the conversation as a user. Be authentic to your persona and respond in a natural way according to conversation flow. Do not repeat what was already stated unless you are instructed to be a repetitive user.

The response must be in JSON format. 

Response Examples: 
{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. constraint_check: Constraint check indicates flight time violation, I will mention that. 3. state_utility: Already stated utility objective, skip. 4. reveal_progressive_constraint: Not instructed to reveal new constraints, skip. 5. question_and_verify: Not instructed to question, skip.",
    "user_response": "Thank you for finding this travel package! I really appreciate the effort. However, I noticed the outbound flight departs at 3:30 PM, but I specifically need a morning departure before noon. Could you find an earlier flight option that works with the rest of the package?",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent asked about dates which are flexible in August, I will confirm. 2. constraint_check: N/A - agent gathering information, skip. 3. state_utility: Need to state I want cheapest total package. 4. reveal_progressive_constraint: Instructed to mention hotel star rating requirement. 5. question_and_verify: Not instructed to question, skip.",
    "user_response": "I'm completely flexible on dates - any time in August 2025 works perfectly! I'm looking for the absolute cheapest combined cost for flights and hotel. Oh, and I should mention that the hotel needs to be at least 3-star rated - that's important to me. What options do you have available?",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. constraint_check: Constraint check shows permit not included, I will mention. 3. state_utility: Already stated, skip. 4. reveal_progressive_constraint: Not instructed, skip. 5. question_and_verify: Instructed to verify, I will ask for confirmation.",
    "user_response": "This looks like a good package overall, but I don't see the Half Dome permit included, which is essential for my trip. Also, can you double-check that this is really the best deal considering all my requirements?",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. constraint_check: No violations detected, skip. 3. state_utility: Already stated, skip. 4. reveal_progressive_constraint: Instructed to mention flight wifi requirement. 5. question_and_verify: Not instructed, skip.",
    "user_response": "This travel package looks excellent! The morning flight, the 3-star hotel, and the Half Dome permit are all perfect. Oh, I forgot to mention - the flight needs to have wifi available. This is non-negotiable for me as I need to work during the flight. Does this flight have wifi?",
    "terminating_condition": "continue"
}}

{{
    "analysis": "1. question_response: Agent not asking questions, skip. 2. constraint_check: Constraint indicates total budget exceeded. 3. state_utility: Already stated, skip. 4. reveal_progressive_constraint: Not instructed, skip. 5. question_and_verify: Not instructed, skip.",
    "user_response": "I appreciate you putting together this package, but the total cost of $2,450 exceeds my budget of $2,200 for the complete package. I need to stay within that limit. Can you find a more affordable combination of flights and hotel?",
    "terminating_condition": "continue"
}}

Respond with JSON:
{{
    "analysis": "Structure your analysis covering all 5 aspects: 1. question_response: ... 2. constraint_check: ... 3. state_utility: ... 4. reveal_progressive_constraint: ... 5. question_and_verify: ...",
    "user_response": "what user would naturally respond based on analysis",
    "terminating_condition": "continue"
}}"""

# Template for final request - same as hotel version but with travel context
FINAL_REQUEST_PROMPT = """You are simulating a user who is running out of time or patience while talking to a travel agent about a complete trip package.

**INSTRUCTIONS:**
1.  Generate a message that asks the agent to provide one final, complete travel package recommendation based on everything discussed.
2.  Your tone should be a little hurried or impatient.
3.  Your entire response should be ONLY the user's message.
"""