"""Statistics of Home Assistant's energy page, nothing is stored."""

from typing import Any

StatisticsRow = dict[str, Any]


def async_add_external_statistics(hass, metadata, statistics):
    """Not stored."""


def async_import_statistics(hass, metadata, statistics):
    """Not stored."""


def get_last_statistics(hass, number_of_stats, statistic_id, convert_units, types):
    return {}


def statistics_during_period(hass, start_time, end_time, statistic_ids, *args):
    return {}


async def async_list_statistic_ids(hass, statistic_ids=None, statistic_type=None):
    return []
