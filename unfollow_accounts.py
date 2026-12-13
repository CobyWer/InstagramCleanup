"""Unfollow usernames from a reviewed list using Instagram's English web interface."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from find_nonfollowers import normalize_username

INSTAGRAM = "https://www.instagram.com"


def read_candidates(path):
    names = (
        normalize_username(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )
    return list(dict.fromkeys(names))


def verify_profile_url(page, username):
    url = urlsplit(page.url)
    if (
        url.scheme != "https"
        or url.netloc not in {"www.instagram.com", "instagram.com"}
        or url.path.rstrip("/").lower() != f"/{username}"
    ):
        raise RuntimeError(f"Instagram did not open @{username}. Current URL: {page.url}")


def visit_profile(page, username):
    response = page.goto(f"{INSTAGRAM}/{username}/", wait_until="domcontentloaded")
    if response is None or not response.ok:
        status = response.status if response else "no response"
        raise RuntimeError(f"Could not load @{username} ({status}).")
    verify_profile_url(page, username)


def unfollow(page, username):
    visit_profile(page, username)
    header = page.get_by_role("main").locator("header")
    following = header.get_by_role("button", name="Following", exact=True)
    follow = header.get_by_role("button", name="Follow", exact=True)
    follow_back = header.get_by_role("button", name="Follow Back", exact=True)
    requested = header.get_by_role("button", name="Requested", exact=True)
    following.or_(follow).or_(follow_back).or_(requested).filter(visible=True).wait_for()
    verify_profile_url(page, username)
    if not following.is_visible():
        return "Skipped (no active follow)"

    following.click()
    # Instagram may show an unfollow action in a dialog or update the profile directly.
    dialogs = page.get_by_role("dialog")
    confirm = dialogs.get_by_text("Unfollow", exact=True).filter(visible=True)
    unfollowed = follow.or_(follow_back).filter(visible=True)
    confirm.or_(unfollowed).first.wait_for()
    verify_profile_url(page, username)
    if confirm.is_visible():
        confirm.click()
    unfollowed.wait_for()
    verify_profile_url(page, username)
    return "Unfollowed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("list", type=Path, help="Text file created by the companion script")
    parser.add_argument("--apply", action="store_true", help="Make changes after browser login")
    parser.add_argument("--account", help="Your Instagram username, required with --apply")
    parser.add_argument("--limit", type=int, help="Process at most this many entries")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.apply and not args.account:
        parser.error("--apply requires --account")

    try:
        account = normalize_username(args.account) if args.account else None
        candidates = [name for name in read_candidates(args.list) if name != account][:args.limit]
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not read the list or account: {error}\n")

    if not candidates:
        print("No accounts to process.")
        return
    print(f"{'Apply' if args.apply else 'Preview'}: {len(candidates)} account(s)")
    for username in candidates:
        print(f"{INSTAGRAM}/{username}/")
    if not args.apply:
        return

    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        parser.exit(1, "Install Playwright with: python3 -m pip install 'playwright>=1.51'\n")

    completed = 0
    current = f"login as @{account}"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            page = browser.new_page(locale="en-US")
            page.set_default_timeout(10_000)
            page.set_default_navigation_timeout(25_000)
            page.goto(INSTAGRAM, wait_until="domcontentloaded")
            input(f"Sign into Instagram as @{account}, then press Enter here to begin: ")
            visit_profile(page, account)
            header = page.get_by_role("main").locator("header")
            header.get_by_text("Edit profile", exact=True).filter(visible=True).wait_for()
            verify_profile_url(page, account)
            for username in candidates:
                current = f"@{username}"
                result = unfollow(page, username)
                completed += result == "Unfollowed"
                print(f"{current}: {result}", flush=True)
    except (Error, RuntimeError, EOFError, KeyboardInterrupt) as error:
        reason = str(error).splitlines()[0] if str(error) else type(error).__name__
        parser.exit(1, f"Stopped at {current} after {completed} verified unfollow(s). {reason}\n")
    print(f"Done. Verified {completed} unfollow(s).")


if __name__ == "__main__":
    main()
