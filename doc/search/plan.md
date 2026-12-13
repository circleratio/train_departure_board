# 時刻表検索ツール（timetable_search）実装計画

[spec.md](spec.md) を実装する順序を示す。共通部分（`timetable_core` / `timetable_tk`）を先に作り、その上に画面を載せる。

## ステップ一覧と依存関係

```
1. パッケージの骨組み
   └─ 2. timetable_core.data ── 3. timetable_core.clock / query ──┐
                                                                  ├─ 5. timetable_search ─ 6. 手動動作確認 ─ 7. 最終確認
      4. timetable_tk（appearance / indicators）──────────────────┘
```

- 2 → 3 は順番に行う（`query.py` は `data.py` のデータ型と `clock.py` を使う）。
- 4 は 1 の後なら 2・3 と並行して進められる。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。
- 5 は 3 と 4 が完成してから行う。

## 1. パッケージの骨組み

やること:
- `pyproject.toml` を作る（[../overview.md](../overview.md) のパッケージングのとおり）。
- `src/timetable_core/__init__.py`（`__version__ = "0.1.0"`）、`src/timetable_tk/__init__.py`、`src/timetable_search/__init__.py` を作る。
- `tests/`、`tests/core/`、`tests/tk/`、`tests/search/` に空の `__init__.py` を置く。
- `pip` と `pytest` が使えるかを確かめる。使えない場合は `PYTHONPATH=src` と `python -m unittest` で進める。

完了条件:
- `PYTHONPATH=src python -c "import timetable_core; print(timetable_core.__version__)"` が `0.1.0` を出力する。

## 2. `timetable_core.data`

やること:
- [../core/spec.md](../core/spec.md) の `data.py` を実装し、`tests/core/test_data.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_data -v` がすべて成功する。

## 3. `timetable_core.clock` / `timetable_core.query`

やること:
- `clock.py`・`query.py` を実装し、`tests/core/test_clock.py`・`tests/core/test_query.py` を書く。
- [requirement.md](requirement.md) の使用例 1〜3 と同じ場面（行先・当駅始発のみ・種別での絞り込み）を `test_query.py` のテストケースにする。時刻表はサンプル（`tests/data/sample_timetable.json`）を使う。京王線のデータでの結果は、手動動作確認で確かめる。

完了条件:
- `PYTHONPATH=src python -m unittest tests.core.test_clock tests.core.test_query -v` がすべて成功する。

## 4. `timetable_tk`

やること:
- [../tk/spec.md](../tk/spec.md) の `appearance.py`・`indicators.py` を実装し、`tests/tk/test_indicators.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.tk.test_indicators -v` がすべて成功する。

## 5. `timetable_search`

やること:
- `defaults.py` を実装し、`tests/search/test_defaults.py` を書く。
- `gui.py` の `App` クラス（条件の部品、結果の `Treeview`、件数欄、`refresh()`）を実装する。
- 方面を変えたときの行先の入れ替え、時刻入力の `trace_add` による即時更新を実装する。
- `__main__.py` に `main()` を実装する（読み込み失敗時はエラーダイアログと終了コード 1）。

完了条件:
- `python -m timetable_search` でウィンドウが開き、初期状態で現在時刻から1時間の電車が表示される。

## 6. 手動動作確認

[requirement.md](requirement.md) の使用例と実際の表示を突き合わせる。京王線調布駅の時刻表データを `data/timetable_default.json` に置いて確かめる（以下の方面・時刻・行先はこのデータのもの）。

```powershell
$env:PYTHONPATH = "src"
python -m timetable_search
```

1. 起動直後: 方面「上り」、行先「すべて」、運行日（04:00 より前は前日）の平日・土休日（発車標と同じ判定。祝日や年末年始は「土曜・休日」）、現在時刻〜1時間後、種別すべて、当駅始発のみオフになっている。ウィンドウのタイトルは「調布駅 時刻表検索」。文字は 16 ポイントで、チェックボックスとラジオボタンの印も文字に釣り合う大きさになっている。
2. 使用例 1: 上り／本八幡／平日／07:30〜08:30 → 07:31・07:43・07:52・07:54 の 4 件。07:43 の備考が「新線新宿から各駅停車 / 女性専用車」。
3. 使用例 2: 下り 相模原線／すべて／土曜・休日／23:30〜00:30／当駅始発のみ → 「該当する電車はありません」。
4. 使用例 3: 下り 京王線／平日／18:00〜19:00／特急のみ → 18:00〜19:00 の特急 7 件。
5. 方面を「上り」→「下り 相模原線」に変えると、行先の選択肢が橋本・京王多摩センター・若葉台になり、「すべて」に戻る。
6. 開始時刻に `7:3a` を入力 → 「時刻は HH:MM 形式で入力してください」。開始 `09:00`・終了 `08:00` → 「終了時刻は開始時刻より後にしてください」。
7. 23:30〜00:30（上り・平日）→ 23:31 から 00:20 まで、日付をまたいで時刻順に表示される。
8. `data/timetable_default.json` の名前を一時的に変えて起動 → エラーダイアログが出て、終了コードが 1（`echo $LASTEXITCODE`）。確認後に名前を戻す。
9. 開始時刻の欄を消して `0`・`07`・`07:` と打っていく → その間は表が空になり、件数の欄に「時刻は HH:MM 形式で入力してください」が出る。`07:30` まで打つと、すぐに結果に戻る。
10. 種別の選択肢が、データの `train_types` の順（京王線のデータでは 特急・急行・区間急行・快速・各駅停車）に並ぶ。

- 定義の無い種別が選択肢の後ろに出ることは、京王線のデータでは全種別が定義済みのため手動確認には入れない。`tests/core/test_data.py`（`train_types` の順）と `tests/core/test_query.py`（定義の無い種別での絞り込み）で確かめる。

完了条件:
- 上記 1〜10 がすべて期待どおりになる。

## 7. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- [requirement.md](requirement.md) の「要求仕様」の各項目が実装されているかを1つずつ確認する。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、要求仕様の全項目を満たしている。
