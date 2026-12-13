# 発車標（timetable_board）設計

[requirement.md](requirement.md) を実現するための設計を記す。全体の構成は [../overview.md](../overview.md)、共通部分は [../core/spec.md](../core/spec.md) と [../tk/spec.md](../tk/spec.md) を参照。

## 方針

- 「いつ・どのダイヤで・どの電車を出すか」は GUI に依存しない共通ライブラリ（`timetable_core`）で決める。運行日・祝日・次の N 本は CUI 検索ツールでも使えるため。
- 各項目の文字（発車時刻・種別の略称・備考・ダイヤの表記・+N分・終電後のメッセージ）は、CLI と共通の `timetable_core.departures` で作る。発車標に固有の色と配置の決定は、tkinter に依存しない純粋な関数（`display.py`）にして単体テストする。`gui.py` はその結果を描くだけにする。
- 時計は差し替えられるようにする（`--now` と単体テストのため）。

## ファイル構成

```
src/timetable_board/
├── __init__.py
├── __main__.py        # 引数の解析と起動
├── timesource.py      # 現在時刻の取得（PC の時計 / --now で指定した時刻から進む時計）
├── settings.py        # 選んだ方面の保存と読み込み
├── display.py         # 表示内容（文字列・色）の組み立て
└── gui.py             # tkinter の画面（Canvas に描く）
tests/board/
├── test_timesource.py
├── test_settings.py
└── test_display.py
```

## 共通ライブラリ（`timetable_core`）の使い方

運行日・平日／土休日の判定・次の N 本と、各項目の文字は `timetable_core.departures.build_departures` を使う（中で `clock.service_date`・`clock.timetable_day_type`・`query.next_trains` を使う）。`--now`・`--offset` の値の読み取りは `clock.parse_now`・`clock.parse_offset` を使う。詳細は [../core/spec.md](../core/spec.md) に記す。時刻表検索ツールの平日・土休日の初期値も同じ判定を使う。

## モジュールごとの責務（`timetable_board`）

### `timesource.py` — 現在時刻

```python
class Clock(Protocol):
    def now(self) -> datetime: ...

class SystemClock:            # datetime.now() を返す
class OffsetClock:            # 起動時に指定した日時から、実時間と同じ速さで進む
    def __init__(self, start: datetime, monotonic: Callable[[], float] = time.monotonic): ...

```

- `--now`・`--offset` の値の読み取り（`parse_now`・`parse_offset`）は CLI と共通なので `timetable_core.clock` にある。

- `OffsetClock` は `start + (monotonic() - 起動時の monotonic())` を返す。PC の時計の変更に影響されない。

### `settings.py` — 方面の保存

```python
def settings_path() -> Path: ...
    # Windows: %APPDATA%\timetable-tools\board.json
    # それ以外または APPDATA が無い場合: ~/.config/timetable-tools/board.json

def load_direction(path: Path, valid_ids: Sequence[str]) -> str: ...
    # {"direction": "<id>"} を読む。ファイルが無い・読めない（OSError）・JSON が壊れている・
    # 中身がオブジェクトでない・id が valid_ids に無い場合は valid_ids[0]（例外は外に出さない）

def save_direction(path: Path, direction_id: str) -> bool: ...
    # フォルダを作って書き込む。OSError のときは False を返す（例外は外に出さない）
```

### `display.py` — 配色と画面の内容（発車標に固有の部分）

```python
@dataclass(frozen=True)
class TypeStyle:
    fill: str | None       # 箱の塗り。None なら塗らない（枠だけ）
    outline: str           # 箱の枠の色
    text: str              # 種別の文字の色

@dataclass(frozen=True)
class Palette:             # 発車標の配色。フィールド名がデータの board_colors の項目名
    background: str = "#000000"
    header_bar: str = "#3a3a3a"
    header_text: str = "#ffffff"
    clock: str = "#ffd800"
    column_heading: str = "#ffffff"
    separator: str = "#333333"
    time: str = "#ffd800"
    destination: str = "#ffd800"
    remarks: str = "#ffffff"
    type_text: str = "#ffffff"     # 色の付いた種別の箱の中の文字
    plain_type: str = "#ffffff"    # 色の無い種別の枠と文字
    message: str = "#ffd800"

PALETTE_ROLES = tuple(f.name for f in fields(Palette))

class PaletteError(ValueError): ...

def palette_from(timetable: Timetable) -> Palette: ...
    # Palette(**timetable.board_colors)。PALETTE_ROLES に無い項目があれば PaletteError（使える項目名をメッセージに含める）

ROWS = 5

@dataclass(frozen=True)
class Row:
    type_label: str
    type_style: TypeStyle
    time: str              # "7:43"
    destination: str
    remarks: str

@dataclass(frozen=True)
class Screen:
    direction: str         # 見出しの方面名
    day_type: str          # "平日ダイヤ" / "土休日ダイヤ"
    offset: str | None     # "+10分"。offset_minutes が 0 なら None
    clock: str             # "7:40:15"
    rows: list[Row]        # 0〜ROWS 件
    message: str | None    # 終電後は END_OF_SERVICE、それ以外は None

def type_style(train_type: TrainType, palette: Palette) -> TypeStyle: ...
    # color があれば TypeStyle(color, color, palette.type_text)、無ければ TypeStyle(None, palette.plain_type, palette.plain_type)

@dataclass(frozen=True)
class TextCandidates:      # 各列に出る可能性のある文字列（重複なし）。列幅と文字の大きさを決めるのに使う
    type_labels: list[str]
    destinations: list[str]
    remarks: list[str]
    directions: list[str]

def text_candidates(timetable: Timetable) -> TextCandidates: ...
    # 備考は departures.departure_remarks で作る
def build_screen(timetable: Timetable, direction_id: str, now: datetime,
                 palette: Palette = Palette(), offset_minutes: int = 0) -> Screen: ...
    # departures.build_departures(timetable, direction_id, now, ROWS, offset_minutes) の結果に、
    # 各行の TypeStyle（DepartureRow.type_name の種別の色から）を足して Screen にする
```

- 各項目の文字（発車時刻・種別の略称・備考・ダイヤの表記・時刻・+N分・終電後のメッセージ）と列の見出し（`COLUMN_HEADINGS`）は、CLI と共通の `timetable_core.departures` で作る（[../core/spec.md](../core/spec.md)）。`display.py` が持つのは、配色と、種別の箱の色、画面に出す行数（`ROWS`）、文字の大きさの見本だけ。
- `gui.py` は、列の見出しを `timetable_core.departures.COLUMN_HEADINGS`、「+N分」の見本を `timetable_core.departures.format_offset`、方面名を `Direction.label` から取る。

- 方面名は `Direction.label`（JSON の `short_name`、省略時は `name`）を使う。方面の id や表示名をツール側に持たない。
- 種別の表示は `Timetable.train_type(t.type)` の `label`（略称）と、その `color` から作った `TypeStyle` を使う。種別の名前・略称・色をツール側に持たない。

### `gui.py` — 画面

```python
class BoardApp:
    def __init__(self, root: tk.Tk, timetable: Timetable, clock: Clock, settings_file: Path,
                 offset_minutes: int = 0): ...
    def set_direction(self, direction_id: str) -> None: ...   # 表示を切り替え、save_direction で保存
    def toggle_fullscreen(self) -> None: ...
    def exit_fullscreen(self) -> None: ...
    def refresh(self) -> None: ...   # build_screen して描き直す（方面の切り替え時にも呼ぶ）
    def tick(self) -> None: ...      # refresh し、次の秒の境目に after で自分を呼ぶ
    def redraw(self) -> None: ...    # 直近の Screen を Canvas に描く
```

- 配色は起動時に `palette_from(timetable)` で作り、`BoardApp.palette` に持つ。ツール側の既定値は、データに書かれていない項目にだけ使う。
- 画面は `tk.Canvas`（背景 `palette.background`、ウィンドウいっぱい）に `create_text` で描く。1 秒ごとに全体を消して描き直す（文字は 30 個程度なので十分軽い）。
- 次の呼び出しは秒の境目に合わせる: `after(1000 - now.microsecond // 1000 + 5, tick)`。
- 配置（ウィンドウの高さを 6.5 段に分け、1 段目が見出し、続く 0.5 段が列の見出し、残り 5 段が電車の行）:
  - 見出し: 1 段目全体を `palette.header_bar` の帯で塗り、左に方面名、右端に時刻、その左に平日／土休日ダイヤ（小さめ）、さらにその左にオフセット（「+10分」、小さめ、`Screen.offset` が None なら描かない）。
  - 電車の行: 左から時刻・種別・行先・備考の 4 列。各列の幅は見本の文字列（時刻は「00:00」、種別と行先はデータの中で最も幅の広いもの）をそのフォントで測って決め、列の間に全角 1 文字分の間隔をあける。時刻は右寄せ（桁がそろうように）、それ以外は左寄せ。
  - 種別は、高さが 1 段の 0.78 倍の箱（`TypeStyle` の塗り・枠）の中央に文字を置く。箱の幅は種別の見本（最も幅の広い略称）の幅＋左右に半角 1 文字分の余白。
  - 列の見出し: `COLUMN_HEADINGS` を `palette.column_heading` の細字（太字でない）で描く。「発車時刻」「種別」は列の中央（「発車時刻」は左端の余白からはみ出さないように寄せる）、「行先」「備考」は列の左端にそろえる。下に `palette.separator` の線を引く。
  - 電車の行と行の間に `palette.separator` の線を引く。
  - 終電後は列の見出しを描かず、電車の行の 1〜2 段目の中央に `message` を表示する。
- 文字の大きさ: `<Configure>`（ウィンドウの大きさの変化）で再計算する。
  - 高さから: 1 段の高さ × 0.62 ピクセル（見出しの「ダイヤ」表示は × 0.4 と本文の 0.65 倍の小さい方、列の見出しは × 0.34 と本文の 0.55 倍の小さい方）。
  - 幅から: 最長の行の見本（「00:00」＋種別の見本＋行先の見本＋最も幅の広い備考）と見出しの見本（最も幅の広い方面名＋「 土休日ダイヤ 00:00:00」、オフセットがあれば「+120分」のようなその表示も前に足す）がウィンドウ幅の 96% に収まる大きさ（100 ピクセルのフォントで測った幅から比例計算する）。見本は起動時に `text_candidates` から選ぶ。
  - 両者の小さい方を使う。フォントは `tkfont.Font(size=-ピクセル, weight="bold")`（列の見出しだけ細字）。
- フォントの種類: `("BIZ UDGothic", "Meiryo", "Yu Gothic UI")` のうち最初に見つかったもの。無ければ `TkDefaultFont` のフォント。
- 操作:
  - `<Key-1>`〜`<Key-9>` → `set_direction`（`timetable.directions` の順に、先頭から最大 9 方面。10 番目以降はメニューからだけ選べる）
  - `<F11>` → `toggle_fullscreen`、`<Escape>` → `exit_fullscreen`
  - `<Button-3>` → `tk.Menu` を `tk_popup`。項目: データのすべての方面（`Radiobutton`、`Direction.label`、現在の方面に印）、区切り、「全画面表示」（`Checkbutton`）、区切り、「終了」
- 全画面は `root.attributes("-fullscreen", True/False)`。起動時はウィンドウ（初期サイズ 1200×450）。
- メニューの文字は `timetable_tk.appearance.apply_font_size(root, 16)` で 16 ポイントにする。
- ウィンドウのタイトルは「{station}駅 発車標」。

### `__main__.py` — 入口

```python
def main(argv: list[str] | None = None) -> int: ...
```

1. `argparse` で `--now` と `--offset` を解析する（`type=` に `parse_now` / `parse_offset` を包んだ関数を渡す）。誤りは `parser.error()`（使い方を標準エラーに出し、終了コード 2）。
2. `enable_high_dpi()` → `tk.Tk()`。
3. `load_timetable(default_json_path())` と `palette_from(timetable)`。`TimetableLoadError` か `PaletteError` ならエラーダイアログ、終了コード 1。
4. `--now` があれば `OffsetClock(parse_now(...))`、無ければ `SystemClock()`。
5. `BoardApp(root, timetable, clock, settings_path(), offset_minutes=args.offset)` → `mainloop()`。閉じたら終了コード 0。

## 起動方法と終了コード

| 起動方法 | 説明 |
|---|---|
| `python -m timetable_board [--now "YYYY-MM-DD HH:MM[:SS]"]` | `pip install -e .` 済み、または `PYTHONPATH=src` |
| `timetable-board` | `pip install -e .` 済みの場合（`[project.gui-scripts]` に登録） |

| 終了コード | 状況 |
|---|---|
| 0 | ウィンドウを閉じて正常終了 |
| 1 | `data/timetable_default.json` を読み込めなかった（ファイルが無い・形式の誤り・`board_colors` の項目名の誤り） |
| 2 | 引数の誤り（`--now` の形式、`--offset` の範囲など） |

## エラーハンドリング方針

| 発生箇所 | 例外・状況 | 扱い |
|---|---|---|
| JSON 読み込み | `TimetableLoadError` | エラーダイアログ、終了コード 1 |
| 配色（`board_colors` の項目名） | `PaletteError` | エラーダイアログ、終了コード 1 |
| `--now`・`--offset` の解析 | `ValueError` | `parser.error()`、終了コード 2 |
| 設定の読み込み | ファイルなし・JSON の誤り・未知の id | 黙って先頭の方面を使う |
| 設定の保存 | `OSError` | `save_direction` が False を返し、表示はそのまま続ける |

## テスト方針

GUI（`gui.py`）は単体テストの対象外とし、[plan.md](plan.md) の手動動作確認で担保する。運行日・祝日・次の N 本のテストは `tests/core/` にある（[../core/spec.md](../core/spec.md)）。

- 時刻表データを使うテストは、実データではなくサンプル（`tests/data/sample_timetable.json`）を使う。
- `tests/board/test_timesource.py`: `OffsetClock` が差し替えた `monotonic` の経過分だけ進むこと（`parse_now`・`parse_offset` のテストは `tests/core/test_clock.py`）
- `tests/board/test_settings.py`: 保存して読み戻せる、ファイルなし・壊れた JSON・未知の id で先頭の方面、保存できない場所で False
- 文字の作り方（発車時刻・備考の略称への置き換え・時刻・+N分・オフセットの扱い）のテストは `tests/core/test_departures.py` にある。
- `tests/board/test_display.py`: `type_style`・`palette_from`（データの配色と既定の色、未知の項目名）・`text_candidates`、`build_screen` が `build_departures` の内容に種別の色（`TypeStyle`）を足すこと、`ROWS` 本までになること、`offset_minutes` が渡ること
