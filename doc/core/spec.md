# timetable_core 設計

全アプリで共有する、GUI・CLI に依存しないライブラリ。標準ライブラリのみを使い、tkinter は import しない。

| モジュール | 内容 |
|---|---|
| `data.py` | JSON の読み込みとデータ型 |
| `clock.py` | 時刻の解釈、運行日、平日／土休日の判定 |
| `holidays.py` | 国民の祝日と、データで定義する休日の暦（`HolidayCalendar`） |
| `query.py` | 条件での絞り込み、次の N 本、備考の組み立て |
| `departures.py` | 次に発車する電車の表示内容（発車標・CLI 共通の文字） |

## `data.py` — JSON の読み込みとデータ型

```python
DAY_TYPES = ("weekday", "holiday")  # JSON の timetables のキー

@dataclass(frozen=True)
class Train:
    time: str              # "HH:MM"
    hour: int
    minute: int
    type: str              # 種別の名前（データの train_types の name）
    destination: str
    starts_here: bool = False
    notes: tuple[str, ...] = ()   # 備考に出す注記（データの順。空文字は除く）

@dataclass(frozen=True)
class Direction:
    id: str                # データで定義した方面の id（例: up）
    name: str              # 画面に出す方面名
    timetables: dict[str, list[Train]]   # キーは DAY_TYPES
    short_name: str = ""   # 短い方面名（JSON で省略されたら空）

    @property
    def label(self) -> str: ...   # short_name、空なら name

    def destinations(self) -> list[str]: ...
        # 平日・土休日の両方に出てくる行先を、出現本数の多い順に重複なく返す（同数なら先に出てきた順）

@dataclass(frozen=True)
class TrainType:
    name: str
    short_name: str = ""
    color: str | None = None   # "#rrggbb"。None なら色の指定なし

    @property
    def label(self) -> str: ...   # short_name、空なら name

@dataclass(frozen=True)
class Timetable:
    station: str
    directions: list[Direction]
    train_types: list[TrainType] = field(default_factory=list)   # 定義された種別（データの順）＋定義が無いが電車に使われている種別（出てきた順）
    board_colors: dict[str, str] = field(default_factory=dict)   # 発車標の配色（項目名 → "#rrggbb"）。項目名の意味は発車標が決める
    holiday_calendar: HolidayCalendar = field(default_factory=HolidayCalendar)   # データの holiday_calendar（省略時は既定値）

    def direction(self, direction_id: str) -> Direction: ...
        # id で方面を取り出す。無ければ KeyError
    def train_type(self, name: str) -> TrainType: ...
        # 名前で種別を取り出す。無ければ TrainType(name)（略称・色なし）
    def train_type_names(self) -> list[str]: ...

class TimetableLoadError(Exception): ...

def default_json_path() -> Path: ...
    # Path(__file__).resolve().parents[2] / "data" / "timetable_default.json"

def load_timetable(path: Path) -> Timetable: ...
```

- `load_timetable` はファイルを `utf-8-sig` で開く（BOM 付きの UTF-8 も読めるようにするため。Windows の PowerShell 5.1 や古いメモ帳は BOM を付けて保存する）。
- `load_timetable` は、ファイルが無い（`OSError`）、JSON の構文が誤っている（`json.JSONDecodeError`）、必要なキーが無いか型が違う（`KeyError` / `TypeError` / `ValueError`）の場合に、原因を書いたメッセージを持つ `TimetableLoadError` に変換して送出する。
- 型は変換せずに確かめる。`station`・方面の `id`・`name`・電車の `type`・`destination`・種別の `name` が文字列でない場合（`null` を含む）と空文字の場合、方面と種別の `short_name` が文字列でも `null` でもない場合、電車の `hour`・`minute` が整数でない場合（真偽値・小数・文字列を含む）は `TimetableLoadError` にする。
- 省略できる項目は、`null` を省略と同じに扱う（`_optional(raw, key, default)` で取り出す）。対象は `train_types`・`board_colors`・`holiday_calendar`、方面と種別の `short_name`、種別の `color`、電車の `starts_here`・`notes`、`holiday_calendar` の `national_holidays`・`periods`・`dates`。`false` や `0` は省略ではなく型の誤りとする。
- 配列・オブジェクトであるべき項目は明示的に確かめ（`_parse_list` / `_parse_object`）、「〜は配列で書いてください」のような日本語のメッセージにする。対象はファイル全体・`directions`・方面・`timetables`・`timetables` の `weekday`/`holiday`・電車・`train_types`・種別・`board_colors`・`holiday_calendar`・`periods`・期間・`dates`。`TypeError` / `AttributeError` の変換は、確かめ漏れに備えた保険として残す。
- エラーには、データの中の場所を添える（コンテキストマネージャー `_at(where)`。項目が無いときの `KeyError` もここで「項目 'x' がありません」にする）。場所の説明は、いちばん内側の単位にだけ付けて重ねない。
  - 方面そのものの項目（`id`・`name`・`short_name`・`timetables`）: 「方面 2 番目（id: down）」
  - 電車: 「方面 up の平日の 3 本目（07:43）」（`time` が読めないときは括弧を省く）
  - 種別: 「train_types の 2 番目」、期間: 「holiday_calendar の periods の 1 番目」
- 方面の数や id はデータ側で定義する。`load_timetable` は、`directions` が空の場合、方面の `id` が空の場合（上の空文字の確かめ）、`id` が重複している場合も `TimetableLoadError` にする。
- 方面の `timetables` には `weekday` と `holiday` の両方が必要（電車が無い日は空の配列）。どちらかが無ければ `TimetableLoadError` にする。
- 種別もデータ側で定義する（`train_types`、省略可）。`color` が `#rrggbb` でない場合と、`name` が重複している場合は `TimetableLoadError` にする。
- `board_colors` は形式（オブジェクトであること、値が `#rrggbb` であること）だけを確かめ、誤りは `TimetableLoadError` にする。項目名の確認は発車標（`timetable_board.display.palette_from`）が行う。core は発車標の画面の構成を知らないため。
- 電車の `time` が `HH:MM`（時・分とも半角数字 2 桁、00〜23 / 00〜59）でない場合と、`time` が `hour`・`minute` と一致しない場合は `TimetableLoadError` にする（`time` は検索ツールの表示に、`hour`・`minute` は並び順と発車標に使うため、食い違うと画面ごとに違う時刻が出る）。
- 電車の `starts_here` が真偽値でない場合、`notes` が文字列の配列でない場合は `TimetableLoadError` にする。どちらも省略できる。
- `holiday_calendar` の期間が `MM-DD` 形式（半角数字）の実在する日付（`02-29` は可）でない場合、`dates` が `YYYY-MM-DD` 形式（半角数字）の実在する日付でない場合、`national_holidays` が真偽値でない場合は `TimetableLoadError` にする。
- `holiday_calendar` に `national_holidays`・`periods`・`dates` 以外の項目がある場合と、期間に `from`・`to` 以外の項目がある場合は、使える項目名を添えて `TimetableLoadError` にする（`_check_keys`）。書き間違えた項目を黙って無視すると、年末年始などが平日ダイヤになり気づけないため。ほかのオブジェクトの知らない項目は無視する。
- JSON の `line`・`source`・`legend`・`mark` はどのアプリでも使わないため読み込まない（型も確かめない）。

## `clock.py` — 時刻の扱い

```python
SERVICE_DAY_START = 4 * 60   # 運行日の区切り（04:00）を分で表したもの
MSG_TIME_FORMAT = "時刻は HH:MM 形式で入力してください"

class TimeFormatError(ValueError): ...       # 利用者にそのまま見せるメッセージを持つ

def parse_time(text: str) -> int: ...
    # "HH:MM"（H は 1 桁も可、00〜23 / 00〜59、前後の空白は無視）を 0:00 からの分に変換する。
    # 形式が誤っていれば TimeFormatError(MSG_TIME_FORMAT)

def service_minutes(minutes: int) -> int: ...
    # 運行日の順に並べるための値。04:00 より前は 24*60 を足す（00:05 → 1445）

def service_date(now: datetime) -> date: ...
    # 運行日。now が 04:00 より前なら前日（(now - 4時間).date()）

def timetable_day_type(d: date, calendar: HolidayCalendar = HolidayCalendar()) -> str: ...
    # 土曜・日曜か calendar.is_holiday(d) なら "holiday"、それ以外は "weekday"

def parse_now(text: str) -> datetime: ...
    # 起動時の --now の値。"YYYY-MM-DD HH:MM" または "YYYY-MM-DD HH:MM:SS"（前後の空白は可）。誤りは ValueError

MAX_OFFSET_MINUTES = 120

def parse_offset(text: str) -> int: ...
    # 起動時の --offset の値。0〜MAX_OFFSET_MINUTES の整数（半角数字。前後の空白は可）。それ以外は ValueError
```

- 発車標（`query.next_trains`）と時刻表検索ツールの初期値（`default_criteria`）の両方が、`timetable.holiday_calendar` を渡して `timetable_day_type` を使う。
- `parse_now`・`parse_offset` は発車標と CLI の起動オプションで共通に使う。誤りの文は利用者にそのまま見せる。

## `query.py` — 絞り込みと表示用の整形

```python
ALL_DESTINATIONS = "すべて"
MSG_TIME_ORDER = "終了時刻は開始時刻より後にしてください"

class CriteriaError(ValueError): ...          # 利用者にそのまま見せるメッセージを持つ

@dataclass(frozen=True)
class Criteria:
    direction_id: str
    destination: str        # ALL_DESTINATIONS または行先名
    day_type: str           # "weekday" / "holiday"
    start: str              # "HH:MM"
    end: str                # "HH:MM"
    train_types: frozenset[str]
    starts_here_only: bool

def train_key(train: Train) -> int: ...
    # 運行日の順の発車時刻（service_minutes を使う）。並べ替えのキー

def search(timetable: Timetable, criteria: Criteria) -> list[Train]: ...
    # 条件をすべて満たす電車を運行日の時刻順で返す。
    # start / end の形式が誤っていれば TimeFormatError を CriteriaError に変換して送出する。
    # service_minutes(end) < service_minutes(start) なら CriteriaError(MSG_TIME_ORDER)。

STARTS_HERE_LABEL = "当駅始発"

def format_remarks(train: Train) -> str: ...
    # notes（データの順）の後ろに、starts_here なら STARTS_HERE_LABEL を加え、" / " で連結する

@dataclass(frozen=True)
class Departures:
    service_date: date
    day_type: str             # "weekday" / "holiday"
    trains: list[Train]       # 発車時刻順、最大 count 本
    finished: bool            # その運行日の電車がもう無い

def next_trains(timetable: Timetable, direction_id: str, now: datetime, count: int) -> Departures: ...
```

- 時刻の範囲判定は `service_minutes(start) <= train_key(電車) <= service_minutes(end)`（両端を含む）。
- 呼び出し側は `CriteriaError` だけを捕まえればよい（`search` が時刻の形式の誤りも `CriteriaError` にそろえる）。
- `next_trains` の運行日は `service_date(now)`、ダイヤは `timetable_day_type(運行日, timetable.holiday_calendar)` で決める。
- 「now より後に発車する」は秒単位で比べる: `train_key(電車) * 60 > service_minutes(now の時・分) * 60 + now.second`。発車時刻ちょうど（秒 0）の電車は含めない。
- 残りが 0 本なら `finished=True`、`trains=[]`。その運行日に電車が 1 本も無い方面は 1 日中 `finished=True` になる。04:00 を過ぎれば運行日が変わるため、自然に翌日の始発から返る。

## `departures.py` — 次に発車する電車の表示内容（発車標・CLI 共通）

発車標（`timetable_board`）と CLI（`timetable_cli`）が同じ文字を出すための処理。どの電車を出すか（`query.next_trains`）と、各項目の文字の作り方をまとめる。色や配置はそれぞれのアプリが決める。

```python
COLUMN_HEADINGS = ("発車時刻", "種別", "行先", "備考")   # 列の見出し（列の順）
DAY_TYPE_LABELS = {"weekday": "平日ダイヤ", "holiday": "土休日ダイヤ"}
END_OF_SERVICE = "本日の運転は終了しました"

@dataclass(frozen=True)
class DepartureRow:
    time: str              # "7:43"（departure_time）
    type_name: str         # 種別の名前（データの name。発車標が色を引くのに使う）
    type_label: str        # 種別の略称（short_name、無ければ name）
    destination: str
    remarks: str           # departure_remarks

@dataclass(frozen=True)
class DepartureView:
    direction: str         # 方面名（Direction.label）
    day_type: str          # DAY_TYPE_LABELS の値
    clock: str             # now の "H:MM:SS"（オフセットは足さない）
    offset: str | None     # "+10分"。オフセットが 0 なら None
    rows: list[DepartureRow]   # 0〜count 件
    message: str | None    # 電車が無ければ END_OF_SERVICE、それ以外は None

def departure_time(train: Train) -> str: ...        # "07:43" → "7:43"、"00:05" → "0:05"
def departure_remarks(timetable: Timetable, train: Train) -> str: ...
    # 注記の中の種別名をデータの short_name に置き換え（名前の長い種別から順に）、
    # query.format_remarks と同じく「 / 」で連結して当駅始発を最後に加える
def format_clock(now: datetime) -> str: ...          # "7:40:15"
def format_offset(offset_minutes: int) -> str | None: ...   # 10 → "+10分"、0 → None

def build_departures(timetable: Timetable, direction_id: str, now: datetime, count: int,
                     offset_minutes: int = 0) -> DepartureView: ...
    # next_trains(timetable, direction_id, now + offset_minutes 分, count) の結果から作る。
    # 運行日と平日・土休日も「now + offset_minutes 分」で決まる。clock は now のまま
```


## `holidays.py` — 祝日と休日の暦

```python
def vernal_equinox_day(year: int) -> int: ...
    # 春分の日（3月の日）: int(20.8431 + 0.242194 * (year - 1980) - (year - 1980) // 4)
def autumnal_equinox_day(year: int) -> int: ...
    # 秋分の日（9月の日）: int(23.2488 + 0.242194 * (year - 1980) - (year - 1980) // 4)

def national_holidays(year: int) -> dict[date, str]: ...
    # その年の国民の祝日を {日付: 名前} で返す（functools.lru_cache で年ごとにキャッシュ）
def is_national_holiday(d: date) -> bool: ...

@dataclass(frozen=True)
class HolidayCalendar:     # データの holiday_calendar。土日以外で土休日ダイヤになる日
    national_holidays: bool = True                              # 国民の祝日を含めるか
    periods: tuple[tuple[MonthDay, MonthDay], ...] = ()         # 毎年くり返す期間 ((月, 日), (月, 日))。両端を含み、年をまたいでもよい
    dates: frozenset[date] = frozenset()                        # その年だけの日

    def in_periods(self, d: date) -> bool: ...
    def is_holiday(self, d: date) -> bool: ...   # periods・dates・（national_holidays なら）祝日のどれかに当たる
```

- 年末年始などの事業者ごとの決まりはツール側に持たない。既定値（`HolidayCalendar()`）は祝日だけを含む。

`national_holidays` の計算手順（現行の祝日法。2022 年以降の正しさを保証し、過去の特例は扱わない）:

1. 基本の祝日を並べる。
   - 日付固定: 元日 1/1、建国記念の日 2/11、天皇誕生日 2/23、昭和の日 4/29、憲法記念日 5/3、みどりの日 5/4、こどもの日 5/5、山の日 8/11、文化の日 11/3、勤労感謝の日 11/23
   - 第 n 月曜日: 成人の日（1 月第 2）、海の日（7 月第 3）、敬老の日（9 月第 3）、スポーツの日（10 月第 2）
   - 春分の日・秋分の日（上の計算式。1980〜2099 年で有効）
2. 国民の休日: 前日と翌日がともに 1. の祝日で、自身は 1. の祝日でない日を「国民の休日」として加える。
3. 振替休日: 1. の祝日が日曜日のとき、その日以降で最初の、1.・2. のどちらでもない日を「振替休日」として加える。

## テスト方針（`tests/core/`）

- 実際の時刻表データ（`data/timetable_default.json`）はリポジトリに含めないため、テストでは使わない。架空の小さな時刻表 `tests/data/sample_timetable.json` を、`tests/sample.py` の `load_sample()` で読み込んで使う。
  - サンプルには、要求仕様の使用例と同じ場面（朝の 5 本、発車時刻ちょうど、残りが 5 本未満、終電後と 04:00、祝日、0 時台の前日扱い）と、データで定義する項目（略称・色・定義の無い種別・当駅始発・注記・休日の暦・配色の一部・`short_name` の省略・電車の無い方面）をすべて入れる。
- `test_data.py`
  - サンプルを読み込み、駅名・方面の順と `label`・本数・電車の各項目が一致すること
  - `destinations()` が本数の多い順（同数なら先に出てきた順）に返すこと、電車の無い方面では空になること
  - `train_types` が定義の順＋定義の無い種別の順になること、`holiday_calendar`・`board_colors` が読めること
  - 存在しないファイル・壊れた JSON・キーが欠けた JSON・型が違う JSON で `TimetableLoadError` になること
  - 任意の id・任意の数（例: 4）の方面を読めること、`label` が `short_name` を返し、省略時は `name` を返すこと
  - 方面の id が重複・空のとき `TimetableLoadError` になること
  - `board_colors` の省略時は空、形式の誤りで `TimetableLoadError` になること
  - 電車の `starts_here`・`notes` を省略できること、`notes` の空文字が除かれること、型の誤りで `TimetableLoadError` になること
  - 電車の `time` の形式の誤り（`7:00`、`24:00`、`07:60`、全角数字）や、`time` と `hour`・`minute` の不一致で `TimetableLoadError` になること
  - `hour`・`minute` が整数でない（小数・文字列・真偽値・`null`）、文字列の項目が文字列でない・必須の文字列が空の場合に `TimetableLoadError` になること、`short_name` の `null`・`""` と省略できる項目の `null` が省略と同じになること
  - BOM 付きの UTF-8 のファイルを読めること
  - 省略できる項目すべてで `null` が省略と同じになること、上位の省略可の項目に `false` を書くとエラーになること
  - 配列・オブジェクトであるべき項目に違う型を書くと、日本語のメッセージ（「〜は配列で」「〜はオブジェクトで」）になること
  - エラーのメッセージに、方面の `id`・平日／土休日・何本目・時刻、種別や期間の何番目かが含まれること
  - `holiday_calendar` の省略時は既定値、日付の形式の誤り・存在しない日付・知らない項目名（`period` など）で `TimetableLoadError` になること
  - `train_types` を省略できること、色の形式誤り・名前の重複で `TimetableLoadError` になること
- `test_clock.py`
  - `parse_time`: 正常（`07:30`、`7:30`、`00:00`、`23:59`、前後の空白）と異常（`24:00`、`07:60`、`7:3a`、空文字など）
  - `service_minutes`: `03:59` が `04:00` より後、`00:05` が `23:59` より後
  - `service_date`: 03:59 は前日、04:00 は当日
  - `timetable_day_type`: 平日・土日・祝日・振替休日、年末年始の期間を持つ `HolidayCalendar` を渡した場合
  - `parse_now`: 正常（秒の有無、前後の空白）と異常（形式の誤り、存在しない日時）
  - `parse_offset`: 正常（`0`・`10`・`120`・前後の空白）と異常（`-5`・`121`・`1.5`・`abc`・全角数字・`+10`・空文字）
- `test_query.py`（サンプルを使う）
  - `search`: 行先・方面・種別（定義の無い種別を含む）・当駅始発のみの絞り込みがそれぞれ効くこと、該当なしで空になること
  - `search`: 範囲の両端を含むこと、日付をまたげること、終了が開始より前・時刻の形式の誤りで `CriteriaError`、1 日全体で全本数が返ること
  - `format_remarks`: 備考なし、注記のみ、複数の注記＋当駅始発（当駅始発が最後）、当駅始発のみ
  - `next_trains`: 発車標の使用例と同じ場面、発車時刻ちょうど（7:43:00 に 7:43 発を含まず、7:42:59 には含む）、終電後、04:00〜始発前、電車の無い方面は `finished`
- `test_departures.py`（サンプルを使う）
  - `departure_time`・`departure_remarks`（データの略称での置き換え、名前の長い種別から、当駅始発は置き換えない）・`format_clock`・`format_offset`
  - `build_departures`: 方面名・ダイヤ・時刻・行の内容、`count` 本まで・残りが少ないとき、終電後と電車の無い方面のメッセージ、`offset_minutes`（時計は now のまま、電車・運行日・ダイヤは now＋分で決まる、「+10分」の表示）
- `test_holidays.py`
  - 2026 年の祝日がすべて一致すること（振替休日 5/6、国民の休日 9/22 を含む 18 日）
  - 2027 年の春分の日 3/21（日）と振替休日 3/22、ハッピーマンデー（成人の日 1/11 など）
  - 2025 年・2028 年の春分・秋分の日
  - `HolidayCalendar`: 年をまたぐ期間（12/29 は False、12/30〜1/3 は True、1/4 は False）、年内の期間、単発の日付、祝日を含めない設定、期間の無い既定値
