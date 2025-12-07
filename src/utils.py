"""
Common utility functions for LHC Stats Bot
Shared helpers used across multiple modules
"""

import json
from typing import Any, Dict, Optional


def safe_json_loads(json_str: Any, default: Optional[Any] = None) -> Any:
    """
    Safely parse JSON string, handling str/dict/None cases

    Args:
        json_str: JSON string, dict, or None
        default: Default value if parsing fails (defaults to {})

    Returns:
        Parsed JSON or default value

    Examples:
        >>> safe_json_loads('{"foo": "bar"}')
        {'foo': 'bar'}
        >>> safe_json_loads({'foo': 'bar'})
        {'foo': 'bar'}
        >>> safe_json_loads(None)
        {}
        >>> safe_json_loads('invalid', [])
        []
    """
    if isinstance(json_str, str):
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            return default if default is not None else {}
    return json_str if json_str is not None else (default if default is not None else {})


def escape_html(text: str) -> str:
    """
    Escape string for use in HTML parse mode.
    
    Args:
        text: Input string
        
    Returns:
        Escaped string
    """
    if not text:
        return ""
    return (text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;"))

