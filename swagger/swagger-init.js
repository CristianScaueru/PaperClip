// Swagger UI for /api/docs. Loaded from a file, not inline, because the page's
// Content-Security-Policy forbids inline scripts. See api/swagger.py and docs/api/README.md.
//
// "Try it out" is on (LOC-144): requests go to this same instance and change real notes. The API has
// no login, so the page adds no access boundary of its own. The description marks If-Match (PUT, DELETE)
// and Idempotency-Key (POST) as required header parameters, so the page asks for them before it sends.
window.addEventListener('load', function () {
  window.ui = SwaggerUIBundle({
    url: '/api/openapi.json',
    dom_id: '#swagger-ui',
    layout: 'BaseLayout',
    presets: [SwaggerUIBundle.presets.apis],
    supportedSubmitMethods: ['get', 'put', 'post', 'delete'],
    requestInterceptor: function (request) {
      // Swagger UI builds Accept from the documented response types. For an operation whose success has
      // no body (DELETE) that is only application/problem+json, which /api answers with 406.
      if (new URL(request.url, window.location.href).pathname.indexOf('/api/') === 0) {
        request.headers.Accept = 'application/json';
      }
      return request;
    },
    // Never send the description to the public validator at validator.swagger.io.
    validatorUrl: null,
    docExpansion: 'list',
    deepLinking: false
  });
});
