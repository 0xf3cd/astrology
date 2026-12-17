"""Event scans and refinement used by the reference recipes.

参考数据生成程序共用的事件扫描与求根。
"""

import hashlib
from collections.abc import Callable, Iterator
from pathlib import Path


def recipe_sha256() -> str:
  return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def bisect(
  function: Callable[[float], float], left: float, right: float, *, strict: bool = False
) -> float:
  """Refine a fixed-level or strict moving-pair bracket.

  细化固定黄经求根区间或移动配对的严格变号区间。
  """
  first = function(left)
  endpoint_product = first * function(right)
  if strict:
    if endpoint_product >= 0:
      raise ValueError("Expected a strict sign-changing bracket")
  elif endpoint_product > 0:
    raise ValueError("Reference root is not bracketed")

  for _ in range(80 if strict else 60):
    middle = (left + right) / 2
    if middle in (left, right):
      break
    value = function(middle)
    if strict:
      if value == 0:
        return middle
      root_in_left_half = value * first < 0
    else:
      root_in_left_half = first * value <= 0
    if root_in_left_half:
      right = middle
    else:
      left, first = middle, value
  return (left + right) / 2


def fixed_crossings(
  position: Callable[[float], tuple[float, float]], level: float, start: float, end: float
) -> Iterator[tuple[float, float, float]]:
  """Yield a fixed-longitude crossing and its scan bracket in TT.

  逐个给出固定黄经穿越及其扫描区间，时标为 TT。
  """

  def deviation(instant: float) -> float:
    return (position(instant)[0] - level + 180) % 360 - 180

  left = start
  while left < end:
    right = min(left + 0.0625, end)
    first, last = deviation(left), deviation(right)
    if first * last < 0 and abs(first - last) < 180:
      yield bisect(deviation, left, right), left, right
    left = right
