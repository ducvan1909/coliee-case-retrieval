"""Offline advisory analysis. No runtime decisions or evidence grants."""
from .quality import analyze_quality
from .efficiency import compare_traces

__all__ = ['analyze_quality', 'compare_traces']
