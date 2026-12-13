# 時刻表 CLI（timetable_cli）実装計画

[spec.md](spec.md) を実装する順序を示す。

前提: [../core/plan.md](../core/plan.md) の手順 1〜5 とテスト用サンプル、[../board/plan.md](../board/plan.md) の発車標が終わっていること。core の `departures.py` と `clock.parse_now` / `parse_offset` は、手順 0 で発車標のコードから移して作る。tkinter は使わないので、`timetable_tk` は不要。

コマンドの書き方: 完了条件のコマンドは bash の書き方（`PYTHONPATH=src python ...`）で書く。PowerShell では先に `$env:PYTHONPATH = "src"` を実行し、各コマンドの `PYTHONPATH=src` を外して実行する。手動動作確認のコマンドは PowerShell の書き方で書く。

## ステップ一覧と依存関係

```
0. 発車標から共通部分を移す ── 1. パッケージの骨組み ── 2. output.py ── 3. __main__.py ── 4. 手動動作確認 ── 5. 最終確認
```

- 0 を最初に行う（CLI が使う `timetable_core.departures` と `clock.parse_now` / `parse_offset` を、今ある発車標のコードから作るため）。0 の間は CLI のファイルを作らない。
- 3 は 2 の完成後に行う（`main` が `output.py` の関数で行を組み立てる）。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。既存のテストも毎回すべて通ることを確かめる。

## 0. 発車標から共通部分を移す

発車標の `timetable_board` にある、CLI と共通の処理を `timetable_core` に移す（アプリどうしは互いに import しないため）。発車標の見た目と動きは変えない。

やること:
- `timetable_board/display.py` から、次のものを `timetable_core/departures.py`（新規）に移す。
  - `COLUMN_HEADINGS` / `DAY_TYPE_LABELS` / `END_OF_SERVICE`
  - `board_time` → `departure_time`、`board_remarks` → `departure_remarks`（名前を変える）
  - `format_clock` / `format_offset`
  - `DepartureRow` / `DepartureView` / `build_departures` を新しく作る。
  - `display.py` に残すのは `ROWS`・`TypeStyle`・`Palette`・`PALETTE_ROLES`・`PaletteError`・`palette_from`・`type_style`・`Row`・`Screen`・`TextCandidates`・`text_candidates`・`build_screen` だけ。`build_screen` は `build_departures` の結果に種別の色を足す形にする。
  - `direction_label` は使う所が無くなるので消す（方面名は `Direction.label`）。
- `timetable_board/timesource.py` から、`parse_now` / `parse_offset` / `MAX_OFFSET_MINUTES` を `timetable_core/clock.py` に移す。`timesource.py` に残すのは `Clock` / `SystemClock` / `OffsetClock` だけ。
- `timetable_board/gui.py`・`__main__.py` の参照を、移した先（`timetable_core.departures`・`timetable_core.clock`）に直す。
- テストを移す。
  - `tests/board/test_display.py` の、文字の作り方のテスト（`board_time`・`board_remarks`・`format_clock`・`format_offset`・オフセットの扱い）→ `tests/core/test_departures.py`（新規。名前を新しい名前に）
  - `tests/board/test_timesource.py` の、`parse_now`・`parse_offset` のテスト → `tests/core/test_clock.py`
  - 発車標のテストには、配色・種別の色・`build_screen` が `build_departures` の内容に色を足すこと・`ROWS` 本までになることを残す。
- 移したあと、`src/` に古い名前（`board_time`・`board_remarks`）や二重の定義が残っていないことを、検索して確かめる。

完了条件:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` がすべて成功する（テストの件数は、移しただけなら減らない）。
- `data/timetable_default.json` を置いた状態で、`python -m timetable_board --offset 10 --now "2026-12-14 07:40:15"` の表示が移す前と同じ（見出しに `+10分`、7:52 区急 本八幡〜8:02 特急 新宿 の 5 本、時計は `7:40:15`）。

## 1. パッケージの骨組み

やること:
- `src/timetable_cli/__init__.py` を作る。
- `tests/cli/` に空の `__init__.py` を置く。
- `pyproject.toml` の `[project.scripts]` に `timetable-cli = "timetable_cli.__main__:main"` を追加する。

完了条件:
- `PYTHONPATH=src python -c "import timetable_cli"` がエラーなく終わる。

## 2. `timetable_cli.output`

やること:
- `SEPARATOR` / `display_width` / `format_table` / `format_departures` / `format_directions` を実装する。
- `tests/cli/test_output.py` を書く（時刻表はサンプル `tests/data/sample_timetable.json` を使う）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.cli.test_output -v` がすべて成功する。

## 3. `timetable_cli.__main__`

やること:
- `MAX_COUNT` / `DEFAULT_COUNT` / `parse_count` と `main(argv=None, data_path=None)` を実装する（[spec.md](spec.md) の手順 1〜7 の順に。最初に標準出力・標準エラー出力を UTF-8・改行 `\n` にする）。
- `tests/cli/test_main.py` を書く（`main(argv, data_path=SAMPLE_PATH)` を呼び、出力と終了コードを確かめる）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.cli.test_main -v` がすべて成功する。
- `data/timetable_default.json` を置いた状態で、`PYTHONPATH=src python -m timetable_cli` が現在時刻より後の 5 本を出力し、終了コード 0 で終わる（データはリポジトリに無いため、別に用意する）。

## 4. 手動動作確認

[requirement.md](requirement.md) の使用例と実際の出力を突き合わせる。京王線調布駅の時刻表データを `data/timetable_default.json` に置いて確かめる（以下の方面・時刻・行先はこのデータのもの）。終了コードは、各コマンドの後に `echo $LASTEXITCODE` で確かめる。

```powershell
$env:PYTHONPATH = "src"
python -m timetable_cli --now "2026-12-14 07:40:15"
```

1. 使用例 1: `--now "2026-12-14 07:40:15"` → 見出し `新宿・都営新宿線方面  平日ダイヤ  7:40:15`、列の見出し、7:43〜7:52 の 5 本。列が表示幅でそろっている。終了コード 0。
2. 使用例 2: `--offset 10 --now "2026-12-14 07:40:15"` → 見出しに `+10分`、7:52〜8:02 の 5 本。
3. 使用例 3: `--direction down_keio --count 3 --now "2026-12-14 18:00"` → 18:03・18:10・18:14 の 3 本（18:00 発は出ない）。
4. 使用例 4: `--now "2026-12-15 00:10"` → 0:11 快速 つつじヶ丘・0:20 各停 桜上水 の 2 本だけ。
5. 使用例 5: `--now "2026-12-15 00:25"` → 見出しと「本日の運転は終了しました」の 2 行。終了コード 0。
6. 使用例 6: `--direction down` → 使いかたと、使える `id` を並べた理由。終了コード 2。
7. 使用例 7: `--list-directions` → 3 方面の `id` と方面名。`--list-directions --direction down` でも一覧が出る（終了コード 0）。
8. `--version` → `timetable_cli 0.1.0`、終了コード 0。`--help` → 使いかた、終了コード 0。
9. `--offset 121`・`--count 0`・`--count 101`・`--now abc`・`--foo` → 使いかたと理由、終了コード 2。`--list-directions --count 0` も終了コード 2。
10. `data/timetable_default.json` の名前を一時的に変えて実行 → 標準エラー出力に理由、終了コード 1。`--count 0` を付けると終了コード 2（引数の誤りが先）。`--version` はデータが無くても `timetable_cli 0.1.0`。確認後に名前を戻す。
11. 文字コード:
    - CLI が書き出すバイト列: `cmd /c "python -m timetable_cli --now ""2026-12-14 07:40:15"" > out.txt"`（cmd の `>` はバイト列をそのまま書く）の `out.txt` が UTF-8（BOM なし、改行 LF）で、VS Code で文字化けせずに読める。
    - PowerShell での使い勝手: `[Console]::OutputEncoding = [Text.Encoding]::UTF8` を実行してから、`python -m timetable_cli --now "2026-12-14 07:40:15" | Select-Object -First 3` が文字化けせずに 3 行出る。
    - 確かめたら `out.txt` を消す。

完了条件:
- 上記 1〜11 がすべて期待どおりになる。

## 5. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- [requirement.md](requirement.md) の「要求仕様」の各項目が実装されているかを 1 つずつ確認する。
- `timetable_cli` が tkinter も `timetable_board`・`timetable_search`・`timetable_tk` も import していないことを確認する。
- [spec.md](spec.md)・[../overview.md](../overview.md)（表の状態を「実装済み」に、ディレクトリ構成・パッケージングに CLI を追加）・`README.md`（CLI の使いかた）を実態に合わせる。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、要求仕様の全項目を満たしている。
