import asyncio
import datetime

from tibber import Tibber
from tibber.exceptions import InvalidLoginError

from .. import fhem, generic, utils


class tibber(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self.tibber_connection = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors.track_connection(hash)

        attr_config = {
            "interval": {
                "default": 3600,
                "format": "int",
                "help": "Change interval, default is 3600s.",
            }
        }
        await self.set_attr_config(attr_config)

        if len(args) != 4:
            return "Usage: define mytibber fhempy tibber TOKEN"

        self.token = args[3]

        self.create_async_task(self.setup_connection())

    async def setup_connection(self):
        while True:
            try:
                home = await self._connect()
            except InvalidLoginError:
                self.logger.error(
                    "Tibber login failed: invalid token, please check the token "
                    "on https://developer.tibber.com and define the device again"
                )
                await fhem.readingsSingleUpdate(self.hash, "state", "invalid token", 1)
                return
            except Exception as ex:
                self._errors.failed(
                    "Failed to connect to Tibber, retrying in the background",
                    key="connect",
                )
                await fhem.readingsSingleUpdate(
                    self.hash, "state", f"connection failed: {ex}", 1
                )
                await self._errors.wait(60, key="connect")
                continue
            self._errors.success(key="connect")
            if home is not None:
                break
            self.logger.warning(
                "No home with an active Tibber subscription found for this "
                f"account, retry in {self._attr_interval}s"
            )
            await fhem.readingsSingleUpdate(
                self.hash, "state", "no home with active subscription", 1
            )
            await asyncio.sleep(self._attr_interval)

        await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)
        await self.update_home_data(home)

    async def _connect(self):
        """Logs in and returns the first home with an active subscription or
        None if there is none."""
        if self.tibber_connection is not None:
            # previous failed attempt
            try:
                await self.tibber_connection.close_connection()
            except Exception:
                pass
        self.tibber_connection = Tibber(
            self.token,
            user_agent="fhempy",
            time_zone=datetime.datetime.now().astimezone().tzinfo,
        )
        await self.tibber_connection.update_info()
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "tibber_name", self.tibber_connection.name, 1
        )
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "tibber_userid", self.tibber_connection.user_id, 1
        )
        homes = self.tibber_connection.get_homes()
        if not homes:
            return None
        home = homes[0]
        await home.update_info()
        return home

    def _rt_callback(self, pkg):
        data = pkg.get("data")
        if data is None:
            return
        self.create_async_task(self.update_rt_data(data.get("liveMeasurement")))

    @staticmethod
    def _hourly_prices(home):
        """
        Returns the prices of today and tomorrow as hourly averages.

        Tibber provides quarter-hourly prices, the readings are based on hourly prices.
        The returned dict maps the ISO timestamp of each hour to its average price.
        """
        hourly = {}
        for starts_at, price in home.price_total.items():
            hour = datetime.datetime.fromisoformat(starts_at).replace(
                minute=0, second=0, microsecond=0
            )
            hourly.setdefault(hour.isoformat(), []).append(price)
        return {
            starts_at: round(sum(prices) / len(prices), 4)
            for starts_at, prices in hourly.items()
        }

    async def update_rt_data(self, data):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for name in data:
                await fhem.readingsBulkUpdate(self.hash, "rt_" + name, data[name])
            # additional total consumption / production reading
            if data.get("power") is not None and data.get("powerProduction") is not None:
                await fhem.readingsBulkUpdate(
                    self.hash, "rt_powerNet", data["power"] - data["powerProduction"]
                )
            self._errors.success(key="realtime")
        except Exception:
            self._errors.failed("Failed to update realtime readings", key="realtime")
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_home_data(self, home):
        if home.has_real_time_consumption:
            await home.rt_subscribe(self._rt_callback)

        self.create_async_task(self.update_current_price_data())
        self.create_async_task(self.update_prices_forPeriods())

        while True:
            try:
                await home.fetch_consumption_data()
                await home.update_info()
            except Exception:
                self._errors.failed(
                    "Failed to update data from tibber, retrying in the background",
                    key="consumption",
                )
                await self._errors.wait(60, key="consumption")
                continue
            self._errors.success(key="consumption")

            await fhem.readingsBeginUpdate(self.hash)
            try:
                for i, (timestamp, value) in enumerate(
                    self._hourly_prices(home).items()
                ):
                    # Extracting date and time
                    date, time = timestamp.split('T')
                    time = time.split('+')[0]  # Removing timezone offset
                    hour = time.split(':')[0].lstrip('0')  # Removing leading zero from hour

                    # Determining whether it's today or tomorrow
                    day_key = 'today' if i < 24 else 'tomorrow'

                    # Creating the new key in the desired format
                    new_key = f'{day_key}_{hour.zfill(2)}00'

                    # Assigning the value to the new key in the new dictionary
                    await fhem.readingsBulkUpdate(self.hash, new_key, value)

                await fhem.readingsBulkUpdate(self.hash, "address", home.address1)
                await fhem.readingsBulkUpdate(
                    self.hash, "has_active_subscription", home.has_active_subscription
                )
                await fhem.readingsBulkUpdate(
                    self.hash, "has_production", home.has_production
                )
                await fhem.readingsBulkUpdate(
                    self.hash,
                    "has_real_time_consumption",
                    home.has_real_time_consumption,
                )
                await fhem.readingsBulkUpdate(self.hash, "home_id", home.home_id)
                await fhem.readingsBulkUpdate(self.hash, "month_cons", home.month_cons)
                await fhem.readingsBulkUpdate(self.hash, "month_cost", home.month_cost)
                await fhem.readingsBulkUpdate(self.hash, "home_name", home.name)
                await fhem.readingsBulkUpdate(self.hash, "peak_hour", home.peak_hour)

                
            except Exception:
                self._errors.failed("Failed to update readings", key="consumption_readings")
            else:
                self._errors.success(key="consumption_readings")
            await fhem.readingsEndUpdate(self.hash, 1)
            
            await asyncio.sleep(self._attr_interval)

    async def update_current_price_data(self):
            """
            Updates the current price data from Tibber API and updates the readings in FHEM.

            This method retrieves the current price information from the Tibber API and updates the corresponding readings
            in FHEM. It continuously fetches the latest price data and updates the readings every new hour.

            Raises:
                Exception: If there is an error updating the data from Tibber API or updating the readings in FHEM.

            """
            home = self.tibber_connection.get_homes()[0]
            
            while True:
                try:
                    await home.update_info()
                except Exception:
                    self._errors.failed(
                        "Failed to update data from tibber, retrying in the background",
                        key="price",
                    )
                    await self._errors.wait(60, key="price")
                    continue
                self._errors.success(key="price")

                await fhem.readingsBeginUpdate(self.hash)
                try:
                    #  price information incl price rank
                    price, time, rank = home.current_price_data()
                    current_price_info = home.info["viewer"]["home"][
                        "currentSubscription"
                    ]["priceInfo"]["current"]

                    # price info
                    await fhem.readingsBulkUpdate(
                        self.hash, "current_price_energy", current_price_info["energy"]
                    )
                    await fhem.readingsBulkUpdate(
                        self.hash, "current_price_tax", current_price_info["tax"]
                    )
                    await fhem.readingsBulkUpdate(
                        self.hash, "current_price_total", current_price_info["total"]
                    )
                    await fhem.readingsBulkUpdate(
                        self.hash,
                        "current_price_startsat",
                        current_price_info["startsAt"],
                    )
                    await fhem.readingsBulkUpdate(
                        self.hash, "current_price_level", current_price_info["level"]
                    )
                    await fhem.readingsBulkUpdate(
                        self.hash, "current_price_rank", rank
                    )

                
                except Exception:
                    self._errors.failed("Failed to update readings", key="price_readings")
                else:
                    self._errors.success(key="price_readings")
                await fhem.readingsEndUpdate(self.hash, 1)
                
                #  update readings every quarter hour to fetch new current_* data
                now = datetime.datetime.now()
                remaining_seconds = 900 - ((now.minute % 15) * 60 + now.second)
                await asyncio.sleep(remaining_seconds + 5)

    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self.tibber_connection:
            try:
                await self.tibber_connection.close_connection()
            except Exception:
                self.logger.exception("Failed to close Tibber connection")
    
    async def update_prices_forPeriods(self):
            """
            Updates the price information for different periods and stores the results in FHEM readings.

            This method retrieves the price information for different periods from the Tibber API and calculates
            the periods with the lowest and highest prices. It then updates the corresponding readings in FHEM.

            Raises:
                Exception: If there is an error updating the data from Tibber or updating the readings in FHEM.

            """
            home = self.tibber_connection.get_homes()[0]
            
            while True:
                try:
                    await home.update_info()
                except Exception:
                    self._errors.failed(
                        "Failed to update data from tibber, retrying in the background",
                        key="periods",
                    )
                    await self._errors.wait(60, key="periods")
                    continue
                self._errors.success(key="periods")

                await fhem.readingsBeginUpdate(self.hash)
                try:

                    hourly_prices = self._hourly_prices(home)
                    time_list = list(hourly_prices.keys())
                    price_list = list(hourly_prices.values())
                    now = datetime.datetime.now()

                    # find the index of the element with lowest price today
                    cheapest_price_idx_today = price_list.index(min(price_list[now.hour:24]))    

                    # find the index of the element with lowest price 
                    cheapest_price_idx_total = price_list.index(min(price_list[now.hour:]))

                    # find 3h window with lowest price
                    cheapest_price_3h_idx = min(range(now.hour, len(price_list) - 3), key=lambda i: sum(price_list[i:i+3]))
                    

                    #find 2h window with lowest price
                    cheapest_price_2h_idx = min(range(now.hour, len(price_list) - 2), key=lambda i: sum(price_list[i:i+2]))
                
                    # find the index of the element with highest price today
                    highest_price_idx_today = price_list.index(max(price_list[now.hour:24])) 

                    # find the index of the element with highest price 
                    highest_price_idx_total = price_list.index(max(price_list[now.hour:]))    

                    # find 3h window with highest price
                    highest_price_3h_idx = max(range(now.hour, len(price_list) - 3), key=lambda i: sum(price_list[i:i+3]))

                    #find 2h window with highest price
                    highest_price_2h = max(range(now.hour, len(price_list) - 2), key=lambda i: sum(price_list[i:i+2]))

                    # update readings

                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_today", price_list[cheapest_price_idx_today])
                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_total", price_list[cheapest_price_idx_total])
                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_today_startsAt", datetime.datetime.fromisoformat(time_list[cheapest_price_idx_today]))  
                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_total_startsAt", datetime.datetime.fromisoformat(time_list[cheapest_price_idx_total]))
                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_3h_window_startsAt", datetime.datetime.fromisoformat(time_list[cheapest_price_3h_idx]))
                    await fhem.readingsBulkUpdate(self.hash, "cheapest_price_2h_window_startsAt", datetime.datetime.fromisoformat(time_list[cheapest_price_2h_idx]))
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_today", price_list[highest_price_idx_today])
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_total", price_list[highest_price_idx_total])    
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_today_startsAt", datetime.datetime.fromisoformat(time_list[highest_price_idx_today]))
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_total_startsAt", datetime.datetime.fromisoformat(time_list[highest_price_idx_total]))
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_3h_window_startsAt", datetime.datetime.fromisoformat(time_list[highest_price_3h_idx]))
                    await fhem.readingsBulkUpdate(self.hash, "highest_price_2h_window_startsAt", datetime.datetime.fromisoformat(time_list[highest_price_2h]))


                
                except Exception:
                    self._errors.failed("Failed to update readings", key="periods_readings")
                else:
                    self._errors.success(key="periods_readings")
                
                await fhem.readingsEndUpdate(self.hash, 1)
                # get remaining seconds until next full hour
                now = datetime.datetime.now()
                remaining_seconds = 3600 - (now.minute * 60 + now.second)
                await asyncio.sleep(remaining_seconds+5)

