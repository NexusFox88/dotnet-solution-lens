"""Run from a checkout with the dotnet-mcp sample solution and a working server."""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(cmd, args, solution, mode):
    env = {
        k: os.environ[k]
        for k in ("DOTNET_ROOT", "DOTNET_CLI_TELEMETRY_OPTOUT")
        if k in os.environ
    }
    params = StdioServerParameters(command=cmd, args=args, cwd=solution.parent, env=env)
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            if mode == "base":
                return await session.call_tool(
                    "dotnet_solution",
                    {"action": "Dependencies", "solution": str(solution)},
                )
            tools = (await session.list_tools()).tools
            assert [t.name for t in tools] == ["solution_dependencies"]
            if mode == "app":
                uri = tools[0].meta["ui"]["resourceUri"]
                r = (await session.read_resource(uri)).contents[0]
                assert (
                    r.mimeType == "text/html;profile=mcp-app"
                    and "ui/initialize" in r.text
                )
            else:
                assert not tools[0].meta
            return await session.call_tool("solution_dependencies", {})


async def main():
    solution = Path(sys.argv[1]).resolve()
    server = sys.argv[2:]
    base = await call(server[0], server[1:], solution, "base")
    assert not base.isError
    for mode in ("text", "app"):
        args = (["--text-only"] if mode == "text" else []) + [str(solution), *server]
        result = await call("solution-lens", args, solution, mode)
        assert not result.isError
        assert (
            result.content == base.content
            and result.structuredContent == base.structuredContent
        )
        if mode == "app":
            lens = result.meta["solution-lens"]
            assert str(solution.parent) not in json.dumps(lens)
            d = lens["data"]
            assert (len(d["projects"]), d["edges"], d["shared"]) == (2, 1, 3)
            assert d["projects"][1]["refs"] == ["DotNetMcp/DotNetMcp.csproj"]
            assert all(lens.get(k) for k in ("svg", "narrow"))
        else:
            assert not result.meta
        print(mode, "OK")


if __name__ == "__main__":
    asyncio.run(main())
