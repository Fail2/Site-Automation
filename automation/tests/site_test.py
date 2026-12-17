import asyncio
import random
import re
from datetime import date, timedelta

from django.conf import settings
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator, Page, expect

from automation.pages.home_page import HomePage
from automation.pages.property_details_page import PropertyDetailsPage
from automation.pages.refine_page import RefinePage
from automation.schemas import SearchData
from automation.services.browser import browser_page
from automation.services.validators import (
    CriticalCheckFailed,
    Validator,
)

LOCATION_KEYWORDS: list[str] = [
    "Dhaka",
    "Paris",
    "Dubai",
    "Bangkok",
    "Tokyo",
]

SITE_NAME = settings.SITE_NAME
BASE_URL = settings.BASE_URL


async def run() -> bool:
    """Run the search journey and return whether all recorded checks passed."""
    validator = Validator(site_name=SITE_NAME)
    current_url = BASE_URL

    try:
        async with browser_page() as page:
            response = await page.goto(
                BASE_URL,
                wait_until="load",
            )

            current_url = page.url
            status = response.status if response else None

            await validator.check(
                name="Home page HTTP status",
                url=current_url,
                passed=status == 200,
                expected=200,
                actual=status,
                critical=True,
            )

            title = await page.title()

            await validator.check(
                name="Home page title",
                url=current_url,
                passed=bool(title.strip()),
                expected="Non-empty page title",
                actual=title,
            )

            home = HomePage(page)

            # Validate homepage selections.
            selected_location = await validate_location(home, validator)

            check_in, check_out = await validate_dates(home, validator)

            guest_count = await validate_guests(home, validator)

            # Preserve search criteria before navigation.
            search_data = SearchData(
                location=selected_location,
                check_in=check_in,
                check_out=check_out,
                guests=guest_count,
            )

            # Submit the search.
            await home.click_search()

            # Pass the existing browser tab to RefinePage.
            refine = RefinePage(page)

            # Validate the refine page.
            await validate_url_parameters(refine, search_data, validator)
            await validate_refine_page(refine, validator)

            await validate_refine_filters(refine, search_data, validator)

            selected_tiles = await validate_tiles(refine, validator)

            for tile in selected_tiles:
                property_id = await tile.get_attribute("data-property_id") or "Unknown"

                await validate_tile_images(
                    refine=refine,
                    tile=tile,
                    property_id=property_id,
                    validator=validator,
                )

                await validate_tile_details(
                    refine=refine,
                    tile=tile,
                    property_id=property_id,
                    validator=validator,
                )
            # Record the successful checkpoint.
            if not validator.has_failures:
                await validator.check(
                    name="Well Done",
                    url=refine.page.url,
                    passed=True,
                    expected="All search validations passed",
                    actual="All search validations passed",
                    critical=False,
                )

    except CriticalCheckFailed:
        return False

    except PlaywrightError as error:
        await validator.check(
            name="Browser operation",
            url=current_url,
            passed=False,
            expected="Successful browser operation",
            actual=str(error),
        )
        return False

    return not validator.has_failures


async def validate_location(
    home: HomePage,
    validator: Validator,
) -> str:
    """Validate autocomplete suggestions and randomized location selection.

    Randomly selects a search keyword, retrieves available location
    suggestions, and selects one suggestion. The selected suggestion's
    text is compared with the actual location input value.

    Each validation result is immediately persisted to the database.

    Args:
        home: Home page object used for browser interactions.
        validator: Validator used to record assertion results.

    Returns:
        The successfully selected location name.

    Raises:
        CriticalCheckFailed: If location suggestions are unavailable
            or the selected location does not match the expected value.
    """
    keyword = random.choice(LOCATION_KEYWORDS)

    # Search and retrieve available location suggestions.
    suggestion_result: int | str

    try:
        await home.search_location(keyword)
        suggestions = await home.get_location_suggestions()
        suggestion_result = len(suggestions)

    except PlaywrightError as error:
        suggestions = []
        suggestion_result = str(error)

    # Assertion 1: Suggestion availability.
    await validator.check(
        name=f"Location suggestions for '{keyword}'",
        url=home.page.url,
        passed=bool(suggestions),
        expected="At least one visible location suggestion",
        actual=suggestion_result,
        critical=True,
    )

    # Randomly select one available location.
    selected_suggestion = random.choice(suggestions)

    expected_location = ""
    actual_location = ""
    selection_error: str | None = None

    try:
        # Capture the suggestion text before clicking.
        expected_location = (await selected_suggestion.inner_text()).strip()

        await home.click_location_suggestion(expected_location)

        # Wait for the location input to update.
        try:
            await expect(home.location_input).to_have_value(expected_location)
        except AssertionError:
            # Retrieve the actual value for failure reporting.
            pass

        actual_location = await home.get_selected_location()

    except PlaywrightError as error:
        selection_error = str(error)

    # Assertion 2: Selected location accuracy.
    await validator.check(
        name=f"Location selection for '{keyword}'",
        url=home.page.url,
        passed=(
            selection_error is None
            and bool(expected_location)
            and expected_location == actual_location
        ),
        expected=expected_location or "Non-empty location suggestion",
        actual=(selection_error if selection_error is not None else actual_location),
        critical=True,
    )

    return actual_location


async def validate_dates(
    home: HomePage,
    validator: Validator,
) -> tuple[date, date]:
    """Record calendar checks and stop on a failed interaction or date mismatch."""
    calendar_error = None
    try:
        await home.open_calendar()
    except PlaywrightError as error:
        calendar_error = str(error)

    await validator.check(
        name="Datepicker visibility",
        url=home.page.url,
        passed=calendar_error is None,
        expected="Visible",
        actual="Visible" if calendar_error is None else calendar_error,
        critical=True,
    )

    try:
        available_dates = await home.get_available_dates()
        availability = str(len(available_dates))
    except PlaywrightError as error:
        available_dates = []
        availability = str(error)

    await validator.check(
        name="Available calendar dates",
        url=home.page.url,
        passed=bool(available_dates),
        expected="At least one selectable date",
        actual=availability,
        critical=True,
    )

    check_in_element = random.choice(available_dates)
    step = "Read check-in date"
    expected = "A full date on the chosen calendar cell"
    try:
        check_in = await home.get_date_value(check_in_element)
        check_out = check_in + timedelta(days=2)
        expected = f"{check_in.isoformat()} to {check_out.isoformat()}"
        step = "Select date range"
        await home.select_dates(check_in_element, check_out)
        step = "Confirm date range"
        await home.confirm_dates()
        step = "Read confirmed date range"
        actual_check_in, actual_check_out = await home.get_selected_dates()
    except (PlaywrightError, ValueError) as error:
        await validator.check(
            name=step,
            url=home.page.url,
            passed=False,
            expected=expected,
            actual=str(error),
            critical=True,
        )

    await validator.check(
        name="Verify check-in date",
        url=home.page.url,
        passed=actual_check_in == check_in.strftime("%b %d"),
        expected=check_in.strftime("%b %d"),
        actual=actual_check_in,
        critical=True,
    )
    await validator.check(
        name="Verify check-out date",
        url=home.page.url,
        passed=actual_check_out == check_out.strftime("%b %d"),
        expected=check_out.strftime("%b %d"),
        actual=actual_check_out,
        critical=True,
    )
    return check_in, check_out


async def validate_guests(
    home: HomePage,
    validator: Validator,
) -> int:
    """Select a random guest count and validate the saved value."""

    default_guests = 2
    tap_count = random.randint(1, 10)
    expected_guests = default_guests + tap_count

    try:
        # Open the guest selector.
        await home.open_guest_selector()

        await validator.check(
            name="Guest selector visibility",
            url=home.page.url,
            passed=True,
            expected="Visible",
            actual="Visible",
            critical=True,
        )

        # Verify the default guest count.
        initial_guests = await home.get_guest_count()

        await validator.check(
            name="Default guest count",
            url=home.page.url,
            passed=initial_guests == default_guests,
            expected=str(default_guests),
            actual=str(initial_guests),
            critical=True,
        )

        # Increase the guest count and save.
        await home.select_guests(tap_count)

        # Retrieve the saved guest count.
        actual_guests = await home.get_guest_count()

        await validator.check(
            name="Selected guest count",
            url=home.page.url,
            passed=actual_guests == expected_guests,
            expected=str(expected_guests),
            actual=str(actual_guests),
            critical=True,
        )

    except (PlaywrightError, ValueError, IndexError) as error:
        await validator.check(
            name="Guest selection",
            url=home.page.url,
            passed=False,
            expected=str(expected_guests),
            actual=str(error),
            critical=True,
        )

    return expected_guests


async def validate_refine_page(
    refine: RefinePage,
    validator: Validator,
) -> None:
    """Record the observed layout and stop if it is not Refine."""
    try:
        layout = await refine.get_page_layout()
    except PlaywrightError as error:
        layout = str(error)

    await validator.check(
        name="Refine page layout",
        url=refine.page.url,
        passed=layout == "Refine",
        expected="Refine",
        actual=layout,
        critical=True,
    )


async def validate_url_parameters(
    refine: RefinePage,
    search_data: SearchData,
    validator: Validator,
) -> None:
    """Validate URL parameters against the original search criteria."""

    refine_url = f"{BASE_URL}refine"
    try:
        await refine.wait_for_refine_page(refine_url)
        landed = True
        observed = refine.page.url
    except PlaywrightError as error:
        landed = False
        observed = f"{refine.page.url}: {error}"

    await validator.check(
        name="Refine landing URL",
        url=refine.page.url,
        passed=landed,
        expected=refine_url,
        actual=observed,
        critical=True,
    )
    parameters = refine.get_url_parameters()

    expected_parameters = {
        "search": search_data.location,
        "dateStart": search_data.check_in.isoformat(),
        "dateEnd": search_data.check_out.isoformat(),
        "pax": str(search_data.guests),
    }

    for key, expected_value in expected_parameters.items():
        actual_value = parameters.get(key, "")

        await validator.check(
            name=f"Verify URL parameter: {key}",
            url=refine.page.url,
            passed=actual_value == expected_value,
            expected=expected_value,
            actual=actual_value,
            critical=True,
        )


async def validate_refine_filters(
    refine: RefinePage,
    search_data: SearchData,
    validator: Validator,
) -> None:
    """Check visible dates, guest count and heading in order, stopping on failure."""

    # Validate check-in and check-out dates.
    expected_check_in = search_data.check_in.strftime("%b %d")
    expected_check_out = search_data.check_out.strftime("%b %d")

    try:
        actual_check_in, actual_check_out = await refine.get_selected_dates()

    except (PlaywrightError, ValueError) as error:
        actual_check_in = str(error)
        actual_check_out = str(error)

    await validator.check(
        name="Verify displayed check-in date",
        url=refine.page.url,
        passed=actual_check_in == expected_check_in,
        expected=expected_check_in,
        actual=actual_check_in,
        critical=True,
    )

    await validator.check(
        name="Verify displayed check-out date",
        url=refine.page.url,
        passed=actual_check_out == expected_check_out,
        expected=expected_check_out,
        actual=actual_check_out,
        critical=True,
    )

    # Validate guest count.
    try:
        actual_guests = str(await refine.get_guest_count())

    except (PlaywrightError, ValueError, IndexError) as error:
        actual_guests = str(error)

    await validator.check(
        name="Verify displayed guest count",
        url=refine.page.url,
        passed=actual_guests == str(search_data.guests),
        expected=str(search_data.guests),
        actual=actual_guests,
        critical=True,
    )


async def validate_tiles(
    refine: RefinePage,
    validator: Validator,
) -> list[Locator]:
    """Validate tile availability and select three random cards."""

    is_visible, tile_cards = await refine.get_tile_cards()

    await validator.check(
        name="Tiles container visibility",
        url=refine.page.url,
        passed=is_visible,
        expected="Visible",
        actual="Visible" if is_visible else "Not visible",
        critical=True,
    )

    await validator.check(
        name="Property tile availability",
        url=refine.page.url,
        passed=len(tile_cards) >= 3,
        expected="At least 3 property tiles",
        actual=f"{len(tile_cards)} property tiles found",
        critical=True,
    )

    return random.sample(tile_cards, k=3)



async def validate_image(
    refine: RefinePage,
    image: Locator,
    image_number: int,
    property_id: str,
    validator: Validator,
) -> None:
    """Validate an image's HTTP status and ALT attribute."""
    try:
        image_url, alt_text = await refine.get_image_data(image)

    except PlaywrightError as error:
        await validator.check(
            name=f"{property_id} - Image {image_number} data extraction",
            url=refine.page.url,
            passed=False,
            expected="Successful image data extraction",
            actual=str(error),
        )
        return

    status: int | str = "Missing image source"

    if image_url:
        try:
            response = await refine.page.request.get(
                image_url,
                timeout=10000,
                fail_on_status_code=False,
            )

            status = response.status
            await response.dispose()

        except PlaywrightError as error:
            status = str(error)

    await validator.check(
        name=f"{property_id} - Image {image_number} HTTP status",
        url=image_url or refine.page.url,
        passed=status == 200,
        expected=200,
        actual=status,
    )

    await validator.check(
        name=f"{property_id} - Image {image_number} ALT attribute",
        url=image_url or refine.page.url,
        passed=bool(alt_text and alt_text.strip()),
        expected="Non-empty ALT attribute",
        actual=alt_text,
    )


async def validate_tile_images(
    refine: RefinePage,
    tile: Locator,
    property_id: str,
    validator: Validator,
) -> None:
    """Validate all property images concurrently."""
    try:
        images = await refine.get_tile_images(tile)

        await asyncio.gather(
            *(
                validate_image(
                    refine=refine,
                    image=image,
                    image_number=index,
                    property_id=property_id,
                    validator=validator,
                )
                for index, image in enumerate(images, start=1)
            )
        )

    except PlaywrightError as error:
        await validator.check(
            name=f"{property_id} - Image slider operation",
            url=refine.page.url,
            passed=False,
            expected="Successful image retrieval",
            actual=str(error),
        )


async def get_property_data(
    fields: dict[str, Locator],
) -> dict[str, str | None]:
    """Retrieve property field values."""
    data: dict[str, str | None] = {}

    for name, locator in fields.items():
        if name == "Rating" and await locator.count() == 0:
            data[name] = ""
            continue

        try:
            value = (await locator.inner_text(timeout=5000)).strip()
            data[name] = value

        except PlaywrightError:
            data[name] = None

    return data


def normalize_property_field(name: str, value: str) -> str:
    """Normalize property fields for comparison."""
    if name == "Title":
        return value.rsplit(" | ", 1)[0].strip().casefold()

    if name == "Price":
        prices = re.findall(r"\d[\d,]*", value)
        return prices[-1].replace(",", "") if prices else ""

    return value.strip()


async def validate_tile_details(
    refine: RefinePage,
    tile: Locator,
    property_id: str,
    validator: Validator,
) -> None:
    """Compare property tile and details page fields."""
    details_page: Page | None = None

    try:
        tile_data = await get_property_data(refine.get_tile_fields(tile))

        details_page = await refine.open_property_details(tile)

        await details_page.wait_for_load_state("load")
        await details_page.wait_for_url("**/property/**")

        details = PropertyDetailsPage(details_page)

        await details.container.wait_for(state="visible")

        details_data = await get_property_data(details.get_fields())

        for name, expected in tile_data.items():
            actual = details_data[name]

            normalized_expected = normalize_property_field(name, expected or "")
            normalized_actual = normalize_property_field(name, actual or "")

            passed = (
                bool(normalized_expected)
                and bool(normalized_actual)
                and normalized_expected == normalized_actual
            )

            await validator.check(
                name=f"{property_id} - Tile vs details {name}",
                url=details_page.url,
                passed=passed,
                expected=expected,
                actual=actual,
            )

    except PlaywrightError as error:
        await validator.check(
            name=f"{property_id} - Property details page operation",
            url=details_page.url if details_page else refine.page.url,
            passed=False,
            expected="Successful property details validation",
            actual=str(error),
        )

    finally:
        if details_page is not None:
            await details_page.close()
