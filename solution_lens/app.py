"""Read a trusted solution via dotnet-mcp without linking to the server assembly."""

import argparse
import asyncio
import os
from importlib.resources import files
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from .model import inside, model
from .render import render

URI = "ui://solution-lens/projects.html"


async def collect(session, solution):
    response = await session.call_tool(
        "dotnet_solution", {"action": "List", "solution": str(solution)}
    )
    if response.isError or not response.structuredContent:
        raise ValueError("Missing project list")
    names = response.structuredContent["projects"]
    if len(names) > 80:
        raise ValueError("Large solution")
    reports = {}
    for path in names:
        file = inside(solution.parent, path)
        if file in reports:
            raise ValueError("Duplicate path")
        result = await session.call_tool(
            "dotnet_project", {"action": "Analyze", "projectPath": str(file)}
        )
        reports[file] = None if result.isError else result.structuredContent
    return model(solution, reports)


async def inspect_solution(solution, server, details=True):
    config = StdioServerParameters(
        command=server[0],
        args=server[1:],
        cwd=solution.parent,
        env={
            k: os.environ[k]
            for k in (
                "DOTNET_ROOT",
                "DOTNET_CLI_HOME",
                "NUGET_PACKAGES",
                "DOTNET_CLI_TELEMETRY_OPTOUT",
            )
            if k in os.environ
        },
    )
    async with stdio_client(config) as io:
        async with ClientSession(*io) as session:
            await session.initialize()
            response = await session.call_tool(
                "dotnet_solution", {"action": "Dependencies", "solution": str(solution)}
            )
            if response.isError or not response.content:
                raise ValueError("Failed to read solution")
            if not details:
                return response
            try:
                data = await collect(session, solution)
            except Exception:
                return response
    try:
        svg = await asyncio.to_thread(render, data)
        narrow = await asyncio.to_thread(render, data, True) if svg else None
    except Exception:
        svg = narrow = None
    return response.model_copy(
        update={"meta": {"solution-lens": {"data": data, "svg": svg, "narrow": narrow}}}
    )


def make_server(solution, server, details=True):
    app = FastMCP(
        "Solution Lens", stateless_http=True, json_response=True, log_level="WARNING"
    )
    if details:

        @app.resource(
            URI,
            mime_type="text/html;profile=mcp-app",
            meta={"ui": {"prefersBorder": True}},
        )
        def resource() -> str:
            return (
                files("solution_lens").joinpath("view.html").read_text(encoding="utf8")
            )

    @app.tool(
        meta={"ui": {"resourceUri": URI}} if details else None, structured_output=False
    )
    async def solution_dependencies() -> types.CallToolResult:
        """Show direct project references and packages for the configured trusted .NET solution."""
        try:
            return await asyncio.wait_for(
                inspect_solution(solution, server, details), timeout=90
            )
        except Exception:
            return types.CallToolResult(
                isError=True,
                content=[
                    types.TextContent(
                        type="text",
                        text="Dependency inspection failed. Check the configured dotnet-mcp command and solution.",
                    )
                ],
            )

    return app


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--text-only", action="store_true")
    p.add_argument("solution", type=Path)
    p.add_argument(
        "server", nargs=argparse.REMAINDER, help="dotnet-mcp executable and arguments"
    )
    args = p.parse_args()
    if not args.server:
        p.error("Provide a dotnet-mcp launch command")
    path = args.solution.resolve(strict=True)
    if path.suffix.lower() not in (".sln", ".slnx"):
        p.error("Expected a .sln or .slnx")
    make_server(path, args.server, not args.text_only).run()


if __name__ == "__main__":
    main()
