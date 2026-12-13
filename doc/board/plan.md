# 発車標（timetable_board）実装計画

[spec.md](spec.md) を実装する順序を示す。共通ライブラリへの追加を先に行い、その上に発車標を載せる。

## ステップ一覧と依存関係

```
1. holidays.py ── 2. clock.py の追加 ── 3. query.next_trains ──┐
                                                               ├─ 6. display.py ── 7. gui.py / __main__.py ── 8. 手動動作確認 ── 9. 最終確認
4. timesource.py ───────────────────────────────────────────────┤
5. settings.py ─────────────────────────────────────────────────┘
```

- 1 → 2 → 3 は順番に行う（後のものが前のものを使う）。
- 4・5 は 1〜3 と独立しており、いつでも進められる。
- 6 は 3 の完成後、7 は 4・5・6 の完成後に行う。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。既存のテストも毎回すべて通ることを確かめる。

## 1. `timetable_core.holidays`

やること:
- `vernal_equinox_day` / `autumnal_equinox_day` / `national_holidays` / `is_national_holiday` と、データの休日の暦 `HolidayCalendar` を実装する。
- `tests/core/test_holidays.py` を書く。2026 年の祝日 18 日を、内閣府が公表している一覧と突き合わせて期待値にする。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_holidays -v` がすべて成功する。

## 2. `timetable_core.clock` への追加

やること:
- `service_date` / `timetable_day_type` を実装し、`tests/core/test_clock.py` にテストを追加する。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_clock -v` がすべて成功する。

## 3. `timetable_core.query.next_trains`

やること:
- `Departures` / `next_trains` を実装する。
- `tests/core/test_query.py` に、[requirement.md](requirement.md) の使用例 1〜6 と同じ場面、発車時刻ちょうどの扱い、終電後、04:00〜始発前のテストを追加する。時刻表はサンプル（`tests/data/sample_timetable.json`）を使う（実データはリポジトリに無いため）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_query -v` がすべて成功する。

## 4. `timetable_board.timesource`

やること:
- `SystemClock` / `OffsetClock` / `parse_now` を実装し、`tests/board/test_timesource.py` を書く（`tests/board/__init__.py` も作る）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_timesource -v` がすべて成功する。

## 5. `timetable_board.settings`

やること:
- `settings_path` / `load_direction` / `save_direction` を実装し、`tests/board/test_settings.py` を書く（一時フォルダを使い、本物の設定フォルダには書かない）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_settings -v` がすべて成功する。

## 6. `timetable_board.display`

やること:
- 表示用の定数、`Row` / `Screen`、`board_time` / `board_remarks` / `format_clock` / `build_screen` を実装し、`tests/board/test_display.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.board.test_display -v` がすべて成功する。

## 7. `timetable_board.gui` と `__main__`

やること:
- `BoardApp`（Canvas への描画、1 秒ごとの更新、文字の大きさの自動調整、キー操作、右クリックメニュー、全画面の切り替え）を実装する。
- `__main__.py` に `main()` を実装する（`--now` の解析、読み込み失敗時のエラーダイアログ）。
- `pyproject.toml` の `[project.gui-scripts]` に `timetable-board` を追加する。

完了条件:
- `python -m timetable_board` でウィンドウが開き、現在時刻と次の 5 本が表示され、時刻が 1 秒ごとに進む。

## 8. 手動動作確認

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
10. `data/timetable_default.json` の名前を一時的に変えて起動 → エラーダイアログ、終了コード 1。`--now "abc"` → 使い方の表示、終了コード 2。
11. `data/timetable_default.json` の `board_colors` に書き間違えた項目（例: `"backgroud": "#000000"`）を一時的に足して起動 → 使える項目名を並べたエラーダイアログ、終了コード 1。確認後に元に戻す。

- 電車が 1 本も無い方面の表示（1 日中「本日の運転は終了しました」）は、京王線のデータに無い場面のため手動確認には入れない。`tests/board/test_display.py` の `build_screen` のテストで確かめる。

完了条件:
- 上記 1〜11 がすべて期待どおりになる。

## 9. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- [requirement.md](requirement.md) の「要求仕様」の各項目が実装されているかを 1 つずつ確認する。
- `timetable_core` が tkinter を import していないことを確認する。
- [../overview.md](../overview.md)・[../core/spec.md](../core/spec.md)・`README.md` を実態に合わせる。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、要求仕様の全項目を満たしている。
