import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup


BASE_URL = "https://www.thegradcafe.com"
START_URL = "https://www.thegradcafe.com/survey"

MODULE_DIR = Path(__file__).resolve().parent
RAW_HTML_DIR = MODULE_DIR / "raw_html"
OUTPUT_FILE = MODULE_DIR / "applicant_data.json"


# =========================================================
# FILE HANDLING
# =========================================================

def load_html(file_path):
    """
    Load a locally saved HTML file.
    """

    with open(file_path, "r", encoding="utf-8") as file:
        return file.read()


def save_html(html, file_path):
    """
    Save raw HTML to disk.
    """

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with open(file_path, "w", encoding="utf-8") as file:
        file.write(html)


def save_data(data, file_path):
    """
    Save applicant data as formatted JSON.
    """

    with open(file_path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
        )


def load_data(file_path):
    """
    Load applicant data from JSON.
    """

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# =========================================================
# URL HANDLING
# =========================================================

def is_gradcafe_url(url):
    """
    Verify that a URL points to GradCafe.
    """

    parsed = urlparse(url)

    return (
        parsed.scheme in ["http", "https"]
        and parsed.netloc in [
            "www.thegradcafe.com",
            "thegradcafe.com",
        ]
    )


def get_next_page_url(html):
    """
    Find GradCafe's Next-page URL.

    GradCafe uses cursor-based pagination, so we read
    the URL provided by the site rather than constructing
    the cursor ourselves.
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    for link in soup.find_all("a", href=True):

        text = link.get_text(
            " ",
            strip=True,
        )

        if text == "Next":

            next_url = urljoin(
                BASE_URL,
                link["href"],
            )

            if is_gradcafe_url(next_url):
                return next_url

    return None


# =========================================================
# HTML RECORD GROUPING
# =========================================================

def group_applicant_rows(soup):
    """
    Group GradCafe table rows into applicant records.

    Each applicant begins with a normal <tr>.
    Supplemental <tr> elements contain a td with
    colspan="100%".
    """

    tbody = soup.find("tbody")

    if tbody is None:
        raise ValueError(
            "Could not find the GradCafe results table."
        )

    rows = tbody.find_all(
        "tr",
        recursive=False,
    )

    records = []
    current_record = []

    for row in rows:

        is_supplemental = (
            row.find(
                "td",
                attrs={"colspan": "100%"},
            )
            is not None
        )

        if not is_supplemental:

            if current_record:
                records.append(current_record)

            current_record = [row]

        else:
            current_record.append(row)

    if current_record:
        records.append(current_record)

    return records


# =========================================================
# FIELD PARSING
# =========================================================

def parse_degree(raw_program):
    """
    Separate program name from degree type.
    """

    possible_degrees = [
        "PhD",
        "Masters",
        "MFA",
        "Other",
    ]

    for degree in possible_degrees:

        if raw_program.endswith(degree):

            program = (
                raw_program
                .removesuffix(degree)
                .strip()
            )

            return program, degree

    return raw_program, None


def parse_status_dates(status):
    """
    Derive acceptance or rejection dates from the
    status field when available.
    """

    acceptance_date = None
    rejection_date = None

    if status.startswith("Accepted on "):

        acceptance_date = (
            status
            .removeprefix("Accepted on ")
            .strip()
        )

    elif status.startswith("Rejected on "):

        rejection_date = (
            status
            .removeprefix("Rejected on ")
            .strip()
        )

    return acceptance_date, rejection_date


def parse_applicant(record):
    """
    Convert one grouped HTML applicant record
    into a Python dictionary.
    """

    main_row = record[0]

    cells = main_row.find_all("td")

    if len(cells) < 4:
        return None


    # -----------------------------------------------------
    # Main fields
    # -----------------------------------------------------

    university = cells[0].get_text(
        " ",
        strip=True,
    )

    raw_program = cells[1].get_text(
        " ",
        strip=True,
    )

    program, degree = parse_degree(
        raw_program
    )

    date_added = cells[2].get_text(
        " ",
        strip=True,
    )

    status = cells[3].get_text(
        " ",
        strip=True,
    )

    acceptance_date, rejection_date = (
        parse_status_dates(status)
    )


    # -----------------------------------------------------
    # Individual result URL
    # -----------------------------------------------------

    result_url = None

    result_link = main_row.find(
        "a",
        href=True,
    )

    if result_link is not None:

        candidate_url = urljoin(
            BASE_URL,
            result_link["href"],
        )

        if is_gradcafe_url(candidate_url):
            result_url = candidate_url


    # -----------------------------------------------------
    # Preserve raw record
    # -----------------------------------------------------

    raw_entry_parts = []

    for row in record:

        text = row.get_text(
            " ",
            strip=True,
        )

        if text:
            raw_entry_parts.append(text)

    raw_entry = " | ".join(
        raw_entry_parts
    )


    # -----------------------------------------------------
    # Applicant dictionary
    # -----------------------------------------------------

    applicant = {
        "university": university,
        "program": program,
        "degree": degree,
        "date_added": date_added,
        "url": result_url,
        "status": status,
        "acceptance_date": acceptance_date,
        "rejection_date": rejection_date,
        "term": None,
        "applicant_type": None,
        "gpa": None,
        "gre": None,
        "gre_v": None,
        "gre_aw": None,
        "comments": None,
        "raw_program": raw_program,
        "raw_supplemental": [],
        "raw_entry": raw_entry,
    }


    # -----------------------------------------------------
    # Supplemental rows
    # -----------------------------------------------------

    supplemental_rows = record[1:]

    for row in supplemental_rows:

        text = row.get_text(
            " ",
            strip=True,
        )

        if text:

            applicant[
                "raw_supplemental"
            ].append(text)


    # -----------------------------------------------------
    # Structured detail row
    # -----------------------------------------------------

    if supplemental_rows:

        detail_row = supplemental_rows[0]

        parts = list(
            detail_row.stripped_strings
        )

        for index, part in enumerate(parts):

            if part in [
                "American",
                "International",
                "Other",
            ]:

                applicant[
                    "applicant_type"
                ] = part


            elif (
                part == "GPA"
                and index + 1 < len(parts)
            ):

                applicant["gpa"] = (
                    parts[index + 1]
                )


            elif (
                part == "GRE"
                and index + 1 < len(parts)
            ):

                applicant["gre"] = (
                    parts[index + 1]
                )


            elif (
                part == "GRE V"
                and index + 1 < len(parts)
            ):

                applicant["gre_v"] = (
                    parts[index + 1]
                )


            elif (
                part == "GRE AW"
                and index + 1 < len(parts)
            ):

                applicant["gre_aw"] = (
                    parts[index + 1]
                )


            elif (
                part.startswith("Fall ")
                or part.startswith("Spring ")
                or part.startswith("Summer ")
                or part.startswith("Winter ")
            ):

                applicant["term"] = part


    # -----------------------------------------------------
    # Comments
    # -----------------------------------------------------

    if len(supplemental_rows) > 1:

        for row in supplemental_rows[1:]:

            comment = row.get_text(
                " ",
                strip=True,
            )

            if comment:

                applicant["comments"] = comment
                break


    return applicant


# =========================================================
# PAGE PARSING
# =========================================================

def scrape_data(html):
    """
    Parse one GradCafe HTML page.
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    records = group_applicant_rows(
        soup
    )

    applicants = []

    for record in records:

        applicant = parse_applicant(
            record
        )

        if applicant is not None:
            applicants.append(applicant)

    return applicants


def page_contains_results(html):
    """
    Verify that captured HTML appears to contain
    GradCafe applicant results.
    """

    try:

        applicants = scrape_data(html)

        return len(applicants) > 0

    except ValueError:

        return False


# =========================================================
# RAW HTML FILE DISCOVERY
# =========================================================

def get_page_number(file_path):
    """
    Extract page number from filenames such as:

    page_1.html
    page_0002.html
    """

    match = re.search(
        r"page_(\d+)\.html$",
        file_path.name,
    )

    if match:
        return int(match.group(1))

    return None


def get_saved_pages():
    """
    Return saved page files ordered by page number.
    """

    RAW_HTML_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    page_files = []

    for file_path in RAW_HTML_DIR.glob(
        "page_*.html"
    ):

        page_number = get_page_number(
            file_path
        )

        if page_number is not None:

            page_files.append(
                (
                    page_number,
                    file_path,
                )
            )

    page_files.sort(
        key=lambda item: item[0]
    )

    return page_files


# =========================================================
# SELENIUM ACQUISITION
# =========================================================

def capture_pages(max_pages, delay):
    """
    Capture GradCafe pages using a headed Chrome browser.

    Existing pages are reused so an interrupted run
    can resume rather than start over.
    """

    try:

        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options

    except ImportError:

        raise ImportError(
            "\nSelenium is not installed.\n"
            "Run:\n"
            "pip install selenium\n"
        )


    saved_pages = get_saved_pages()


    # -----------------------------------------------------
    # Determine where to resume
    # -----------------------------------------------------

    if saved_pages:

        last_page_number, last_file = (
            saved_pages[-1]
        )

        last_html = load_html(
            last_file
        )

        next_url = get_next_page_url(
            last_html
        )

        next_page_number = (
            last_page_number + 1
        )

        print(
            f"Found {len(saved_pages)} "
            f"saved page(s)."
        )

        print(
            f"Resuming after page "
            f"{last_page_number}."
        )

    else:

        next_url = START_URL

        next_page_number = 1


    if next_page_number > max_pages:

        print(
            f"Already have enough pages "
            f"for the requested maximum "
            f"of {max_pages}."
        )

        return


    if next_url is None:

        print(
            "No Next URL was found in the "
            "last saved page."
        )

        return


    # -----------------------------------------------------
    # Start headed Chrome
    # -----------------------------------------------------

    options = Options()

    options.add_argument(
        "--start-maximized"
    )

    driver = webdriver.Chrome(
        options=options
    )


    try:

        print(
            "\nOpening GradCafe in Chrome..."
        )

        driver.get(next_url)

        print(
            "\nIf GradCafe displays a "
            "Cloudflare verification page, "
            "complete it manually in Chrome."
        )

        print(
            "When the GradCafe admissions "
            "results are visible, return here."
        )

        input(
            "\nPress Enter to begin capture..."
        )


        # -------------------------------------------------
        # Capture loop
        # -------------------------------------------------

        page_number = next_page_number

        while page_number <= max_pages:

            print(
                f"\nCapturing page "
                f"{page_number}..."
            )

            html = driver.page_source


            # ---------------------------------------------
            # Make sure we actually received results
            # ---------------------------------------------

            if not page_contains_results(
                html
            ):

                print(
                    "\nSTOPPED: The current "
                    "page does not contain "
                    "GradCafe applicant results."
                )

                print(
                    "The site may have displayed "
                    "a verification, error, or "
                    "rate-limit page."
                )

                print(
                    "No attempt will be made to "
                    "bypass it."
                )

                break


            applicants = scrape_data(
                html
            )

            print(
                f"Found "
                f"{len(applicants)} "
                f"applicant records."
            )


            # ---------------------------------------------
            # Save raw page
            # ---------------------------------------------

            output_path = (
                RAW_HTML_DIR
                / f"page_{page_number:04d}.html"
            )

            save_html(
                html,
                output_path,
            )

            print(
                f"Saved: {output_path}"
            )


            # ---------------------------------------------
            # Obtain the site's Next URL
            # ---------------------------------------------

            next_url = get_next_page_url(
                html
            )

            if next_url is None:

                print(
                    "No Next link found."
                )

                print(
                    "Reached the end of "
                    "available results."
                )

                break


            if not is_gradcafe_url(
                next_url
            ):

                print(
                    "STOPPED: Unexpected "
                    "pagination URL."
                )

                break


            page_number += 1


            if page_number > max_pages:
                break


            # ---------------------------------------------
            # Polite delay
            # ---------------------------------------------

            print(
                f"Waiting {delay} seconds..."
            )

            time.sleep(delay)


            # ---------------------------------------------
            # Navigate to next page
            # ---------------------------------------------

            driver.get(next_url)


        print(
            "\nCapture session complete."
        )


    finally:

        driver.quit()

def refresh_pages(max_pages=3, delay=5):
    """
    Capture the newest GradCafe pages for a database refresh.

    Unlike capture_pages(), this function always begins at the current
    GradCafe survey page instead of resuming after historical saved pages.
    It returns the parsed applicant records directly so they can be added
    to PostgreSQL without overwriting the historical Module 2 dataset.
    """

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
    except ImportError:
        raise ImportError(
            "\nSelenium is not installed.\n"
            "Run:\n"
            "pip install selenium\n"
        )

    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(options=options)
    applicants = []

    try:
        print("\nOpening the newest GradCafe results in Chrome...")
        driver.get(START_URL)

        print(
            "\nIf GradCafe displays a Cloudflare verification page, "
            "complete it manually in Chrome."
        )
        print(
            "When the GradCafe admissions results are visible, "
            "return to this terminal."
        )

        input("\nPress Enter to begin the refresh...")

        page_number = 1

        while page_number <= max_pages:
            print(f"\nRefreshing page {page_number}...")

            html = driver.page_source

            if not page_contains_results(html):
                print(
                    "STOPPED: The current page does not contain "
                    "GradCafe applicant results."
                )
                break

            page_applicants = scrape_data(html)
            applicants.extend(page_applicants)

            print(
                f"Found {len(page_applicants)} applicant records "
                f"on page {page_number}."
            )

            if page_number >= max_pages:
                break

            next_url = get_next_page_url(html)

            if next_url is None or not is_gradcafe_url(next_url):
                print("No valid next GradCafe page was found.")
                break

            page_number += 1

            print(f"Waiting {delay} seconds...")
            time.sleep(delay)

            driver.get(next_url)

        # Remove duplicate URLs that may occur across refreshed pages.
        unique_applicants = {}
        for applicant in applicants:
            url = applicant.get("url")
            if url:
                unique_applicants[url] = applicant

        results = list(unique_applicants.values())

        print(
            f"\nRefresh complete: {len(results)} unique "
            "applicant records retrieved."
        )

        return results

    finally:
        driver.quit()


# =========================================================
# PARSE ALL SAVED HTML
# =========================================================

def parse_saved_pages():
    """
    Parse all locally saved GradCafe HTML pages and
    write the combined applicant_data.json file.
    """

    saved_pages = get_saved_pages()

    if not saved_pages:

        print(
            "No saved HTML pages found."
        )

        return


    all_applicants = []

    seen_urls = set()


    for page_number, file_path in saved_pages:

        html = load_html(
            file_path
        )

        try:

            applicants = scrape_data(
                html
            )

        except ValueError as error:

            print(
                f"Skipping page "
                f"{page_number}: {error}"
            )

            continue


        added = 0

        for applicant in applicants:

            applicant_url = (
                applicant.get("url")
            )


            # Avoid accidental duplicate records
            if (
                applicant_url
                and applicant_url in seen_urls
            ):

                continue


            if applicant_url:
                seen_urls.add(
                    applicant_url
                )


            all_applicants.append(
                applicant
            )

            added += 1


        print(
            f"Page {page_number}: "
            f"{added} records added."
        )


    save_data(
        all_applicants,
        OUTPUT_FILE,
    )


    print(
        "\nParsing complete."
    )

    print(
        f"Total applicant records: "
        f"{len(all_applicants)}"
    )

    print(
        f"Saved to: {OUTPUT_FILE}"
    )


# =========================================================
# COMMAND LINE
# =========================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Capture and parse GradCafe "
            "graduate admissions data."
        )
    )


    parser.add_argument(
        "--capture",
        action="store_true",
        help=(
            "Capture GradCafe pages "
            "with headed Chrome/Selenium."
        ),
    )


    parser.add_argument(
        "--parse",
        action="store_true",
        help=(
            "Parse all saved raw HTML "
            "into applicant_data.json."
        ),
    )


    parser.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help=(
            "Maximum page number to capture. "
            "Default: 3."
        ),
    )


    parser.add_argument(
        "--delay",
        type=float,
        default=5.0,
        help=(
            "Seconds to wait between pages. "
            "Default: 5."
        ),
    )


    args = parser.parse_args()


    if not args.capture and not args.parse:

        parser.print_help()

        print(
            "\nExample:"
        )

        print(
            "python module_2/scrape.py "
            "--capture --max-pages 3"
        )

        return


    if args.capture:

        capture_pages(
            max_pages=args.max_pages,
            delay=args.delay,
        )


    if args.parse:

        parse_saved_pages()


if __name__ == "__main__":
    main()