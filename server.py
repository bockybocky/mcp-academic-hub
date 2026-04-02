# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "mcp",
#     "requests",
#     "beautifulsoup4",
#     "lxml",
#     "cloudscraper",
# ]
# ///

import os
import re
import requests
import urllib.parse
import cloudscraper
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from mcp.server.fastmcp import FastMCP

# Initialize Unified Academic Hub MCP server
mcp = FastMCP("AcademicHub")
scraper = cloudscraper.create_scraper()

# --- Configuration (via environment variables) ---
EMAIL = os.environ.get("UNPAYWALL_EMAIL", "your-email@example.com")
CORE_API_KEY = os.environ.get("CORE_API_KEY", "")
DEFAULT_DOWNLOAD_DIR = os.environ.get("DOWNLOAD_DIR", os.path.join(os.path.expanduser("~"), "academic-hub-downloads"))
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
}

# --- Core Tools: Discovery (Search) ---

@mcp.tool()
def search_papers(query: str, start_year: int = 2020, limit: int = 10) -> str:
    """
    Search for papers across OpenAlex (Formal) and ArXiv (Preprints).
    Best for finding the newest research (2020+).
    """
    results = []

    # 1. Search OpenAlex
    try:
        oa_url = f"https://api.openalex.org/works?search={urllib.parse.quote(query)}&filter=publication_year:{start_year}-2030&per-page={limit}"
        res = requests.get(oa_url, headers=HEADERS, timeout=15)
        if res.status_code == 200:
            data = res.json()
            for work in data.get('results', []):
                title = work.get('title', 'No Title')
                doi = work.get('doi', 'No DOI')
                year = work.get('publication_year', 'N/A')
                journal = (work.get('primary_location') or {}).get('source') or {}
                journal = journal.get('display_name', 'Unknown')
                pdf_url = (work.get('open_access') or {}).get('oa_url', '')
                results.append(f"[OpenAlex] {title}\nJournal: {journal} ({year})\nDOI: {doi}\nPDF: {pdf_url}\n---")
    except Exception as e:
        results.append(f"OpenAlex Search Error: {e}")

    # 2. Search ArXiv
    try:
        arxiv_url = f"http://export.arxiv.org/api/query?search_query=all:{urllib.parse.quote(query)}&start=0&max_results={limit//2}&sortBy=submittedDate&sortOrder=descending"
        res = requests.get(arxiv_url, timeout=15)
        if res.status_code == 200:
            soup = BeautifulSoup(res.content, 'xml')
            for entry in soup.find_all('entry'):
                title = entry.find('title').text.strip()
                link = entry.find('link', title='pdf')
                pdf_url = link['href'] if link else entry.find('id').text
                date = entry.find('published').text[:4]
                results.append(f"[ArXiv Preprint] {title}\nYear: {date}\nLink: {pdf_url}\n---")
    except Exception as e:
        results.append(f"ArXiv Search Error: {e}")

    return "\n".join(results) if results else "No results found from all sources."

@mcp.tool()
def search_ocean_of_pdf(query: str, limit: int = 5) -> str:
    """
    Search OceanofPDF for books and papers.
    Returns direct links to book detail pages where download links are available.
    """
    search_url = f"https://oceanofpdf.com/?s={urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if res.status_code != 200:
            return f"Error: OceanofPDF returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        articles = soup.find_all('article')
        for article in articles[:limit]:
            title_tag = article.find('h2', class_='entry-title') or article.find('a', class_='entry-title-link')
            if title_tag:
                title = title_tag.get_text(strip=True)
                link = title_tag.find('a')['href'] if title_tag.find('a') else title_tag['href']
                author = "Unknown"
                author_tag = article.find('span', class_='entry-author')
                if author_tag:
                    author = author_tag.get_text(strip=True)
                results.append(f"[OceanofPDF] {title}\nAuthor: {author}\nLink: {link}\n---")

        return "\n".join(results) if results else "No results found on OceanofPDF."
    except Exception as e:
        return f"OceanofPDF Search Error: {e}"

@mcp.tool()
def search_pdf_drive(query: str, limit: int = 5) -> str:
    """
    Search PDF Drive (pdfdrive.com) for books.
    Returns direct links to book detail pages.
    """
    search_url = f"https://www.pdfdrive.com/?s={urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if res.status_code != 200:
            return f"Error: PDF Drive returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        titles = soup.find_all('h2', class_='entry-title')
        for title_tag in titles[:limit]:
            a_tag = title_tag.find('a')
            if a_tag:
                title = a_tag.get_text(strip=True)
                link = a_tag['href']
                results.append(f"[PDFDrive] {title}\nLink: {link}\n---")

        return "\n".join(results) if results else "No results found on PDF Drive."
    except Exception as e:
        return f"PDF Drive Search Error: {e}"

@mcp.tool()
def search_manybooks(query: str, limit: int = 5) -> str:
    """
    Search ManyBooks (manybooks.net) for books.
    Most books here are public domain or free.
    """
    search_url = f"https://manybooks.net/search-book?search={urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if res.status_code != 200:
            return f"Error: ManyBooks returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        seen_links = set()
        for a in soup.find_all('a', href=True):
            if '/titles/' in a['href'] and a.get_text(strip=True):
                href = a['href']
                if not href.startswith('http'):
                    href = "https://manybooks.net" + href
                if href not in seen_links:
                    seen_links.add(href)
                    title = a.get_text(strip=True)
                    results.append(f"[ManyBooks] {title}\nLink: {href}\n---")
                    if len(results) >= limit:
                        break

        return "\n".join(results) if results else "No results found on ManyBooks."
    except Exception as e:
        return f"ManyBooks Search Error: {e}"

@mcp.tool()
def search_bdebooks(query: str, limit: int = 5) -> str:
    """Search BDeBooks (bdebooks.com) for English books."""
    search_url = f"https://bdebooks.com/en/?s={urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if res.status_code != 200:
            return f"Error: BDeBooks returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        seen_links = set()
        for a in soup.find_all('a', href=True):
            if '/en/books/' in a['href'] and a.get_text(strip=True):
                href = a['href']
                if href not in seen_links:
                    seen_links.add(href)
                    title = a.get_text(strip=True)
                    results.append(f"[BDeBooks] {title}\nLink: {href}\n---")
                    if len(results) >= limit:
                        break

        return "\n".join(results) if results else "No results found on BDeBooks."
    except Exception as e:
        return f"BDeBooks Search Error: {e}"

@mcp.tool()
def search_digilibraries(query: str, limit: int = 5) -> str:
    """Search DigiLibraries (digilibraries.com) for free ebooks."""
    url = "https://digilibraries.com/search"
    data = {'keywords': query}
    try:
        res = requests.post(url, data=data, headers=HEADERS, timeout=20, verify=False)
        if res.status_code != 200:
            return f"Error: DigiLibraries returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        seen_links = set()
        for a in soup.find_all('a', href=True):
            if '/book/' in a['href'] and a.get_text(strip=True):
                href = a['href']
                if not href.startswith('http'):
                    href = "https://digilibraries.com" + href
                if href not in seen_links:
                    seen_links.add(href)
                    title = a.get_text(strip=True)
                    results.append(f"[DigiLibraries] {title}\nLink: {href}\n---")
                    if len(results) >= limit:
                        break

        return "\n".join(results) if results else "No results found on DigiLibraries."
    except Exception as e:
        return f"DigiLibraries Search Error: {e}"

@mcp.tool()
def search_smashwords(query: str, limit: int = 5) -> str:
    """
    Search Smashwords (smashwords.com) for ebooks.
    Note: Smashwords often requires login for internal search.
    """
    search_url = f"https://www.smashwords.com/books/search?query={urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if "logged in to search" in res.text.lower():
            return "Smashwords currently requires a login to use their internal search."

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        for a in soup.find_all('a', href=True):
            if '/books/view/' in a['href'] and a.get_text(strip=True):
                href = a['href']
                if not href.startswith('http'):
                    href = "https://www.smashwords.com" + href
                title = a.get_text(strip=True)
                results.append(f"[Smashwords] {title}\nLink: {href}\n---")
                if len(results) >= limit:
                    break

        return "\n".join(results) if results else "No results found on Smashwords."
    except Exception as e:
        return f"Smashwords Search Error: {e}"

@mcp.tool()
def search_zlibrary_to(query: str, limit: int = 5) -> str:
    """Search Z-Library (z-lib.fm) for books."""
    search_url = f"https://z-lib.fm/s/{urllib.parse.quote(query)}"
    try:
        res = scraper.get(search_url, headers=HEADERS, timeout=20)
        if res.status_code != 200:
            return f"Error: Z-Library returned status code {res.status_code}"

        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        for card in soup.find_all('z-bookcard'):
            title_el = card.find('div', attrs={'slot': 'title'})
            author_el = card.find('div', attrs={'slot': 'author'})
            title = title_el.get_text(strip=True) if title_el else 'Unknown'
            author = author_el.get_text(strip=True) if author_el else ''
            year = card.get('year', '')
            ext = card.get('extension', '')
            size = card.get('filesize', '')
            lang = card.get('language', '')
            dl = card.get('download', '')
            href = card.get('href', '')
            if dl and not dl.startswith('http'):
                dl = "https://z-lib.fm" + dl
            if href and not href.startswith('http'):
                href = "https://z-lib.fm" + href
            info = f"[Z-Library] {title}"
            if author:
                info += f"\nAuthor: {author}"
            info += f"\nYear: {year} | Format: {ext} | Size: {size} | Language: {lang}"
            info += f"\nDownload: {dl}"
            info += f"\nDetail: {href}"
            info += "\n---"
            results.append(info)
            if len(results) >= limit:
                break

        return "\n".join(results) if results else "No results found on Z-Library."
    except Exception as e:
        return f"Z-Library Search Error: {e}"

# --- Detail Page Link Extractors ---

@mcp.tool()
def get_zlibrary_to_links(detail_url: str) -> str:
    """Extract download link from a Z-Library (z-lib.fm) detail page."""
    try:
        res = scraper.get(detail_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        # z-lib.fm detail pages have z-bookcard with download attribute
        card = soup.find('z-bookcard')
        if card and card.get('download'):
            dl = card['download']
            if not dl.startswith('http'):
                dl = "https://z-lib.fm" + dl
            ext = card.get('extension', '')
            size = card.get('filesize', '')
            return f"- Download ({ext}, {size}): {dl}"
        # Fallback: look for download links
        links = []
        for a in soup.find_all('a', href=True):
            if '/dl/' in a['href']:
                href = a['href']
                if not href.startswith('http'):
                    href = "https://z-lib.fm" + href
                text = a.get_text(strip=True) or 'Download'
                links.append(f"- {text}: {href}")
        return "\n".join(links) if links else "No download links found on this page."
    except Exception as e:
        return f"Error extracting Z-Library links: {e}"

@mcp.tool()
def get_smashwords_links(detail_url: str) -> str:
    """Extract metadata and attempt to find download links for a Smashwords book."""
    try:
        res = scraper.get(detail_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        title = soup.find('meta', property='og:title')
        title = title['content'] if title else "Unknown Title"
        links = [f"Book: {title}"]
        book_id = detail_url.split('/')[-1]
        links.append(f"Book ID: {book_id}")
        links.append("Note: Smashwords downloads usually require login.")
        return "\n".join(links)
    except Exception as e:
        return f"Error extracting Smashwords info: {e}"

@mcp.tool()
def get_pdf_drive_links(detail_url: str) -> str:
    """Extract direct PDF download links from a PDF Drive detail page."""
    try:
        res = scraper.get(detail_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        links = []
        for a in soup.find_all('a', href=True):
            if 'download' in a.get_text().lower() and '.pdf' in a['href'].lower():
                links.append(f"- PDF: {a['href']}")
        return "\n".join(links) if links else "No direct PDF download links found."
    except Exception as e:
        return f"Error extracting PDF Drive links: {e}"

@mcp.tool()
def get_digilibraries_links(detail_url: str) -> str:
    """Extract direct download links from a DigiLibraries detail page (PDF, EPUB, MOBI)."""
    try:
        res = requests.get(detail_url, headers=HEADERS, timeout=15, verify=False)
        soup = BeautifulSoup(res.text, 'html.parser')
        links = []
        for a in soup.find_all('a', href=True):
            if '/download/' in a['href']:
                text = a.get_text(strip=True)
                if not text:
                    parent_text = a.parent.get_text(strip=True)
                    text = parent_text if parent_text else "Download"
                href = a['href']
                if not href.startswith('http'):
                    href = "https://digilibraries.com" + href
                links.append(f"- {text}: {href}")
        return "\n".join(links) if links else "No download links found."
    except Exception as e:
        return f"Error extracting DigiLibraries links: {e}"

@mcp.tool()
def get_ocean_of_pdf_links(detail_url: str) -> str:
    """Follow the download chain on an OceanofPDF book detail page to extract PDF/EPUB links."""
    try:
        res = scraper.get(detail_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        forms = soup.find_all('form', action='https://oceanofpdf.com/Fetching_Resource.php')
        if not forms:
            return "No download forms found on this detail page."

        final_links = []
        for form in forms:
            data = {i['name']: i.get('value', '') for i in form.find_all('input') if i.get('name')}
            filename = data.get('filename', 'Unknown File')
            try:
                res1 = scraper.post('https://oceanofpdf.com/Fetching_Resource.php', data=data, headers={'Referer': detail_url}, timeout=15)
                soup1 = BeautifulSoup(res1.text, 'html.parser')
                form2 = soup1.find('form')
                if not form2: continue
                action2 = form2['action']
                data2 = {i['name']: i.get('value', '') for i in form2.find_all('input') if i.get('name')}
                res2 = scraper.post(action2, data=data2, timeout=15)
                soup2 = BeautifulSoup(res2.text, 'html.parser')
                form3 = soup2.find('form')
                if not form3: continue
                action3 = form3['action']
                data3 = {i['name']: i.get('value', '') for i in form3.find_all('input') if i.get('name')}
                res3 = scraper.post(action3, data=data3, timeout=15)
                soup3 = BeautifulSoup(res3.text, 'html.parser')
                for a in soup3.find_all('a', href=True):
                    href = a['href']
                    if '.pdf' in href.lower() or '.epub' in href.lower():
                        final_links.append(f"- {filename}: {href}")
                        break
            except Exception as e:
                final_links.append(f"- Error processing {filename}: {e}")

        return "\n".join(final_links) if final_links else "Followed the redirection chain but no final direct links were found."
    except Exception as e:
        return f"Error extracting OceanofPDF links: {e}"

# --- Core Tools: Access (Full-Text Fetching) ---

@mcp.tool()
def get_pdf_links(doi: str) -> str:
    """
    Find PDF links for a DOI using Unpaywall, CORE, and Sci-Hub.
    Ensures maximum probability of finding the full paper.
    """
    if not doi: return "Error: DOI is required."
    doi_clean = doi.replace("https://doi.org/", "").strip()
    links = []

    # 1. Try Unpaywall (Legal OA)
    try:
        unpay_url = f"https://api.unpaywall.org/v2/{doi_clean}?email={EMAIL}"
        res = requests.get(unpay_url, timeout=10)
        if res.status_code == 200:
            data = res.json()
            if data.get('is_oa'):
                best_oa = data.get('best_oa_location', {}).get('url_for_pdf', '')
                if best_oa: links.append(f"- [Unpaywall/Legal OA]({best_oa})")
    except: pass

    # 2. Try CORE (Library OA)
    if CORE_API_KEY:
        try:
            core_url = f"https://api.core.ac.uk/v3/discover/works/{doi_clean}"
            res = requests.get(core_url, headers={"Authorization": f"Bearer {CORE_API_KEY}"}, timeout=10)
            if res.status_code == 200:
                data = res.json()
                fulltext_url = data.get('fullTextLink')
                if fulltext_url:
                    links.append(f"- [CORE/Library OA]({fulltext_url})")
        except: pass

    # 3. Try Sci-Hub (Fallback)
    try:
        scihub_base = "https://www.sci-hub.in/"
        res = requests.get(f"{scihub_base}{doi_clean}", headers=HEADERS, timeout=15)
        if res.status_code == 200:
            soup = BeautifulSoup(res.content, 'html.parser')
            embed = soup.find('embed', id='pdf') or soup.find('iframe', id='pdf')
            if embed and embed.get('src'):
                src = embed.get('src')
                full_scihub = src if src.startswith('http') else ("https:" + src if src.startswith('//') else scihub_base + src)
                links.append(f"- [Sci-Hub Fallback]({full_scihub})")
    except: pass

    return "\n".join(links) if links else "No PDF links found across all backends."

@mcp.tool()
def download_paper(url: str, filename: str, output_dir: str = "") -> str:
    """Download a PDF from a direct URL to a local directory."""
    if not output_dir:
        output_dir = DEFAULT_DOWNLOAD_DIR
    os.makedirs(output_dir, exist_ok=True)
    if not filename.endswith('.pdf'): filename += '.pdf'
    safe_filename = "".join([c for c in filename if c.isalnum() or c in (' ', '.', '_', '-')]).strip()
    path = os.path.join(output_dir, safe_filename)
    try:
        res = requests.get(url, headers=HEADERS, stream=True, timeout=60)
        res.raise_for_status()
        with open(path, 'wb') as f:
            for chunk in res.iter_content(8192): f.write(chunk)
        return f"Successfully downloaded to: {path}"
    except Exception as e:
        return f"Download failed: {e}"

# --- Legacy Support (Anna's Archive) ---

@mcp.tool()
def search_annas_archive(query: str, limit: int = 5) -> str:
    """Search Anna's Archive for books and papers."""
    url = f"https://annas-archive.pk/search?q={urllib.parse.quote(query)}"
    try:
        res = scraper.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        results = []
        items = soup.find_all('a', href=re.compile(r'^/md5/'))
        for item in items[:limit]:
            md5 = item.get('href').split('/')[-1]
            text = item.get_text(separator=' | ', strip=True)
            results.append(f"MD5: {md5}\nDetails: {text}\n---")
        return "\n".join(results) if results else "No results in Anna's Archive."
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    mcp.run()
