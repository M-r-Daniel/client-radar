import importlib.util
import os
from pathlib import Path
import sys
import unittest


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional official MCP SDK not installed')
class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_real_sdk_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        root = Path(__file__).resolve().parents[1]
        paths = [str((root / p).resolve()) if p and not Path(p).is_absolute() else p for p in
                 os.environ.get('PYTHONPATH', '').split(os.pathsep)]
        params = StdioServerParameters(command=sys.executable, cwd=str(root),
            args=['-B', '-m', 'clientradar.mcp_local'],
            env={'PYTHONPATH': os.pathsep.join([str(root), *paths])})
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                listing = await session.list_tools()
                self.assertEqual({tool.name for tool in listing.tools},
                                 {'clientradar_list_sources', 'clientradar_search_plan', 'clientradar_workbench'})
                self.assertTrue(all(tool.annotations.readOnlyHint for tool in listing.tools))
                result = await session.call_tool('clientradar_search_plan',
                    arguments={'mode':'buyer_project', 'country':'IQ', 'language':'ckb', 'city':'Erbil'})
                self.assertFalse(result.isError)
                self.assertTrue(any('هەولێر' in item.text for item in result.content if item.type == 'text'))
                workbench = await session.call_tool('clientradar_workbench',arguments={'action':'catalog','inputs':{}})
                self.assertFalse(workbench.isError)
                self.assertTrue(any('twenty_crm' in item.text for item in workbench.content if item.type=='text'))
                disallowed = await session.call_tool('clientradar_send', arguments={})
                self.assertTrue(disallowed.isError)
