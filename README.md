# Instagram Non-Follower Checker

Compare your Instagram followers and following lists locally to find accounts you follow that don't appear in your followers export. Review the results, open profile links from a preview, or use the experimental Playwright script to unfollow accounts from the list.

## Get your Instagram export

In Instagram's Accounts Center, open **Your information and permissions** and choose **Export your information**. Select your Instagram profile and export **Followers and following** to your device. Set the date range to **All time** and the format to **JSON**.

## Find and review accounts

Keep both Python scripts in the same folder and run the commands from that folder. The comparison and preview use Python's standard library.

```sh
python3 find_nonfollowers.py "/path/to/instagram-export.zip"
python3 unfollow_accounts.py to_unfollow.txt
```

You can also give the first script the path to the extracted export folder. It writes one username per line to `to_unfollow.txt` and replaces that file each time it runs. Remove any accounts you want to keep before applying changes. The second command prints profile links without signing in or making changes.

## Unfollow from the reviewed list

This mode uses Instagram's English-language website through Playwright. It was tested with mocked browser flows. Live Instagram compatibility is unverified, and website changes can break it. Instagram restricts unauthorized automated access. Check the [Instagram Terms of Use](https://help.instagram.com/581066165581870) before running this mode.

Install Playwright in your Python environment and download Chromium.

```sh
python3 -m pip install "playwright>=1.51"
python3 -m playwright install chromium
```

Start with one account. Replace `YOUR_USERNAME` with the username of the Instagram account that generated the export.

```sh
python3 unfollow_accounts.py to_unfollow.txt --apply --account YOUR_USERNAME --limit 1
```

Sign in directly in the browser window, then press Enter in the terminal. Check the result in Instagram before rerunning without `--limit 1` to process the rest. Use a fresh export because the candidate list reflects a snapshot. The browser script does not recheck whether someone follows you before clicking Unfollow.

## Keep account data private

Keep your export ZIP, extracted JSON, and generated username lists outside the public repository. The comparison runs locally. For browser automation, enter your password and any verification codes only on Instagram's sign-in page.
