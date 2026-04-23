# SearchMPC

指定したフォルダ内を検索・参照できる MCP (Model Context Protocol) サーバです。  
Claude Desktop などの MCP クライアントと連携することで、ローカルフォルダや社内共有フォルダをコンテキストとして AI に参照させることができます。

---

## 必要要件

- [uv](https://docs.astral.sh/uv/) がインストールされていること
- Python 3.11 以上（uv が自動で管理）

---

## セットアップ

### 1. リポジトリをクローン（または ZIP 展開）

```bash
git clone https://github.com/yourname/searchmcp.git
cd searchmcp
```

### 2. 依存パッケージのインストール

```bash
uv sync
```

`uv sync` を実行すると、`.venv` 仮想環境の作成と依存パッケージのインストールが自動で行われます。

インストールされる主なパッケージ:

| パッケージ | 用途 |
|---|---|
| `mcp[cli]` | MCP サーバフレームワーク |
| `python-docx` | `.docx` ファイルのテキスト抽出 |
| `openpyxl` | `.xlsx` ファイルのテキスト抽出 |
| `xlrd` | `.xls` ファイルのテキスト抽出 |
| `python-pptx` | `.pptx` ファイルのテキスト抽出 |
| `pdfminer.six` | `.pdf` ファイルのテキスト抽出 |
| `chardet` | テキストファイルの文字コード自動判定 |
| `pyyaml` | YAML 形式での出力 |

---

## サーバの起動

```bash
uv run python server.py --root /path/to/folder
```

### オプション

| オプション | 必須 | 説明 |
|---|---|---|
| `--root DIR` | ✅ | サーバが読み取りを許可するルートディレクトリ |

### 起動例

```bash
# Windows
uv run python server.py --root C:\Users\yourname\Documents\shared

# macOS / Linux
uv run python server.py --root /home/yourname/shared
```

起動に成功すると、標準エラー出力に以下のようなメッセージが表示されます。

```
[searchmcp] Serving root: /home/yourname/shared
```

`--root` に存在しないパスやファイルを指定した場合はエラーメッセージを表示して終了します。

---

## Claude Desktop への設定

Claude Desktop の設定ファイル（`claude_desktop_config.json`）に以下を追加します。

### 設定ファイルの場所

| OS | パス |
|---|---|
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |

### 設定例（Windows）

```json
{
  "mcpServers": {
    "searchmcp": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "C:\\Users\\yourname\\searchmcp",
        "python",
        "server.py",
        "--root",
        "C:\\Users\\yourname\\Documents\\shared"
      ]
    }
  }
}
```

### 設定例（macOS / Linux）

```json
{
  "mcpServers": {
    "searchmcp": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "/home/yourname/searchmcp",
        "python",
        "server.py",
        "--root",
        "/home/yourname/shared"
      ]
    }
  }
}
```

設定ファイルを保存後、Claude Desktop を再起動するとツールが利用可能になります。

---

## 提供ツール一覧

### `get_tree` — ディレクトリツリーの取得

指定したディレクトリ以下のフォルダ・ファイル名を階層ツリーとして返します。

#### パラメータ

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `path` | string | No | サーバのルート | 取得するディレクトリパス（ルートからの相対パスまたは絶対パス） |
| `depth` | integer | No | `3` | 探索する最大深さ（`-1` で無制限） |
| `format` | string | No | `"markdown"` | 返却形式: `"markdown"` / `"json"` / `"yaml"` |

#### 返却例（markdown）

```
shared/
├── docs/
│   ├── design.md
│   └── api.md
├── src/
│   └── main.py
└── README.md
```

#### 返却例（json）

```json
{
  "name": "shared",
  "type": "directory",
  "children": [
    {
      "name": "docs",
      "type": "directory",
      "children": [
        { "name": "design.md", "type": "file" },
        { "name": "api.md",    "type": "file" }
      ]
    },
    { "name": "README.md", "type": "file" }
  ]
}
```

---

### `read_file` — ファイル内容の取得

指定したファイルのテキスト内容を返します。  
Office 系ファイル（Word / Excel / PowerPoint）や PDF はテキスト抽出を自動で行います。

#### パラメータ

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `path` | string | Yes | — | 読み取るファイルパス（ルートからの相対パスまたは絶対パス） |
| `encoding` | string | No | `"auto"` | 文字コード。`"auto"` で自動判定（chardet 使用） |

#### 返却例

```json
{
  "path": "docs/design.md",
  "content": "# 設計ドキュメント\n\n...",
  "encoding": "utf-8",
  "size_bytes": 2048
}
```

#### 対応ファイル形式

| 拡張子 | 処理方法 |
|---|---|
| `.txt` `.md` `.csv` `.log` `.json` `.yaml` `.toml` `.ini` `.py` `.js` `.ts` `.html` `.xml` など | そのまま読み込み（文字コード自動判定） |
| `.docx` | 本文・段落テキストを抽出 |
| `.xlsx` | シート名とセル内容を抽出 |
| `.xls` | シート名とセル内容を抽出 |
| `.pptx` | スライドごとのテキストを抽出 |
| `.pdf` | テキストレイヤーを抽出 |
| その他バイナリ | 非対応の旨をメッセージとして返却 |

---

## セキュリティ

- **パストラバーサル防止**: すべての入力パスを `os.path.realpath` で正規化し、`--root` の範囲外へのアクセスは拒否します。
- **ファイルサイズ制限**: 1 ファイルあたり最大 **10 MB** まで読み込みます。
- **読み取り専用**: ファイルの書き込み・削除・移動 API は提供していません。
- **シンボリックリンク**: デフォルトではシンボリックリンクをたどりません。

---

## ライセンス

MIT License