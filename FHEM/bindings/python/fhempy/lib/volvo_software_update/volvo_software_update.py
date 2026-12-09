import asyncio
import functools
import re
from datetime import datetime

import aiohttp
from bs4 import BeautifulSoup

from .. import fhem, generic, utils


class volvo_software_update(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        attr_config = {
            "interval": {
                "default": 1800,
                "format": "int",
                "help": "Change interval, default is 1800s.",
            }
        }
        await self.set_attr_config(attr_config)

        if len(args) != 4:
            return "Usage: define my_volvo_update fhempy volvo_software_update URL"

        self.update_url = args[3]

        self.create_async_task(self.update_loop, restart=True)

    async def update_loop(self):
        while True:
            # aiohttp get
            headers = {
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9",
                "accept-language": "en-AT,en;q=0.9,de-AT;q=0.8,de;q=0.7,en-GB;q=0.6,en-US;q=0.5",
                "authority": "www.volvocars.at",
                "sec-ch-ua": '"Not?A_Brand";v="8", "Chromium";v="108", "Google Chrome";v="108"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Chrome OS"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "same-origin",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "User-Agent": "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
            }
            try:
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get(self.update_url) as resp:
                        if resp.status == 200:
                            await self.handle_response(await resp.text())
                            self._errors.success()
                        else:
                            await fhem.readingsSingleUpdate(
                                self.hash,
                                "state",
                                f"failed: HTTP error {resp.status}",
                                1,
                            )
                            self._errors.failed(
                                f"Failed to fetch {self.update_url}, "
                                f"failed with status {resp.status}"
                            )
            except Exception:
                self._errors.failed("Failed to update")
            await asyncio.sleep(self._attr_interval)

    async def handle_response(self, response):
        # parsing the page takes ~0.6s on a Raspberry Pi, not in the event loop
        found = await utils.run_blocking(functools.partial(parse_release, response))
        if found is None:
            return
        notes, release_text = found
        release_numbers = re.findall("\\d+\\.\\d+", release_text)
        if len(release_numbers) > 0:
            release_number = release_numbers[0]
            state_text = "Version "
        else:
            release_number = release_text
            state_text = ""

        updated = (
            await fhem.ReadingsVal(self.hash["NAME"], "latest_release", "")
            != release_number
        )
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "latest_release_notes", f"<html>{notes}</html>"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "latest_release", release_number
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "state", f"{state_text}{release_number}"
            )
            if updated:
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, "latest_update", datetime.now()
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)


def parse_release(response):
    """(release notes HTML, headline) of the first section with a headline,
    None if there is none"""
    soup = BeautifulSoup(response, "html.parser")
    for entry in soup.find_all("section"):
        headline = entry.find("h2")
        if headline:
            return str(entry), headline.text
    return None
