CSP = "default-src 'self'; connect-src 'self' ws: wss:; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization,content-type", "Access-Control-Allow-Methods": "GET,POST,OPTIONS"}


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import HttpResponse

        api = request.path.startswith("/api/")
        length = request.META.get("CONTENT_LENGTH") or "0"
        if api and request.method == "OPTIONS":
            response = HttpResponse(status=204)
        elif not length.isdigit() or int(length) > 10 * 1024:
            response = HttpResponse('{"error":"Request too large"}', status=413, content_type="application/json")
        else:
            response = self.get_response(request)
        headers = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                   "Referrer-Policy": "no-referrer", "Content-Security-Policy": CSP, **(CORS if api else {})}
        for name, value in headers.items():
            response.headers[name] = value
        return response
