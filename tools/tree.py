"""
tools/tree.py — get_tree ツール
指定ディレクトリ以下のファイル・フォルダ構造をツリー形式で返す。
"""
from __future__ import annotations

import json
import os
from typing import Any

import yaml


# ---------------------------------------------------------------------------
# 内部ユーティリティ
# ---------------------------------------------------------------------------

def _validate_path(target: str, root: str) -> str:
    """
    target を realpath で正規化し、root の配下にあることを検証する。
    検証に失敗した場合は ValueError を送出する。
    正規化済みの絶対パスを返す。
    """
    real_root = os.path.realpath(root)
    real_target = os.path.realpath(target)

    if not real_target.startswith(real_root + os.sep) and real_target != real_root:
        raise ValueError(
            f"アクセス拒否: '{target}' は許可されたルート '{root}' の外にあります。"
        )
    return real_target


def _build_tree(
    path: str,
    root: str,
    current_depth: int,
    max_depth: int,
    follow_symlinks: bool,
) -> dict[str, Any]:
    """
    path 以下のファイルシステムを再帰的にたどり、
    ネストした dict を返す。
    {
        "name": "...",
        "type": "directory" | "file",
        "children": [...]   # directory のみ
    }
    """
    name = os.path.basename(path) or path  # ルートがドライブ直下の場合の保険

    # シンボリックリンクをたどらない
    if not follow_symlinks and os.path.islink(path):
        return {"name": name, "type": "symlink"}

    if os.path.isfile(path):
        return {"name": name, "type": "file"}

    if not os.path.isdir(path):
        return {"name": name, "type": "unknown"}

    node: dict[str, Any] = {"name": name, "type": "directory", "children": []}

    # 深さ制限に達したらこれ以上たどらない（max_depth == -1 は無制限）
    if max_depth != -1 and current_depth >= max_depth:
        return node

    try:
        entries = sorted(os.scandir(path), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()))
    except PermissionError:
        return node

    for entry in entries:
        entry_path = os.path.realpath(entry.path) if not follow_symlinks else entry.path

        # セキュリティ: ルート外へのシンボリックリンクを排除
        real_root = os.path.realpath(root)
        if not entry_path.startswith(real_root + os.sep) and entry_path != real_root:
            continue

        child = _build_tree(
            entry_path,
            root,
            current_depth + 1,
            max_depth,
            follow_symlinks,
        )
        node["children"].append(child)

    return node


# ---------------------------------------------------------------------------
# フォーマット変換
# ---------------------------------------------------------------------------

def _to_markdown(node: dict[str, Any], prefix: str = "", is_last: bool = True, is_root: bool = True) -> str:
    """ネスト dict を Markdown ツリー文字列に変換する。"""
    name = node["name"]
    node_type = node.get("type", "unknown")

    if is_root:
        # ルートノードはそのまま表示（末尾 / 付き）
        line = name + ("/" if node_type == "directory" else "") + "\n"
        child_prefix = ""
    else:
        connector = "└── " if is_last else "├── "
        suffix = "/" if node_type == "directory" else ""
        line = prefix + connector + name + suffix + "\n"
        child_prefix = prefix + ("    " if is_last else "│   ")

    result = line

    children = node.get("children", [])
    for i, child in enumerate(children):
        result += _to_markdown(
            child,
            prefix=child_prefix,
            is_last=(i == len(children) - 1),
            is_root=False,
        )

    return result


def _to_json_str(node: dict[str, Any]) -> str:
    return json.dumps(node, ensure_ascii=False, indent=2)


def _to_yaml_str(node: dict[str, Any]) -> str:
    return yaml.dump(node, allow_unicode=True, sort_keys=False, default_flow_style=False)


# ---------------------------------------------------------------------------
# 公開インターフェース
# ---------------------------------------------------------------------------

async def get_tree_impl(
    root: str,
    path: str | None = None,
    depth: int = 3,
    format: str = "markdown",
) -> str:
    """
    指定ディレクトリ以下のファイル・フォルダ構造をツリー形式で返す。

    Args:
        root:   サーバ起動時に指定されたルートディレクトリ（絶対パス）。
        path:   取得するディレクトリパス。省略時は root を使用。
                root からの相対パスまたは絶対パスを受け付ける。
        depth:  探索する最大深さ（-1 で無制限）。デフォルト 3。
        format: 返却形式。"markdown" / "json" / "yaml" のいずれか。

    Returns:
        フォーマットに応じた文字列。
    """
    # パス解決
    if path is None or path == "":
        target = root
    elif os.path.isabs(path):
        target = path
    else:
        target = os.path.join(root, path)

    # セキュリティ検証
    validated = _validate_path(target, root)

    if not os.path.exists(validated):
        raise ValueError(f"パスが存在しません: '{path}'")
    if not os.path.isdir(validated):
        raise ValueError(f"指定されたパスはディレクトリではありません: '{path}'")

    # フォーマット検証
    format_lower = format.lower()
    if format_lower not in ("json", "yaml", "markdown"):
        raise ValueError(f"未対応のフォーマット: '{format}'。'json' / 'yaml' / 'markdown' のいずれかを指定してください。")

    # ツリー構築
    tree = _build_tree(
        path=validated,
        root=root,
        current_depth=0,
        max_depth=depth,
        follow_symlinks=False,
    )

    # 出力
    if format_lower == "json":
        return _to_json_str(tree)
    elif format_lower == "yaml":
        return _to_yaml_str(tree)
    else:
        return _to_markdown(tree)