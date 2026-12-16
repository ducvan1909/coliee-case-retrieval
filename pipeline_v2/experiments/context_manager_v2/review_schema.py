"""Reversible model-facing review schema descriptors; decoder schemas stay exact."""
from copy import deepcopy

VERSION = 'cm4-review-schema-positional-v1'
MARKER = 'review_schema_notation'
GUIDANCE = (
    'Only tool parameters and tool_field_specs use schema tuples: '
    '["object",properties,required,additionalProperties,optional extra keywords] or '
    '["array",items,optional extra keywords]. Expand recursively at schema nodes. '
    'Extra keywords retain their JSON Schema semantics and constrain the same node. Property names and literal values '
    'are unchanged. These tuples describe schemas, not output argument arrays; use original argument names and refs.')
_LITERAL = {'type','required','enum','const','minItems','maxItems','minLength','maxLength',
    'minimum','maximum','exclusiveMinimum','exclusiveMaximum','multipleOf','pattern','format',
    'uniqueItems','description','title','default','examples','minProperties','maxProperties'}
_SINGLE = {'items','not','if','then','else','contains','propertyNames'}
_BRANCHES = {'anyOf','allOf','oneOf'}
_SUPPORTED = _LITERAL | _SINGLE | _BRANCHES | {'properties','additionalProperties'}


def _walk(node, *, expand=False):
    if expand and isinstance(node,list):
        if len(node) in (4,5) and node[0]=='object':
            result = {'type':'object','properties':node[1],'required':node[2],'additionalProperties':node[3]}
            tail = node[4] if len(node)==5 else {}
        elif len(node) in (2,3) and node[0]=='array':
            result = {'type':'array','items':node[1]}
            tail = node[2] if len(node)==3 else {}
        else:
            raise ValueError('Malformed review schema tuple')
        if not isinstance(tail,dict) or set(tail)&set(result):
            raise ValueError('Review schema tuple constraint collision')
        node = {**result,**tail}
    if not isinstance(node,dict):
        raise ValueError('Unsupported review schema node')
    if set(node)=={'spec_ref'} and isinstance(node['spec_ref'],str):
        return deepcopy(node)
    if not set(node)<=_SUPPORTED:
        raise ValueError('Unsupported review schema keyword')
    if 'required' in node and (not isinstance(node['required'],list)
            or any(not isinstance(name,str) for name in node['required'])):
        raise ValueError('Invalid required-property list')
    if 'additionalProperties' in node and not isinstance(node['additionalProperties'],(bool,dict,list)):
        raise ValueError('Invalid additional-properties schema')
    if 'type' in node and not (isinstance(node['type'],str) or isinstance(node['type'],list)
            and all(isinstance(kind,str) for kind in node['type'])):
        raise ValueError('Invalid schema type')
    result = {}
    for key,value in node.items():
        if key=='properties':
            if not isinstance(value,dict): raise ValueError('Invalid schema properties')
            value = {name:_walk(child,expand=expand) for name,child in value.items()}
        elif key in _SINGLE:
            value = _walk(value,expand=expand)
        elif key=='additionalProperties' and isinstance(value,(dict,list)):
            value = _walk(value,expand=expand)
        elif key in _BRANCHES:
            if not isinstance(value,list): raise ValueError('Invalid schema branches')
            value = [_walk(child,expand=expand) for child in value]
        result[key] = deepcopy(value)
    if expand:
        return result
    if result.get('type')=='object' and all(key in result for key in ('properties','required','additionalProperties')):
        value = ['object',result.pop('properties'),result.pop('required'),result.pop('additionalProperties')]
        result.pop('type')
        return value+([result] if result else [])
    if result.get('type')=='array' and 'items' in result:
        value = ['array',result.pop('items')]
        result.pop('type')
        return value+([result] if result else [])
    return result


def _transform(payload, *, expand):
    result = deepcopy(payload)
    for tool in result.get('available_tools',[]):
        if 'parameters' in tool:
            tool['parameters'] = _walk(tool['parameters'],expand=expand)
    library = result.get('m6',{}).get('tool_field_specs')
    if library is not None:
        if not isinstance(library,dict): raise ValueError('Invalid shared schema library')
        result['m6']['tool_field_specs'] = {key:_walk(node,expand=expand) for key,node in library.items()}
    return result


def expand(payload):
    """Expand a versioned projection; malformed/unknown markers fail closed."""
    metadata = payload.get('m6',{})
    if MARKER not in metadata:
        return payload
    if metadata[MARKER] != {'version':VERSION,'guidance':GUIDANCE}:
        raise ValueError('Unknown review schema notation')
    result = _transform(payload,expand=True)
    result['m6'].pop(MARKER)
    return result


def propose(payload):
    """Return an exact reversible proposal, or unchanged unsupported input.

    This is not a token gate: caller counts complete frozen requests and selects
    a proposal only when strictly smaller than its already fitted baseline.
    """
    if MARKER in payload.get('m6',{}):
        expand(payload)  # Reject malformed reserved metadata, never reinterpret it.
        return payload
    try:
        result = _transform(payload,expand=False)
    except (ValueError,TypeError,KeyError):
        return payload
    if result==payload:
        return payload
    result.setdefault('m6',{})[MARKER] = {'version':VERSION,'guidance':GUIDANCE}
    return result if expand(result)==payload else payload
