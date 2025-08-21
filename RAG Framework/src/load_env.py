#!/usr/bin/env python
"""Load environment variables from .env file."""

import os
from pathlib import Path


def load_env(env_file=None):
    """Load environment variables from .env file.
    
    Args:
        env_file: Path to .env file. If None, looks in current directory
                 and parent directories.
    
    Returns:
        dict: Dictionary of loaded environment variables
    """
    if env_file is None:
        # Try to find .env file in current and parent directories
        current_dir = Path.cwd()
        potential_paths = [current_dir]
        
        # Add parent directories
        parent = current_dir.parent
        while parent != parent.parent:  # Stop at root
            potential_paths.append(parent)
            parent = parent.parent
        
        for path in potential_paths:
            env_path = path / ".env"
            if env_path.exists():
                env_file = env_path
                break
    
    if env_file is None or not Path(env_file).exists():
        print(f"Warning: .env file not found")
        return {}
    
    # Load variables from .env file
    env_vars = {}
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
                
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            
            # Remove quotes if present
            if (value.startswith('"') and value.endswith('"')) or \
               (value.startswith("'") and value.endswith("'")):
                value = value[1:-1]
                
            env_vars[key] = value
            os.environ[key] = value
    
    return env_vars


if __name__ == "__main__":
    # When run directly, load and display environment variables
    env_vars = load_env()
    
    if env_vars:
        print("Loaded environment variables:")
        for key, value in env_vars.items():
            # Mask API keys for security
            if "API_KEY" in key or "SECRET" in key:
                masked_value = value[:4] + "..." + value[-4:] if len(value) > 8 else "****"
                print(f"  {key}={masked_value}")
            else:
                print(f"  {key}={value}")
    else:
        print("No environment variables loaded") 