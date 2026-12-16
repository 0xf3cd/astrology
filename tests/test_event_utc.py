"""Common exact-event UTC reader. 精确事件共用的 UTC 读取入口。"""

from dataclasses import fields
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

import astrology
from astrology import (
  Body,
  MajorAspect,
  MovingAspectEvents,
  MovingAspectHit,
  RelativeDirection,
  TransitDirection,
  TransitHit,
  TransitSource,
  event_utc,
  format_moving_events,
  load_catalog,
)


def _hit(moving_pair: bool) -> TransitHit | MovingAspectHit:
  if moving_pair:
    return MovingAspectHit(
      Body.SUN,
      Body.MOON,
      MajorAspect.CONJUNCTION,
      0,
      2460392.2373059206,
      10,
      10,
      1,
      2,
      0,
      RelativeDirection.INCREASING,
    )
  return TransitHit(
    Body.SUN,
    Body.SUN,
    MajorAspect.CONJUNCTION,
    0,
    10,
    2460392.2373059206,
    10,
    1,
    TransitDirection.INCREASING,
  )


@pytest.mark.parametrize("moving_pair", (False, True))
def test_event_utc_accepts_both_exact_hit_families(moving_pair: bool) -> None:
  hit = _hit(moving_pair)
  assert event_utc(hit) == datetime(2024, 3, 22, 17, 40, 34, 47537, tzinfo=UTC)
  assert hit.jde_tt == 2460392.2373059206


@pytest.mark.parametrize("moving_pair", (False, True))
def test_both_families_use_the_same_adapter(
  moving_pair: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
  import astrology.celestial as adapter

  calls: list[float] = []

  def convert(jde_tt: float) -> datetime:
    calls.append(jde_tt)
    return datetime(2024, 1, 1, tzinfo=UTC)

  monkeypatch.setattr(adapter, "event_utc", convert)
  hit = _hit(moving_pair)
  assert event_utc(hit) == datetime(2024, 1, 1, tzinfo=UTC)
  assert calls == [hit.jde_tt]


@pytest.mark.parametrize("value", (None, True, "hit", 2460392, SimpleNamespace(jde_tt=2460392)))
def test_common_reader_rejects_non_hits(value: object) -> None:
  with pytest.raises(TypeError, match="TransitHit or MovingAspectHit"):
    event_utc(value)  # type: ignore[arg-type]


@pytest.mark.parametrize("moving_pair", (False, True))
def test_common_reader_rejects_hit_subclasses(moving_pair: bool) -> None:
  hit = _hit(moving_pair)
  subclass = type("HitSubclass", (type(hit),), {})
  derived = subclass(**{field.name: getattr(hit, field.name) for field in fields(hit)})
  with pytest.raises(TypeError, match="TransitHit or MovingAspectHit"):
    event_utc(derived)


def test_unpublished_old_readers_are_removed() -> None:
  from astrology import moving_events, transits

  for owner in (astrology, transits, moving_events):
    assert not hasattr(owner, "transit_hit_utc")
    assert not hasattr(owner, "moving_hit_utc")
  assert {"transit_hit_utc", "moving_hit_utc"}.isdisjoint(astrology.__all__)
  assert "event_utc" in astrology.__all__


@pytest.mark.parametrize("direction", (RelativeDirection.INCREASING, RelativeDirection.DECREASING))
@pytest.mark.parametrize("language", ("en", "zh-CN"))
def test_opposition_direction_names_longitude_difference(
  direction: RelativeDirection, language: str
) -> None:
  rate = 2 if direction is RelativeDirection.INCREASING else 0
  hit = MovingAspectHit(
    Body.SUN,
    Body.MOON,
    MajorAspect.OPPOSITION,
    180,
    2460392.2373059206,
    10,
    190,
    1,
    rate,
    180,
    direction,
  )
  sources = tuple(
    TransitSource(body, "position_source", 1, "synthetic", 2400000, 2500000, 3660, "window")
    for body in (Body.SUN, Body.MOON)
  )
  result = MovingAspectEvents(
    datetime(2024, 3, 1, tzinfo=UTC),
    datetime(2024, 6, 1, tzinfo=UTC),
    2460370.5,
    2460462.5,
    ((Body.SUN, Body.MOON),),
    (MajorAspect.OPPOSITION,),
    sources,
    (hit,),
    "synthetic",
    "synthetic",
  )
  text = format_moving_events(result, load_catalog(), language=language)  # type: ignore[arg-type]
  if language == "en":
    assert f"difference {direction.value}" in text
    assert "separation increasing" not in text and "separation decreasing" not in text
  else:
    assert ("黄经差增大" if rate == 2 else "黄经差减小") in text
    assert "角距增大" not in text and "角距减小" not in text
  assert hit.separation_deg == 180
