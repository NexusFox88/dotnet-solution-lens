# Solution Lens

Follow a project reference in a .NET solution, then see which NuGet packages those projects share. This is an independent [dotnet-mcp](https://github.com/jongalloway/dotnet-mcp) client and MCP App. It runs as a separate stdio server.

![The test project references the server project. Selecting the test project shows seven direct packages.](examples/solution.png)

## Try it

Use Python 3.11+, a working dotnet-mcp launch command, and a **trusted** solution. Reading a project with MSBuild can evaluate project code. Choose the solution and executable in your local configuration. The model cannot supply either path.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
# Optional SVG map. Without the CLI the project list still works.
go install github.com/NexusFox88/iso-topology/cmd/isotopo@v0.36.0
```

Add this entry to an MCP Apps client. Replace all three paths and ensure `isotopo` is on the server's PATH. For a server built from source, replace the final argument with `"dotnet", "/absolute/path/to/DotNetMcp.dll"`.

```json
{
  "mcpServers": {
    "solution-lens": {
      "command": "/absolute/path/to/.venv/bin/solution-lens",
      "args": ["/absolute/path/to/Demo.slnx", "/absolute/path/to/dotnet-mcp"]
    }
  }
}
```

Call `solution_dependencies` with no arguments. Choose a project on the diagram or from the list. Arrows point from a project to the project it references. Follow **Referenced by** in the other direction. Select **Shared packages** to compare the declared versions in each project.

## What the tool reads

The app forwards the text and structured output of `dotnet_solution Dependencies`. It gets membership from `dotnet_solution List` and direct references from `dotnet_project Analyze` over stdio. Diagram and inspector data travel in result metadata. Projects use solution-relative paths so two `Lib.csproj` files remain distinct. If a project fails to load, select it in the list of unread projects. Its own references and packages are unknown. You can still follow a reference to it from another project. Counts cover confirmed results only. Fix the project and call `solution_dependencies` again to refresh the view. An unlisted reference is counted separately. Package names are matched case-insensitively and each project retains its declared version.

The view covers direct references from the server's evaluation. It does not resolve transitive packages, evaluate a framework compatibility matrix or inspect every conditional build. Choose a solution below which all member projects reside. The tool sends no requests to a drawing service. Your MCP client receives the solution data, including any diagnostics from dotnet-mcp.

- Small acyclic maps use [iso-topology](https://github.com/NexusFox88/iso-topology). Each projection is checked against the directed project references.
- Cycles, over eight projects, over twelve references, unsupported labels or missing renderers use the project list. Above 80 projects, or without structured membership, the app shows the original response.
- For text clients pass `--text-only` before the solution path to skip resource registration, extra project analysis and rendering.
- To remove, delete the client entry and run `python -m pip uninstall solution-lens` in the virtual environment. The upstream server and solution need no modifications.

## Reproduce with dotnet-mcp

From the checkout with this package installed, `isotopo` available and .NET SDK 11.0.1xx installed, use the upstream solution itself.

```sh
python -m unittest discover -s tests
git clone https://github.com/jongalloway/dotnet-mcp.git ../dotnet-mcp
git -C ../dotnet-mcp checkout a42c373fbaf33c1b1be0124b7aa46aca55285431
(cd ../dotnet-mcp && dotnet build DotNetMcp.slnx)
python tests/protocol.py ../dotnet-mcp/DotNetMcp.slnx dotnet \
  "$PWD/../dotnet-mcp/DotNetMcp/bin/Debug/net11.0/DotNetMcp.dll"
```

The check compares the original and wrapped responses, loads the UI resource and verifies two projects, one directed reference and three shared packages. `DotNetMcp.SdkHelper` is on disk but outside this solution. The [narrow view](examples/narrow.png) stacks the same two projects vertically.

To check how the installed view handles an unreadable project, recovery, empty packages and plain text, use a machine with Chrome. Run `python -m pip install playwright` and `python tests/browser.py`. The browser test is offline and uses a generated solution model.

Apache-2.0. This project is maintained independently of dotnet-mcp and the MCP project.
