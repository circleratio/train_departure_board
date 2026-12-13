# 発車標（timetable_board）設計

[requirement.md](requirement.md) を実現するための設計を記す。全体の構成は [../overview.md](../overview.md)、共通部分は [../core/spec.md](../core/spec.md) と [../tk/spec.md](../tk/spec.md) を参照。

## 方針

- 「いつ・どのダイヤで・どの電車を出すか」は GUI に依存しない共通ライブラリ（`timetable_core`）で決める。運行日・祝日・次の N 本は CUI 検索ツールでも使えるため。
- 表示用の文字列や色の決定も、tkinter に依存しない純粋な関数（`display.py`）にして単体テストする。`gui.py` はその結果を描くだけにする。
- 時計は差し替えられるようにする（`--now` と単体テストのため）。

## ファイル構成

```
src/timetable_core/
├── holidays.py        # 新規: 国民の祝日・年末年始の判定
├── clock.py           # 追加: service_date / timetable_day_type
└── query.py           # 追加: next_trains / Departures
src/timetable_board/
├── __init__.py
├── __main__.py        # 引数の解析と起動
├── timesource.py      # 現在時刻の取得（PC の時計 / --now で指定した時刻から進む時計）
├── settings.py        # 選んだ方面の保存と読み込み
├── display.py         # 表示内容（文字列・色）の組み立て
└── gui.py             # tkinter の画面（Canvas に描く）
tests/core/
├── test_holidays.py   # 新規
├── test_clock.py      # 追加
└── test_query.py      # 追加
tests/board/
├── test_timesource.py
├── test_settings.py
└── test_display.py
```

## 共通ライブラリへの追加（`timetable_core`）

詳細は [../core/spec.md](../core/spec.md) に記す。要点:

- `holidays.national_holidays(year) -> dict[date, str]`: その年の国民の祝日（振替休日・国民の休日を含む）と名前。
- `holidays.is_national_holiday(d)`、`holidays.HolidayCalendar`（データの `holiday_calendar`。毎年の期間・単発の日付・祝日を含めるか）。
- `clock.service_date(now) -> date`: 04:00 より前は前日を返す。
- `clock.timetable_day_type(d, calendar) -> str`: 土日か `calendar.is_holiday(d)` なら `"holiday"`、それ以外は `"weekday"`。`next_trains` は `timetable.holiday_calendar` を渡す。
- `query.next_trains(timetable, direction_id, now, count) -> Departures`: その運行日のダイヤで、`now` より後に発車する電車を最大 `count` 本。

時刻表検索ツールの曜日の初期値も同じ判定を使う。

## モジュールごとの責務（`timetable_board`）

### `timesource.py` — 現在時刻

```python
class Clock(Protocol):
    def now(self) -> datetime: ...

class SystemClock:            # datetime.now() を返す
class OffsetClock:            # 起動時に指定した日時から、実時間と同じ速さで進む
    def __init__(self, start: datetime, monotonic: Callable[[], float] = time.monotonic): ...

def parse_now(text: str) -> datetime: ...
    # "YYYY-MM-DD HH:MM" または "YYYY-MM-DD HH:MM:SS"。誤りは ValueError
```

- `OffsetClock` は `start + (monotonic() - 起動時の monotonic())` を返す。PC の時計の変更に影響されない。

### `settings.py` — 方面の保存

```python
def settings_path() -> Path: ...
    # Windows: %APPDATA%\timetable-tools\board.json
    # それ以外または APPDATA が無い場合: ~/.config/timetable-tools/board.json

def load_direction(path: Path, valid_ids: Sequence[str]) -> str: ...
    # {"direction": "<id>"} を読む。ファイルが無い・JSON が壊れている・id が valid_ids に無い場合は valid_ids[0]

def save_direction(path: Path, direction_id: str) -> bool: ...
    # フォルダを作って書き込む。OSError のときは False を返す（例外は外に出さない）
```

### `display.py` — 表示内容の組み立て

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

COLUMN_HEADINGS = ("発車時刻", "種別", "行先", "備考")   # 列の見出し（列の順）
DAY_TYPE_LABELS = {"weekday": "平日ダイヤ", "holiday": "土休日ダイヤ"}
END_OF_SERVICE = "本日の運転は終了しました"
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
    clock: str             # "7:40:15"
    rows: list[Row]        # 0〜ROWS 件
    message: str | None    # 終電後は END_OF_SERVICE、それ以外は None

def board_time(train: Train) -> str: ...       # "07:43" → "7:43"、"00:05" → "0:05"
def type_style(train_type: TrainType, palette: Palette) -> TypeStyle: ...
    # color があれば TypeStyle(color, color, palette.type_text)、無ければ TypeStyle(None, palette.plain_type, palette.plain_type)
def board_remarks(timetable: Timetable, train: Train) -> str: ...
    # query.format_remarks の中の種別名を、データの short_name に置き換える（名前の長い種別から順に）

@dataclass(frozen=True)
class TextCandidates:      # 各列に出る可能性のある文字列（重複なし）。列幅と文字の大きさを決めるのに使う
    type_labels: list[str]
    destinations: list[str]
    remarks: list[str]
    directions: list[str]

def text_candidates(timetable: Timetable) -> TextCandidates: ...
def format_clock(now: datetime) -> str: ...    # "7:40:15"
def direction_label(timetable: Timetable, direction_id: str) -> str: ...   # Direction.label
def build_screen(timetable: Timetable, direction_id: str, now: datetime) -> Screen: ...
    # next_trains(..., count=ROWS) の結果から Screen を作る。Departures.finished なら message を入れ rows は空
```

- 方面名は `Direction.label`（JSON の `short_name`、省略時は `name`）を使う。方面の id や表示名をツール側に持たない。
- 種別の表示は `Timetable.train_type(t.type)` の `label`（略称）と、その `color` から作った `TypeStyle` を使う。種別の名前・略称・色をツール側に持たない。

### `gui.py` — 画面

```python
class BoardApp:
    def __init__(self, root: tk.Tk, timetable: Timetable, clock: Clock, settings_file: Path): ...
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
  - 見出し: 1 段目全体を `palette.header_bar` の帯で塗り、左に方面名、右端に時刻、その左に平日／土休日ダイヤ（小さめ）。
  - 電車の行: 左から時刻・種別・行先・備考の 4 列（京王線の駅の発車案内表示と同じ順）。各列の幅は見本の文字列（時刻は「00:00」、種別と行先はデータの中で最も幅の広いもの）をそのフォントで測って決め、列の間に全角 1 文字分の間隔をあける。時刻は右寄せ（桁がそろうように）、それ以外は左寄せ。
  - 種別は、高さが 1 段の 0.78 倍の箱（`TypeStyle` の塗り・枠）の中央に文字を置く。箱の幅は種別の見本（最も幅の広い略称）の幅＋左右に半角 1 文字分の余白。
  - 列の見出し: `COLUMN_HEADINGS` を `palette.column_heading` の細字（太字でない）で描く。「発車時刻」「種別」は列の中央（「発車時刻」は左端の余白からはみ出さないように寄せる）、「行先」「備考」は列の左端にそろえる。下に `palette.separator` の線を引く。
  - 電車の行と行の間に `palette.separator` の線を引く。
  - 終電後は列の見出しを描かず、電車の行の 1〜2 段目の中央に `message` を表示する。
- 文字の大きさ: `<Configure>`（ウィンドウの大きさの変化）で再計算する。
  - 高さから: 1 段の高さ × 0.62 ピクセル（見出しの「ダイヤ」表示は × 0.4、列の見出しは × 0.34 と本文の 0.55 倍の小さい方）。
  - 幅から: 最長の行の見本（「00:00」＋種別の見本＋行先の見本＋最も幅の広い備考）と見出しの見本（最も幅の広い方面名＋「 土休日ダイヤ 00:00:00」）がウィンドウ幅の 96% に収まる大きさ（100 ピクセルのフォントで測った幅から比例計算する）。見本は起動時に `text_candidates` から選ぶ。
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

1. `argparse` で `--now` を解析する。形式の誤りは `parser.error()`（使い方を標準エラーに出し、終了コード 2）。
2. `enable_high_dpi()` → `tk.Tk()`。
3. `load_timetable(default_json_path())` と `palette_from(timetable)`。`TimetableLoadError` か `PaletteError` ならエラーダイアログ、終了コード 1。
4. `--now` があれば `OffsetClock(parse_now(...))`、無ければ `SystemClock()`。
5. `BoardApp(root, timetable, clock, settings_path())` → `mainloop()`。閉じたら終了コード 0。

## 起動方法と終了コード

| 起動方法 | 説明 |
|---|---|
| `python -m timetable_board [--now "YYYY-MM-DD HH:MM[:SS]"]` | `pip install -e .` 済み、または `PYTHONPATH=src` |
| `timetable-board` | `pip install -e .` 済みの場合（`[project.gui-scripts]` に登録） |

| 終了コード | 状況 |
|---|---|
| 0 | ウィンドウを閉じて正常終了 |
| 1 | `data/timetable_default.json` を読み込めなかった |
| 2 | 引数の誤り（`--now` の形式など） |

## エラーハンドリング方針

| 発生箇所 | 例外・状況 | 扱い |
|---|---|---|
| JSON 読み込み | `TimetableLoadError` | エラーダイアログ、終了コード 1 |
| 配色（`board_colors` の項目名） | `PaletteError` | エラーダイアログ、終了コード 1 |
| `--now` の解析 | `ValueError` | `parser.error()`、終了コード 2 |
| 設定の読み込み | ファイルなし・JSON の誤り・未知の id | 黙って先頭の方面（上り）を使う |
| 設定の保存 | `OSError` | `save_direction` が False を返し、表示はそのまま続ける |

## テスト方針

GUI（`gui.py`）は単体テストの対象外とし、[plan.md](plan.md) の手動動作確認で担保する。

- `tests/core/test_holidays.py`
  - 2026 年の祝日がすべて一致すること（振替休日 5/6、国民の休日 9/22 を含む 18 日）
  - 2027 年の春分の日 3/21（日）と振替休日 3/22、ハッピーマンデー（成人の日 1/11 など）
  - 2025 年・2028 年の春分・秋分の日
  - `HolidayCalendar`: 年をまたぐ期間（12/29 は False、12/30〜1/3 は True、1/4 は False）、年内の期間、単発の日付、祝日を含めない設定、期間の無い既定値
- `tests/core/test_clock.py`（追加分）
  - `service_date`: 03:59 は前日、04:00 は当日
  - `timetable_day_type`: 平日・土日・祝日・振替休日、年末年始の期間を持つ `HolidayCalendar` を渡した場合
- `tests/core/test_query.py`（追加分）
  - [requirement.md](requirement.md) の使用例 1〜6 と同じ電車・同じダイヤになること
  - 発車時刻ちょうど（7:43:00）に 7:43 発が含まれず、7:42:59 には含まれること
  - 終電後は `finished` が True、04:00 から始発前は始発から返ること
- `tests/board/test_timesource.py`: `parse_now` の正常・異常、`OffsetClock` が差し替えた `monotonic` の経過分だけ進むこと
- `tests/board/test_settings.py`: 保存して読み戻せる、ファイルなし・壊れた JSON・未知の id で先頭の方面、保存できない場所で False
- `tests/board/test_display.py`: `board_time`・`board_remarks`（データの略称での置き換え）・`format_clock`・`type_style`・`text_candidates`、`build_screen` の見出し・行・色・終電後のメッセージ
