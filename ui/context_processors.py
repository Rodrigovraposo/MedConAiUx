from django.conf import settings
from django.utils.translation import get_language

THEME_COOKIE = "mc_theme"

LANG_CODES = {"de": "DE", "en": "EN", "pt": "PT"}
LANG_NAMES = {"de": "Deutsch", "en": "English", "pt": "Português"}


def ui(request):
    theme = request.COOKIES.get(THEME_COOKIE)
    current = (get_language() or settings.LANGUAGE_CODE)[:2]
    return {
        # "light" / "dark" when the user picked one, otherwise the browser decides.
        "theme": theme if theme in ("light", "dark") else "",
        "ui_languages": [
            {"code": code, "short": LANG_CODES.get(code, code.upper()),
             "name": LANG_NAMES.get(code, code), "active": code == current}
            for code, _name in settings.LANGUAGES
        ],
        "app_version": "0.1",
    }
