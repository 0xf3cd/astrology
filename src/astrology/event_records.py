"""Provider records, result validation and UTC display shared by exact-event queries.

精确事件查询共用的事件模型记录、结果校验及 UTC 显示。
"""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeVar, cast

from astrology._validation import finite_number, nonempty_text
from astrology.birth import _normalize_utc
from astrology.objects import AstronomicalObject, _is_astronomical_object

if TYPE_CHECKING:
  from astrology.moving_events import MovingAspectHit
  from astrology.transits import TransitHit

_Member = TypeVar("_Member")


def event_utc(hit: TransitHit | MovingAspectHit) -> datetime.datetime:
  """Read an exact event's TT as an aware UTC datetime, without a location or chart.

  Accepts TransitHit (including returns) and MovingAspectHit. Conversion lazily
  initializes upstream time conversion, without searching or calculating houses.
  The hit and its raw TT are unchanged.

  Pre-1972 UT1 substitutes and conversion/range failures raise EventDisplayError
  with the source TT. Conversion/range failures also retain the upstream message
  and chained cause. Native CelestialError propagates unchanged.
  Python datetime cannot represent a leap second: near leap boundaries display
  can repeat a second, enter the next day/year or reverse order. Membership,
  ordering and classification continue to use hit.jde_tt.

  将精确事件的 TT 读为带时区的 UTC datetime，无需地点或建盘。
  接受 TransitHit（包括返照）和 MovingAspectHit；仅延迟初始化上游时刻转换，
  不搜索事件或计算宫位，命中及其原始 TT 不变。

  1972 年前的 UT1 替代值及转换或范围失败抛 EventDisplayError，保留源 TT；
  转换或范围失败还保留上游错误文本和异常因果链。原生 CelestialError 原样传播。
  Python datetime 无法表示闰秒：闰秒边界的显示值可能重复
  一秒、进入次日或次年，或逆转顺序。区间归属、排序和分类仍使用 hit.jde_tt。
  """
  from astrology.moving_events import MovingAspectHit
  from astrology.transits import TransitHit

  if type(hit) not in (TransitHit, MovingAspectHit):
    raise TypeError("hit must be a TransitHit or MovingAspectHit")
  from astrology.celestial import event_utc as convert_tt

  return convert_tt(hit.jde_tt)


class EventDisplayError(ValueError):
  """A retained event TT cannot be represented as ordinary display UTC.

  The source-event TT and conversion operation are retained. Conversion failures also
  retain the exact upstream message and chained cause.
  Native computation failures propagate unchanged instead of becoming this error.

  保留事件的 TT 无法表示为普通显示 UTC。保留源事件 TT 和转换操作；
  转换失败时还保留上游原始错误文本及异常因果链。
  原生计算失败直接向外抛出，不改写为本错误。
  """

  def __init__(
    self,
    message: str,
    *,
    jde_tt: float,
    operation: str = "jde_to_utc",
    upstream_message: str | None = None,
  ) -> None:
    super().__init__(message)
    self.jde_tt = jde_tt
    self.operation = operation
    self.upstream_message = upstream_message


@dataclass(frozen=True, slots=True)
class TransitSource:
  """One moving object's effective model and bounded event window.

  Bounds and maximum span are in JDE(TT) and TT days. Descriptions are copied from
  the upstream; these implementation windows are not astronomical accuracy bounds.

  一个移动对象实际使用的模型及有界事件求值窗口。端点为 JDE(TT)，最长区间以 TT 日计。
  说明文字复制自上游；实现求值窗口不是天文精度界。
  """

  moving_object: AstronomicalObject
  model_kind: str
  model_identity: int
  model_description: str
  domain_start_jde_tt: float
  domain_end_jde_tt: float
  maximum_span_tt_days: float
  capability_description: str

  def __post_init__(self) -> None:
    if not _is_astronomical_object(self.moving_object):
      raise TypeError("moving_object must be a Body or LunarNode")
    if type(self.model_kind) is not str or self.model_kind != "position_source":
      raise ValueError("model_kind must be position_source")
    if type(self.model_identity) is not int or self.model_identity <= 0:
      raise ValueError("model_identity must be a positive integer")
    nonempty_text(self.model_description, "model_description")
    nonempty_text(self.capability_description, "capability_description")
    for name in ("domain_start_jde_tt", "domain_end_jde_tt", "maximum_span_tt_days"):
      object.__setattr__(self, name, finite_number(getattr(self, name), name))
    if self.domain_start_jde_tt >= self.domain_end_jde_tt or self.maximum_span_tt_days <= 0:
      raise ValueError("Event domain and maximum span must be nonempty and positive")


def _event_interval(
  start_utc: datetime.datetime,
  end_utc: datetime.datetime,
  start_jde_tt: float,
  end_jde_tt: float,
) -> tuple[datetime.datetime, datetime.datetime, float, float]:
  start = _normalize_utc(start_utc, "start_utc")
  end = _normalize_utc(end_utc, "end_utc")
  if start >= end:
    raise ValueError("UTC interval must be nonempty and increasing")

  start_tt = finite_number(start_jde_tt, "start_jde_tt")
  end_tt = finite_number(end_jde_tt, "end_jde_tt")
  if start_tt >= end_tt:
    raise ValueError("TT interval must be nonempty and increasing")
  return start, end, start_tt, end_tt


def _event_members(values: object, name: str, member_type: type[_Member]) -> tuple[_Member, ...]:
  if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
    raise TypeError(f"{name} must be a sequence")
  members = tuple(values)
  if any(type(member) is not member_type for member in members):
    raise TypeError(f"{name} must contain only {member_type.__name__} values")
  return cast("tuple[_Member, ...]", members)


def _require_source_windows(
  sources: tuple[TransitSource, ...], start_jde_tt: float, end_jde_tt: float
) -> None:
  for source in sources:
    if not source.domain_start_jde_tt <= start_jde_tt < end_jde_tt <= source.domain_end_jde_tt:
      raise ValueError("TT interval leaves a retained event-source domain")
    if end_jde_tt - start_jde_tt > source.maximum_span_tt_days:
      raise ValueError("TT interval exceeds a retained event-source span")


def _require_event_versions(celestial_version: str, astrology_version: str) -> None:
  nonempty_text(celestial_version, "celestial_version")
  nonempty_text(astrology_version, "astrology_version")
