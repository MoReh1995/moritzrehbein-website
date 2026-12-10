import datetime
import glob
import json
import os
import re
import shutil
import sys

# run from the repo root regardless of where this is invoked from
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open('editor.html', 'r', encoding='utf-8') as f:
    html = f.read()

# --- mirrors the stripTransientClasses() rules that matter for a disk-read source ---
# Hero slides must carry no inline background-image, so the deferral resets
html = re.sub(r'(<div class="hero-slide(?: active)?" id="slide-\d+"[^>]*?)\s*style="[^"]*"', r'\1', html)

# --- keep the hero <link rel=preload> href in sync with slide-0's data-bg ---
m = re.search(r'<div class="hero-slide active" id="slide-0" data-bg="([^"]+)"', html)
if not m:
    sys.exit('! slide-0 data-bg nicht gefunden — Preload kann nicht synchronisiert werden')
hero = m.group(1)
html, n = re.subn(
    r'(<link rel="preload" href=")[^"]*(" as="image" fetchpriority="high">)',
    lambda mm: mm.group(1) + '/' + hero + mm.group(2), html, count=1)
if n != 1:
    sys.exit('! Hero-Preload-Tag nicht gefunden')

# --- mirrors getPublishedHTML() (count=1 where the JS uses .replace() without /g) ---
html = re.sub(r'<!-- EDITOR:TOOLBAR:START -->[\s\S]*?<!-- EDITOR:TOOLBAR:END -->',
               '<div id="edit-toolbar" style="display:none;"></div>', html, count=1)
html = re.sub(r'<!-- EDITOR:TOGGLE:START -->[\s\S]*?<!-- EDITOR:TOGGLE:END -->',
               '<div id="edit-toggle" onclick="toggleEditMode()" style="display:none;" class="visible on"></div>', html, count=1)
html = re.sub(r'<!-- EDITOR:PANEL:START -->[\s\S]*?<!-- EDITOR:PANEL:END -->',
               '<button id="settings-toggle" onclick="toggleSettings()" class="" style="display:block;"></button>\n<div id="editor-panel" class=""></div>', html, count=1)
html = re.sub(r'(data-idx="\d+">)<div class="sec-ctrl">[\s\S]*?</div>', r'\1', html)
html = re.sub(r'// EDITOR:AUTH:START[\s\S]*?// EDITOR:AUTH:END\n', '', html, count=1)
html = re.sub(r'<div id="proj-canvas">[\s\S]*<\/div><\/div>\n\n  <!-- Canvas edit toolbar -->',
               '<div id="proj-canvas"></div>\n\n  <!-- Canvas edit toolbar -->', html, count=1)
html = re.sub(r'<div id="projectsGrid">[\s\S]*?</div>\s*</section>',
               '<div id="projectsGrid"></div>\n  </section>', html, count=1)

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(html)

# ══════════════════════════════════════════════════════════════
# Static entry pages, one real URL per view
# ══════════════════════════════════════════════════════════════
# The app itself is a single page, so crawlers and link-preview bots — neither
# of which run its JS, and neither of which ever even receives a #hash — only
# ever saw the home page. Each view therefore also gets a real file with its own
# title/description/og:image, declaring via window.__route which view to open.

SITE = 'https://moritzrehbein.de'
BRAND = 'Moritz Rehbein'
TAGLINE = 'Dokumentarischer und künstlerischer Fotograf aus Hamburg.'

OVERLAY_PAGES = {
    'info':        ('Info',        f'Über {BRAND} — {TAGLINE}'),
    'impressum':   ('Impressum',   f'Impressum und Anbieterkennzeichnung von {BRAND}.'),
    'datenschutz': ('Datenschutz', f'Datenschutzerklärung von {BRAND}.'),
    'agb':         ('AGB',         f'Allgemeine Geschäftsbedingungen von {BRAND}.'),
}


def slugify(s):
    """Mirrors slugify() in editor.html — the two must agree or the app will
    not recognise the URL the static page was published at."""
    s = (s or '').lower()
    for a, b in (('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue'), ('ß', 'ss'),
                 ("'", ''), ('’', '')):   # DON'T -> dont, not don-t
        s = s.replace(a, b)
    return re.sub(r'^-+|-+$', '', re.sub(r'[^a-z0-9]+', '-', s))


def strip_tags(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip()


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;')
             .replace('>', '&gt;').replace('"', '&quot;'))


m = re.search(r'let state = (\{.*?\n\});', html, re.S)
if not m:
    sys.exit('! state-Block nicht gefunden — Unterseiten können nicht erzeugt werden')
state = json.loads(m.group(1))

HEAD_META = re.compile(
    r'<title>.*?</title>|'
    r'<meta (?:name|property)="(?:description|og:title|og:description|og:url|og:image|og:type|twitter:title|twitter:description|twitter:image|twitter:card)"[^>]*>|'
    r'<link rel="canonical"[^>]*>',
    re.S)


def entry_page(route_js, title, description, url, image):
    """index.html with a rewritten <head> and a route marker."""
    page = HEAD_META.sub('', html)
    tags = (
        f'<title>{esc(title)}</title>\n'
        f'<meta name="description" content="{esc(description)}">\n'
        f'<link rel="canonical" href="{esc(url)}">\n'
        f'<meta property="og:type" content="website">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        f'<meta property="og:url" content="{esc(url)}">\n'
        f'<meta property="og:image" content="{esc(image)}">\n'
        f'<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(description)}">\n'
        f'<meta name="twitter:image" content="{esc(image)}">\n'
        f'<script>window.__route={route_js};</script>\n'
    )
    # <base> so every relative asset path still resolves from a nested folder,
    # and it has to precede the first element carrying a URL
    page = page.replace('<head>', '<head>\n<base href="/">\n' + tags, 1)
    # the hero belongs to the home view, which is hidden behind the overlay here
    page = re.sub(r'<link rel="preload" href="[^"]*" as="image" fetchpriority="high">\n?',
                  '', page, count=1)
    return page


# Projects sit directly at /<slug>/ to keep shared links short, so a slug must
# never shadow something else at the repo root.
RESERVED = {'bilder', 'bilder-800', 'bilder-1400', 'fonts', 'scripts', 'projekte',
            'assets', 'static', '.git', '.github'} | set(OVERLAY_PAGES)

# Only directories listed here are ever deleted, so pruning can never wander
# into bilder/ or fonts/.
LEDGER = '.generated-pages.json'
try:
    with open(LEDGER) as f:
        previous = set(json.load(f))
except (OSError, ValueError):
    previous = set()

written, urls = [], [f'{SITE}/']

for p in state.get('projects', []):
    if p.get('hidden'):
        continue
    slug = p.get('slug') or slugify(p.get('title')) or p['id']
    if slug in RESERVED:
        # keep the longer form rather than clobbering a real directory
        print(f'  ! "{slug}" ist ein reservierter Name -> bleibt unter /projekte/{slug}/')
        folder = f'projekte/{slug}'
    else:
        folder = slug
    title = f"{p.get('title', '').strip()} — {BRAND}"
    desc = strip_tags(p.get('desc')) or f"{strip_tags(p.get('series'))} — {BRAND}. {TAGLINE}"
    if len(desc) > 300:
        desc = desc[:297].rsplit(' ', 1)[0] + '…'
    url = f'{SITE}/{folder}/'
    cover = p.get('cover') or hero
    route = '{page:"project",id:%s}' % json.dumps(p['id'])
    os.makedirs(folder, exist_ok=True)
    with open(f'{folder}/index.html', 'w', encoding='utf-8') as f:
        f.write(entry_page(route, title, desc, url, f'{SITE}/{cover}'))
    written.append(folder)
    urls.append(url)

for name, (label, desc) in OVERLAY_PAGES.items():
    url = f'{SITE}/{name}/'
    os.makedirs(name, exist_ok=True)
    with open(f'{name}/index.html', 'w', encoding='utf-8') as f:
        f.write(entry_page('{page:%s}' % json.dumps(name),
                           f'{label} — {BRAND}', desc, url, f'{SITE}/{hero}'))
    written.append(name)
    urls.append(url)

# drop pages we generated earlier that are no longer wanted (renamed, hidden,
# deleted, or moved to a shorter path)
for stale in sorted(previous - set(written)):
    if os.path.isdir(stale):
        shutil.rmtree(stale)
        print(f'  entfernt (verwaist): {stale}/')
if os.path.isdir('projekte') and not os.listdir('projekte'):
    os.rmdir('projekte')

with open(LEDGER, 'w') as f:
    json.dump(sorted(written), f, indent=0)

today = datetime.date.today().isoformat()
with open('sitemap.xml', 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for u in urls:
        prio = '1.0' if u == f'{SITE}/' else '0.8'
        f.write(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{today}</lastmod>\n'
                f'    <changefreq>monthly</changefreq>\n    <priority>{prio}</priority>\n  </url>\n')
    f.write('</urlset>\n')

print(f'published (hero preload -> {hero})')
print(f'  {len(written)} Unterseiten, sitemap.xml mit {len(urls)} URLs')
