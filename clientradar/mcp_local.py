"""Official MCP SDK prototype: local stdio only, no live search, tokens or mutations."""
from dataclasses import asdict
from typing import Literal

from .discovery import plan_page
from .registry import catalog
from .public_workbench3 import run_workbench

try:
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations
except ImportError as exc:
    raise SystemExit('Optional SDK required: python -m pip install mcp==1.28.1') from exc

ServerMode = Literal['business', 'buyer_project', 'employment', 'tender']
Country = Literal['IQ', 'SA', 'AE', 'QA', 'KW', 'BH', 'OM']
Language = Literal['ar', 'ckb', 'en']
server = FastMCP('ClientRadar (local prototype)')
safe = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


@server.tool(annotations=safe)
def clientradar_list_sources() -> list[dict[str, str]]:
    """Read the connector status catalog. Listing does not turn on a connector."""
    return catalog()


@server.tool(annotations=safe)
def clientradar_search_plan(
    mode: ServerMode, country: Country = 'IQ', city: str = '', sector: str = '',
    service: str = 'website', language: Language = 'ar', cursor: int = 0,
) -> dict:
    """Plan public-index discovery queries without executing searches or storing any data."""
    out = plan_page(mode, (country,), city=city, sector=sector, service=service,
                    languages=(language,), max_plans=8, cursor=cursor)
    out['queries'] = [asdict(q) for q in out['queries']]
    return out

@server.tool(annotations=safe)
def clientradar_workbench(
    action: Literal['catalog','site_fit','buyer_fit','local_draft','crm_preview'], inputs: dict,
) -> dict:
    """Read bounded public evidence or draft/CRM projections locally. No outbound or file actions."""
    import json
    if len(json.dumps(inputs,ensure_ascii=False)) > 70000:
        raise ValueError('workbench input too large')
    return {'output':run_workbench(action,inputs)}



if __name__ == '__main__':
    server.run(transport='stdio')
