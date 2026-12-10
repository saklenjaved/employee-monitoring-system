from django import forms

from accounts.models import Role, User

from .models import Organization


def _check_invitable(email):
    """The Super Admin's email is global and can never be used for an organization account."""
    email = email.strip().lower()
    if User.objects.filter(email=email, role=Role.SUPER_ADMIN).exists():
        raise forms.ValidationError("This email cannot be used.")
    return email


class OrganizationForm(forms.ModelForm):
    """Rename an organization."""

    class Meta:
        model = Organization
        fields = ["name"]
        labels = {"name": "Organization name"}

    def clean_name(self):
        name = self.cleaned_data["name"]
        if Organization.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An organization with this name already exists.")
        return name


class NewCustomerForm(OrganizationForm):
    """A new organization and its first Admin, in one form."""

    admin_full_name = forms.CharField(max_length=200, label="Admin full name")
    admin_email = forms.EmailField(max_length=254, label="Admin email", help_text="We email an 8-digit activation code to this address.")

    def clean_admin_email(self):
        return _check_invitable(self.cleaned_data["admin_email"])


class AdminAccountForm(forms.Form):
    email = forms.EmailField(max_length=254)
    full_name = forms.CharField(max_length=200)

    def __init__(self, organization, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization = organization

    def clean_email(self):
        # The same email may have an account in another organization; only this organization must not have one.
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email, organization=self.organization).exists():
            raise forms.ValidationError("An account with this email already exists in this organization.")
        if User.objects.filter(email=email, role=Role.SUPER_ADMIN).exists():
            raise forms.ValidationError("This email cannot be used.")
        return email


class PickOrganizationAdminForm(forms.Form):
    """Add an Admin from the Admins list: the same fields, plus the organization."""

    organization = forms.ModelChoiceField(
        queryset=Organization.objects.filter(is_active=True), empty_label="Choose an organization"
    )
    email = forms.EmailField(max_length=254)
    full_name = forms.CharField(max_length=200)

    def clean(self):
        data = super().clean()
        organization, email = data.get("organization"), data.get("email")
        if organization and email:
            # The same rules as the form on the organization page.
            check = AdminAccountForm(organization, {"email": email, "full_name": data.get("full_name")})
            if not check.is_valid():
                for error in check.errors.get("email", []):
                    self.add_error("email", error)
            else:
                data["email"] = check.cleaned_data["email"]
        return data


class AdminEditForm(forms.Form):
    """Edit an Admin's name and email. The current account is not counted as a duplicate."""

    email = forms.EmailField(max_length=254)
    full_name = forms.CharField(max_length=200)

    def __init__(self, admin, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.admin = admin

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email, organization=self.admin.organization).exclude(pk=self.admin.pk).exists():
            raise forms.ValidationError("Another account in this organization already uses this email.")
        if User.objects.filter(email=email, role=Role.SUPER_ADMIN).exists():
            raise forms.ValidationError("This email cannot be used.")
        return email
