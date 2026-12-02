#!/usr/bin/env python3
"""Collect Kaggle competition pages and complete discussion threads; no dataset ZIPs."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import re
import signal
import time
import uuid


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def append_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False) + "\n")


def plain(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if hasattr(value, "to_dict"):
        return plain(value.to_dict(ignore_defaults=False))
    raise TypeError(f"Unsupported API object: {type(value).__name__}")


def field(record, *names, default=None):
    for name in names:
        if name in record and record[name] is not None:
            return record[name]
    return default


def safe_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value):
        raise ValueError("Unsafe or missing identifier")
    return value


def iso_date(value):
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


@contextlib.contextmanager
def deadline(seconds):
    """Bound each SDK request on macOS/Linux, including SDK internal retries."""
    def expired(*_):
        raise TimeoutError("API request exceeded timeout")
    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


@contextlib.contextmanager
def lock_folder(root):
    # flock releases after a crash, unlike sentinel-file locks.
    import fcntl
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".lock").open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another process is using this output folder") from None
        yield


class Fetcher:
    def __init__(self, root, retries=3, delay=0.5, timeout=120):
        self.root, self.retries, self.delay, self.timeout = root, retries, delay, timeout

    def get(self, relative, operation, callback):
        path = self.root / relative
        if path.exists():
            saved = read_json(path)
            if saved["operation"] != operation or digest(saved["data"]) != saved["sha256"]:
                raise ValueError("Cached request or hash mismatch")
            return saved
        for attempt in range(1, self.retries + 1):
            try:
                time.sleep(self.delay)
                with deadline(self.timeout):
                    data = plain(callback())
                result = {"retrieved_at": now(), "operation": operation,
                          "sha256": digest(data), "data": data}
                write_json(path, result)
                return result
            except Exception as error:
                # Never log exception bodies/headers that could contain credentials.
                append_json(self.root / "errors.jsonl", {
                    "at": now(), "operation": operation, "attempt": attempt,
                    "error_type": type(error).__name__,
                    "http_status": getattr(getattr(error, "response", None), "status_code", None)})
                response = getattr(error, "response", None)
                rate_limited = getattr(response, "status_code", None) == 429
                if rate_limited:
                    retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                    try:
                        cooldown = float(retry_after)
                    except (TypeError, ValueError):
                        try:
                            cooldown = parsedate_to_datetime(retry_after).timestamp() - time.time()
                        except (TypeError, ValueError, OverflowError):
                            cooldown = 60
                    time.sleep(max(0, cooldown))
                if attempt == self.retries:
                    raise RuntimeError(f"{operation}: {type(error).__name__}; see errors.jsonl") from None
                if not rate_limited:
                    time.sleep(min(2 ** attempt, 20))


def paginated(fetch, directory, method, kwargs, collection_key, id_key, prefer_page=False):
    return [item for batch in iter_paginated(fetch, directory, method, kwargs,
                                              collection_key, id_key, prefer_page) for item in batch]


def iter_paginated(fetch, directory, method, kwargs, collection_key, id_key, prefer_page=False):
    """Handle the installed page-based SDK and newer token-based variants."""
    parameters = inspect.signature(method).parameters
    token_mode = "page_token" in parameters and not (prefer_page and "page" in parameters)
    page, token, seen_pages, seen_tokens, seen_ids = 1, None, set(), set(), set()
    no_progress_pages = 0
    while page <= 10000:
        call = dict(kwargs)
        if token_mode:
            call.update(page_token=token, page_size=100)
        else:
            call["page"] = page
            if "page_size" in parameters:
                call["page_size"] = 100
        result = fetch.get(f"{directory}/{page:06d}.json", {"method": method.__name__, **call},
                           lambda: method(**call))["data"]
        if isinstance(result, list):
            items, next_token, total = result, None, None
        elif isinstance(result, dict) and collection_key in result:
            items = result[collection_key] or []
            next_token = field(result, "nextPageToken", "next_page_token")
            total = field(result, "totalCount", "total_count")
        else:
            raise ValueError(f"Unexpected {collection_key} response shape")
        signature = digest(items)
        if items and signature in seen_pages:
            raise RuntimeError("API repeated a pagination page; collection is incomplete")
        seen_pages.add(signature)
        new_items = []
        for item in items:
            key = str(item[id_key])
            if key not in seen_ids:
                seen_ids.add(key)
                new_items.append(item)
        # Process a fetched batch before asking the API for the next page.
        yield new_items
        if token_mode:
            if not next_token:
                break
            if next_token in seen_tokens:
                raise RuntimeError("Repeated pagination token")
            seen_tokens.add(next_token)
            token = next_token
        else:
            if not items:
                if total and len(seen_ids) < total:
                    raise RuntimeError("Topic listing ended before reported total")
                break
            no_progress_pages = 0 if new_items else no_progress_pages + 1
            if no_progress_pages >= 5:
                raise RuntimeError("Pagination made no progress for 5 consecutive pages; collection is incomplete")
            if total is not None and len(seen_ids) >= total:
                break
        page += 1
    else:
        raise RuntimeError("Pagination safety limit reached")


def get_thread(api, fetch, slug, topic_id):
    token, seen_tokens, pages, comments = None, set(), [], {}
    for number in range(1, 100000):
        call = {"topic_id": int(topic_id), "page_size": 100, "page_token": token}
        saved = fetch.get(f"raw/{slug}/threads/{topic_id}/{number:06d}.json",
                          {"method": "forums_topic_show", **call},
                          lambda: api.forums_topic_show(**call))
        topic, batch, next_token = saved["data"]
        if not topic:
            raise ValueError("Missing discussion opening post")
        pages.append(saved)
        for comment in batch:
            comments[str(comment["id"])] = comment
        if not next_token:
            break
        if next_token in seen_tokens:
            raise RuntimeError("Repeated comment pagination token")
        seen_tokens.add(next_token)
        token = next_token
    else:
        raise RuntimeError("Comment pagination safety limit reached")
    return pages[0]["data"][0], list(comments.values()), pages


def normalize_thread(slug, topic, comments, retrieved_at):
    topic_id = str(topic["id"])
    url = f"https://www.kaggle.com/competitions/{slug}/discussion/{topic_id}"
    result = []
    seen = set()

    def add(item, opening=False, parent=None):
        identifier = "opening" if opening else str(item["id"])
        source_id = f"{slug}:thread:{topic_id}:{identifier}"
        if source_id not in seen:
            seen.add(source_id)
            content = item.get("content") or ""
            result.append({"thread_id": topic_id, "comment_id": identifier,
                           "source_id": source_id, "parent_comment_id": parent,
                           "url": url if opening else url + f"#comment-{identifier}",
                           "created_at": field(item, "postDate", "post_date"),
                           "edited_at": None, "retrieved_at": retrieved_at,
                           "author_name": field(item, "authorName", "author_name"),
                           "author_role": "unknown",  # SDK does not supply verified host roles.
                           "text": ((topic.get("title", "") + "\n\n") if opening else "") + content,
                           "body_available": bool(content)})
        for child in item.get("replies", []) or []:
            add(child, parent=identifier)

    add(topic, opening=True)
    for comment in comments:
        add(comment)
    return result


def collect(api, args):
    root = args.output.resolve()
    group, category = args.group, args.category
    competition_ids = args.competition_ids or []
    if len(set(competition_ids)) != len(competition_ids):
        raise ValueError("Duplicate competition ID")
    for slug in competition_ids:
        safe_name(slug)
    config = {"schema_version": "1.0", "start_date": args.start_date,
              "end_date": args.end_date, "date_field": args.date_field,
              "max_competitions": args.max_competitions,
              "selection": "inclusive competition date range; all returned discussion threads",
              "listing_group": group, "listing_category": category, "sort_by": "recentlyCreated"}
    if competition_ids:
        config["competition_ids"] = competition_ids
    exclude_existing = getattr(args, "exclude_existing", False)
    if exclude_existing and (args.max_competitions or competition_ids or args.index_only or
                             not (root / "manifest.json").exists()):
        raise ValueError("--exclude-existing requires an existing capped collection, an uncapped run, and no index-only or explicit IDs")
    if (root / "manifest.json").exists():
        manifest = read_json(root / "manifest.json")
        previous_config = manifest["config"]
        previous_limit = previous_config["max_competitions"]
        extending = previous_limit != args.max_competitions
        if ({k: v for k, v in previous_config.items() if k not in ("max_competitions", "excluded_existing_count")} !=
                {k: v for k, v in config.items() if k != "max_competitions"} or
                (extending and (not previous_limit or
                                (args.max_competitions and args.max_competitions <= previous_limit)))):
            raise ValueError("Output belongs to different selection settings; choose a new folder")
        existing = read_json(root / "collection.json")
        if previous_limit and len(existing) > previous_limit:
            raise ValueError("Saved collection exceeds previous cap")
        excluded_existing_count = previous_config.get("excluded_existing_count", 0)
        if exclude_existing:
            if not previous_limit and not excluded_existing_count:
                raise ValueError("--exclude-existing requires a previously capped collection")
            if not excluded_existing_count:
                if len(existing) != previous_limit:
                    raise ValueError("--exclude-existing requires a completed capped prefix")
                excluded_existing_count = len(existing)
            config["excluded_existing_count"] = excluded_existing_count
        elif excluded_existing_count:
            raise ValueError("Resume this folder with --exclude-existing")
    else:
        existing, extending, excluded_existing_count = [], False, 0
        try:
            sdk_version = importlib.metadata.version("kaggle")
        except importlib.metadata.PackageNotFoundError:
            sdk_version = "test-double"
        manifest = {"config": config, "created_at": now(), "kaggle_version": sdk_version,
                    "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "limitations": ["Only competitions visible to the authenticated API account",
                                    "Current pages and edited/deleted discussions do not provide a full historical archive",
                                    "Date range selects competitions, not comment dates",
                                    "No dataset files, linked notebooks, or external documents downloaded"]}
    manifest.update(config=config, status="running", updated_at=now(), listing_complete=False)
    write_json(root / "manifest.json", manifest)
    fetch = Fetcher(root, args.retries, args.delay, args.timeout)
    start, end = dt.date.fromisoformat(args.start_date), dt.date.fromisoformat(args.end_date)
    selection, outcomes = [], list(existing)
    listed_count = selected_count = missing_dates = 0
    listing_complete = False
    aliases = {"enabled_date": ("enabledDate", "enabled_date"),
               "date_created": ("dateCreated", "date_created"), "deadline": ("deadline",)}

    def selected_competitions():
        nonlocal listed_count, selected_count, missing_dates, listing_complete
        if competition_ids:
            def search_batches():
                for slug in competition_ids:
                    matches = paginated(fetch, f"raw/competition_search/{slug}", api.competitions_list,
                                        {"group": group, "category": category, "sort_by": "recentlyCreated",
                                         "search": slug}, "competitions", "ref", prefer_page=True)
                    exact = [item for item in matches if str(item["ref"]).rstrip("/").split("/")[-1] == slug]
                    if len(exact) != 1:
                        raise ValueError(f"Expected exactly one API-visible competition for {slug}")
                    yield exact
            batches = search_batches()
        else:
            batches = iter_paginated(fetch, "raw/competition_index", api.competitions_list,
                                     {"group": group, "category": category, "sort_by": "recentlyCreated"},
                                     "competitions", "ref", prefer_page=True)
        yielded = 0
        for batch in batches:
            selected_batch = []
            for competition in batch:
                listed_count += 1
                date = iso_date(field(competition, *aliases[args.date_field]))
                status = "missing_date" if date is None else ("selected" if start <= date <= end else "outside_range")
                slug = safe_name(str(competition["ref"]).rstrip("/").split("/")[-1])
                selection.append({"competition_id": slug, "date": str(date) if date else None, "status": status})
                missing_dates += status == "missing_date"
                if status == "selected":
                    selected_count += 1
                    selected_batch.append((slug, competition))
            write_json(root / "selection.json", selection)
            for slug, competition in selected_batch:
                if args.max_competitions and yielded >= args.max_competitions:
                    break
                yielded += 1
                yield slug, competition
                if args.max_competitions and yielded >= args.max_competitions:
                    return
        listing_complete = True

    if not (root / "collection.json").exists():
        write_json(root / "collection.json", [])
    resume_position = consecutive_errors = 0
    stopped_after_errors = False
    try:
        for slug, competition in selected_competitions():
            if args.index_only:
                continue
            index = resume_position + 1
            if resume_position < len(existing):
                if existing[resume_position]["competition_id"] != slug:
                    raise ValueError("Saved collection prefix does not match cached listing")
                previous = existing[resume_position]
                resume_position += 1
                if (exclude_existing and resume_position <= excluded_existing_count or
                    extending and not previous["errors"] and previous["current_pages_retrieved"] and
                        previous["topic_listing_complete"] and
                        (root / previous["task_path"]).exists() and
                        all((root / path).exists() for path in previous["thread_paths"])):
                    consecutive_errors = 0
                    continue
            else:
                resume_position += 1
            print(f"[{index}] {slug}", flush=True)
            task_errors, documents, topics, page_ok, topic_ok = [], [], [], False, False
            raw_meta = root / "raw" / slug / "competition.json"
            write_json(raw_meta, competition)
            try:
                saved = fetch.get(f"raw/{slug}/pages.json", {"method": "competition_list_pages", "competition": slug},
                                  lambda: api.competition_list_pages(slug))
                pages = saved["data"]
                if not isinstance(pages, list):
                    raise ValueError("Unexpected competition pages response")
                pages = [p for p in pages if field(p, "isPublished", "is_published") is not False]
                page_ok = bool(pages) and all(p.get("content") for p in pages)
                for number, page in enumerate(pages):
                    name = page.get("name", str(number))
                    documents.append({"source_id": f"{slug}:page:{number}:{name}", "page_name": name,
                                      "url": f"https://www.kaggle.com/competitions/{slug}/overview/{name}",
                                      "published_at": None, "version_at": None, "retrieved_at": saved["retrieved_at"],
                                      "text": page.get("content") or ""})
            except Exception as error:
                task_errors.append({"operation": "pages", "error_type": type(error).__name__})
            try:
                topics = paginated(fetch, f"raw/{slug}/topic_index", api.competition_list_topics,
                                   {"competition": slug, "sort_by": "new"}, "topics", "id")
                topic_ok = True
            except Exception as error:
                task_errors.append({"operation": "topic_index", "error_type": type(error).__name__})
            docs_path = root / "normalized" / slug / "task.json"
            write_json(docs_path, {"competition_id": slug, "task_documents": documents,
                                  "metadata": competition, "current_pages_retrieved": page_ok,
                                  "historical_documentation_complete": False})
            thread_paths = []
            for topic_summary in topics:
                topic_id = safe_name(str(topic_summary["id"]))
                try:
                    topic, comments, snapshots = get_thread(api, fetch, slug, topic_id)
                    discussion = normalize_thread(slug, topic, comments, snapshots[-1]["retrieved_at"])
                    bodies_ok = all(r["body_available"] for r in discussion)
                    rel = f"normalized/{slug}/threads/{topic_id}.json"
                    write_json(root / rel, {"competition_id": slug, "thread_id": topic_id,
                                           "discussion": discussion,
                                           "raw_pages": [f"raw/{slug}/threads/{topic_id}/{i:06d}.json" for i in range(1, len(snapshots) + 1)],
                                           "coverage": {"discussion_complete": bodies_ok,
                                                        "api_pagination_complete": True,
                                                        "historical_completeness": "unknown",
                                                        "reported_comment_count": field(topic, "commentCount", "comment_count"),
                                                        "comments_recovered": len(discussion) - 1,
                                                        "notes": "Current API content; edits/deletions and organizer roles are not recoverable from this endpoint."}})
                    thread_paths.append(rel)
                    if not bodies_ok:
                        task_errors.append({"operation": "thread_body", "thread_id": topic_id, "error_type": "MissingBody"})
                except Exception as error:
                    task_errors.append({"operation": "thread", "thread_id": topic_id, "error_type": type(error).__name__})
            outcome = {"competition_id": slug, "task_path": str(docs_path.relative_to(root)),
                       "thread_paths": thread_paths, "topics_listed": len(topics),
                       "topic_listing_complete": topic_ok, "current_pages_retrieved": page_ok,
                       "errors": task_errors}
            if index <= len(outcomes):
                outcomes[index - 1] = outcome
            else:
                outcomes.append(outcome)
            write_json(root / "collection.json", outcomes)
            consecutive_errors = consecutive_errors + 1 if task_errors or not page_ok or not topic_ok else 0
            if consecutive_errors >= 10:
                stopped_after_errors = True
                print("Stopping after 10 consecutive competition failures; progress saved. Resume later.", flush=True)
                break
        if not args.index_only and resume_position < len(existing) and not stopped_after_errors:
            raise ValueError("Saved collection prefix exceeds selected competitions")
    except Exception as error:
        manifest.update(status="listing_failed", error_type=type(error).__name__, updated_at=now(),
                        competitions_listed=listed_count, competitions_in_range=selected_count,
                        competitions_collected=len(outcomes), threads_collected=sum(len(x["thread_paths"]) for x in outcomes))
        write_json(root / "manifest.json", manifest)
        raise
    # Empty selection also gets an explicit, valid inventory.
    write_json(root / "collection.json", outcomes)
    partial = any(x["errors"] or not x["current_pages_retrieved"] for x in outcomes)
    limited = not listing_complete
    if args.index_only:
        manifest.update(status="index_only", updated_at=now(), competitions_listed=listed_count,
                        listing_complete=listing_complete, competitions_missing_selection_date=missing_dates,
                        competitions_in_range=selected_count, competitions_collected=0, threads_collected=0)
        write_json(root / "manifest.json", manifest)
        print(json.dumps({k: manifest[k] for k in ("status", "competitions_in_range",
                                                  "competitions_collected", "threads_collected")}), flush=True)
        return 0
    manifest.update(status="partial" if partial or limited or missing_dates or competition_ids else "complete_for_api_selection",
                    updated_at=now(), listing_complete=listing_complete, competitions_listed=listed_count,
                    competitions_missing_selection_date=missing_dates,
                    competitions_in_range=selected_count, competitions_collected=len(outcomes),
                    threads_collected=sum(len(x["thread_paths"]) for x in outcomes),
                    collection_sha256=digest(outcomes))
    if stopped_after_errors:
        manifest.update(stop_reason="10_consecutive_competition_errors", consecutive_errors=consecutive_errors,
                        stopped_at_competition=outcomes[index - 1]["competition_id"])
    else:
        for key in ("stop_reason", "consecutive_errors", "stopped_at_competition"):
            manifest.pop(key, None)
    write_json(root / "manifest.json", manifest)
    print(json.dumps({k: manifest[k] for k in ("status", "competitions_in_range", "competitions_collected", "threads_collected")}), flush=True)
    return 2 if partial else 0


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start-date", required=True, help="Inclusive YYYY-MM-DD")
    p.add_argument("--end-date", required=True, help="Inclusive YYYY-MM-DD")
    p.add_argument("--group", choices=["all", "general", "entered", "community", "hosted",
                                       "unlaunched", "unlaunched_community"], default="all",
                   help="Kaggle listing group; community includes Solar Filament Segmentation")
    p.add_argument("--category", choices=["all", "featured", "research", "recruitment",
                                          "gettingStarted", "masters", "playground"], default="all",
                   help="Kaggle listing category; all avoids excluding community competitions")
    p.add_argument("--date-field", choices=["enabled_date", "date_created", "deadline"], default="enabled_date",
                   help="Competition selection date; default is launch/enabled date, never silently falls back")
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--competition-ids", nargs="+", metavar="SLUG",
                   help="Explicit pilot: search and verify only these exact competition IDs; skips full index")
    p.add_argument("--index-only", action="store_true",
                   help="Discover and select competition metadata without fetching task pages or discussions")
    p.add_argument("--max-competitions", type=int, default=0,
                   help="0 = full index; positive = collect first selected competitions and stop discovery")
    p.add_argument("--exclude-existing", action="store_true",
                   help="Resume a capped output uncapped, preserving its original collected prefix without refetching")
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--delay", type=float, default=0.5, help="Seconds between uncached API requests")
    p.add_argument("--timeout", type=float, default=120)
    return p


def main():
    args = parser().parse_args()
    if dt.date.fromisoformat(args.start_date) > dt.date.fromisoformat(args.end_date):
        raise SystemExit("start-date must be <= end-date")
    if args.retries < 1 or args.delay < 0 or args.timeout <= 0 or args.max_competitions < 0:
        raise SystemExit("Invalid limits")
    if args.competition_ids and args.max_competitions:
        raise SystemExit("Use --competition-ids or --max-competitions, not both")
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()  # Standard local Kaggle authentication; no credentials copied or logged.
    with lock_folder(args.output):
        return collect(api, args)


if __name__ == "__main__":
    raise SystemExit(main())
