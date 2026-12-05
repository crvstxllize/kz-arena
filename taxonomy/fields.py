from django import forms
from django.core.exceptions import ValidationError
from django.db import models

from .registry import discipline_choices


class DisciplineCodeField(models.CharField):
    def validate(self, value, model_instance):
        super().validate(value, model_instance)
        if value and value not in dict(discipline_choices(model_instance.DISCIPLINE_CHOICES, include_inactive=True)):
            raise ValidationError("Укажите дисциплину из справочника.", code="invalid_choice")

    def formfield(self, **kwargs):
        def available_choices():
            return [("", "---------"), *discipline_choices(self.model.DISCIPLINE_CHOICES)]

        return forms.ChoiceField(
            choices=available_choices, required=not self.blank,
            label=kwargs.get("label"), help_text=kwargs.get("help_text", self.help_text),
        )
