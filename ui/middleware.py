from django.conf import settings


class DefaultLanguageMiddleware:
    """
    Start every visitor in German (settings.LANGUAGE_CODE) instead of the
    browser language. Once someone picks DE/EN/PT, the language cookie wins.
    Must come before django.middleware.locale.LocaleMiddleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.LANGUAGE_COOKIE_NAME not in request.COOKIES:
            request.META.pop("HTTP_ACCEPT_LANGUAGE", None)
        return self.get_response(request)
