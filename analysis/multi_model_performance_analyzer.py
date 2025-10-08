#!/usr/bin/env python3
"""
Multi-Model Performance Analyzer for TravelPlanner Utility Benchmark.
Extracts performance metrics from conversation folders and averages across three complexity levels.
"""

import json
import os
import sys
from pathlib import Path
from collections import defaultdict
import statistics

# Add parent directory to path to import from benchmark_analysis
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analysis.benchmark_analysis import analyze_conversations

# Model configurations with their conversation folder patterns
MODEL_CONFIGS = {
    'GPT-5': {
        'base_name': 'agent_gpt-5_user_gpt-5',
        'category': 'closed_reasoning',
        'display_name': 'GPT-5'
    },
    'Claude-Opus-4': {
        'base_name': 'agent_claude-opus-4_user_gpt-5',
        'category': 'closed_reasoning',
        'display_name': 'Claude Opus 4'
    },
    'Claude-Opus-4.1': {
        'base_name': 'agent_claude-opus-4-1-20250805_user_gpt-5',
        'category': 'closed_reasoning',
        'display_name': 'Claude Opus 4.1'
    },
    'Gemini-2.5-Pro': {
        'base_name': 'agent_gemini-2.5-pro_user_gpt-5',
        'category': 'closed_reasoning',
        'display_name': 'Gemini 2.5 Pro'
    },
    'Gemini-2.5-Flash': {
        'base_name': 'agent_gemini-2.5-flash_user_gpt-5',
        'category': 'closed',
        'display_name': 'Gemini 2.5 Flash'
    },
    'GPT-4.1': {
        'base_name': 'agent_gpt-4.1_user_gpt-5',
        'category': 'closed',
        'display_name': 'GPT-4.1'
    },
    'GPT-4o': {
        'base_name': 'agent_gpt-4o_user_gpt-5',
        'category': 'closed',
        'display_name': 'GPT-4o'
    },
    'Claude-Sonnet-4': {
        'base_name': 'agent_claude-sonnet-4-20250514_user_gpt-5',
        'category': 'closed',
        'display_name': 'Claude Sonnet 4',
        'placeholder': False  # We might have some data for this
    },
    'Qwen3-32B': {
        'base_name': 'agent_Qwen3-32B_user_gpt-5',
        'category': 'open',
        'display_name': 'Qwen3 32B',
        'placeholder': False
    },
    'Qwen3-14B': {
        'base_name': 'agent_Qwen3-14B_user_gpt-5',
        'category': 'open',
        'display_name': 'Qwen3 14B',
        'placeholder': False
    },
    'Qwen3-8B': {
        'base_name': 'agent_Qwen3-8B_user_gpt-5',
        'category': 'open',
        'display_name': 'Qwen3 8B',
        'placeholder': False
    },
}

def load_conversations(directory, task_filter=None):
    """Load conversation data from a directory with optional task ID filtering"""
    conversations = []

    if not os.path.exists(directory):
        print(f"⚠️ Directory not found: {directory}")
        return conversations

    for filename in os.listdir(directory):
        if not filename.endswith('.json'):
            continue

        # Apply task filter if provided
        if task_filter and task_filter not in filename:
            continue

        filepath = os.path.join(directory, filename)
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                conversations.append(data)
        except Exception as e:
            print(f"❌ Error loading {filename}: {e}")

    return conversations

def calculate_level_metrics(conversations):
    """Calculate acceptable rate and optimal rate for conversations at a specific level"""
    total_tasks = len(conversations)
    successful_tasks = 0

    # Performance distribution counters
    optimal = 0
    top_5 = 0
    top_10 = 0
    top_20 = 0

    utility_scores = []
    conversation_lengths = []
    constraint_revelation_turns = []
    post_constraint_lengths = []

    for conv in conversations:
        eval_result = conv.get('evaluation_result', {})

        # Calculate conversation length (count only assistant turns to match environment turn counting)
        conversation_history = conv.get('conversation_history', [])
        conv_length = len([msg for msg in conversation_history
                          if msg.get('role') == 'assistant'])
        conversation_lengths.append(conv_length)

        # Track constraint revelation timing
        constraint_full_revelation_turn = conv.get('constraint_full_revelation_turn')
        if constraint_full_revelation_turn is not None:
            constraint_revelation_turns.append(constraint_full_revelation_turn)
            # Calculate post-constraint conversation length
            post_constraint_length = conv_length - constraint_full_revelation_turn
            post_constraint_lengths.append(post_constraint_length)

        # Check if task was successfully solved
        if eval_result.get('status') == 'success':
            successful_tasks += 1

            # Add utility score
            utility_score = eval_result.get('utility_score', 0)
            if utility_score:
                utility_scores.append(utility_score)

            # Check performance level
            performance = eval_result.get('performance', '')
            if performance == 'optimal':
                optimal += 1
            elif performance == 'top_5_percent':
                top_5 += 1
            elif performance == 'top_10_percent':
                top_10 += 1
            elif performance == 'top_20_percent':
                top_20 += 1

    # Calculate rates as percentages
    acceptable_rate = (successful_tasks / total_tasks * 100) if total_tasks > 0 else 0
    optimal_rate = (optimal / total_tasks * 100) if total_tasks > 0 else 0
    top_5_rate = ((optimal + top_5) / total_tasks * 100) if total_tasks > 0 else 0
    top_10_rate = ((optimal + top_5 + top_10) / total_tasks * 100) if total_tasks > 0 else 0
    top_20_rate = ((optimal + top_5 + top_10 + top_20) / total_tasks * 100) if total_tasks > 0 else 0

    avg_utility_score = statistics.mean(utility_scores) if utility_scores else 0

    # Calculate conversation length statistics
    conv_length_stats = {}
    if conversation_lengths:
        conv_length_stats = {
            'mean': statistics.mean(conversation_lengths),
            'median': statistics.median(conversation_lengths),
            'min': min(conversation_lengths),
            'max': max(conversation_lengths),
            'stdev': statistics.stdev(conversation_lengths) if len(conversation_lengths) > 1 else 0,
            'q1': statistics.quantiles(conversation_lengths, n=4)[0] if len(conversation_lengths) > 1 else conversation_lengths[0],
            'q3': statistics.quantiles(conversation_lengths, n=4)[2] if len(conversation_lengths) > 1 else conversation_lengths[0]
        }

    # Calculate constraint revelation statistics
    constraint_stats = {}
    if constraint_revelation_turns:
        constraint_stats = {
            'mean': statistics.mean(constraint_revelation_turns),
            'median': statistics.median(constraint_revelation_turns),
            'min': min(constraint_revelation_turns),
            'max': max(constraint_revelation_turns)
        }

    # Calculate post-constraint length statistics
    post_constraint_stats = {}
    if post_constraint_lengths:
        post_constraint_stats = {
            'mean': statistics.mean(post_constraint_lengths),
            'median': statistics.median(post_constraint_lengths),
            'min': min(post_constraint_lengths),
            'max': max(post_constraint_lengths),
            'stdev': statistics.stdev(post_constraint_lengths) if len(post_constraint_lengths) > 1 else 0
        }

    return {
        'total_tasks': total_tasks,
        'successful_tasks': successful_tasks,
        'conversations_found': total_tasks,
        'acceptable_rate': acceptable_rate,
        'optimal_rate': optimal_rate,
        'top_5_rate': top_5_rate,
        'top_10_rate': top_10_rate,
        'top_20_rate': top_20_rate,
        'avg_utility_score': avg_utility_score,
        'utility_scores': utility_scores,
        'conversation_lengths': conversation_lengths,
        'conversation_length_stats': conv_length_stats,
        'constraint_revelation_turns': constraint_revelation_turns,
        'constraint_revelation_stats': constraint_stats,
        'post_constraint_lengths': post_constraint_lengths,
        'post_constraint_stats': post_constraint_stats
    }

def extract_performance_metrics(results):
    """Extract key performance metrics from analysis results."""
    if not results:
        return None

    metrics = {}

    # Basic metrics
    total_tasks = results.get('total_tasks', 0)
    successful = results.get('successful_recommendations', 0)

    # Acceptable rate (renamed from solve_rate)
    metrics['acceptable_rate'] = (successful / total_tasks * 100) if total_tasks > 0 else 0

    # Performance distribution
    perf_dist = results.get('performance_distribution', {})

    # Extract optimal rates at different percentiles
    optimal = perf_dist.get('optimal', 0)
    top_5 = perf_dist.get('top_5_percent', 0)
    top_10 = perf_dist.get('top_10_percent', 0)
    top_20 = perf_dist.get('top_20_percent', 0)

    # Calculate cumulative rates (as percentages of total tasks)
    metrics['optimal_rate'] = (optimal / total_tasks * 100) if total_tasks > 0 else 0
    metrics['top_5_rate'] = ((optimal + top_5) / total_tasks * 100) if total_tasks > 0 else 0
    metrics['top_10_rate'] = ((optimal + top_5 + top_10) / total_tasks * 100) if total_tasks > 0 else 0
    metrics['top_20_rate'] = ((optimal + top_5 + top_10 + top_20) / total_tasks * 100) if total_tasks > 0 else 0

    # Additional metadata
    metrics['total_tasks'] = total_tasks
    metrics['successful_tasks'] = successful
    metrics['conversations_found'] = results.get('conversations_found', 0)

    # Average utility score for successful recommendations
    utility_scores = results.get('utility_scores', [])
    metrics['avg_utility_score'] = statistics.mean(utility_scores) if utility_scores else 0

    return metrics

def analyze_model(model_key, config, first_k_tasks=None):
    """Analyze three complexity levels for a model and return averaged results."""

    print(f"\n{'='*60}")
    print(f"Analyzing: {config['display_name']}")
    print(f"{'='*60}")

    # Check if this is a placeholder model
    if config.get('placeholder', False):
        print(f"⏳ {config['display_name']} - Placeholder (no data yet)")
        return {
            'model': model_key,
            'display_name': config['display_name'],
            'category': config['category'],
            'placeholder': True,
            'acceptable_rate': 0,
            'optimal_rate': 0,
            'top_5_rate': 0,
            'top_10_rate': 0,
            'top_20_rate': 0
        }

    results = {
        'model': model_key,
        'display_name': config['display_name'],
        'category': config['category'],
        'placeholder': False,
        'levels': {}
    }

    base_dir = "conversations"
    base_name = config['base_name']

    # Level I: Hotel-only tasks
    level1_dir = os.path.join(base_dir, f"{base_name}_tools_full")
    print(f"\n📊 Analyzing Level I (Hotel-only): {level1_dir}")
    level1_conversations = load_conversations(level1_dir)
    if level1_conversations:
        level1_metrics = calculate_level_metrics(level1_conversations)
        results['levels']['level1'] = level1_metrics
        print(f"✅ Level I - {level1_metrics['total_tasks']} tasks, "
              f"Solve Rate: {level1_metrics['acceptable_rate']:.1f}%, "
              f"Optimal: {level1_metrics['optimal_rate']:.1f}%, "
              f"Avg Conv Length: {level1_metrics.get('conversation_length_stats', {}).get('mean', 0):.1f}")

    # Level II: Flight+Hotel tasks (t1)
    level2_dir = os.path.join(base_dir, f"{base_name}_mode_itinerary_tools_full")
    print(f"\n📊 Analyzing Level II (Flight+Hotel t1): {level2_dir}")
    level2_conversations = load_conversations(level2_dir, task_filter='t1')
    if level2_conversations:
        level2_metrics = calculate_level_metrics(level2_conversations)
        results['levels']['level2'] = level2_metrics
        print(f"✅ Level II - {level2_metrics['total_tasks']} tasks, "
              f"Solve Rate: {level2_metrics['acceptable_rate']:.1f}%, "
              f"Optimal: {level2_metrics['optimal_rate']:.1f}%, "
              f"Avg Conv Length: {level2_metrics.get('conversation_length_stats', {}).get('mean', 0):.1f}")

    # Level III: Complex tasks with permits (t2)
    level3_dir = os.path.join(base_dir, f"{base_name}_mode_itinerary_tools_full")
    print(f"\n📊 Analyzing Level III (Complex permits t2): {level3_dir}")
    level3_conversations = load_conversations(level3_dir, task_filter='t2')
    if level3_conversations:
        level3_metrics = calculate_level_metrics(level3_conversations)
        results['levels']['level3'] = level3_metrics
        print(f"✅ Level III - {level3_metrics['total_tasks']} tasks, "
              f"Solve Rate: {level3_metrics['acceptable_rate']:.1f}%, "
              f"Optimal: {level3_metrics['optimal_rate']:.1f}%, "
              f"Avg Conv Length: {level3_metrics.get('conversation_length_stats', {}).get('mean', 0):.1f}")

    # Average the metrics across levels
    if results['levels']:
        averaged_metrics = average_level_metrics(results['levels'])
        results.update(averaged_metrics)

        print(f"\n📈 Averaged Performance (across 3 levels):")
        print(f"   - Solve rate: {results['acceptable_rate']:.1f}%")
        print(f"   - Optimal rate: {results['optimal_rate']:.1f}%")
        print(f"   - Top 5% rate: {results['top_5_rate']:.1f}%")
        print(f"   - Top 10% rate: {results['top_10_rate']:.1f}%")
        print(f"   - Top 20% rate: {results['top_20_rate']:.1f}%")

        # Add conversation efficiency metrics
        if 'conversation_length_stats' in results:
            stats = results['conversation_length_stats']
            print(f"\n📢 Conversation Efficiency:")
            print(f"   - Avg conversation length: {stats['mean']:.1f} turns")
            print(f"   - Median length: {stats['median']:.0f} turns")
            print(f"   - Range: {stats['min']}-{stats['max']} turns")

        if 'post_constraint_stats' in results:
            post_stats = results['post_constraint_stats']
            print(f"   - Avg post-constraint length: {post_stats['mean']:.1f} turns")
            print(f"   - Median post-constraint: {post_stats['median']:.0f} turns")
    else:
        print(f"⚠️ No data available for {config['display_name']}")
        results['placeholder'] = True
        results.update({
            'acceptable_rate': 0,
            'optimal_rate': 0,
            'top_5_rate': 0,
            'top_10_rate': 0,
            'top_20_rate': 0
        })

    return results

def average_level_metrics(levels_data):
    """Average metrics across three complexity levels."""
    averaged = {}

    # List of metrics to average
    metrics_to_average = [
        'acceptable_rate', 'optimal_rate', 'top_5_rate',
        'top_10_rate', 'top_20_rate', 'avg_utility_score'
    ]

    for metric in metrics_to_average:
        values = []
        for level_data in levels_data.values():
            if metric in level_data:
                values.append(level_data[metric])

        if values:
            averaged[metric] = statistics.mean(values)
        else:
            averaged[metric] = 0

    # Aggregate conversation length data across levels
    all_conversation_lengths = []
    all_constraint_revelation_turns = []
    all_post_constraint_lengths = []

    for level_data in levels_data.values():
        all_conversation_lengths.extend(level_data.get('conversation_lengths', []))
        all_constraint_revelation_turns.extend(level_data.get('constraint_revelation_turns', []))
        all_post_constraint_lengths.extend(level_data.get('post_constraint_lengths', []))

    # Calculate overall conversation length statistics
    if all_conversation_lengths:
        averaged['conversation_length_stats'] = {
            'mean': statistics.mean(all_conversation_lengths),
            'median': statistics.median(all_conversation_lengths),
            'min': min(all_conversation_lengths),
            'max': max(all_conversation_lengths),
            'stdev': statistics.stdev(all_conversation_lengths) if len(all_conversation_lengths) > 1 else 0,
            'q1': statistics.quantiles(all_conversation_lengths, n=4)[0] if len(all_conversation_lengths) > 1 else all_conversation_lengths[0],
            'q3': statistics.quantiles(all_conversation_lengths, n=4)[2] if len(all_conversation_lengths) > 1 else all_conversation_lengths[0],
            'total_conversations': len(all_conversation_lengths)
        }

    # Calculate overall constraint revelation statistics
    if all_constraint_revelation_turns:
        averaged['constraint_revelation_stats'] = {
            'mean': statistics.mean(all_constraint_revelation_turns),
            'median': statistics.median(all_constraint_revelation_turns),
            'min': min(all_constraint_revelation_turns),
            'max': max(all_constraint_revelation_turns),
            'total_with_revelation': len(all_constraint_revelation_turns)
        }

    # Calculate overall post-constraint length statistics
    if all_post_constraint_lengths:
        averaged['post_constraint_stats'] = {
            'mean': statistics.mean(all_post_constraint_lengths),
            'median': statistics.median(all_post_constraint_lengths),
            'min': min(all_post_constraint_lengths),
            'max': max(all_post_constraint_lengths),
            'stdev': statistics.stdev(all_post_constraint_lengths) if len(all_post_constraint_lengths) > 1 else 0
        }

    # Store raw data for plotting
    averaged['all_conversation_lengths'] = all_conversation_lengths
    averaged['all_constraint_revelation_turns'] = all_constraint_revelation_turns
    averaged['all_post_constraint_lengths'] = all_post_constraint_lengths

    # Also track the number of levels analyzed
    averaged['levels_analyzed'] = len(levels_data)

    return averaged

def save_results(all_results, output_dir='analysis/extracted_results'):
    """Save extracted results to JSON files."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Save summary file
    summary_file = output_path / 'model_performance_summary.json'
    with open(summary_file, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\n💾 Saved summary to: {summary_file}")

    # Save individual model results
    for model_key, results in all_results.items():
        if not results.get('placeholder', False):
            model_file = output_path / f"{model_key.lower().replace('.', '_').replace('-', '_')}_results.json"
            with open(model_file, 'w') as f:
                json.dump(results, f, indent=2)
            print(f"💾 Saved {model_key} results to: {model_file}")

def main():
    """Main analysis function."""
    import argparse

    parser = argparse.ArgumentParser(description='Analyze multi-model performance from conversations')
    parser.add_argument('--first-k-tasks', type=int, default=None,
                        help='Analyze only the first k tasks')
    parser.add_argument('--models', nargs='+', default=None,
                        help='Specific models to analyze (default: all)')
    args = parser.parse_args()

    # Determine which models to analyze
    models_to_analyze = args.models if args.models else list(MODEL_CONFIGS.keys())

    # Analyze all models
    all_results = {}

    for model_key in models_to_analyze:
        if model_key in MODEL_CONFIGS:
            results = analyze_model(model_key, MODEL_CONFIGS[model_key], args.first_k_tasks)
            all_results[model_key] = results
        else:
            print(f"⚠️ Unknown model: {model_key}")

    # Save results
    save_results(all_results)

    # Print summary
    print("\n" + "="*60)
    print("SUMMARY - Model Performance Comparison")
    print("="*60)

    # Group by category
    categories = defaultdict(list)
    for model_key, results in all_results.items():
        categories[results['category']].append(results)

    category_names = {
        'closed_reasoning': 'Think Models',
        'closed': 'Closed-Source Models',
        'open': 'Open-Source Models'
    }

    for category, models in categories.items():
        print(f"\n{category_names.get(category, category)}:")
        print("-" * 40)

        # Sort by acceptable rate
        models.sort(key=lambda x: x.get('acceptable_rate', 0), reverse=True)

        for model in models:
            if not model.get('placeholder', False):
                print(f"{model['display_name']:20} | "
                      f"Solve Rate: {model['acceptable_rate']:6.1f}% | "
                      f"Optimal: {model['optimal_rate']:6.1f}% | "
                      f"Top-5%: {model['top_5_rate']:6.1f}% | "
                      f"Top-10%: {model['top_10_rate']:6.1f}%")
            else:
                print(f"{model['display_name']:20} | [Placeholder - No data yet]")

    print("\n✅ Analysis complete!")
    return all_results

if __name__ == "__main__":
    main()