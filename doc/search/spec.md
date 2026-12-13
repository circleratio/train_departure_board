# 時刻表検索ツール（timetable_search）設計

[requirement.md](requirement.md) を実現するための設計を記す。全体の構成は [../overview.md](../overview.md)、共通部分は [../core/spec.md](../core/spec.md)（データ・時刻・絞り込み）と [../tk/spec.md](../tk/spec.md)（高DPI・文字の大きさ・印）を参照。

## 方針

- 画面（tkinter）と検索ロジックを分ける。検索ロジックは `timetable_core` のものを使い、このパッケージには画面と起動時の初期値だけを置く。
- 外部パッケージは使わない（標準ライブラリのみ）。

## ファイル構成

```
src/timetable_search/
├── __init__.py
├── __main__.py        # python -m timetable_search の入口
├── defaults.py        # 起動時の初期条件
└── gui.py             # tkinter の画面
tests/search/
└── test_defaults.py
```

## モジュールごとの責務

### `defaults.py` — 起動時の初期条件

```python
def default_criteria(timetable: Timetable, now: datetime) -> Criteria: ...
    # 方面＝先頭、行先＝すべて、平日・土休日＝clock.timetable_day_type(clock.service_date(now), timetable.holiday_calendar)、
    # 開始＝now の HH:MM、終了＝now + 1 時間の HH:MM、種別＝すべて、当駅始発のみ＝False
```

- 初期値の終了時刻が運行日の区切りをまたぐ場合（例: 現在 03:30 → 終了 04:30）は開始より前の扱いになるため、終了を 03:59 に丸める。

```python
def direction_choices(timetable: Timetable) -> list[str]: ...
    # 方面の選択肢の文字列（データの順）。name が重複する方面だけ「name（id）」にする
```

- `ttk.Combobox` は選ばれた文字列の位置（`current()`）で方面を見分けるが、同じ文字列が複数あると先頭のものの位置を返す。そのため選択肢の文字列は重複させない。

### `gui.py` — 画面

```python
class App:
    def __init__(self, root: tk.Tk, timetable: Timetable, now: datetime): ...
    def refresh(self) -> None: ...   # 現在の入力から Criteria を作って検索し、表と件数を更新する
```

| 部品 | ウィジェット | 変更時の動作 |
|---|---|---|
| 方面 | `ttk.Combobox`（readonly、選択肢は `direction_choices`） | 行先の選択肢を入れ替えて「すべて」に戻し、`refresh()` |
| 行先 | `ttk.Combobox`（readonly） | `refresh()` |
| 平日・土休日（ラベルは「ダイヤ」） | `ttk.Radiobutton` ×2 | `refresh()` |
| 開始・終了時刻 | `ttk.Entry`（`StringVar` の `trace_add("write")`） | `refresh()` |
| 種別 | `ttk.Checkbutton`（`timetable.train_type_names()` の数、1 行に 5 個まで並べて折り返す） | `refresh()` |
| 当駅始発のみ | `ttk.Checkbutton` | `refresh()` |
| 結果 | `ttk.Treeview`（列: 時刻・種別・行先・備考）＋縦スクロールバー | — |
| 件数・メッセージ | `ttk.Label` | — |

- `refresh()` は `search()` が `CriteriaError` を送出したら表を空にし、例外のメッセージを件数欄に表示する。
- 0 件のときは「該当する電車はありません」、1 件以上なら「N件」を表示する。
- ウィンドウのタイトルは「{station}駅 時刻表検索」。ウィンドウの拡大に合わせて結果の表が広がるようにする。
- 文字の大きさは定数 `FONT_SIZE = 16`（ポイント）で決め、`App` の初期化時、部品を作る前に `timetable_tk.appearance.apply_font_size()` を呼ぶ。
- チェックボックスとラジオボタンは `timetable_tk.indicators.install_styles()` で作ったスタイルを使う。印の大きさは既定フォントの行の高さ × `INDICATOR_RATIO`（0.62）ピクセル。
- 表の列幅と行の高さは、既定フォントで見本の文字列を測って決める。種別列と行先列は、データの中で最も幅の広い種別名・行先を見本にする。画面の拡大率（DPI）が変わっても文字が収まるようにするため。

### `__main__.py` — 入口

```python
def main() -> int: ...
```

1. `enable_high_dpi()` → `tk.Tk()`。
2. `load_timetable(default_json_path())`。`TimetableLoadError` なら、空のメインウィンドウを `withdraw()` で隠して `messagebox.showerror("時刻表検索", メッセージ)` を出し、`destroy()` して終了コード 1。
3. `App(root, timetable, datetime.now())` → `mainloop()`。閉じたら終了コード 0。

## 起動方法と終了コード

| 起動方法 | 説明 |
|---|---|
| `python -m timetable_search` または `timetable-search` | `pip install -e .` 済みの場合 |
| `PYTHONPATH=src python -m timetable_search` | インストールしない場合（PowerShell では `$env:PYTHONPATH="src"`） |

コマンドライン引数は取らない。

| 終了コード | 状況 |
|---|---|
| 0 | ウィンドウを閉じて正常終了 |
| 1 | `data/timetable_default.json` を読み込めなかった |

## エラーハンドリング方針

| 発生箇所 | 例外 | 変換・表示 |
|---|---|---|
| JSON 読み込み | `TimetableLoadError`（`timetable_core.data`） | `__main__.py` でエラーダイアログ、終了コード 1 |
| 時刻の入力 | `CriteriaError`（`timetable_core.query.search`） | `gui.py` で件数欄にメッセージ表示（ダイアログは出さない） |

## パッケージング

[../overview.md](../overview.md) のとおり。起動コマンド `timetable-search` を `[project.gui-scripts]` に登録する。

## テスト方針

- GUI（`gui.py`）は単体テストの対象外とし、[plan.md](plan.md) の手動動作確認で担保する。検索ロジックのテストは `tests/core/`、印のテストは `tests/tk/` にある。
- `tests/search/test_defaults.py`（サンプルの時刻表 `tests/data/sample_timetable.json` を使う）
  - `default_criteria`: 土曜・日曜は holiday、平日は weekday。終了が 1 時間後になり、23:30 なら 00:30、03:30 なら 03:59 に丸められること
  - `direction_choices`: 名前の重複が無ければ名前そのまま、重複があればその方面だけ `id` が付き、すべての選択肢が異なること
