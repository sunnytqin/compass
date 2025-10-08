# COMPASS: Constrained Optimization through Multi-turn Planning and Strategic Solutions

## Overview

COMPASS is a benchmark that evaluates LLM agents on realistic travel planning scenarios requiring both strategic tool orchestration and user preference optimization. We cast travel planning as a *constrained preference optimization* problem, where agents must satisfy hard constraints (e.g., budget limits, travel dates) while simultaneously optimizing soft user preferences (e.g., minimizing cost, maximizing amenities).

![Benchmark Overview](figures/benchmark_overview.jpg)
*Figure 1: COMPASS benchmark framework integrating modular LLM-based user simulator, constrained preference optimization, and realistic travel databases.*

**Key Findings:**
- **Acceptable-Optimal Gap**: All tested models show high constraint satisfaction rates but significantly lower preference optimization rates (~20% gap), revealing that agents settle for feasible solutions rather than finding optimal ones
- **Plan-Coordination Gap**: Performance degrades sharply when tasks require coordination across multiple services (hotels, flights, permits), especially for open-source models

![Main Results](figures/solve_optimal_gap.jpg)
*Figure 2: Acceptable rate vs. Optimal rate across models, showing the consistent gap between constraint satisfaction and preference optimization.*

## Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd utility_bench

# Install dependencies
pip install python-dotenv litellm openai anthropic pandas numpy requests


# Edit .env to add your API keys:
# - OPENAI_API_KEY for GPT models
# - ANTHROPIC_API_KEY for Claude models
# - GOOGLE_API_KEY for Gemini models
```

### Running the Benchmark

```bash
# Run a single task
python run.py --task_id 0

# Run multiple tasks (range)
python run.py --task_id "1-14"

# Run first N tasks
python run.py --task_id "first:10"

# Run all tasks
python run.py --task_id "all"

# Specify different models
python run.py --task_id 0 --agent_model "gpt-4o" --user_model "gpt-5"
python run.py --task_id 0 --agent_model "claude-sonnet-4-20250514" --user_model "gpt-5"

# Run with different task complexity levels
python run.py --task_id 0 --mode hotel  # Level I: Hotel only (default)
python run.py --task_id 0 --mode itinerary  # Level II-III: Hotel + Flight + Permits

# Run Qwen models locally with vLLM
nohup vllm serve Qwen/Qwen3-32B --enable-auto-tool-choice --tool-call-parser hermes --reasoning-parser deepseek_r1  --tensor-parallel-size 4  > vllm.log 2>&1 &
nohup python run.py --task_id "all" --agent_model "Qwen/Qwen3-32B" --user_model "gpt-4o" --parallel --batch-size 10  --reveal-pattern upfront > benchmark.log 2>&1 &


# Interact directly with the agent (human user)
python src/utility_benchmark/environment.py --task_id 0 --mode itinerary --user_simulator human
```

## Repository Structure

```
utility_bench/
├── run.py                          # Main entry point for running benchmark
├── src/
│   ├── utility_benchmark/
│   │   ├── tool_calling_agents.py  # Core agent implementation with tool calling
│   │   ├── environment.py          # Orchestrates agent-user interactions
│   │   ├── user/
│   │   │   ├── llm_user_v2.py     # User simulator for hotel-only tasks
│   │   │   └── llm_user_itinerary.py  # User simulator for multi-service tasks
│   │   └── prompts.py              # Agent system prompts
│   └── tools/
│       ├── accommodations/         # Hotel search and booking APIs
│       ├── flights/                # Flight search APIs (Level II-III)
│       ├── permits/                # Activity permit APIs (Level III)
│       ├── recommender/            # Formal recommendation tool
│       ├── notebook/               # Agent memory and planning
│       └── utils/                  # Calendar and calculator utilities
├── tasks/
│   ├── sampled_tasks.jsonl        # Level I hotel-only tasks
│   ├── complex_sampled_tasks.jsonl # Level II-III multi-service tasks
│   └── task_archetypes.json       # User persona templates
├── api_data/
│   ├── accommodations.sqlite      # Real hotel data from 20 National Parks
│   ├── flights.sqlite              # Flight data for major airlines
│   └── permits.sqlite              # Activity permits data for parks
└── results/                        # Evaluation results and conversation logs



