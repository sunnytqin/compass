"""
Model handling utilities for different LLM providers.
Supports OpenAI, Anthropic, and Google Gemini models with both LiteLLM and direct API access.
"""

import os
import json
import requests
import litellm
from anthropic import Anthropic
from openai import OpenAI
from typing import List, Dict, Any, Optional, Tuple


class ModelConfig:
    """Handles model configuration and provider detection for LiteLLM and direct clients."""
    
    @staticmethod
    def detect_provider(model_name: str) -> str:
        """Detect the provider based on model name."""
        model_lower = model_name.lower()

        # Handle explicit provider prefixes first
        if "/" in model_name:
            provider_prefix = model_name.split("/")[0].lower()
            # Map common provider prefixes
            provider_map = {
                "openai": "openai",
                "anthropic": "anthropic",
                "google": "google"
            }
            mapped_provider = provider_map.get(provider_prefix, None)
            if mapped_provider:
                return mapped_provider
            # If no explicit mapping found, fall through to auto-detection

        # Auto-detect based on model name patterns
        if model_lower.startswith(("gpt-")):
            return "openai"
        elif model_lower.startswith(("claude", "anthropic")):
            return "anthropic"
        elif model_lower.startswith(("gemini", "google")):
            return "google"
        elif model_lower.startswith(("vllm", "qwen", "llama", "hermes", "mistral")) or "/qwen" in model_lower or "qwen/" in model_lower:
            return "vllm"
        else:
            # Default to OpenAI for backward compatibility
            return "openai"
    
    @staticmethod
    def requires_direct_client(model_name: str) -> bool:
        """Determine if a model requires direct client instead of LiteLLM."""
        # Anthropic models use direct client for better control
        if "claude" in model_name.lower() or "anthropic" in model_name.lower():
            return True
        # Add other conditions here as needed
        return False
    
    @staticmethod
    def validate_provider_keys(provider: str, model_name: str = None) -> None:
        """Validate that required API keys are available for the provider."""
        required_keys = {
            "openai": ["OPENAI_API_KEY"],
            "anthropic": ["ANTHROPIC_API_KEY"],
            "google": ["GOOGLE_API_KEY"],
            "vllm": [],  # No API key required for local vLLM
        }
        
        if provider in required_keys:
            missing_keys = [key for key in required_keys[provider] if key not in os.environ]
            if missing_keys:
                raise ValueError(f"Missing required environment variables for {provider}: {missing_keys}")
    
    @staticmethod
    def get_model_params(model_name: str, provider: str) -> Dict[str, Any]:
        """Get provider-specific model parameters."""
        if model_name in ['gpt-5', 'openai/gpt-5']:
            base_params = {
                    "model": model_name,
                    "temperature": 1,
            }
        elif provider == "vllm":
            # Use slightly higher temperature for Qwen models for more natural responses
            temperature = 0.3 if "qwen" in model_name.lower() else 0.0
            
            base_params = {
                "model": model_name,
                "temperature": temperature,
                "top_p": 0.8,
                "max_tokens": 8192,
                "extra_body": {
                    "repetition_penalty": 1.05,
                    "chat_template_kwargs": {"enable_thinking": True}
                }
            }
        else:
            base_params = {
                "model": model_name,
                "temperature": 0.0,
            }
        
        return base_params
    
    @staticmethod
    def create_anthropic_client() -> Anthropic:
        """Create an Anthropic client using API key."""
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        return Anthropic(api_key=api_key)


class ModelHandler:
    """Unified model handler that can work with different providers."""
    
    def __init__(self, model_name: str, **model_kwargs):
        self.model_name = model_name
        self.provider = ModelConfig.detect_provider(model_name)
        self.use_direct_client = ModelConfig.requires_direct_client(model_name)
        
        # Validate provider keys
        ModelConfig.validate_provider_keys(self.provider, model_name)
        
        # Get model parameters
        self.model_params = ModelConfig.get_model_params(model_name, self.provider)
        self.model_params.update(model_kwargs)
        
        # Initialize clients
        self.anthropic_client = None
        self.vllm_client = None

        if self.use_direct_client:
            if self.provider == "anthropic":
                self.anthropic_client = ModelConfig.create_anthropic_client()
        
        # Always use direct OpenAI client for vLLM models
        if self.provider == "vllm":
            self.vllm_client = OpenAI(
                api_key="EMPTY",
                base_url="http://localhost:8000/v1"
            )
    
    def create_completion(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Create a completion and return (response_message, usage_stats)."""
        
        if self.provider == "vllm":
            # Use direct OpenAI client for vLLM models
            completion_kwargs = {
                "model": self.model_name,
                "messages": messages,
                **{k: v for k, v in self.model_params.items() if k not in ["model", "extra_body"]},
                **kwargs
            }
            
            if tools:
                completion_kwargs["tools"] = tools
                completion_kwargs["tool_choice"] = "auto"
            
            # Handle extra_body parameters
            extra_body = self.model_params.get("extra_body", {})
            if extra_body:
                completion_kwargs["extra_body"] = extra_body
            
            # Note: Some vLLM servers may not support response_format, so we rely on prompt instructions
            
            response = self.vllm_client.chat.completions.create(**completion_kwargs)
            
            # Extract response message
            # Handle reasoning models (like Qwen) that put content in reasoning_content
            message = response.choices[0].message
            content = message.content
            
            # Clean up thinking tags for Qwen models to improve JSON parsing
            # Note: We still count all tokens (including thinking) in usage stats
            if "qwen" in self.model_name.lower() and content:
                import re
                # Remove <think>...</think> tags but keep the actual response
                cleaned_content = re.sub(r'<think>.*?</think>\s*', '', content, flags=re.DOTALL).strip()
                if cleaned_content:  # Only use cleaned content if it's not empty
                    content = cleaned_content
              
            response_message = {
                "role": message.role,
                "content": content,
                "tool_calls": getattr(message, 'tool_calls', None)
            }
            
            # Extract usage stats
            usage_stats = {
                "prompt_tokens": getattr(response.usage, 'prompt_tokens', 0) if response.usage else 0,
                "completion_tokens": getattr(response.usage, 'completion_tokens', 0) if response.usage else 0,
                "total_tokens": getattr(response.usage, 'total_tokens', 0) if response.usage else 0
            }
            
            return response_message, usage_stats

        elif self.use_direct_client and self.anthropic_client:
            # Use direct Anthropic client - existing code
            from .tool_calling_agents import ToolAgent  # Import here to avoid circular imports
            # This would need to be refactored to extract the Anthropic handling
            raise NotImplementedError("Direct Anthropic handling needs to be extracted from ToolAgent")

        else:
            # Use LiteLLM - but never for vLLM models
            if self.provider == "vllm":
                raise RuntimeError(f"vLLM model {self.model_name} should use direct OpenAI client, not LiteLLM")
                
            completion_kwargs = {
                "model": self.model_name,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto" if tools else None,
                **{k: v for k, v in self.model_params.items() if k != "model"},
                **kwargs
            }
            
            response = litellm.completion(**completion_kwargs)
            
            response_message = response.choices[0].message.model_dump()
            usage_stats = {
                "prompt_tokens": getattr(response.usage, 'prompt_tokens', 0),
                "completion_tokens": getattr(response.usage, 'completion_tokens', 0), 
                "total_tokens": getattr(response.usage, 'total_tokens', 0)
            }
            
            return response_message, usage_stats
