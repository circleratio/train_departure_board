# 時刻表 CLI（timetable_cli）設計

[requirement.md](requirement.md) を実現するための設計を記す。全体の構成は [../overview.md](../overview.md)、共通部分は [../core/spec.md](../core/spec.md) を参照。

## 方針

- 「どの電車を出すか」と「各項目の文字（発車時刻・種別の略称・備考・ダイヤの表記・+10分・終電後のメッセージ）」は、発車標と同じものを使う。そのため、これらを作る処理を発車標（`timetable_board.display`）から `timetable_core.departures` に移し、発車標と CLI の両方がそれを使う（アプリどうしは互いに import しない決まりのため）。
- `--now`・`--offset` の値の読み取りも発車標と同じ決まりなので、`timetable_board.timesource` から `timetable_core.clock` に移す。
- このパッケージには、引数の解析と、文字の行への整形（列をそろえる処理）だけを置く。整形は入出力に依存しない関数にして単体テストする。
- tkinter を import しない（`timetable_core` も import しない）。

## ファイル構成

```
src/timetable_cli/
├── __init__.py
├── __main__.py        # 引数の解析と起動（python -m timetable_cli / timetable-cli）
└── output.py          # 出力する行の組み立て（表示幅でそろえる）
tests/cli/
├── __init__.py
├── test_output.py
└── test_main.py
```

## 共通ライブラリ（`timetable_core`）の使い方

詳細は [../core/spec.md](../core/spec.md) に記す。要点:

- `departures.build_departures(timetable, direction_id, now, count, offset_minutes) -> DepartureView`: 基準時刻（`now` ＋ `offset_minutes` 分）より後の電車を最大 `count` 本と、見出しの文字（方面名・ダイヤ・時刻・+N分）、終電後のメッセージ。
- `departures.COLUMN_HEADINGS`: 列の見出し（「発車時刻」「種別」「行先」「備考」）。
- `clock.parse_now(text)`・`clock.parse_offset(text)`・`clock.MAX_OFFSET_MINUTES`: `--now`・`--offset` の値の読み取り（誤りは `ValueError`）。
- `data.load_timetable` / `data.default_json_path` / `data.TimetableLoadError`。
- `timetable_core.__version__`: `--version` で出す版数。

## モジュールごとの責務

### `output.py` — 出力する行の組み立て

```python
SEPARATOR = "  "   # 見出しの項目の間、列の間、--list-directions の id と方面名の間

def display_width(text: str) -> int: ...
    # 表示幅。unicodedata.east_asian_width が "F" か "W" の文字は 2、それ以外（"A" を含む）は 1

def format_departures(view: DepartureView) -> list[str]: ...
    # 出力する行（改行を含まない）。
    # 1 行目: 見出し（view.direction、view.offset があればそれ、view.day_type、view.clock を SEPARATOR で連結）
    # view.message があれば 2 行目にそれだけを置いて終わる（列の見出しは出さない）
    # それ以外は、列の見出しの行と電車の行を format_table で組み立てる

def format_table(header: Sequence[str], rows: Sequence[Sequence[str]], right_aligned: Sequence[bool]) -> list[str]: ...
    # 列ごとに、header と rows の中で最も display_width の大きいものに幅をそろえる。
    # right_aligned の列は右寄せ、それ以外は左寄せ。列の間は SEPARATOR。各行の末尾の空白は取り除く。
    # 最後の列は幅をそろえる必要がないので、右側を埋めない（末尾の空白を取り除けば同じ）

def format_directions(timetable: Timetable) -> list[str]: ...
    # --list-directions の行。データの順に f"{d.id}{SEPARATOR}{d.name}"
```

- 電車の行は `DepartureRow` の `time`・`type_label`・`destination`・`remarks` を、この順の 4 列にする。右寄せは発車時刻の列だけ。
- 幅を埋めるのは半角スペース。全角の文字は display_width で 2 と数えるので、半角スペース 2 つ分と同じ幅になる。

### `__main__.py` — 入口

```python
MAX_COUNT = 100
DEFAULT_COUNT = 5

def parse_count(text: str) -> int: ...
    # --count の値。1〜MAX_COUNT の整数（半角数字。前後の空白は可）。それ以外は ValueError

def main(argv: list[str] | None = None, data_path: Path | None = None) -> int: ...
    # data_path はテスト用（省略時は default_json_path()）
```

`main` の手順（要求仕様の「確かめる順番」に合わせる）:

1. 標準出力と標準エラー出力を UTF-8・改行 `\n` にする（`stream.reconfigure(encoding="utf-8", newline="\n")`。`reconfigure` を持たない置き換えられたストリーム（テストの `io.StringIO` など）では何もしない）。argparse のエラーや `--help` もこの後に出すため、最初に行う。
2. `argparse` で引数を解析する。
   - `--direction`（文字列。値はこの時点では確かめない）
   - `--offset`（`type=` に `clock.parse_offset`）、`--count`（`type=` に `parse_count`、既定 `DEFAULT_COUNT`）、`--now`（`type=` に `clock.parse_now`）。`ValueError` は `argparse.ArgumentTypeError` に包み、理由の文をそのまま出す（発車標と同じ）。
   - `--list-directions`（`store_true`）
   - `--version`（`action="version"`、`version=f"timetable_cli {timetable_core.__version__}"`。argparse が標準出力に出して終了コード 0 で終わる。データは読まない）
   - `-h` / `--help` は argparse の既定（データは読まない）
   - 値の誤り・知らないオプションは `parser.error()` と同じ扱いで、使いかたと理由を標準エラー出力に出して終了コード 2（`SystemExit(2)`）。
3. `load_timetable(data_path or default_json_path())`。`TimetableLoadError` なら、そのメッセージを標準エラー出力に出して `1` を返す。
4. `--list-directions` なら `format_directions` の行を出して `0` を返す（`--direction` は確かめない）。
5. 方面を決める。`--direction` が無ければ先頭の方面。あればデータの `id` にあるか確かめ、無ければ `parser.error(...)`（終了コード 2）。理由は「方面の id が見つかりません: down（使える id: up＝上り（…）, …）」の形で、使える `id` と方面の `name` を `＝` でつなぎ「, 」で並べる。argparse の他のエラーと形をそろえるため、`argument --direction: ` を前に付ける。
6. `now = args.now or datetime.now()`、`view = build_departures(timetable, direction_id, now, args.count, args.offset)`。
7. `format_departures(view)` の行を出して `0` を返す。

- 出力は `print(line)` で 1 行ずつ書く（手順 1 で改行は `\n`、文字コードは UTF-8 になっている）。
- `if __name__ == "__main__": sys.exit(main())`。

## 起動方法と終了コード

| 起動方法 | 説明 |
|---|---|
| `python -m timetable_cli [オプション]` | `pip install -e .` 済み、または `PYTHONPATH=src` |
| `timetable-cli [オプション]` | `pip install -e .` 済みの場合（`[project.scripts]` に登録） |

| 終了コード | 状況 |
|---|---|
| 0 | 電車または終電後のメッセージを出力した。`--list-directions`・`--version`・`--help` |
| 1 | 時刻表データを読み込めなかった（`TimetableLoadError`） |
| 2 | 引数の誤り（`--offset`・`--count`・`--now` の値、知らないオプション、データに無い `--direction`） |

## エラーハンドリング方針

| 発生箇所 | 例外・状況 | 扱い |
|---|---|---|
| 引数の解析 | `ValueError`（`parse_offset`・`parse_count`・`parse_now`）、知らないオプション | `argparse` のエラー、終了コード 2 |
| JSON 読み込み | `TimetableLoadError` | メッセージを標準エラー出力へ、終了コード 1 |
| 方面の確認 | データに無い `id` | `parser.error()`、終了コード 2 |

## パッケージング

- `pyproject.toml` の `[project.scripts]`（CLI 用）に `timetable-cli = "timetable_cli.__main__:main"` を登録する。
- [../overview.md](../overview.md) の表・ディレクトリ構成・パッケージングの記述を、実装に合わせて更新する（状態を「実装済み」に）。

## テスト方針

時刻表はサンプル（`tests/data/sample_timetable.json`）を使う。

- `tests/cli/test_output.py`
  - `display_width`: 半角（`a`・`1`・`/`・空白）は 1、全角・広い文字（`あ`・`漢`・`・`・`ヶ`）は 2、幅が曖昧な文字（`○`・`※`）は 1
  - `format_table`: 全角を含む列が表示幅でそろうこと、右寄せの列、行の末尾に空白が残らないこと、最後の列が空の行
  - `format_departures`: サンプルで、見出しの行（+N分 の有無）、列の見出し、電車の行がそろうこと、終電後は見出しとメッセージの 2 行だけになること
  - `format_directions`: データの順に `id` と方面名が並ぶこと
- `tests/cli/test_main.py`（`main(argv, data_path=SAMPLE_PATH)` を呼び、`contextlib.redirect_stdout` / `redirect_stderr` で出力を受け取る）
  - オプションなし・`--offset`・`--count`・`--direction`・`--now` の組み合わせで、期待した行が出て `0` を返すこと
  - 終電後と電車の無い方面で、メッセージが出て `0` を返すこと
  - `--list-directions`（`--direction` に誤った `id` があっても一覧を出す）
  - `--version` が `timetable_cli <版数>` を出して `SystemExit(0)`
  - `--offset 121`・`--count 0`・`--count 101`・`--now abc`・知らないオプションで `SystemExit(2)`。`--list-directions` と一緒でも同じ
  - データに無い `--direction` で `SystemExit(2)`、理由に使える `id` が並ぶこと
  - 存在しないデータファイルで `1` を返し、標準エラー出力に理由が出ること。引数の誤りが同時にあれば `SystemExit(2)` が先（確かめる順番）
  - `parse_count`: 正常（`1`・`5`・`100`・前後の空白）と異常（`0`・`101`・`-1`・`1.5`・`abc`・全角数字・空文字）
