"""Write Instagram usernames you follow that are absent from your followers export."""

import argparse
import json
import re
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

USERNAME = re.compile(r"[a-z0-9_](?:[a-z0-9_.]{0,28}[a-z0-9_])?", re.ASCII)
FOLLOWERS_FILE = re.compile(r"followers(?:_([1-9][0-9]*))?\.json")


def normalize_username(value):
    if isinstance(value, str):
        username = value.strip().removeprefix("@").lower()
        if USERNAME.fullmatch(username) and ".." not in username:
            return username
    raise ValueError(f"Invalid Instagram username: {value!r}")


@contextmanager
def export_files(source):
    if source.is_dir():
        paths = {
            path.relative_to(source).as_posix(): path
            for path in source.rglob("*.json")
            if path.is_file()
        }
        yield paths, lambda name: paths[name].read_bytes()
    else:
        with ZipFile(source) as archive:
            names = [item.filename for item in archive.infolist() if not item.is_dir()]
            if len(set(names)) != len(names):
                raise ValueError("The archive contains duplicate file paths.")
            yield names, archive.read


def relationship_files(names):
    following = []
    followers = {}
    for name in names:
        path = PurePosixPath(name)
        if path.name == "following.json":
            following.append(path)
        match = FOLLOWERS_FILE.fullmatch(path.name)
        if match:
            directory = followers.setdefault(path.parent, {})
            directory[int(match[1]) if match[1] else 0] = path
    if len(following) != 1 or set(followers) != {following[0].parent}:
        raise ValueError("Expected one folder with following.json and followers JSON files.")
    shards = followers[following[0].parent]
    indexes = sorted(shards)
    if indexes != [0] and any(index != expected for expected, index in enumerate(indexes, 1)):
        raise ValueError("Follower files are incomplete or mix numbered and unnumbered files.")
    return str(following[0]), [str(shards[index]) for index in indexes]


def row_username(row):
    if not isinstance(row, dict):
        raise ValueError("Expected a relationship object.")
    links = row.get("string_list_data", [])
    if not isinstance(links, list) or any(not isinstance(link, dict) for link in links):
        raise ValueError("Invalid string_list_data in a relationship record.")
    values = {normalize_username(link["value"]) for link in links if link.get("value")}
    if not values and row.get("title"):
        values.add(normalize_username(row["title"]))
    if not values:
        for link in links:
            url = urlsplit(link.get("href") or "")
            if url.scheme != "https" or url.netloc not in {"instagram.com", "www.instagram.com"}:
                continue
            values.add(normalize_username(url.path.strip("/").removeprefix("_u/")))
    if len(values) != 1:
        raise ValueError("A relationship record has a missing or ambiguous username.")
    return values.pop()


def usernames(data, key):
    if isinstance(data, dict):
        data = data.get(key)
    if not isinstance(data, list):
        raise ValueError(f"Expected a list of records for {key}.")
    return {row_username(row) for row in data}


def compare(source):
    with export_files(source) as (names, read):
        following_file, follower_files = relationship_files(names)
        following = usernames(json.loads(read(following_file)), "relationships_following")
        followers = set()
        for path in follower_files:
            followers.update(usernames(json.loads(read(path)), "relationships_followers"))
    return following, followers


def write_list(output, candidates):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.writelines(f"{username}\n" for username in sorted(candidates))
            file.close()
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="Instagram export ZIP or extracted folder")
    parser.add_argument("--output", type=Path, default=Path("to_unfollow.txt"))
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".txt" or args.output.resolve() == args.export.resolve():
            raise ValueError("Choose a separate .txt file for the output.")
        following, followers = compare(args.export)
        candidates = following - followers
        write_list(args.output, candidates)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Could not create a list: {error}\n")
    print(f"Found {len(following)} following and {len(followers)} followers.")
    print(f"Wrote {len(candidates)} candidates to {args.output}.")


if __name__ == "__main__":
    main()
