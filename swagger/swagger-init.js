// Swagger UI for /api/docs (read-only). Loaded from a file, not inline, because the page's
// Content-Security-Policy forbids inline scripts. See api/swagger.py and docs/api/README.md.
window.addEventListener('load', function () {
  window.ui = SwaggerUIBundle({
    url: '/api/openapi.json',
    dom_id: '#swagger-ui',
    layout: 'BaseLayout',
    presets: [SwaggerUIBundle.presets.apis],
    // Read-only: no operation shows "Try it out". Calls to the live notes go through examples/http.
    supportedSubmitMethods: [],
    // Never send the description to the public validator at validator.swagger.io.
    validatorUrl: null,
    docExpansion: 'list',
    deepLinking: false
  });
});
