"""Public legacy-compatible read-only views. Authoritative drafts live in the campaign DB."""
from .research import run_workbench as local_workbench
def run_workbench(action,inputs):
    if action in ('local_draft','crm_preview'):
        raise ValueError('Use the reviewed campaign card for drafts. External CRM projections are disabled.')
    out=local_workbench(action,inputs)
    if action=='catalog' and isinstance(out,list):
        return [{**r,'external_enabled':False,'access':'reviewed_campaign_only' if r.get('action') in ('local_draft','crm_preview') else 'local'} for r in out]
    return out