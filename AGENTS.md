# SearchMPC - 設計ドキュメント

## 概要

指定したフォルダ内を検索・参照できる MCP (Model Context Protocol) サーバ。
AI 駆動開発において、社内の共有フォルダなどをコンテキストとして参照し、スムーズな社内システム構築を支援する。

---

## アーキテクチャ

```
searchmcp/
├── AGENTS.md           # 本設計ドキュメント
├── README.md           # セットアップ・使い方
├── requirements.txt    # 依存パッケージ
├── server.py           # エントリポイント（サーバ起動）
└── tools/
    ├── __init__.py
    ├── tree.py         # ファイル・フォルダツリー取得ツール
    └── reader.py       # ファイル内容読み取りツール
```

---

## サーバ起動

```bash
python server.py --root [検索するフォルダのルート]
```

### 起動時の動作
1. `--root` で指定したパスの存在確認
2. MCP サーバとして stdio トランスポートで起動
3. 登録済みの Tool を MCP クライアント（Claude Desktop 等）に公開

---

## MCP Tools 一覧

### 1. `get_tree` — ファイル・フォルダ名をツリーで取得

#### 概要
指定したルートディレクトリ以下のフォルダ・ファイル名を階層ツリーとして返す。

#### 入力パラメータ

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `path` | string | No | サーバ起動時の `--root` | 取得するディレクトリパス（`--root` 配下の相対パスまたは絶対パス） |
| `depth` | integer | No | `3` | 探索する最大深さ（`-1` で無制限） |
| `format` | string | No | `"markdown"` | 返却形式: `"json"` / `"yaml"` / `"markdown"` |

#### 返却形式の例

**`markdown`（デフォルト）**
```
root/
├── docs/
│   ├── design.md
│   └── api.md
├── src/
│   └── main.py
└── README.md
```

**`json`**
```json
{
  "name": "root",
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

**`yaml`**
```yaml
name: root
type: directory
children:
  - name: docs
    type: directory
    children:
      - name: design.md
        type: file
      - name: api.md
        type: file
  - name: README.md
    type: file
```

#### 制約・セキュリティ
- 返却パスは `--root` の範囲外に出ないよう検証（パストラバーサル防止）
- シンボリックリンクはデフォルトでたどらない（オプションで切替可能）

---

### 2. `read_file` — ファイルの中身を返却

#### 概要
指定したファイルのテキスト内容を返す。
Office 系ファイルや PDF など、バイナリ形式のファイルはテキスト抽出を行う。

#### 入力パラメータ

| パラメータ | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `path` | string | Yes | — | 読み取るファイルパス（`--root` 配下の相対パスまたは絶対パス） |
| `encoding` | string | No | `"auto"` | テキストファイルの文字コード。`"auto"` で自動判定 |

#### 対応ファイル形式

| 拡張子 | 処理方法 | 使用ライブラリ |
|---|---|---|
| `.txt` `.md` `.csv` `.log` `.json` `.yaml` `.toml` `.ini` `.py` `.js` `.ts` `.html` `.xml` 等 | そのまま読み込み | 標準ライブラリ + `chardet`（文字コード自動判定） |
| `.docx` | 本文・段落を抽出 | `python-docx` |
| `.xlsx` `.xls` | シート名とセル内容を抽出 | `openpyxl` / `xlrd` |
| `.pptx` | スライドごとのテキストを抽出 | `python-pptx` |
| `.pdf` | テキストレイヤーを抽出 | `pdfminer.six` |
| その他バイナリ | エラーメッセージを返却 | — |

#### 返却形式

```json
{
  "path": "docs/design.md",
  "content": "...(ファイルの中身)...",
  "encoding": "utf-8",
  "size_bytes": 2048
}
```

#### 制約・セキュリティ
- `--root` の範囲外へのアクセスは拒否（パストラバーサル防止）
- 1 ファイルあたりの最大読み込みサイズ: デフォルト `10 MB`（設定変更可）
- 画像・動画等の純バイナリファイルはテキスト抽出不可として旨を返却

---

## セキュリティ方針

1. **パストラバーサル防止**  
   すべての入力パスを `os.path.realpath` で正規化し、`--root` のプレフィックスを持つことを検証する。

2. **ファイルサイズ制限**  
   巨大ファイルをそのまま返さないよう、読み込みサイズに上限を設ける。

3. **読み取り専用**  
   本サーバは読み取り専用とし、ファイルの書き込み・削除・移動 API は提供しない。

---

## 依存パッケージ

```
mcp[cli]        # MCP サーバフレームワーク
python-docx     # .docx 読み取り
openpyxl        # .xlsx 読み取り
xlrd            # .xls 読み取り
python-pptx     # .pptx 読み取り
pdfminer.six    # .pdf テキスト抽出
chardet         # 文字コード自動判定
pyyaml          # YAML 形式出力
```

---

## 今後の拡張候補

- `search_files` ツール: ファイル名または内容でのキーワード検索
- `get_metadata` ツール: ファイルの更新日時・サイズ・作成者などのメタ情報取得
- HTTP トランスポート対応（現在は stdio のみ）
- `.zip` / `.tar.gz` アーカイブ内の展開・読み取り対応