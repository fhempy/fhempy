"""Rows of the statistics."""

from enum import IntEnum
from typing import Any

StatisticData = dict[str, Any]
StatisticMetaData = dict[str, Any]


class StatisticMeanType(IntEnum):
    """How the mean value is calculated."""

    NONE = 0
    ARITHMETIC = 1
    CIRCULAR = 2
