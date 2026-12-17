"""Event scans and refinement used by the reference recipes.

参考数据生成程序共用的事件扫描与求根。
"""

import hashlib
from collections.abc import Callable
from pathlib import Path


def recipe_sha256() -> str:
  return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def bisect(
  function: Callable[[float], float], left: float, right: float, *, strict: bool = False
) -> float:
  """Refine a fixed-level bracket (60 steps) or a strict moving-pair bracket (80).

  Strict mode rejects a nonnegative endpoint product and returns exact
  midpoint roots immediately. In fixed-level mode, a zero product of the
  left and midpoint values selects the left half.

  细化固定黄经求根区间（最多 60 次）或移动配对的严格变号区间（最多 80 次）。

  严格模式拒绝端点函数值乘积非负的区间，并在中点恰为根时立即返回。固定黄经
  模式下，左端与中点的函数值乘积为零时选左半区间。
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


def scan_fixed_crossings(
  position: Callable[[float], tuple[float, float]],
  level: float,
  start: float,
  end: float,
  record_crossing: Callable[[float, float, float], None],
) -> None:
  """Call `record_crossing` with each crossing and its scan endpoints in TT.

  对每次固定黄经穿越调用 `record_crossing`，传入穿越时刻及扫描区间的两个端点，时标均为 TT。
  """

  def deviation(instant: float) -> float:
    return (position(instant)[0] - level + 180) % 360 - 180

  left = start
  while left < end:
    right = min(left + 0.0625, end)
    first, last = deviation(left), deviation(right)
    if first * last < 0 and abs(first - last) < 180:
      record_crossing(bisect(deviation, left, right), left, right)
    left = right
