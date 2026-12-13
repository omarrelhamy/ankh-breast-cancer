"""Constrained LLM synthesis: only approved evidence sentences can be returned.

No identifiers, images, raw alleles, source labels or user text leave this module.
An optional operator-configured provider orders the entire approved sentence set.
"""
import json
import os
import time
from collections import Counter
from urllib.parse import urlparse
import httpx


def compare(imaging, genomic):
    counts = Counter(v['clinical_significance'] for v in (genomic or {}).get('variants', []))
    return {
        'algorithm_version': 'independent-evidence.v1',
        'status': 'independent_unpaired' if imaging and genomic else 'missing_stream',
        'imaging_status': imaging['original_output']['summary']['overall_label'] if imaging else 'missing',
        'genomic_classifications': dict(sorted(counts.items())),
        'conflicting_variant_count': counts['conflicting'],
        'cross_modal_concordance': 'not_evaluable_without_verified_pairing',
        'combined_probability': None,
        'subtype_confirmation': False,
        'reason_codes': ['unverified_patient_pairing', 'inherited_risk_is_not_current_malignancy',
                         'variant_pathogenicity_is_not_subtype_confirmation'],
    }


def genomic_sentence(classes):
    """Plain-language count of variant classifications (no raw JSON in the report text)."""
    if not classes:
        return 'Genomic evidence: no variant file analyzed, or no variants retained.'
    parts = ', '.join(f"{n} {k.replace('_', ' ')}" for k, n in sorted(classes.items()) if n)
    return 'Genomic variant classifications: ' + (parts or 'none') + '. Conflicting and uncertain classifications remain unresolved.'


def narrative(comparison, *, client=None):
    clauses = {
        'scope': 'These are independent research evidence streams with unverified patient pairing.',
        'imaging': 'Imaging output: ' + comparison['imaging_status'].replace('_', ' ') + '. A missed lesion does not establish benignity.',
        'genomics': genomic_sentence(comparison['genomic_classifications']),
        'limits': 'Inherited susceptibility does not establish current malignancy. No combined probability, confirmed molecular subtype or clinical validation is available.',
    }
    order = list(clauses)
    mode, reason = 'deterministic_fallback', 'provider_not_configured'
    endpoint, model, key = (os.getenv(k) for k in ('ANKH_LLM_URL', 'ANKH_LLM_MODEL', 'ANKH_LLM_API_KEY'))
    if endpoint and model and key:
        try:
            u = urlparse(endpoint)
            if u.scheme != 'https' or not u.hostname or u.username or u.password or u.fragment:
                raise ValueError('invalid provider URL')
            # Explicit startup configuration only; never accept a URL or prompt from uploads.
            own = client is None
            transport = client or httpx.Client(timeout=12, follow_redirects=False, trust_env=False)
            try:
                started = time.monotonic()
                with transport.stream('POST', endpoint, headers={'Authorization': 'Bearer ' + key}, json={
                    'model': model, 'temperature': 0, 'max_tokens': 150,
                    'messages': [{'role': 'system', 'content': 'Order these four approved report clauses for readability. Return only JSON {"order":["scope","imaging","genomics","limits"]}, each id exactly once. Do not write clinical prose.'},
                                 {'role': 'user', 'content': json.dumps(clauses)}],
                }) as response:
                    response.raise_for_status()
                    raw = bytearray()
                    for block in response.iter_bytes():
                        raw.extend(block)
                        if len(raw) > 16000 or time.monotonic() - started > 12:
                            raise ValueError('provider output too large')
                value = json.loads(json.loads(raw)['choices'][0]['message']['content'])
                candidate = value['order']
                if set(value) != {'order'} or not isinstance(candidate, list) or len(candidate) != 4 or set(candidate) != set(clauses):
                    raise ValueError('invalid approved-clause selection')
                order = candidate
                mode, reason = 'llm_constrained_synthesis', None
            finally:
                if own:
                    transport.close()
        except Exception:
            reason = 'provider_failed_or_unapproved_output'
    return {'mode': mode, 'fallback_reason': reason, 'text': '\n\n'.join(clauses[k] for k in order),
            'sent_data': 'approved_sentences_and_aggregate_class_counts_only' if mode == 'llm_constrained_synthesis' else 'none_or_bounded_provider_attempt',
            'clinical_claims_generated': False}
