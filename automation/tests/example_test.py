import random
from datetime import date, timedelta

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import expect

from automation.pages.home_page import HomePage
from automation.pages.refine_page import RefinePage
from automation.schemas import SearchData
from automation.services.browser import browser_page
from automation.services.validators import (
    CriticalCheckFailed,
    Validator,
)

LOCATION_KEYWORDS: tuple[str, ...] = (
    "Rangamati",
    "Dhaka",
    "London",
    "Paris",
    "Dubai",
    "Bangkok",
    "Singapore",
    "Tokyo",
    "Sydney",
    "Toronto",
)

SITE_NAME = "simplytravelguide.org"
BASE_URL = "https://simplytravelguide.org/"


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

