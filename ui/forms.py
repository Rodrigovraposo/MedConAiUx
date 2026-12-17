from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils.translation import gettext_lazy as _


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": _("Check your details and try again."),
        "inactive": _("This account is inactive. Ask your lab administrator."),
    }

    remember = forms.BooleanField(
        required=False,
        initial=True,
        label=_("Keep me signed in on this computer"),
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].label = _("Username")
        self.fields["password"].label = _("Password")
        self.fields["username"].widget.attrs.update({
            "class": "mc-field-control",
            "placeholder": _("e.g. lab"),
            "autocomplete": "username",
            "autocapitalize": "none",
        })
        self.fields["password"].widget.attrs.update({
            "class": "mc-field-control",
            "placeholder": _("Your password"),
            "autocomplete": "current-password",
            "aria-describedby": "pass-hint",
        })
