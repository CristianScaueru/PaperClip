"""The Swagger UI page at /api/docs, its Content-Security-Policy, and the files it loads.

Only this page gets the relaxed policy. Every other web and API response keeps the strict policy
in api/app.py (CSP). The relaxed policy differs from the strict one in one source only, and that is the minimum
Swagger UI 5.36.0 needs:

- img-src data: : its stylesheet uses data: URIs for background images (jpeg and png). Without
  it, three images are refused (checked in Chromium, LOC-76).

style-src stays 'self'. Expanding every operation in Chromium with style-src 'self' reported no
violation, so Swagger UI does not need 'unsafe-inline' (LOC-76, checked in Chromium).

Everything else stays as strict as the rest of the web app:
- script-src 'self' and no 'unsafe-eval' (the bundle's only `new Function` runs only when
  `globalThis` is missing, which does not happen in a browser);
- connect-src falls back to default-src 'self', so the page cannot call another origin;
- no inline script: the configuration is in /swagger-ui/swagger-init.js.

The files under /swagger-ui/ are copied into the image by swagger/build.sh (see the Dockerfile).
"""

DOCS_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")

# Every URL in this page is a relative path on this origin. The <link rel="icon"> is a data: URL so the
# browser does not ask for /favicon.ico.
DOCS_PAGE = (b'<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
             b'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
             b'<title>PaperClip API documentation</title>\n'
             b'<link rel="icon" href="data:,">\n'
             b'<link rel="stylesheet" href="/swagger-ui/swagger-ui.css">\n'
             b'<body>\n'
             b'<noscript><p>The API documentation needs JavaScript. The description is at '
             b'<a href="/api/openapi.json">/api/openapi.json</a>.</p></noscript>\n'
             b'<div id="swagger-ui"></div>\n'
             b'<script src="/swagger-ui/swagger-ui-bundle.js"></script>\n'
             b'<script src="/swagger-ui/swagger-init.js"></script>\n'
             b'</body>\n</html>\n')
