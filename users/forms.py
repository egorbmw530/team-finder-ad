from django import forms
from django.contrib.auth import (
    authenticate,
    get_user_model,
    password_validation,
)
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.core.exceptions import ValidationError

from common.constants import (
    AVATAR_UPLOAD_FORMATS,
    AVATAR_UPLOAD_MAX_BYTES,
    EMAIL_MAX_LENGTH,
)
from common.validators import normalize_phone

User = get_user_model()


class RegistrationForm(forms.ModelForm):
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("name", "surname", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Этот email уже зарегистрирован.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password"):
            user = User(
                **{
                    key: data.get(key, "")
                    for key in ("name", "surname", "email")
                }
            )
            password_validation.validate_password(data["password"], user)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Email",
        max_length=EMAIL_MAX_LENGTH,
        widget=forms.EmailInput(
            attrs={"autocomplete": "username"},
        ),
    )
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password"},
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        if data.get("email") and data.get("password"):
            self.user = authenticate(
                self.request,
                email=data["email"].lower(),
                password=data["password"],
            )
            if self.user is None:
                raise ValidationError("Неверный email или пароль.")
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "name",
            "surname",
            "email",
            "avatar",
            "about",
            "phone",
            "github_url",
        )
        widgets = {
            "avatar": forms.FileInput(
                attrs={"accept": "image/png,image/jpeg,image/webp"}
            ),
            "about": forms.Textarea(attrs={"rows": 4}),
            "phone": forms.TextInput(attrs={"placeholder": "+79001234567"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise ValidationError("Этот email уже зарегистрирован.")
        return email

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data.get("phone"))
        if (
            phone
            and User.objects.filter(phone=phone)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise ValidationError("Этот телефон уже указан другим участником.")
        return phone

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and hasattr(avatar, "content_type"):
            if avatar.size > AVATAR_UPLOAD_MAX_BYTES:
                raise ValidationError("Максимальный размер аватара: 5 МБ.")
            if avatar.image.format not in AVATAR_UPLOAD_FORMATS:
                raise ValidationError("Используйте PNG, JPEG или WebP.")
        return avatar


class AdminUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "name", "surname")


class AdminUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"

    def clean_phone(self):
        return normalize_phone(self.cleaned_data.get("phone"))
