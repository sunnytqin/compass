import json
import os
import matplotlib.pyplot as plt
import numpy as np
from collections import defaultdict

def extract_conversation_data(conversations_dir):
    """Extract token usage and performance data from conversation folders."""
    results = {}
    
    folder_names = [
        "agent_claude-sonnet-4_user_gpt-4o_tools_full",
        "agent_claude-opus-4_user_gpt-4o_tools_full",
        "agent_gemini-2.5-flash_user_gpt-4o_tools_full", 
        "agent_gemini-2.5-pro_user_gpt-4o_tools_full", 
        "agent_gpt-4.1_user_gpt-4o_tools_full",
        "agent_gpt-4o_user_gpt-4o_tools_full",
        "agent_gpt-5_user_gpt-4o_tools_full"
    ]
    
    for folder_name in folder_names:
        folder_path = os.path.join(conversations_dir, folder_name)
        if not os.path.exists(folder_path):
            print(f"Warning: Folder {folder_path} does not exist")
            continue
            
        print(f"Processing {folder_name}...")
        
        total_agent_output_tokens = 0  # reasoning + visible tokens
        total_conversations = 0
        optimal_count = 0
        success_count = 0
        
        # Process each conversation file
        for filename in os.listdir(folder_path):
            if filename.endswith('.json'):
                file_path = os.path.join(folder_path, filename)
                try:
                    with open(file_path, 'r') as f:
                        data = json.load(f)
                    
                    total_conversations += 1
                    
                    # Extract agent output token usage (reasoning + visible)
                    if 'token_analytics' in data:
                        # total_completion_tokens includes both reasoning and visible tokens
                        completion_tokens = data['token_analytics'].get('total_completion_tokens', 0)
                        total_agent_output_tokens += completion_tokens
                    
                    # Extract performance metrics
                    if 'evaluation_result' in data:
                        eval_result = data['evaluation_result']
                        
                        # Check success (recommendation accepted) - based on evaluation status
                        if eval_result.get('status') == 'success':
                            success_count += 1
                            
                            # For successful conversations, check if optimal (top 10%)
                            performance = eval_result.get('performance', 'unknown')
                            if performance in ['optimal', 'top_5_percent', 'top_10_percent']:
                                optimal_count += 1
                            
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
                    continue
        
        if total_conversations > 0:
            optimal_rate = optimal_count / total_conversations
            success_rate = success_count / total_conversations
            avg_tokens_per_conv = total_agent_output_tokens / total_conversations
            
            results[folder_name] = {
                'total_agent_output_tokens': total_agent_output_tokens,
                'total_conversations': total_conversations,
                'avg_tokens_per_conversation': avg_tokens_per_conv,
                'optimal_rate': optimal_rate,
                'success_rate': success_rate,
                'optimal_count': optimal_count,
                'success_count': success_count
            }
            
            print(f"  Total conversations: {total_conversations}")
            print(f"  Total agent output tokens: {total_agent_output_tokens:,}")
            print(f"  Avg output tokens per conversation: {avg_tokens_per_conv:.0f}")
            print(f"  10% optimal rate: {optimal_rate:.3f}")
            print(f"  Success rate: {success_rate:.3f}")
            print()
    
    return results

def create_compute_performance_plot(results):
    """Create publication-ready plots showing relationship between compute and performance."""
    
    # Extract data for plotting
    model_names = []
    avg_tokens = []
    optimal_rates = []
    success_rates = []
    
    # Clean up model names for display
    model_name_mapping = {
        "agent_claude-sonnet-4_user_gpt-4o_tools_full": "Claude Sonnet 4",
        "agent_claude-opus-4_user_gpt-4o_tools_full": "Claude Opus 4",
        "agent_gemini-2.5-flash_user_gpt-4o_tools_full": "Gemini 2.5 Flash",
        "agent_gemini-2.5-pro_user_gpt-4o_tools_full": "Gemini 2.5 Pro",
        "agent_gpt-4.1_user_gpt-4o_tools_full": "GPT-4.1",
        "agent_gpt-4o_user_gpt-4o_tools_full": "GPT-4o",
        "agent_gpt-5_user_gpt-4o_tools_full": "GPT-5"
    }
    
    # Define colors for each model
    colors = {
        "Claude Sonnet 4": "#FF6B35",
        "Claude Opus 4": "#8E44AD",
        "Gemini 2.5 Flash": "#4285F4", 
        "Gemini 2.5 Pro": "#9C27B0",
        "GPT-4.1": "#10A37F",
        "GPT-4o": "#74AA9C",
        "GPT-5": "#AB68FF"
    }
    
    for folder_name, data in results.items():
        model_name = model_name_mapping.get(folder_name, folder_name)
        model_names.append(model_name)
        avg_tokens.append(data['avg_tokens_per_conversation'])
        optimal_rates.append(data['optimal_rate'] * 100)  # Convert to percentage
        success_rates.append(data['success_rate'] * 100)  # Convert to percentage
    
    # Set up publication style
    plt.style.use('default')
    plt.rcParams.update({
        'font.size': 16,
        'font.family': 'sans-serif',
        'font.sans-serif': ['Arial', 'DejaVu Sans'],
        'axes.linewidth': 1.5,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'xtick.major.size': 8,
        'ytick.major.size': 8,
        'xtick.major.width': 1.5,
        'ytick.major.width': 1.5,
        'figure.dpi': 300
    })
    
    # Create single plot
    fig, ax1 = plt.subplots(1, 1, figsize=(8, 6))
    
    # Plot 1: Tokens vs 10% Optimal Rate
    for i, (name, tokens, rate) in enumerate(zip(model_names, avg_tokens, optimal_rates)):
        ax1.scatter(tokens, rate, s=200, alpha=0.8, color=colors[name], 
                   edgecolors='white', linewidth=2, zorder=3)
    
    # Add model labels with better positioning and connecting lines
    for i, (name, tokens, rate) in enumerate(zip(model_names, avg_tokens, optimal_rates)):
        # Adjust label position based on model to avoid overlap
        offset_x, offset_y = 45, 0
        
        if name == "GPT-5":
            offset_x, offset_y = 30, 0
        elif name == "Claude Sonnet 4":
            offset_x, offset_y = 60, 0
        elif name == "Claude Opus 4":
            offset_x, offset_y = 55, 0
        elif name == "GPT-4o":
            offset_x, offset_y = 40, 0
        elif name == "GPT-4.1":
            offset_x, offset_y = 40, -5
        elif name == "Gemini 2.5 Flash":
            offset_x, offset_y = 60, 10
        elif name == "Gemini 2.5 Pro":
            offset_x, offset_y = 55, 0
    
        
        ax1.annotate(name, (tokens, rate), 
                    xytext=(offset_x, offset_y), textcoords='offset points', 
                    fontsize=12, fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', 
                             edgecolor=colors[name], alpha=0.9),
                    ha='center')
    
    ax1.set_xlabel('Average Output Tokens per Conversation', fontsize=18, fontweight='bold')
    ax1.set_ylabel('Top-10% Optimal Rate (%)', fontsize=18, fontweight='bold')
    # ax1.set_title('Test-Time Compute vs Optimal Performance', fontsize=20, fontweight='bold', pad=20)
    ax1.set_xscale('log')
    ax1.set_ylim(20, 80)
    ax1.tick_params(axis='both', which='major', labelsize=14)
    
    plt.tight_layout(pad=3.0)
    return fig

def print_summary_table(results):
    """Print a formatted summary table of results."""
    print("\n" + "="*80)
    print("TEST TIME COMPUTE ANALYSIS SUMMARY")
    print("="*80)
    print(f"{'Model':<20} {'Avg Tokens':<12} {'10% Optimal':<12} {'Success Rate':<12} {'Conversations':<12}")
    print("-"*80)
    
    model_name_mapping = {
        "agent_claude-sonnet-4_user_gpt-4o_tools_full": "Claude Sonnet 4",
        "agent_claude-opus-4_user_gpt-4o_tools_full": "Claude Opus 4",
        "agent_gemini-2.5-flash_user_gpt-4o_tools_full": "Gemini 2.5 Flash",
        "agent_gemini-2.5-pro_user_gpt-4o_tools_full": "Gemini 2.5 Pro",
        "agent_gpt-4.1_user_gpt-4o_tools_full": "GPT-4.1",
        "agent_gpt-4o_user_gpt-4o_tools_full": "GPT-4o",
        "agent_gpt-5_user_gpt-4o_tools_full": "GPT-5"
    }
    
    for folder_name, data in results.items():
        model_name = model_name_mapping.get(folder_name, folder_name)
        print(f"{model_name:<20} {data['avg_tokens_per_conversation']:<12.0f} "
              f"{data['optimal_rate']:<12.3f} {data['success_rate']:<12.3f} "
              f"{data['total_conversations']:<12}")

def main():
    """Main function to run the test time compute analysis."""
    conversations_dir = "../conversations"
    
    if not os.path.exists(conversations_dir):
        print(f"Error: Conversations directory {conversations_dir} does not exist")
        return
    
    print("Starting Test Time Compute Analysis...")
    print("="*50)
    
    # Extract data from conversation folders
    results = extract_conversation_data(conversations_dir)
    
    if not results:
        print("No data found in conversation folders")
        return
    
    # Print summary table
    print_summary_table(results)
    
    # Create and save plots
    fig = create_compute_performance_plot(results)
    
    # Save plot
    output_path = "test_time_compute_analysis.pdf"
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"\nPlot saved as: {output_path}")
    
    # Save raw results to JSON
    results_path = "test_time_compute_results.json"
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Raw results saved as: {results_path}")
    

if __name__ == "__main__":
    main()