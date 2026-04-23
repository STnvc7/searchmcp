"""
server.py — SearchMPC entry point

Usage:
    python server.py --root /path/to/folder
"""

import argparse
import os
import sys

from mcp.server.fastmcp import FastMCP

from tools.tree import get_tree_impl
from tools.reader import read_file_impl

# ---------------------------------------------------------------------------
# Global configuration — populated from CLI args before the server starts
# ---------------------------------------------------------------------------
ROOT_PATH: str = ""

mcp = FastMCP(
    "searchmcp",
    instructions=(
        "A read-only MCP server that exposes files under a configured root directory. "
        "Use `get_tree` to browse the directory structure and `read_file` to read file contents."
    ),
)


# ---------------------------------------------------------------------------
# Tool: get_tree
# ---------------------------------------------------------------------------
@mcp.tool()
async def get_tree(
    path: str = "",
    depth: int = 3,
    format: str = "markdown",
) -> str:
    """Return the directory tree rooted at *path*.

    Args:
        path: Directory to list — relative to the server root, or an absolute
              path that must still reside under the server root.
              Defaults to the server root itself.
        depth: Maximum traversal depth.  Use -1 for unlimited.  Defaults to 3.
        format: Output format — one of "markdown" (default), "json", or "yaml".

    Returns:
        Tree representation as a string in the requested format.
    """
    target = path if path else ROOT_PATH
    return await get_tree_impl(ROOT_PATH, target, depth, format)


# ---------------------------------------------------------------------------
# Tool: read_file
# ---------------------------------------------------------------------------
@mcp.tool()
async def read_file(
    path: str,
    encoding: str = "auto",
) -> dict:
    """Read the content of a file and return it together with metadata.

    Args:
        path: File to read — relative to the server root, or an absolute path
              that must still reside under the server root.
        encoding: Character encoding to use when reading plain-text files.
                  Pass "auto" (default) to let chardet detect the encoding.

    Returns:
        A dict with keys:
          - path        (str)  relative path from root
          - content     (str)  file contents (or extracted text for Office/PDF)
          - encoding    (str)  encoding used (or file type label for binary)
          - size_bytes  (int)  raw file size in bytes
    """
    return await read_file_impl(ROOT_PATH, path, encoding)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SearchMPC — MCP server for searching/reading files in a folder",
    )
    parser.add_argument(
        "--root",
        required=True,
        metavar="DIR",
        help="Root directory that the server is allowed to read from.",
    )
    return parser.parse_args()


def main() -> None:
    global ROOT_PATH

    args = _parse_args()
    root = os.path.realpath(args.root)

    if not os.path.exists(root):
        print(
            f"[searchmcp] ERROR: Root path does not exist: {root}",
            file=sys.stderr,
        )
        sys.exit(1)

    if not os.path.isdir(root):
        print(
            f"[searchmcp] ERROR: Root path is not a directory: {root}",
            file=sys.stderr,
        )
        sys.exit(1)

    ROOT_PATH = root
    print(f"[searchmcp] Serving root: {ROOT_PATH}", file=sys.stderr)

    # FastMCP.run() defaults to stdio transport — suitable for Claude Desktop
    mcp.run()


if __name__ == "__main__":
    main()