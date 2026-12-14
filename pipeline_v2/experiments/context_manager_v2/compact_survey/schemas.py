"""The E1-Compact v2 wire contract, restricted to this experiment."""
from jsonschema import Draft202012Validator
from ..grammar_compat import compatible_schema
from ..source_gate import ATTRIBUTIONS
SCHEMA_VERSION_E1_COMPACT = 'cm4-batch-e1-compact-v2'
BATCH_REASONS = ['authority_reference','quoted_authority','masked_authority','legal_proposition','source_relationship','attribution_unclear','mixed_or_unclear']
E_VARIANTS = ('E1_Compact',)

def normalize_e_variant(variant):
    if variant != 'E1_Compact':
        raise ValueError('Only E1_Compact is supported')
    return variant

def build_schema_e(primary_unit_ids, *, variant='E1_Compact', allow_subspan=False, allow_same_unit_continuation=True):
    normalize_e_variant(variant)
    if allow_subspan or not allow_same_unit_continuation or not primary_unit_ids:
        raise ValueError('E1-Compact requires full sentence units and same-unit continuation')
    ids = {'type':'string','enum':list(primary_unit_ids)}
    refs = {'type':'array','minItems':1,'maxItems':6,'items':ids}
    def obj(props):
        return {'type':'object','additionalProperties':False,'required':list(props),'properties':props}
    def string(lo, hi): return {'type':'string','minLength':lo,'maxLength':hi}
    need = obj({'refs':refs,'anc':{'anyOf':[{'type':'null'},string(8,240)]},
        'attr':{'type':'string','enum':list(ATTRIBUTIONS)},'rc':{'type':'string','enum':BATCH_REASONS},
        'ok':{'type':'boolean'},'rq':string(8,640)})
    return obj({'st':{'type':'string','enum':['complete','continuation_required','context_required']},
        'needs':{'type':'array','maxItems':24,'items':need},
        'ns':{'type':'array','items':ids},
        'mc':{'type':'array','items':obj({'ids':{'type':'array','minItems':1,'maxItems':4,'items':ids},
            'dir':{'type':'string','enum':['prev','next','both']},'why':string(4,160)})},
        'cont':{'anyOf':[{'type':'null'},obj({'next_id':ids,
            'pending_ids':{'type':'array','minItems':1,'items':ids},'same_unit':{'type':'boolean'}})]}})

def validate_response_against_schema(parsed, schema):
    errors = [e.message for e in Draft202012Validator(schema).iter_errors(parsed)]
    return not errors, errors

def check_schema_compatibility(schema):
    Draft202012Validator.check_schema(schema)
    compatible_schema(schema)
    from pipeline_v2.agent_harness.contracts import fingerprint
    return {'valid':True,'schema_sha256':fingerprint(schema)}
