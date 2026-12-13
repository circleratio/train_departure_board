# timetable_core 実装計画

[spec.md](spec.md) を実装する順序を示す。すべてのアプリが使う共通ライブラリなので、アプリ（[../search/plan.md](../search/plan.md)・[../board/plan.md](../board/plan.md)・[../cli/plan.md](../cli/plan.md)）より先に行う。

コマンドの書き方: 完了条件のコマンドは bash の書き方（`PYTHONPATH=src python ...`）で書く。PowerShell では先に `$env:PYTHONPATH = "src"` を実行し、各コマンドの `PYTHONPATH=src` を外して実行する。手動動作確認のコマンドは PowerShell の書き方で書く。

## ステップ一覧と依存関係

```
1. パッケージの骨組み ── 2. holidays.py ──┬─ 3. data.py（＋テスト用サンプル）──┬─ 5. query.py ── 6. departures.py ── 7. 手動動作確認 ── 8. 最終確認
                                          └─ 4. clock.py ─────────────────────┘
```

- 2 を先に行う（`data.py` が `holiday_calendar` を読み込んで `HolidayCalendar` にし、`clock.py` の `timetable_day_type` も `HolidayCalendar` を使うため）。
- 3 と 4 は互いに独立しており、どちらを先に進めてもよい。
- 5 は 3・4 の完成後に行う（`query.py` は `data.py` のデータ型と `clock.py` を使う）。
- 6 は 5 の完成後に行う（`departures.py` は `query.next_trains` と `format_remarks` を使う）。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。既存のテストも毎回すべて通ることを確かめる。

## 1. パッケージの骨組み

やること:
- `pyproject.toml` を作る（[../overview.md](../overview.md) のパッケージングのとおり。起動コマンドは各アプリの計画で登録する）。
- `src/timetable_core/__init__.py`（`__version__ = "0.1.0"`）を作る。
- `tests/`・`tests/core/` に空の `__init__.py` を置く。
- `pip` と `pytest` が使えるかを確かめる。使えない場合は `PYTHONPATH=src` と `python -m unittest` で進める。

完了条件:
- `PYTHONPATH=src python -c "import timetable_core; print(timetable_core.__version__)"` が `0.1.0` を出力する。

## 2. `holidays.py`

やること:
- `vernal_equinox_day` / `autumnal_equinox_day` / `national_holidays` / `is_national_holiday` と、データの休日の暦 `HolidayCalendar` を実装する。
- `tests/core/test_holidays.py` を書く。2026 年の祝日 18 日を、内閣府が公表している一覧と突き合わせて期待値にする。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_holidays -v` がすべて成功する。

## 3. `data.py` とテスト用サンプル

やること:
- `data.py` を実装する（データ型、`load_timetable`、[spec.md](spec.md) に挙げた読み込みエラーのすべて。`train_types`・`board_colors`・`holiday_calendar`・電車の `notes`・`time` と `hour`/`minute` の検査を含む）。
- テスト用の架空の時刻表 `tests/data/sample_timetable.json` と、それを読み込む `tests/sample.py`（`load_sample()`）を作る。中身は [spec.md](spec.md) のテスト方針に挙げた場面と項目をすべて含める。
- `tests/core/test_data.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_data -v` がすべて成功する。

## 4. `clock.py`

やること:
- `parse_time` / `service_minutes` / `service_date` / `timetable_day_type` と、起動オプションの値の読み取り `parse_now` / `parse_offset` / `MAX_OFFSET_MINUTES` を実装し、`tests/core/test_clock.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_clock -v` がすべて成功する。

## 5. `query.py`

やること:
- `Criteria` / `search` / `format_remarks` / `Departures` / `next_trains` を実装し、`tests/core/test_query.py` を書く。
- 時刻表検索ツールの使用例 1〜3 と発車標の使用例 1〜6 と同じ場面を、サンプルの時刻表でテストにする（実データはリポジトリに無いため）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_query -v` がすべて成功する。

## 6. `departures.py`

やること:
- 発車標と CLI が共通に使う表示内容を実装する: `COLUMN_HEADINGS` / `DAY_TYPE_LABELS` / `END_OF_SERVICE`、`DepartureRow` / `DepartureView`、`departure_time` / `departure_remarks` / `format_clock` / `format_offset` / `build_departures`。
- `tests/core/test_departures.py` を書く（サンプルの時刻表を使う。発車標の使用例 1〜8 と同じ場面を含める）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_departures -v` がすべて成功する。

## 7. 手動動作確認

画面が無いため、京王線調布駅の時刻表データを `data/timetable_default.json` に置き、Python から呼び出して要求仕様の使用例と突き合わせる（以下の結果はこのデータのもの）。

```powershell
$env:PYTHONPATH = "src"
python -c "from timetable_core.data import *; t = load_timetable(default_json_path()); print(t.station, [d.label for d in t.directions])"
python -c "from datetime import datetime; from timetable_core.data import *; from timetable_core.query import next_trains; t = load_timetable(default_json_path()); d = next_trains(t, 'up', datetime(2026, 12, 14, 7, 40, 15), 5); print(d.day_type, [(x.time, x.type, x.destination) for x in d.trains])"
python -c "from timetable_core.data import *; from timetable_core.query import *; t = load_timetable(default_json_path()); c = Criteria('up', '本八幡', 'weekday', '07:30', '08:30', frozenset(t.train_type_names()), False); print([x.time for x in search(t, c)])"
python -c "from datetime import datetime; from timetable_core.data import *; from timetable_core.departures import build_departures; t = load_timetable(default_json_path()); v = build_departures(t, 'up', datetime(2026, 12, 14, 7, 40, 15), 5, 10); print(v.direction, v.offset, v.day_type, v.clock, [(r.time, r.type_label, r.destination, r.remarks) for r in v.rows])"
```

1. 駅名「調布」と、3 つの方面の短い名前が表示される。
2. 発車標の使用例 1: `weekday` と、7:43 急行 本八幡・7:45 区間急行 新宿・7:47 各駅停車 新宿・7:50 急行 新宿・7:52 区間急行 本八幡。
3. 時刻表検索ツールの使用例 1: `['07:31', '07:43', '07:52', '07:54']`。
4. 発車標の使用例 7（`--offset 10`）: `新宿・都営新宿線方面 +10分 平日ダイヤ 7:40:15` と、7:52 区急 本八幡（女性専用車）・7:54 各停 本八幡・7:58 特急 新宿（女性専用車）・7:59 各停 新宿・8:02 特急 新宿（女性専用車）。

完了条件:
- 上記 1〜4 がすべて期待どおりになる。

## 8. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- `timetable_core` が tkinter も他のパッケージも import していないことを確認する。
- [spec.md](spec.md)・[../data-format.md](../data-format.md)・[../overview.md](../overview.md)・`README.md`（テストの実行方法とサンプルの時刻表）を実態に合わせる。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、`timetable_core` の import が標準ライブラリだけ。
