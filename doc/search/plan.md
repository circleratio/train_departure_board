# 時刻表検索ツール（timetable_search）実装計画

[spec.md](spec.md) を実装する順序を示す。

前提: [../core/plan.md](../core/plan.md)（`timetable_core` とテスト用サンプル）が終わっていること。tkinter の共通部品（`timetable_tk`）はこの計画で作る。

コマンドの書き方: 完了条件のコマンドは bash の書き方（`PYTHONPATH=src python ...`）で書く。PowerShell では先に `$env:PYTHONPATH = "src"` を実行し、各コマンドの `PYTHONPATH=src` を外して実行する。手動動作確認のコマンドは PowerShell の書き方で書く。

## ステップ一覧と依存関係

```
1. パッケージの骨組み ── 2. timetable_tk（appearance / indicators）── 3. timetable_search ── 4. 手動動作確認 ── 5. 最終確認
```

- 3 は 2 の完成後に行う（画面の文字の大きさと印に `timetable_tk` を使う）。
- 各ステップのテストは、そのステップの中で書いてすぐ実行する。既存のテストも毎回すべて通ることを確かめる。

## 1. パッケージの骨組み

やること:
- `src/timetable_tk/__init__.py`、`src/timetable_search/__init__.py` を作る。
- `tests/tk/`、`tests/search/` に空の `__init__.py` を置く。
- `pyproject.toml` の `[project.gui-scripts]` に `timetable-search` を追加する。

完了条件:
- `PYTHONPATH=src python -c "import timetable_tk, timetable_search"` がエラーなく終わる。

## 2. `timetable_tk`

やること:
- [../tk/spec.md](../tk/spec.md) の `appearance.py`・`indicators.py` を実装し、`tests/tk/test_indicators.py` を書く。

完了条件:
- `PYTHONPATH=src python -m unittest tests.tk.test_indicators -v` がすべて成功する。

## 3. `timetable_search`

やること:
- `defaults.py` を実装し、`tests/search/test_defaults.py` を書く（時刻表はサンプル `tests/data/sample_timetable.json` を使う）。
- `gui.py` の `App` クラス（条件の部品、結果の `Treeview`、件数欄、`refresh()`）を実装する。
- 方面を変えたときの行先の入れ替え、時刻入力の `trace_add` による即時更新を実装する。
- `__main__.py` に `main()` を実装する（読み込み失敗時はエラーダイアログと終了コード 1）。

完了条件:
- `PYTHONPATH=src python -m unittest tests.search.test_defaults -v` がすべて成功する。
- `data/timetable_default.json` を置いた状態で、`python -m timetable_search` でウィンドウが開き、初期状態で現在時刻から1時間の電車が表示される（データはリポジトリに無いため、別に用意する）。

## 4. 手動動作確認

[requirement.md](requirement.md) の使用例と実際の表示を突き合わせる。京王線調布駅の時刻表データを `data/timetable_default.json` に置いて確かめる（以下の方面・時刻・行先はこのデータのもの）。

```powershell
$env:PYTHONPATH = "src"
python -m timetable_search
```

1. 起動直後: 方面「上り」、行先「すべて」、運行日（04:00 より前は前日）の平日・土休日（発車標と同じ判定。祝日や年末年始は「土曜・休日」）、現在時刻〜1時間後、種別すべて、当駅始発のみオフになっている。ウィンドウのタイトルは「調布駅 時刻表検索」。文字は 16 ポイントで、チェックボックスとラジオボタンの印も文字に釣り合う大きさになっている。
2. 使用例 1: 上り／本八幡／平日／07:30〜08:30 → 07:31・07:43・07:52・07:54 の 4 件。07:43 の備考が「新線新宿から各駅停車 / 女性専用車」。
3. 使用例 2: 下り 相模原線／すべて／土曜・休日／23:30〜00:30／当駅始発のみ → 「該当する電車はありません」。
4. 使用例 3: 下り 京王線／平日／18:00〜19:00／特急のみ → 18:00〜19:00 の特急 7 件。
5. 方面を「上り」→「下り 相模原線」に変えると、行先が「すべて」に戻り、選択肢が橋本・京王多摩センター・若葉台になる。並びは本数の多い順（同数なら先に出てきた順）。
6. 開始時刻に `7:3a` を入力 → 「時刻は HH:MM 形式で入力してください」。開始 `09:00`・終了 `08:00` → 「終了時刻は開始時刻より後にしてください」。
7. 23:30〜00:30（上り・平日）→ 23:31 から 00:20 まで、日付をまたいで時刻順に表示される。
8. `data/timetable_default.json` の名前を一時的に変えて起動 → エラーダイアログが出て、終了コードが 1（`echo $LASTEXITCODE`）。確認後に名前を戻す。
9. 開始時刻の欄を消して `0`・`07`・`07:` と打っていく → その間は表が空になり、件数の欄に「時刻は HH:MM 形式で入力してください」が出る。`07:30` まで打つと、すぐに結果に戻る。
10. 種別の選択肢が、データの `train_types` の順（京王線のデータでは 特急・急行・区間急行・快速・各駅停車）に並ぶ。
11. `data/timetable_default.json` の `board_colors` に書き間違えた項目（例: `"backgroud": "#000000"`）を一時的に足して起動 → エラーにならず、普通に起動する（発車標だけがエラーにする）。確認後に元に戻す。

- 定義の無い種別が選択肢の後ろに出ることは、京王線のデータでは全種別が定義済みのため手動確認には入れない。`tests/core/test_data.py`（`train_types` の順）と `tests/core/test_query.py`（定義の無い種別での絞り込み）で確かめる。

完了条件:
- 上記 1〜11 がすべて期待どおりになる。

## 5. 最終確認

やること:
- `PYTHONPATH=src python -m unittest discover -s tests -t . -v` を実行し、全件成功を確認する。
- [requirement.md](requirement.md) の「要求仕様」の各項目が実装されているかを1つずつ確認する。
- [spec.md](spec.md)・[../tk/spec.md](../tk/spec.md)・[../overview.md](../overview.md)・`README.md` を実態に合わせる。
- `__pycache__` などの副産物を削除する。

完了条件:
- テスト全件成功、要求仕様の全項目を満たしている。
