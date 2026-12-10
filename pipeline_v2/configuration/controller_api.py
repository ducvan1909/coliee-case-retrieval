"""Offline API controller validation; no SDK imports."""
from copy import deepcopy
from decimal import Decimal

def api_settings(profile):
    return profile.get('transport') if isinstance(profile, dict) else None


def validate_api(settings, *, allow_unlimited=False):
    keys = {'backend','model','provider','quantization','base_url','prompt_price_usd_per_million',
            'completion_price_usd_per_million','max_cost_usd','timeout_seconds'}
    if (not isinstance(settings, dict) or set(settings) != keys
            or settings['backend'] != 'openrouter' or settings['model'] != 'qwen/qwen3.8-27b'
            or settings['provider'] != 'chutes' or settings['quantization'] != 'fp8'
            or settings['base_url'] != 'https://openrouter.ai/api/v1'):
        raise ValueError('Invalid OpenRouter controller settings')
    for key in keys - {'backend','model','provider','quantization','base_url'}:
        value=settings[key]
        if allow_unlimited and key == 'max_cost_usd' and value is None:
            continue
        if type(value) not in (int,float) or not Decimal(str(value)).is_finite() or value <= 0:
            raise ValueError('Invalid OpenRouter numeric limit')
    return deepcopy(settings)


