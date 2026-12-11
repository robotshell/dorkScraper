#!/usr/bin/env python3
import argparse
import json
import os
import random
import sys
import time

import requests

__version__ = "2.0.0"

USE_COLOR = sys.stderr.isatty() and not os.environ.get("NO_COLOR")
QUIET = False


def paint(code):
    return f"\033[{code}m" if USE_COLOR else ""


BOLD, DIM, RED, GREEN, YELLOW, CYAN, RESET = (
    paint(c) for c in ("1", "2", "31", "32", "33", "36", "0")
)


def banner():
    print(
        f"\n  {BOLD}dorkScraper{RESET} {DIM}v{__version__}{RESET}\n"
        f"  {DIM}google dorks to urls · github.com/robotshell{RESET}\n",
        file=sys.stderr,
    )


def log(tag, color, msg):
    if not QUIET:
        print(f"{color}[{tag}]{RESET} {msg}", file=sys.stderr)


def info(msg):
    log("*", CYAN, msg)


def good(msg):
    log("+", GREEN, msg)


def warn(msg):
    log("!", YELLOW, msg)


def fail(msg):
    print(f"{RED}[x]{RESET} {msg}", file=sys.stderr)
    sys.exit(1)


class RateLimited(Exception):
    pass


def get(url, opts, **kwargs):
    proxies = {"http": opts.proxy, "https": opts.proxy} if opts.proxy else None
    try:
        r = requests.get(url, timeout=opts.timeout, proxies=proxies, **kwargs)
    except requests.RequestException as e:
        fail(f"request failed: {e}")
    if r.status_code == 429:
        raise RateLimited
    if r.status_code in (401, 403):
        fail(f"api key rejected ({r.status_code})")
    if r.status_code >= 500:
        fail(f"server error {r.status_code}")
    try:
        return r.json()
    except ValueError:
        fail(f"invalid response ({r.status_code})")


def page_ddgs(dork, page, opts):
    try:
        from ddgs import DDGS
        from ddgs.exceptions import DDGSException, RatelimitException
    except ImportError:
        fail("ddgs is not installed, run: pip install -r requirements.txt")

    try:
        results = DDGS(proxy=opts.proxy, timeout=opts.timeout).text(
            dork,
            region=opts.region,
            safesearch="off",
            backend=opts.backend,
            page=page,
            max_results=None,
        )
    except RatelimitException:
        raise RateLimited
    except DDGSException as e:
        if "No results" not in str(e) and page == 1:
            warn(f"ddgs: {e}")
        return []
    return [r["href"] for r in results if r.get("href")]


def page_serpapi(dork, page, opts):
    key = opts.key or os.environ.get("SERPAPI_KEY")
    if not key:
        fail("serpapi needs a key (--key or SERPAPI_KEY)")

    country, _, lang = opts.region.partition("-")
    data = get(
        "https://serpapi.com/search.json",
        opts,
        params={
            "engine": "google",
            "q": dork,
            "api_key": key,
            "start": (page - 1) * 10,
            "gl": country,
            "hl": lang or "en",
            "filter": 0,
        },
    )
    if "error" in data and "any results" not in data["error"]:
        fail(f"serpapi: {data['error']}")
    return [o["link"] for o in data.get("organic_results", []) if o.get("link")]


def page_brave(dork, page, opts):
    key = opts.key or os.environ.get("BRAVE_API_KEY")
    if not key:
        fail("brave needs a key (--key or BRAVE_API_KEY)")
    if page > 10:
        return []

    country = opts.region.partition("-")[0]
    data = get(
        "https://api.search.brave.com/res/v1/web/search",
        opts,
        params={
            "q": dork,
            "count": 20,
            "offset": page - 1,
            "country": country,
            "safesearch": "off",
        },
        headers={"Accept": "application/json", "X-Subscription-Token": key},
    )
    return [i["url"] for i in data.get("web", {}).get("results", []) if i.get("url")]


ENGINES = {
    "ddgs": page_ddgs,
    "serpapi": page_serpapi,
    "brave": page_brave,
}


def build_dork(dork, target):
    if target and "site:" not in dork:
        return f"site:{target} {dork}"
    return dork


def load_dorks(args):
    dorks = list(args.dork or [])
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as fh:
                dorks += [l.strip() for l in fh if l.strip() and not l.lstrip().startswith("#")]
        except OSError as e:
            fail(f"can't read {args.file}: {e.strerror}")
    if not dorks and not sys.stdin.isatty():
        dorks += [l.strip() for l in sys.stdin if l.strip()]
    return dorks


def scrape(dork, opts, seen, out):
    fetch = ENGINES[opts.engine]
    local = set()
    found = []
    page = 1
    retries = 0

    while len(found) < opts.number:
        try:
            batch = fetch(dork, page, opts)
        except RateLimited:
            retries += 1
            if retries > 3:
                warn("still rate limited, skipping")
                break
            wait = 30 * retries
            warn(f"rate limited, sleeping {wait}s")
            time.sleep(wait)
            continue

        fresh = [u for u in batch if u not in local]
        if not fresh:
            break
        local.update(fresh)

        for url in fresh:
            if url in seen:
                continue
            seen.add(url)
            found.append(url)
            print(url, flush=True)
            if out and not opts.json:
                out.write(url + "\n")
                out.flush()
            if len(found) >= opts.number:
                break

        page += 1
        retries = 0
        time.sleep(opts.delay + random.uniform(0, opts.delay / 2))

    return found


def parse_args():
    p = argparse.ArgumentParser(
        prog="dorkscraper",
        usage="%(prog)s -d DORK [options]",
        formatter_class=lambda prog: argparse.HelpFormatter(prog, max_help_position=30),
    )
    p.add_argument("-d", "--dork", action="append", help="dork to search, can be repeated")
    p.add_argument("-f", "--file", help="file with one dork per line")
    p.add_argument("-t", "--target", help="limit every dork to a domain (adds site:)")
    p.add_argument("-n", "--number", type=int, default=50, help="max urls per dork (default 50)")
    p.add_argument("-e", "--engine", choices=ENGINES, default="ddgs", help="ddgs, serpapi or brave (default ddgs)")
    p.add_argument("-b", "--backend", default="google,bing,duckduckgo", help="ddgs backends (default google,bing,duckduckgo)")
    p.add_argument("-k", "--key", help="api key for serpapi or brave")
    p.add_argument("-r", "--region", default="us-en", help="region, e.g. es-es (default us-en)")
    p.add_argument("-o", "-s", "--output", dest="output", help="save results to file")
    p.add_argument("--json", action="store_true", help="save output as json grouped by dork")
    p.add_argument("-p", "--proxy", help="http or socks5 proxy")
    p.add_argument("--delay", type=float, default=2.0, help="seconds between pages (default 2)")
    p.add_argument("--timeout", type=int, default=10, help="request timeout (default 10)")
    p.add_argument("-q", "--quiet", action="store_true", help="print only urls")
    p.add_argument("-v", "--version", action="version", version=f"dorkScraper {__version__}")
    return p, p.parse_args()


def main():
    global QUIET
    parser, opts = parse_args()
    QUIET = opts.quiet

    if not QUIET:
        banner()

    dorks = load_dorks(opts)
    if not dorks:
        parser.print_usage(sys.stderr)
        fail("no dork given, use -d, -f or pipe them through stdin")
    if opts.number < 1:
        fail("--number must be greater than 0")

    out = None
    if opts.output:
        try:
            out = open(opts.output, "w" if opts.json else "a", encoding="utf-8")
        except OSError as e:
            fail(f"can't write {opts.output}: {e.strerror}")

    seen = set()
    report = {}

    try:
        for raw in dorks:
            dork = build_dork(raw, opts.target)
            info(f"{BOLD}{dork}{RESET} {DIM}via {opts.engine}{RESET}")
            urls = scrape(dork, opts, seen, out)
            report[dork] = urls
            if urls:
                good(f"{len(urls)} urls\n")
            else:
                warn("nothing found\n")
    except KeyboardInterrupt:
        warn("interrupted")
    finally:
        if out:
            if opts.json:
                json.dump(report, out, indent=2, ensure_ascii=False)
            out.close()

    total = sum(map(len, report.values()))
    if opts.output and total:
        good(f"{total} urls saved to {opts.output}")


if __name__ == "__main__":
    main()
