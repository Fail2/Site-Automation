
import re
from datetime import date, datetime

from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class HomePage:
    def __init__(self, page: Page) -> None:
        self.page = page

        self.location_input = page.get_by_placeholder("Enter a location", exact=True)

        self.location_suggestions = page.locator(
            ".pac-item.pac-location > .auto-content:visible"
        )

        self.date_input = page.locator("#datepicker")

        self.datepicker = page.locator("#datepicker-js-date-picker")

        self.available_dates = self.datepicker.locator(
            'td[daytype="visibleMonth"][aria-disabled="false"]:visible'
        )

        self.visible_dates = self.datepicker.locator(
            'td[daytype="visibleMonth"][aria-label]:visible'
        )

        self.next_month_button = self.datepicker.get_by_role(
            "button",
            name="Move forward to switch to the next month",
            exact=True,
        )

        self.confirm_date_button = self.datepicker.get_by_role(
            "button",
            name="Submit the form",
            exact=True,
        )

        self.guest_input = page.locator("#guestInput")

        self.guest_container = page.locator(".auto-guest-content.active")

        self.increase_guest_button = self.guest_container.locator(".increase-btn")

        self.save_guest_button = self.guest_container.locator(".guests-save-btn")

        self.search_button = page.get_by_role("button", name="Search", exact=True)

    async def search_location(self, keyword: str) -> None:
        await self.page.wait_for_timeout(1000)
        await self.location_input.click()
        await self.location_input.fill(keyword)

    async def get_location_suggestions(self) -> list[Locator]:
        try:
            await self.location_suggestions.first.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return []

        return await self.location_suggestions.all()

    async def get_selected_location(self) -> str:
        return (await self.location_input.input_value()).strip()

    async def click_location_suggestion(self, text: str) -> None:
        """Click the visible geographical suggestion by exact text, not list index."""
        await self.location_suggestions.and_(
            self.page.get_by_text(text, exact=True)
        ).click()

    async def open_calendar(self) -> None:
        """Open the datepicker and wait until it becomes visible."""

        await self.date_input.click()
        await self.datepicker.wait_for(state="visible")


    async def get_available_dates(self) -> list[Locator]:
        """Return all visible and selectable calendar dates."""

        try:
            await self.available_dates.first.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return []

        return await self.available_dates.all()


    async def get_date_value(self, element: Locator) -> date:
        """Extract the full date from a calendar element's aria-label."""

        label = await element.get_attribute("aria-label")

        match = re.search(r"[A-Za-z]{3} \d{2}, \d{4}", label or "")

        if not match:
            raise ValueError(f"Invalid calendar date label: {label}")

        return datetime.strptime(match.group(), "%b %d, %Y").date()


    async def select_dates(
        self,
        check_in_element: Locator,
        check_out: date,
    ) -> None:
        """Select the range, briefly displaying check-in before choosing check-out."""

        last_displayed_date = await self.get_date_value(
            self.visible_dates.last
        )

        await check_in_element.click()
        await self.page.wait_for_timeout(1000)

        if check_out > last_displayed_date:
            await self.next_month_button.click()

        await self.datepicker.get_by_role(
            "button",
            name=f"Choose {check_out:%b %d, %Y} as your check-out date",
            exact=True,
        ).click()


    async def confirm_dates(self) -> None:
        """Confirm the selected date range."""

        await self.confirm_date_button.click()
        await self.datepicker.wait_for(state="hidden")


    async def get_selected_dates(self) -> tuple[str, str]:
        """Extract confirmed check-in and check-out from the date input."""

        date_range = await self.date_input.input_value()

        parts = date_range.split(" - ")
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError(f"Invalid confirmed date range: {date_range!r}")
        check_in, check_out = parts

        return check_in.strip(), check_out.strip()

    async def open_guest_selector(self) -> None:
        """Open the guest selector and wait until it becomes visible."""

        await self.guest_input.click()
        await self.guest_container.wait_for(state="visible")

    async def select_guests(self, tap_count: int) -> None:
        """Increase the guest count and save the selection."""

        for _ in range(tap_count):
            await self.increase_guest_button.click()

        await self.save_guest_button.click()
        await self.guest_container.wait_for(state="hidden")

    async def get_guest_count(self) -> int:
        """Extract the guest count from the guest input value."""

        guest_value = await self.guest_input.input_value()

        return int(guest_value.split()[0])

    async def click_search(self) -> None:
        """Submit the property search."""

        await self.search_button.click()
