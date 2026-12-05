"""Narrow existing action schemas for finite decoder probes, without mutating them.

These subsets exercise protocol branches only; they are not legal labels. Keep
the restriction in every native citation union branch because XGrammar 0.1.33
does not intersect sibling ``properties`` constraints with ``anyOf``.
"""
from copy import deepcopy


def _relation_subset(node, relation):
    """Restrict the native citation args schema, retaining all other guards."""
    properties = node.get('properties', {})
    field = properties.get('citation_relation')
    if not isinstance(field, dict) or not isinstance(field.get('enum'), list):
        raise ValueError('Expected native citation_relation enum')
    if relation not in field['enum']:
        return None
    field['enum'] = [relation]
    if 'anyOf' in node:
        if not isinstance(node['anyOf'], list) or not node['anyOf']:
            raise ValueError('Expected nonempty native citation union')
        children = [_relation_subset(child, relation) for child in node['anyOf']]
        node['anyOf'] = [child for child in children if child is not None]
        if not node['anyOf']:
            return None
    return node


def only_action(schema, action, relation=None):
    """Copy an existing action subset and optionally one allowed citation label.

    Native ``args.anyOf`` branches retain their complete ref, required-field,
    optional-control and additional-property constraints. An unavailable label
    fails locally instead of creating an unsatisfiable or weakened probe.
    """
    result = deepcopy(schema)
    branches = [branch for branch in result.get('anyOf', [])
                if branch.get('properties', {}).get('action', {}).get('const') == action]
    if not branches:
        raise ValueError('Expected actual action schema absent: ' + action)
    if relation is not None:
        selected = []
        for branch in branches:
            args = _relation_subset(branch['properties']['args'], relation)
            if args is not None:
                branch['properties']['args'] = args
                selected.append(branch)
        branches = selected
        if not branches:
            raise ValueError('Requested citation relation is unavailable: ' + relation)
    result['anyOf'] = branches
    return result
