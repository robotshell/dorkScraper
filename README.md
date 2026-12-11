<h1 align="center">
  <br>
  <a href="https://github.com/robotshell/dorkScraper"><img src="https://i.ibb.co/1LwdRCw/dorkscraper.png" alt="dorkScraper" style="width:100%"></a>
</h1>

# dorkScraper

**dorkScraper** is a dork-driven URL collector built for recon in Bug Bounty and penetration testing engagements.

It takes one or many search dorks, runs them against the engine of your choice, deduplicates the results and gives you a clean list of URLs ready to pipe into the rest of your workflow.

dorkScraper focuses on **getting results that actually come back**, not on scraping Google until it bans you

---

## 🚀 Features

- Multiple search engines:
  - **ddgs** → Google, Bing and DuckDuckGo merged, no API key needed
  - **SerpApi** → Real Google results through the SerpApi API
  - **Brave** → Brave Search API with its own independent index
- Single dork, multiple dorks, dork files or stdin
- Target mode to scope every dork to a domain (--target)
- Automatic pagination until the requested number of URLs
- URL deduplication across all dorks in the same run
- Rate limit detection with automatic backoff and retries
- Random delay between pages to look less like a bot
- HTTP and SOCKS5 proxy support
- Plain text or JSON export grouped by dork
- Quiet mode with clean stdout for piping into other tools

---

## 🧠 Why multiple engines?

Google stopped offering a free API for full web results, and the Custom Search JSON API is shut down on January 1, 2027.

Scraping Google directly gets blocked after a handful of requests, so a dork tool that only talks to Google is a tool that stops working halfway through your recon.

dorkScraper solves this by:

- Using a metasearch backend by default that spreads queries across several engines

- Supporting paid APIs when you need reliable, high-volume Google results

- Backing off automatically when an engine starts rate limiting

- Keeping the same dork syntax regardless of the engine
---

## 📦 Installation

```bash
git clone https://github.com/robotshell/dorkScraper.git
cd dorkScraper
pip install -r requirements.txt
```

Python 3.9 or newer is required.

## ⚙️ Usage
Run a single dork
```bash
python3 dorkscraper.py -d 'inurl:admin intitle:login' -n 20
```

Run several dorks at once
```bash
python3 dorkscraper.py -d 'inurl:wp-admin' -d 'filetype:sql "INSERT INTO"'
```

Run a dork file against a single target
```bash
python3 dorkscraper.py -f dorks.txt -t target.com -o urls.txt
```
- --target → Prepends site:target.com to every dork that doesn't already have a site: operator

- Lines starting with # in the dork file are ignored

- Works well with large dork lists like the GHDB

Use SerpApi for real Google results
```bash
export SERPAPI_KEY=xxxxxxxx
python3 dorkscraper.py -e serpapi -d 'filetype:env "DB_PASSWORD"' -t target.com
```

Use Brave Search
```bash
export BRAVE_API_KEY=xxxxxxxx
python3 dorkscraper.py -e brave -f dorks.txt -t target.com
```

JSON output
```bash
python3 dorkscraper.py -f dorks.txt -t target.com -o report.json --json
```

Pipe into other tools
```bash
cat dorks.txt | python3 dorkscraper.py -q -t target.com | httpx -silent -mc 200
```

## 🛠️ Options
```
-d, --dork DORK         dork to search, can be repeated
-f, --file FILE         file with one dork per line
-t, --target TARGET     limit every dork to a domain (adds site:)
-n, --number NUMBER     max urls per dork (default 50)
-e, --engine ENGINE     ddgs, serpapi or brave (default ddgs)
-b, --backend BACKEND   ddgs backends (default google,bing,duckduckgo)
-k, --key KEY           api key for serpapi or brave
-r, --region REGION     region, e.g. es-es (default us-en)
-o, -s, --output FILE   save results to file
--json                  save output as json grouped by dork
-p, --proxy PROXY       http or socks5 proxy
--delay DELAY           seconds between pages (default 2)
--timeout TIMEOUT       request timeout (default 10)
-q, --quiet             print only urls
-v, --version           show version
```

## 🔍 Example Output
```bash
  dorkScraper v2.0.0
  google dorks to urls · github.com/robotshell

[*] site:target.com inurl:admin via ddgs
https://target.com/admin/login.php
https://dev.target.com/administrator/
https://target.com/wp-admin/
[+] 3 urls

[*] site:target.com filetype:log via ddgs
[!] nothing found

[+] 3 urls saved to urls.txt
```

If an engine starts rate limiting:

```
[!] rate limited, sleeping 30s
```

## 📐 Engine Logic
Pages are requested until:

- The number of URLs set with --number is reached

- The engine returns a page with no new URLs

- The engine keeps rate limiting after three retries

dorkScraper does NOT:

- Hammer search engines without delays

- Return the same URL twice in a run

- Mix logs with results on stdout

- Require an API key to get started

## 📜 License
MIT License

## 🛡️ Responsible Usage

This tool is intended for:
- Authorized security testing.
- Bug bounty programs within scope.
- Research environments.

Important: Do not access, download or exploit exposed resources found with this tool without authorization. Always follow responsible disclosure policies.
