import os

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()

# Same 24px / 2px-stroke icon set as the MedConAI design system.
ICONS = {
    "flask": "M9 3h6 M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3 M7.5 15h9",
    "droplet": "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z",
    "file": "M6 3h8l4 4v14H6z M14 3v4h4 M9 12h6 M9 16h6",
    "search": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M20 20l-4-4",
    "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2",
    "check-circle": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M8 12.5l3 3 5-6",
    "alert-circle": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 8v5 M12 16v.01",
    "loader": "M12 3a9 9 0 1 0 9 9",
    "download": "M12 4v11 M7 10l5 5 5-5 M5 20h14",
    "x": "M6 6l12 12 M18 6L6 18",
    "sun": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v2 M12 20v2 M4.9 4.9l1.4 1.4 M17.7 17.7l1.4 1.4 M2 12h2 M20 12h2 M4.9 19.1l1.4-1.4 M17.7 6.3l1.4-1.4",
    "moon": "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z",
    "monitor": "M4 4h16v11H4z M9 20h6 M12 15v5",
    "wifi": "M5 12.5a10 10 0 0 1 14 0 M8.5 16a5 5 0 0 1 7 0 M12 19.5v.01 M2 9a15 15 0 0 1 20 0",
    "wifi-off": "M3 3l18 18 M8.5 16a5 5 0 0 1 7 0 M12 19.5v.01 M5 12.5a10 10 0 0 1 4.2-2.6 M2 9a15 15 0 0 1 5.2-3.1 M14.5 10.2A10 10 0 0 1 19 12.5 M12.5 5A15 15 0 0 1 22 9",
    "sparkle": "M12 2c.6 4.8 2.6 7.4 8 8.5-5.4 1.1-7.4 3.7-8 8.5-.6-4.8-2.6-7.4-8-8.5 5.4-1.1 7.4-3.7 8-8.5z",
}

PILL_ICONS = {"normal": "check-circle", "processing": "loader", "critical": "alert-circle", "neutral": "clock"}


@register.simple_tag
def icon(name, size=20, css_class=""):
    d = ICONS.get(name, ICONS["file"])
    filled = name == "sparkle"
    return format_html(
        '<svg class="mc-icon {}" width="{}" height="{}" viewBox="0 0 24 24" fill="{}" stroke="{}" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{}"/></svg>',
        css_class, size, size, "currentColor" if filled else "none", "none" if filled else "currentColor", d,
    )


@register.simple_tag
def icon_badge(name, size=44):
    return format_html(
        '<span class="mc-iconbadge" style="width:{0}px;height:{0}px">{1}</span>',
        size, icon(name, round(size * 0.5)),
    )


@register.simple_tag
def pill_icon(tone):
    return icon(PILL_ICONS.get(tone, "clock"), 14)


@register.simple_tag
def asset(path):
    """
    {% static %} plus a cache-buster in development. runserver serves files under
    the same URL after they change, so browsers keep the old CSS/JS. Production
    (DEBUG=False) already gets hashed file names from ManifestStaticFilesStorage.
    """
    url = static(path)
    if settings.DEBUG:
        found = finders.find(path)
        if found:
            url += f"?v={int(os.path.getmtime(found))}"
    return url
