# 発車標（timetable_board）実装計画

[spec.md](spec.md) を実装する順序を示す。

前提: [../core/plan.md](../core/plan.md)（`timetable_core` とテスト用サンプル）と、[../search/plan.md](../search/plan.md) で作る `timetable_tk`（`src/timetable_tk/` と `tests/tk/`）が終わっていること。運行日・祝日・次の N 本、各項目の文字（`timetable_core.departures`）、`--now`・`--offset` の値の読み取り（`timetable_core.clock`）は `timetable_core` のものを使い、この計画では作らない。

コマンドの書き方: 完了条件のコマンドは bash の書き方（`PYTHONPATH=src python ...`）で書く。PowerShell では先に `$env:PYTHONPATH = "src"` を実行し、各コマンドの `PYTHONPATH=src` を外して実行する。手動動作確認のコマンドは PowerShell の書き方で書く。

## ステップ一覧と依存関係

```
1. パッケージの骨組み ──┬─ 2. timesource.py ──┐
                        ├─ 3. settings.py ────┼─ 5. gui.py / __main__.py ── 6. 手動動作確認 ── 7. 最終確認
                        └─ 4. display.py ─────┘
```

- 1 を最初に行う。2・3・4 は互いに独立しており、どの順で進めてもよい。
- 5 は 2・3・4 の完成後に行う。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。既存のテストも毎回すべて通ることを確かめる。

## 1. パッケージの骨組み

やること:
- `src/timetable_board/__init__.py` を作る。
- `tests/board/` に空の `__init__.py` を置く。
- `pyproject.toml` の `[project.gui-scripts]` に `timetable-board` を追加する。

完了条件:
- `PYTHONPATH=src python -c "import timetable_board"` がエラーなく終わる。

## 2. `timetable_board.timesource`

やること:
- `Clock` / `SystemClock` / `OffsetClock` を実装し、`tests/board/test_timesource.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_timesource -v` がすべて成功する。

## 3. `timetable_board.settings`

やること:
- `settings_path` / `load_direction` / `save_direction` を実装し、`tests/board/test_settings.py` を書く（一時フォルダを使い、本物の設定フォルダには書かない）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_settings -v` がすべて成功する。

## 4. `timetable_board.display`

やること:
- 配色: `Palette` / `PALETTE_ROLES` / `PaletteError` / `palette_from` を実装する。
- 種別の表示: `TypeStyle` / `type_style` を実装する。
- 画面の行数 `ROWS`、`Row` / `Screen`、`build_screen`（`timetable_core.departures.build_departures` の結果に種別の色を足す。`offset_minutes` を含む）を実装する。
- 文字の大きさの見本: `TextCandidates` / `text_candidates` を実装する。
- `tests/board/test_display.py` を書く（時刻表はサンプル `tests/data/sample_timetable.json` を使う）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_display -v` がすべて成功する。

## 5. `timetable_board.gui` と `__main__`

やること:
- `BoardApp`（Canvas への描画、1 秒ごとの更新、文字の大きさの自動調整、キー操作、右クリックメニュー、全画面の切り替え）を実装する。
- `__main__.py` に `main()` を実装する。
  - `--now` と `--offset` の解析（`timetable_core.clock.parse_now` / `parse_offset`）。誤りは `parser.error()` で終了コード 2。`--offset` の値は `BoardApp` に渡す。
  - 時刻表の読み込みの失敗（`TimetableLoadError`）と、`board_colors` の項目名の誤り（`PaletteError`）は、エラーダイアログを出して終了コード 1。

完了条件:
- `data/timetable_default.json` を置いた状態で、`python -m timetable_board` でウィンドウが開き、現在時刻と次の 5 本が表示され、時刻が 1 秒ごとに進む（データはリポジトリに無いため、別に用意する）。

## 6. 手動動作確認

[requirement.md](requirement.md) の使用例と実際の表示を突き合わせる。日時は `--now` で指定する。京王線調布駅の時刻表データを `data/timetable_default.json` に置いて確かめる（以下の方面・時刻・行先・色はこのデータのもの）。

```powershell
$env:PYTHONPATH = "src"
python -m timetable_board --now "2026-12-14 07:40:15"
```

1. 起動直後: 黒地に見出し（方面名・「平日ダイヤ」・`7:40:15`）と 5 本が表示され、時刻が 1 秒ごとに進む。種別の色が、京王線のデータでは特急＝桃色、急行＝緑、区急＝黄緑、快速＝青、各停＝白い枠になっている。
2. 使用例 1: `--now "2026-12-14 07:40:15"`、上り → 7:43 急行 本八幡〜7:52 区急 本八幡 の 5 本。7:43 の備考が「新線新宿から各停 / 女性専用車」。
3. 使用例 2: `--now "2026-12-14 07:42:55"` で起動し 5 秒待つ → 7:43:00 に 7:43 発が消え、末尾に 7:54 各停 本八幡 が加わる。
4. 使用例 3: `--now "2026-12-15 00:10"`（運行日は 12/14・月曜のため平日ダイヤ）→ 0:11 快速 つつじヶ丘、0:20 各停 桜上水 の 2 本と空白の 3 行、見出しは「平日ダイヤ」。
   - 参考: `--now "2026-12-14 00:10"`（運行日は 12/13・日曜）では、見出しが「土休日ダイヤ」になる。京王線のデータでは、この時刻以降の電車は平日と同じ 2 本。
5. 使用例 4: `--now "2026-12-15 03:59:55"` で起動し 5 秒待つ → 「本日の運転は終了しました」から、4:00:00 に 5:00 各停 新宿からの 5 本に切り替わる。
6. 使用例 5: `--now "2027-01-11 09:00"` で `3` を押す → 下り 相模原線、「土休日ダイヤ」。
7. 使用例 6: `--now "2026-12-14 00:01"`、上り → 0:06 各停 桜上水、0:11 快速 つつじヶ丘、0:20 各停 桜上水 の 3 本、「土休日ダイヤ」。
8. 方面の切り替えと記憶: `1`・`2`・`3` と右クリックメニューで切り替わる。メニューには 3 つの方面（現在の方面に印）、「全画面表示」、「終了」が並び、「終了」でアプリが閉じる。`2` を選んで閉じ、再び起動すると下り 京王線で始まる。ウィンドウのタイトルは「調布駅 発車標」。
9. 全画面: `F11` で全画面になり、文字が画面に合わせて大きくなる。`Esc` または `F11` でウィンドウに戻る。ウィンドウの大きさを変えても、見出しと 5 行がはみ出さない。
10. `data/timetable_default.json` の名前を一時的に変えて起動 → エラーダイアログ、終了コード 1（`echo $LASTEXITCODE`）。確認後に名前を戻す。`--now "abc"` → 使い方の表示、終了コード 2。
11. `data/timetable_default.json` の `board_colors` に書き間違えた項目（例: `"backgroud": "#000000"`）を一時的に足して起動 → 使える項目名を並べたエラーダイアログ、終了コード 1。確認後に元に戻す。
12. 使用例 7: `--offset 10 --now "2026-12-14 07:40:15"`、上り → 時計は `7:40:15`、見出しに「+10分」、7:52 区急 本八幡〜8:02 特急 新宿 の 5 本。7:42:00 になると 7:52 発が消える。
13. 使用例 8: `--offset 15 --now "2026-12-15 03:50"`、上り → 5:00 各停 新宿からの 5 本、見出しは「平日ダイヤ」。
14. `--offset 121`・`--offset -5`・`--offset abc` → 使い方の表示、終了コード 2。`--offset 0` → 「+N分」は出ず、`--offset` なしと同じ表示。

- 電車が 1 本も無い方面の表示（1 日中「本日の運転は終了しました」）は、京王線のデータに無い場面のため手動確認には入れない。`tests/board/test_display.py` の `build_screen` のテストで確かめる。

完了条件:
- 上記 1〜14 がすべて期待どおりになる。

## 7. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- [requirement.md](requirement.md) の「要求仕様」の各項目が実装されているかを 1 つずつ確認する。
- [spec.md](spec.md)・[../overview.md](../overview.md)・`README.md` を実態に合わせる。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、要求仕様の全項目を満たしている。
