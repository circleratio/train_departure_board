# timetable_tk 設計

tkinter アプリ（`timetable_search`、今後の `timetable_board`）で共有する見た目の部品。`timetable_core` 以外のアプリのパッケージは import しない。

## `appearance.py` — 高DPI対応と文字の大きさ

```python
NAMED_FONTS = ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont", "TkCaptionFont", "TkFixedFont")

def enable_high_dpi() -> None: ...
    # Windows では ctypes.windll.shcore.SetProcessDpiAwareness(1) を呼び、高DPI画面で文字がにじまないようにする。
    # Windows 以外では何もしない。失敗しても無視する。tk.Tk() を作る前に呼ぶ。

def apply_font_size(root, size: int) -> None: ...
    # NAMED_FONTS の大きさを size ポイントにそろえる。部品を作る前に呼ぶ。
    # ttk.Combobox のドロップダウン一覧は名前付きフォントに従わないため、
    # option_add("*TCombobox*Listbox.font", ...) で別途指定する。
```

## `indicators.py` — チェックボックス・ラジオボタンの印

Windows の ttk テーマは印を固定サイズの画像で描くため、文字を大きくしても印が小さいままになる。そこで印を任意のピクセルサイズで描いた画像を作り、独自の ttk スタイルとして登録する。

```python
CHECK_STYLE = "Big.TCheckbutton"
RADIO_STYLE = "Big.TRadiobutton"

@dataclass(frozen=True)
class Palette: ...        # 背景・枠・塗り・アクセント（選択時）・印の色。マウスを乗せたときの色も持つ

def render_checkbox(size: int, gap: int, checked: bool, hover: bool, pal: Palette) -> list[list[RGB]]: ...
def render_radio(size: int, gap: int, selected: bool, hover: bool, pal: Palette) -> list[list[RGB]]: ...
    # size×size の印の右に gap ピクセルの余白（ラベルとの間隔）を付けた画素の配列を返す。
    # 1 ピクセルを 4×4 点で標本化して縁をなめらかにする（アンチエイリアス）。tkinter に依存しない。

def install_styles(root, size: int) -> list[tk.PhotoImage]: ...
    # 未選択・選択 × 通常・マウスを乗せた状態の 4 画像を作り、
    # style.element_create(..., "image", ...) で印の要素を作って上記 2 スタイルのレイアウトに組み込む。
    # 画像はガベージコレクションで消えないよう、呼び出し側が参照を保持する。
```

- PhotoImage は半透明を扱えないため、印の外側はテーマの背景色（`TCheckbutton` → `TFrame` → ルートの順に取得）で塗る。
- 色は Windows 11 の見た目に合わせる（未選択: 灰色の枠と白の塗り、選択: 青の塗りに白のチェック／白の点）。

## テスト方針（`tests/tk/`）

- `appearance.py` は Tk の画面を必要とするため単体テストの対象外とし、各アプリの手動確認で担保する。
- `test_indicators.py`（描画関数は tkinter に依存しないため単体テストする）
  - 画像の大きさが size ×（size + gap）になること、余白と印の外側が背景色になること
  - 未選択・選択・マウスを乗せた状態で、それぞれ期待する色が中心付近に塗られること
