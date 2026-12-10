import os
import re
import sys

# run from the repo root regardless of where this is invoked from
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open('editor.html', 'r', encoding='utf-8') as f:
    html = f.read()

# --- mirrors the stripTransientClasses() rules that matter for a disk-read source ---
# Hero slides must carry no inline background-image, so the deferral resets
html = re.sub(r'(<div class="hero-slide(?: active)?" id="slide-\d+"[^>]*?)\s*style="[^"]*"', r'\1', html)

# --- keep the hero <link rel=preload> hrefs in sync with slide-0's data-bg ---
m = re.search(r'<div class="hero-slide active" id="slide-0" data-bg="([^"]+)"', html)
if not m:
    sys.exit('! slide-0 data-bg nicht gefunden — Preload kann nicht synchronisiert werden')
hero = m.group(1)
rel = re.sub(r'^bilder/', '', hero)
for bucket, href in (
    ('(max-width: 768px)', f'bilder-800/{rel}'),
    ('(min-width: 769px) and (max-width: 1600px)', f'bilder-1400/{rel}'),
    ('(min-width: 1601px)', hero),
):
    html, n = re.subn(
        r'(<link rel="preload" href=")[^"]*(" as="image" fetchpriority="high" media="'
        + re.escape(bucket) + r'">)',
        lambda mm: mm.group(1) + href + mm.group(2), html, count=1)
    if n != 1:
        sys.exit(f'! Preload-Tag für {bucket} nicht gefunden')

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

print(f'published (hero preload -> {rel})')
