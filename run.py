import json
import os
import sys
import argparse
import glob
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import litellm
import time
from datetime import datetime

# Load environment variables from a .env file
load_dotenv()

# Ensure the src directory is in the system path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'src')))

from utility_benchmark.tool_calling_agents import ToolAgent
from utility_benchmark.user.llm_user_v2 import LLMUserV2
from utility_benchmark.user.llm_user_itinerary import LLMUserItinerary
from utility_benchmark.environment import InteractionEnvironment, load_task_data, get_short_model_name

# Global lock for thread-safe printing
print_lock = threading.Lock()

def generate_folder_suffix(reveal_pattern="default", disable_constraint_checking=False, tool_visibility="hidden", mode="hotel"):
    """Generate folder suffix based on ablation study flags, tool visibility settings, and planning mode."""
    folder_suffixes = []
    
    # Add mode to folder name (only if not default hotel mode)
    if mode != "hotel":
        folder_suffixes.append(f"mode_{mode}")
    
    # Add tool visibility to folder name (always include)
    tool_visibility_suffix = f"tools_{tool_visibility}"
    folder_suffixes.append(tool_visibility_suffix)
    
    # Add ablation study flags
    if reveal_pattern != "default":
        folder_suffixes.append(f"reveal_{reveal_pattern}")
    if disable_constraint_checking:
        folder_suffixes.append("disable_constraint_checking")
    
    return "_" + "_".join(folder_suffixes) if folder_suffixes else ""

def get_completed_task_ids(agent_model, user_model, reveal_pattern="default", disable_constraint_checking=False, tool_visibility="hidden", mode="hotel"):
    """Get set of task IDs that have already been completed based on existing conversation files."""
    # Get short model names for directory naming
    agent_short_name = get_short_model_name(agent_model)
    user_short_name = get_short_model_name(user_model)
    
    folder_suffix = generate_folder_suffix(reveal_pattern, disable_constraint_checking, tool_visibility, mode)
    conversations_dir = f"conversations/agent_{agent_short_name}_user_{user_short_name}{folder_suffix}"
    
    if not os.path.exists(conversations_dir):
        return set()
    
    completed_task_ids = set()
    
    # Get all conversation files in the directory
    conversation_files = glob.glob(os.path.join(conversations_dir, "conversation_*.json"))
    
    for file_path in conversation_files:
        try:
            with open(file_path, 'r') as f:
                conversation_data = json.load(f)
                task_id = conversation_data.get('task_id')
                if task_id:
                    completed_task_ids.add(task_id)
        except (json.JSONDecodeError, KeyError, IOError) as e:
            print(f"Warning: Could not read task_id from {file_path}: {e}")
            continue
    
    return completed_task_ids

def filter_uncompleted_tasks(tasks, completed_task_ids):
    """Filter out tasks that have already been completed."""
    uncompleted_tasks = []
    skipped_count = 0
    
    for task in tasks:
        task_id = task.get('task_id')
        if task_id in completed_task_ids:
            skipped_count += 1
        else:
            uncompleted_tasks.append(task)
    
    return uncompleted_tasks, skipped_count

def load_all_tasks(mode="hotel"):
    """Loads all tasks from the appropriate tasks file based on mode."""
    if mode == "itinerary":
        tasks_file = "tasks/complex_sampled_tasks.jsonl"
    else:
        tasks_file = "tasks/sampled_tasks.jsonl"
    
    if not os.path.exists(tasks_file):
        print(f"Error: Task file not found at {tasks_file}")
        return []
        
    tasks = []
    try:
        with open(tasks_file, 'r') as f:
            for line in f:
                if line.strip():
                    task = json.loads(line.strip())
                    tasks.append(task)
        return tasks
    except Exception as e:
        print(f"Error loading tasks: {e}")
        return []

def parse_task_range(task_id_str):
    """Parse task ID string and return list of task indices to run.

    Supported formats:
    - "all": Run all tasks
    - "first:10": Run first 10 tasks
    - "1-14": Run tasks 1 through 14
    - "0,3,5,10": Run specific tasks by ID (comma-separated list)
    - "task_id": Run single task
    """
    if task_id_str == "all":
        return "all"
    elif task_id_str.startswith("first:"):
        try:
            num_tasks = int(task_id_str.split(":")[1])
            return ("first", num_tasks)
        except (IndexError, ValueError):
            raise ValueError(f"Invalid format: {task_id_str}. Use 'first:10' to run first 10 tasks.")
    elif "," in task_id_str:
        # Handle comma-separated list like "0,3,5,10"
        try:
            task_ids = [tid.strip() for tid in task_id_str.split(",")]
            # Validate that all IDs are non-empty
            if any(not tid for tid in task_ids):
                raise ValueError(f"Invalid list format: {task_id_str}. Empty task ID found.")
            return ("list", task_ids)
        except Exception as e:
            raise ValueError(f"Invalid list format: {task_id_str}. Use format like '0,3,5,10'")
    elif "-" in task_id_str and "," not in task_id_str:
        # Handle range like "1-14" (but not if it contains commas)
        try:
            start, end = task_id_str.split("-")
            start_idx = int(start)
            end_idx = int(end)
            if start_idx > end_idx:
                raise ValueError(f"Invalid range: start ({start_idx}) must be <= end ({end_idx})")
            return ("range", start_idx, end_idx)
        except ValueError as e:
            if "invalid literal" in str(e):
                raise ValueError(f"Invalid range format: {task_id_str}. Use format like '1-14'")
            raise e
    else:
        # Single task ID
        return ("single", task_id_str)

def run_single_task(task_data, args, task_index, total_tasks):
    """Run a single task and return the result."""
    task_id = task_data.get('task_id', f'task_{task_index}')

    # Track task timing
    task_start_time = time.time()
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]

    # Thread-safe printing
    with print_lock:
        print(f"\n{'='*60}")
        print(f"[TASK START] {timestamp} - Running Task {task_index+1}/{total_tasks}: {task_id}")
        print(f"{'='*60}")
    
    try:
        # Create fresh agent and user simulator instances for each task
        # Select tools based on mode
        if args.mode == "itinerary":
            tools = ["accommodations", "flights", "permits", "distance_estimator", "notebook", "recommender", "utils"]
        else:
            tools = ["accommodations", "notebook", "recommender", "utils"]
            
        agent = ToolAgent(
            model_name=args.agent_model, 
            tools_list=tools
        )
        
        # Select appropriate user simulator based on mode
        if args.mode == "itinerary":
            user_sim = LLMUserItinerary(task_data=task_data, model_name=args.user_model, 
                                       disable_constraint_checking=args.disable_constraint_checking,
                                       reveal_pattern=args.reveal_pattern)
        else:  # Default to hotel mode
            user_sim = LLMUserV2(task_data=task_data, model_name=args.user_model, 
                                disable_constraint_checking=args.disable_constraint_checking,
                                reveal_pattern=args.reveal_pattern)
        env = InteractionEnvironment(agent=agent, user_simulator=user_sim, task_data=task_data,
                                   test_run=args.test_run, tool_visibility=args.tool_visibility,
                                   save_human_eval=args.save_human_eval, mode=args.mode)
        evaluation = env.run_episode()

        # Task completion timing
        task_duration = time.time() - task_start_time
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        with print_lock:
            print(f"[TASK COMPLETE] {timestamp} - Task {task_id} completed in {task_duration:.2f}s")
            print(f"{'='*60}")

        return {
            "task_id": task_id,
            "evaluation": evaluation,
            "duration": task_duration
        }
    
    except litellm.ContextWindowExceededError as e:
        task_duration = time.time() - task_start_time
        with print_lock:
            print(f"⚠️  Context limit exceeded for task {task_id} after {task_duration:.2f}s, skipping to next task")
        return None  # Return None to indicate task should be skipped
        
    except Exception as e:
        task_duration = time.time() - task_start_time
        with print_lock:
            print(f"❌ Error running task {task_id} after {task_duration:.2f}s: {e}")
        return {
            "task_id": task_id,
            "evaluation": {"status": "error", "message": str(e)},
            "duration": task_duration
        }

def print_token_summary(results, agent_model):
    """Print token usage summary for all completed tasks."""
    print(f"\n{'='*60}")
    print(f"🧠 TOKEN USAGE SUMMARY ({agent_model})")
    print(f"{'='*60}")
    
    # Extract token analytics from results
    token_analytics = []
    for result in results:
        evaluation = result.get("evaluation", {})
        token_data = evaluation.get("token_analytics", {})
        if token_data:
            token_analytics.append(token_data)
    
    if not token_analytics:
        print("No token analytics available.")
        return
    
    # Calculate aggregate statistics
    total_tokens = sum(t.get("total_tokens", 0) for t in token_analytics)
    total_reasoning = sum(t.get("total_reasoning_tokens", 0) for t in token_analytics)
    total_visible = sum(t.get("total_visible_tokens", 0) for t in token_analytics)
    total_cost = sum(t.get("total_cost", 0) for t in token_analytics)
    total_turns = sum(t.get("turns_count", 0) for t in token_analytics)
    
    # Calculate averages
    num_tasks = len(token_analytics)
    avg_tokens_per_task = total_tokens / num_tasks if num_tasks > 0 else 0
    avg_reasoning_per_task = total_reasoning / num_tasks if num_tasks > 0 else 0
    avg_visible_per_task = total_visible / num_tasks if num_tasks > 0 else 0
    avg_turns_per_task = total_turns / num_tasks if num_tasks > 0 else 0
    
    # Calculate overall reasoning ratio
    overall_reasoning_ratio = (total_reasoning / (total_reasoning + total_visible)) if (total_reasoning + total_visible) > 0 else 0
    
    print(f"📊 Aggregate Statistics:")
    print(f"   • Total tokens across all tasks: {total_tokens:,}")
    print(f"   • Total thinking tokens: {total_reasoning:,} ({overall_reasoning_ratio:.1%})")
    print(f"   • Total visible tokens: {total_visible:,}")
    print(f"   • Total conversation turns: {total_turns}")
    print(f"   • Total cost: ${total_cost:.4f}")
    
    print(f"\n📈 Per-Task Averages:")
    print(f"   • Avg tokens/task: {avg_tokens_per_task:.1f}")
    print(f"   • Avg thinking/task: {avg_reasoning_per_task:.1f}")
    print(f"   • Avg visible/task: {avg_visible_per_task:.1f}")
    print(f"   • Avg turns/task: {avg_turns_per_task:.1f}")
    print(f"   • Avg cost/task: ${total_cost/num_tasks:.4f}")
    
    # Show thinking model insights
    thinking_tasks = [t for t in token_analytics if t.get("total_reasoning_tokens", 0) > 0]
    if thinking_tasks:
        print(f"\n🤔 Thinking Model Analysis:")
        print(f"   • Tasks with thinking tokens: {len(thinking_tasks)}/{num_tasks}")
        
        if len(thinking_tasks) > 0:
            avg_thinking_ratio = sum(t.get("avg_reasoning_ratio", 0) for t in thinking_tasks) / len(thinking_tasks)
            print(f"   • Avg thinking ratio: {avg_thinking_ratio:.1%}")
            
            # Find most/least thinking-intensive tasks
            thinking_ratios = [(i, t.get("avg_reasoning_ratio", 0)) for i, t in enumerate(thinking_tasks)]
            thinking_ratios.sort(key=lambda x: x[1], reverse=True)
            
            if len(thinking_ratios) >= 3:
                print(f"   • Most thinking-intensive tasks: {thinking_ratios[0][1]:.1%}, {thinking_ratios[1][1]:.1%}, {thinking_ratios[2][1]:.1%}")
                print(f"   • Least thinking-intensive tasks: {thinking_ratios[-1][1]:.1%}, {thinking_ratios[-2][1]:.1%}, {thinking_ratios[-3][1]:.1%}")
    
    print(f"{'='*60}")

def main(args):

    try:
        parsed_task = parse_task_range(args.task_id)
    except ValueError as e:
        print(f"Error: {e}")
        return

    if parsed_task == "all" or (isinstance(parsed_task, tuple) and parsed_task[0] in ["first", "range", "list"]):
        # Run all tasks, first X tasks, range of tasks, or specific list of tasks
        all_tasks = load_all_tasks(args.mode)

        if not all_tasks:
            print("No tasks found. Aborting.")
            return

        if parsed_task == "all":
            tasks_to_run = all_tasks
            print("--- Running Benchmark for ALL Tasks ---")
        elif parsed_task[0] == "first":
            num_tasks = parsed_task[1]
            tasks_to_run = all_tasks[:num_tasks]
            print(f"--- Running Benchmark for First {num_tasks} Tasks ---")
        elif parsed_task[0] == "range":
            start_idx = parsed_task[1] - 1  # Convert to 0-based indexing
            end_idx = parsed_task[2]  # End is exclusive in slice
            if start_idx < 0:
                print(f"Error: Task indices must be >= 1")
                return
            if end_idx > len(all_tasks):
                print(f"Error: Task index {parsed_task[2]} exceeds total tasks ({len(all_tasks)})")
                return
            tasks_to_run = all_tasks[start_idx:end_idx]
            print(f"--- Running Benchmark for Tasks {parsed_task[1]}-{parsed_task[2]} ---")
        elif parsed_task[0] == "list":
            # Handle comma-separated list of task IDs
            task_ids = parsed_task[1]
            tasks_to_run = []
            missing_tasks = []

            # Create a map of task_id to task data for efficient lookup
            task_map = {task.get('task_id', ''): task for task in all_tasks}

            for task_id in task_ids:
                if task_id in task_map:
                    tasks_to_run.append(task_map[task_id])
                else:
                    # Try as integer index if not found as task_id
                    try:
                        idx = int(task_id)
                        if 0 <= idx < len(all_tasks):
                            tasks_to_run.append(all_tasks[idx])
                        else:
                            missing_tasks.append(task_id)
                    except (ValueError, IndexError):
                        missing_tasks.append(task_id)

            if missing_tasks:
                print(f"Warning: Could not find tasks: {', '.join(missing_tasks)}")

            if not tasks_to_run:
                print("No valid tasks found in the list. Aborting.")
                return

            print(f"--- Running Benchmark for {len(tasks_to_run)} Selected Tasks ---")
            print(f"Task IDs: {', '.join([t.get('task_id', 'unknown') for t in tasks_to_run])}")
        
        # Apply skip completed functionality if enabled
        if args.skip_completed:
            completed_task_ids = get_completed_task_ids(args.agent_model, args.user_model, 
                                                       args.reveal_pattern, args.disable_constraint_checking, 
                                                       args.tool_visibility, args.mode)
            tasks_to_run, skipped_count = filter_uncompleted_tasks(tasks_to_run, completed_task_ids)
            
            if skipped_count > 0:
                print(f"Skipping {skipped_count} already completed tasks.")
            
            if not tasks_to_run:
                print("All tasks have already been completed. Nothing to run.")
                return
        
        print(f"Found {len(all_tasks)} total tasks, running {len(tasks_to_run)} tasks.")
        
        results = []
        
        if args.parallel:
            # Parallel execution
            print(f"Running tasks in parallel with batch size: {args.batch_size}")
            
            with ThreadPoolExecutor(max_workers=args.batch_size) as executor:
                # Submit all tasks
                future_to_task = {
                    executor.submit(run_single_task, task_data, args, i, len(tasks_to_run)): i
                    for i, task_data in enumerate(tasks_to_run)
                }
                
                # Collect results as they complete
                for future in as_completed(future_to_task):
                    task_index = future_to_task[future]
                    try:
                        result = future.result()
                        if result is not None:  # Skip None results (context limit exceeded)
                            results.append(result)
                            
                            with print_lock:
                                print(f"✅ Completed task {task_index+1}/{len(tasks_to_run)}: {result['task_id']}")
                            
                    except Exception as e:
                        task_data = tasks_to_run[task_index]
                        task_id = task_data.get('task_id', f'task_{task_index}')
                        print(f"❌ Error in parallel execution for task {task_id}: {e}")
                        results.append({
                            "task_id": task_id,
                            "evaluation": {"status": "error", "message": str(e)}
                        })
        else:
            # Sequential execution (original behavior)
            for i, task_data in enumerate(tasks_to_run):
                result = run_single_task(task_data, args, i, len(tasks_to_run))
                if result is not None:  # Skip None results (context limit exceeded)
                    results.append(result)
        
        # Print summary
        print(f"\n{'='*60}")
        print("BENCHMARK SUMMARY")
        print(f"{'='*60}")

        successful_tasks = [r for r in results if r["evaluation"].get("status") == "success"]
        optimal_tasks = [r for r in successful_tasks if r["evaluation"].get("performance") == "optimal"]
        top_5_tasks = [r for r in successful_tasks if r["evaluation"].get("performance") in ["optimal", "top_5_percent"]]
        top_10_tasks = [r for r in successful_tasks if r["evaluation"].get("performance") in ["optimal", "top_5_percent", "top_10_percent"]]
        top_20_tasks = [r for r in successful_tasks if r["evaluation"].get("performance") in ["optimal", "top_5_percent", "top_10_percent", "top_20_percent"]]

        print(f"Total tasks: {len(results)}")
        print(f"Successful recommendations: {len(successful_tasks)}")
        print(f"Optimal choices: {len(optimal_tasks)} ({len(optimal_tasks)/len(results)*100:.1f}%)")
        print(f"Top 5% choices: {len(top_5_tasks)} ({len(top_5_tasks)/len(results)*100:.1f}%)")
        print(f"Top 10% choices: {len(top_10_tasks)} ({len(top_10_tasks)/len(results)*100:.1f}%)")
        print(f"Top 20% choices: {len(top_20_tasks)} ({len(top_20_tasks)/len(results)*100:.1f}%)")

        # Print timing summary
        print(f"\n{'='*60}")
        print("TIMING SUMMARY")
        print(f"{'='*60}")
        total_duration = sum(r.get("duration", 0) for r in results)
        avg_duration = total_duration / len(results) if results else 0
        durations = [r.get("duration", 0) for r in results if "duration" in r]
        if durations:
            min_duration = min(durations)
            max_duration = max(durations)
            print(f"Total benchmark time: {total_duration:.2f}s")
            print(f"Average task time: {avg_duration:.2f}s")
            print(f"Fastest task: {min_duration:.2f}s")
            print(f"Slowest task: {max_duration:.2f}s")
        
        # Add token analytics summary
        print_token_summary(results, args.agent_model)
        
    else:
        # Run single task
        task_id = parsed_task[1]
        print(f"--- Running Benchmark for Task: {task_id} ---")
        
        task_data = load_task_data(task_id, args.mode)
        if not task_data:
            print(f"Task '{task_id}' not found.")
            return
        
        # Check if single task is already completed when skip is enabled
        if args.skip_completed:
            completed_task_ids = get_completed_task_ids(args.agent_model, args.user_model, 
                                                       args.reveal_pattern, args.disable_constraint_checking, 
                                                       args.tool_visibility, args.mode)
            actual_task_id = task_data.get('task_id', task_id)
            if actual_task_id in completed_task_ids:
                print(f"Task {actual_task_id} has already been completed. Skipping.")
                return
        
        result = run_single_task(task_data, args, 0, 1)
        evaluation = result["evaluation"]
        
        print(f"\n--- Benchmark Complete for Task: {task_id} ---")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Run the Utility Maximization Benchmark.")
    parser.add_argument(
        "--task_id",
        type=str,
        default="0",
        help="The specific ID of the task to run, 'all' to run all tasks, 'first:X' to run first X tasks (e.g., 'first:10'), "
             "'X-Y' to run tasks X through Y inclusive (e.g., '1-14'), or comma-separated list of task IDs (e.g., '0,3,5,10' or 'task_abc,task_xyz')."
    )
    parser.add_argument(
        "--agent_model",
        type=str,
        default="gpt-5",
        help="The model to use for the agent. Supports OpenAI (gpt-*), Anthropic (claude-*), Google (gemini-*), and vLLM models."
    )
    parser.add_argument(
        "--user_model",
        type=str,
        default="gpt-5",
        help="The model to use for the user simulator. Supports OpenAI (gpt-*), Anthropic (claude-*), Google (gemini-*), and vLLM models."
    )
    parser.add_argument(
        "--test-run",
        action="store_true",
        default=False,
        help="If set, conversations will not be saved during the run."
    )
    parser.add_argument(
        "--reveal-pattern",
        type=str,
        choices=["default", "upfront", "gradual"],
        default="default",
        help="Control preference revelation pattern: 'default' (random), 'upfront' (all at once), 'gradual' (minimal rate)."
    )
    parser.add_argument(
        "--disable-constraint-checking",
        action="store_true",
        default=False,
        help="Ablation study: If set, user will have low attention and never catch constraint violations."
    )
    parser.add_argument(
        "--skip-completed",
        action="store_true",
        default=False,
        help="If set, skip tasks that already have conversation files saved."
    )
    parser.add_argument(
        "--tool-visibility",
        type=str,
        choices=["hidden", "calls_only", "full"],
        default="full",
        help="Control what tool call context the agent sees: 'hidden' (no tool context), 'calls_only' (tool calls but not responses), 'full' (complete tool calls and responses)."
    )
    parser.add_argument(
        "--save-human-eval",
        action="store_true",
        default=False,
        help="If set, save human evaluation data for each conversation turn."
    )
    parser.add_argument(
        "--parallel",
        action="store_true",
        default=False,
        help="If set, run tasks in parallel instead of sequentially."
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Number of tasks to run concurrently when using parallel execution (default: 10)."
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["hotel", "itinerary"],
        default="hotel",
        help="The planning mode: 'hotel' for accommodation only, 'itinerary' for complete trip planning (default: hotel)."
    )
    
    args = parser.parse_args()
    main(args) 