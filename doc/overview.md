# 全体構成

駅の時刻表データ（`data/timetable_default.json`）を使う複数のアプリを、1つのプロジェクトで共存させるための構成を記す。

## アプリと共通パッケージ

| パッケージ | 種類 | 状態 | ドキュメント |
|---|---|---|---|
| `timetable_core` | 共通ライブラリ（GUI・CLI に依存しない） | 実装済み | [core/spec.md](core/spec.md) |
| `timetable_tk` | tkinter アプリの共通部品 | 実装済み | [tk/spec.md](tk/spec.md) |
| `timetable_search` | GUI 時刻表検索ツール | 実装済み | [search/](search/requirement.md) |
| `timetable_board` | 発車標（次に来る電車をリアルタイム表示、tkinter） | 実装済み | [board/](board/requirement.md) |
| `timetable_cli` | 次に発車する電車を発車標と同じ内容の文字で出力する CLI | 実装済み | [cli/](cli/requirement.md) |

JSON の形式は [data-format.md](data-format.md) に記す。

## 依存の向き

| パッケージ | import してよいもの（このプロジェクトの中） | tkinter |
|---|---|---|
| `timetable_core` | なし | 使わない |
| `timetable_tk` | `timetable_core`（今は使っていない） | 使う |
| `timetable_search` | `timetable_core`、`timetable_tk` | 使う |
| `timetable_board` | `timetable_core`、`timetable_tk` | 使う |
| `timetable_cli` | `timetable_core` | 使わない |

- 依存は表のとおり一方向だけにする（アプリ → `timetable_tk` → `timetable_core`、アプリ → `timetable_core`）。`timetable_core` は他のパッケージを import しない。
- `timetable_core` と `timetable_cli` は tkinter を import しない（tkinter の無い環境でも CLI が動くようにする）。
- アプリどうしは互いに import しない。複数のアプリで使いたくなった機能は `timetable_core`（GUI 非依存のもの）か `timetable_tk`（tkinter のもの）へ移す。

## ディレクトリ構成

```
timetable/
├── data/
│   ├── timetable_default.json # 時刻表データ（全アプリ共通。リポジトリには含めない）
│   └── 6197.pdf               # 元の PDF（リポジトリには含めない）
├── pyproject.toml             # 全パッケージを 1 つの配布物にまとめる
├── README.md
├── doc/
│   ├── overview.md            # この文書
│   ├── data-format.md         # JSON の形式
│   ├── core/                  # spec.md / plan.md（アプリより先に実装する）
│   ├── tk/spec.md
│   ├── search/                # requirement.md / spec.md / plan.md
│   ├── board/                 # requirement.md / spec.md / plan.md
│   └── cli/                   # requirement.md / spec.md / plan.md
├── src/
│   ├── timetable_core/        # data.py / clock.py / query.py / holidays.py / departures.py
│   ├── timetable_tk/          # appearance.py / indicators.py
│   ├── timetable_search/      # __main__.py / gui.py / defaults.py
│   ├── timetable_board/       # __main__.py / gui.py / display.py / settings.py / timesource.py
│   └── timetable_cli/         # __main__.py / output.py
└── tests/
    ├── sample.py              # テスト用の時刻表を読み込む load_sample()
    ├── data/sample_timetable.json  # テスト用の架空の時刻表（実データはリポジトリに無いため）
    ├── core/
    ├── tk/
    ├── search/
    ├── board/
    └── cli/
```

- 新しいアプリを追加するときは、`src/<パッケージ>/`、`tests/<略称>/`、`doc/<略称>/`（requirement / spec / plan）の 3 つを作る。
- `tests/` とその下の各フォルダには空の `__init__.py` を置く（`unittest` の discover で見つけるため）。

## パッケージング

- `pyproject.toml` は 1 つ（setuptools、`src` レイアウト、依存パッケージなし、`requires-python = ">=3.10"`）。配布物名は `timetable-tools`。
- バージョンは `timetable_core.__version__` に一元化し、`[tool.setuptools.dynamic]` で参照する。
- 起動コマンドを `[project.gui-scripts]`（GUI アプリ）と `[project.scripts]`（CLI）に登録する。現在は GUI が `timetable-search` と `timetable-board`、CLI が `timetable-cli`。
- `data/timetable_default.json` はパッケージに含めず、プロジェクトの `data/` から読む。そのため通常インストール（editable でないもの）は対象外とし、`pip install -e .` か `PYTHONPATH=src` で使う。

## テストの実行

```
PYTHONPATH=src python -m unittest discover -s tests -t .
```
